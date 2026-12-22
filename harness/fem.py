"""FEM (tứ diện bậc 2) cho tấm ép và chốt gài + Monte Carlo dung sai + sốc. N, mm, MPa."""
import numpy as np,gmsh,tempfile,cadquery as cq
from skfem import *; from skfem.helpers import *
from skfem.models.elasticity import linear_elasticity,lame_parameters
import model as K
from cfg import C,save
_m=C["material"]; E,NU=_m["E_MPa"],_m["nu"]
def luoi(s,h):
    d=tempfile.mkdtemp(); cq.exporters.export(s,d+"/a.step"); gmsh.initialize(); gmsh.option.setNumber("General.Terminal",0)
    gmsh.model.occ.importShapes(d+"/a.step"); gmsh.model.occ.synchronize(); gmsh.option.setNumber("Mesh.MeshSizeMax",h); gmsh.option.setNumber("Mesh.MeshSizeMin",h*.5)
    gmsh.model.mesh.generate(3); t,x,_=gmsh.model.mesh.getNodes(); et=gmsh.model.mesh.getElementsByType(4)[1].reshape(-1,4)
    m={a:i for i,a in enumerate(t)}; e=np.vectorize(m.get)(et); X=x.reshape(-1,3); gmsh.finalize()
    u,inv=np.unique(e,return_inverse=True); return MeshTet(X[u].T,inv.reshape(e.shape).T)
def giai(m,ngam,day,huong):
    """ngam/day: hàm chọn điểm; đặt chuyển vị 1 mm theo 'huong' tại 'day'. Trả độ cứng, ứng suất von Mises 99,5%."""
    ib=Basis(m,ElementVector(ElementTetP2())); A=linear_elasticity(*lame_parameters(E,NU)).assemble(ib)
    X=ib.doflocs; c=np.arange(ib.N)%3; comp=np.zeros(ib.N,int)
    for k in range(3):
        comp[ib.nodal_dofs[k]]=k; comp[ib.edge_dofs[k]]=k
    f=np.where(ngam(X))[0]; p=np.where(day(X)&(comp==huong))[0]; u=np.zeros(ib.N); u[p]=1
    u=solve(*condense(A,x=u,D=np.union1d(f,p))); R=(A@u)[p].sum()
    w=ib.interpolate(u); e=sym_grad(w); la,mu=lame_parameters(E,NU); s=2*mu*e.value if hasattr(e,'value') else 2*mu*e
    tr=e[0,0]+e[1,1]+e[2,2]; s=s+la*np.einsum('ij,kl->ijkl',np.eye(3),tr)
    sd=s-np.einsum('ij,kl->ijkl',np.eye(3),(s[0,0]+s[1,1]+s[2,2])/3); vm=np.sqrt(1.5*np.einsum('ijkl,ijkl->kl',sd,sd))
    return R,np.percentile(vm.max(1),99.5),m.t.shape[1]
if __name__=="__main__":
    b=max(K.CX,K.CY)/2+3.7; q=K.NAP/2
    san=K.box(-b,b,-b,b,0,K.SAN).cut(K.khe_san())
    kt,st,n1=giai(luoi(san,1.7),lambda X:(abs(X[0])>b-3)|(abs(X[1])>b-3),lambda X:(abs(X[0])<=q)&(abs(X[1])<=q)&(X[2]<.01),2)
    kl,sl,n2=giai(luoi(K.lo_xo(),1.3),lambda X:X[0]<K.X0+.01,lambda X:(X[1]<K.YB-K.NG+.05)&(abs(X[0]-K.XL+2.5)<.7),1); kl=abs(kl)
    Fr=4*kl*K.NG/np.tan(np.arctan(K.G30)-np.arctan(_m["friction"]))
    t={k:v for k,v in C["tolerance_3sigma"].items() if k!="source"}; r=np.random.default_rng(1); g=lambda k:r.normal(0,t[k]/3,400000)
    d=K.EP+g("chip_height")+g("print_height")-(g("chip_size")+g("pocket_size"))/2+g("floor_warp")+g("first_layer")
    lo,hi=np.percentile(d,[.15,99.85]); xau=K.EP+sum(t.values())-(t["chip_size"]+t["pocket_size"])/2
    long_=float(np.mean(d<=0)*100); m=C["chip"]["mass_g"]/1000; cu=K.H-(K.Z0+K.DE); al=_m["allow_stress_MPa"]
    f=lambda x:round(float(x),2)
    # Phân tích "nếu số giả định sai": bắt buộc có trong báo cáo, không phụ thuộc ai nhớ làm
    def neu(ten,dh=0.,e=1.,mu=_m["friction"],mm=1.):
        Fx=4*kl*e*K.NG/np.tan(np.arctan(K.G30)-np.arctan(mu)); lx=max(0,K.EP+dh)
        return dict(case=ten,hold_N=f(kt*e*lx),worst_hold_N=f(kt*e*(xau+dh)),latch_SF=f(Fx/(4*kt*e*(xau+dh))),keeps_contact_to_g=f(kt*e*lx/(m*mm)/9.81),
          verdict="LOOSE" if lx<=0 else "OVERLOAD" if kt*e*(xau+dh)>10 or Fx/(4*kt*e*(xau+dh))<1.5 else "ok")
    WI=[neu("height_total did not include balls",dh=K.BI),neu("chip 0.3 mm taller",dh=.3),neu("chip 0.3 mm shorter",dh=-.3),neu("chip 0.5 mm shorter",dh=-.5),
        neu("PETG 40% softer (heat, creep)",e=.6),neu("PETG 25% stiffer",e=1.25),neu("friction 0.10",mu=.10),neu("chip twice as heavy",mm=2)]
    save("fem",dict(pad_stiffness=f(kt),latch_stiffness=f(kl),latch_release_N=f(Fr),elements=[n1,n2],
      hold_force_N=dict(nominal=f(kt*K.EP),low=f(kt*max(lo,0)),high=f(kt*hi),worst=f(kt*xau)),lift_worst_mm=f(xau),g_keep_contact=f(kt*K.EP/m/9.81),g_hard_stop=f(kt*(K.EP+cu)/m/9.81),what_if=WI,gates={
      "loose_chip_percent":f(long_),"worst_hold_force_N":f(kt*xau),"latch_safety_factor":f(Fr/(4*kt*xau)),
      "latch_stress_ratio":f(sl*K.NG/al),"pad_stress_ratio_at_hard_stop":f(st*(K.EP+cu)/al)}))
    for w in WI: print("  what-if",w)
