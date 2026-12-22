"""MuJoCo: 1 ổ chip, khay đứng yên, đổi hướng trọng lực + gia tốc quán tính (tương đương lắc cả khay)."""
import os
os.environ.setdefault("OMP_NUM_THREADS","1")
import mujoco,numpy as np,model as K
from cfg import C,save,load
from concurrent.futures import ProcessPoolExecutor as PP
M=.001; _f=load("fem")
if not _f: raise SystemExit("Chưa có kết quả fem khớp cấu hình hiện tại: chạy bước fem trước")
KT=_f["pad_stiffness"]*1000   # N/m, lấy từ FEM
_c=C["chip"]; MC=_c["mass_g"]/1000; LO=.04; EP0=K.EP
def hop(x0,x1,y0,y1,z0,z1,t=""): 
    return f'<geom type="box" pos="{(x0+x1)/2*M} {(y0+y1)/2*M} {(z0+z1)/2*M}" size="{(x1-x0)/2*M} {(y1-y0)/2*M} {(z1-z0)/2*M}" {t}/>'
BN=max(K.CX,K.CY)/2+2.7
def model(ep,nap=True,mu=C["material"]["friction"]):
    a_s=[];g=[];dH=K.EP-ep; H=K.H+dH
    def go(ten,w,dai,rot,x,y):
        a=w/2; p=[(a-.5,K.SAN),(a-.5,K.Z0-.5),(a+.5,K.Z0+.5),(a+2.6,K.Z0+.5),(a+2.6,K.SAN)]
        v=" ".join(f"{u*M} {s*dai/2*M} {z*M}" for s in(-1,1) for u,z in p)
        a_s.append(f'<mesh name="{ten}" vertex="{v}"/>'); e=f'euler="0 0 {rot}" pos="{x*M} {y*M} 0"'
        c,s_=np.cos(np.radians(rot)),np.sin(np.radians(rot)); cx=a+1.55
        g.append(f'<geom type="mesh" mesh="{ten}" {e}/><geom type="box" euler="0 0 {rot}" pos="{(x+c*cx)*M} {(y+s_*cx)*M} {(K.Z0+.5+H)/2*M}" size="{1.05*M} {dai/2*M} {(H-K.Z0-.5)/2*M}"/>')
    n=0
    for r in(90,-90): go(f"k{n}",K.CY,K.GD,r,0,0); n+=1
    for r in(0,180):
        for t in(-1,1): go(f"k{n}",K.CX,K.GN,r,0,t*K.YN); n+=1
    tren=tam=""
    if nap:
        b=K.TAM+2*K.KS+K.TAY;B=BN;t2=H+K.SAN;tren="".join([hop(b,B,-B,B,H,t2),hop(-B,-b,-B,B,H,t2),hop(-b,b,b,B,H,t2),hop(-b,b,-B,-b,H,t2)])
        tam=f'<body name="tam"><joint name="tam" type="slide" axis="0 0 1" stiffness="{KT}" damping="1.0" range="0 0.01" limited="true"/>{hop(-K.TAM,K.TAM,-K.TAM,K.TAM,H,H+K.SAN,chr(109)+"ass=\"0.005\"")}</body>'
    z=K.SAN+K.HO_BI; q=K.NAP/2
    f=_c["ball_field"]/2; a,b_=z+K.BI,z+K.BI+K.DE; ms=lambda p:f'mass="{MC*p}"'
    chip=hop(-K.CX/2,K.CX/2,-K.CY/2,K.CY/2,a,b_,ms(.25))+hop(-q,q,-q,q,b_,z+K.CH,ms(.70))+hop(-f,f,-f,f,z,a,ms(.05))
    return mujoco.MjModel.from_xml_string(f'''<mujoco><compiler angle="degree"/><option timestep="0.00005" cone="elliptic" integrator="implicitfast" iterations="60"/>
    <default><geom friction="{mu} 0.0001 0.0001" solref="0.0003 1" solimp="0.95 0.99 0.00005" margin="0"/></default>
    <asset>{"".join(a_s)}</asset><worldbody>{hop(-BN,BN,-BN,BN,0,K.SAN)}{"".join(g)}{tren}{tam}<body name="chip"><freejoint/>{chip}</body></worldbody></mujoco>'''),H
def chay(ten,ep,f,T,nap=True):
    m,H=model(ep,nap); d=mujoco.MjData(m); G=9.81; j=mujoco.mj_name2id(m,3,"tam") if nap else -1; ic=mujoco.mj_name2id(m,1,"chip"); qa=m.jnt_qposadr[m.body_jntadr[ic]]
    if nap: d.qpos[m.jnt_qposadr[j]]=max(ep,0)*M
    m.opt.gravity[:]=(0,0,-G)
    for _ in range(4000): mujoco.mj_step(m,d)
    p0=d.qpos[qa:qa+3].copy(); mx=np.zeros(3); nang=0; roi=None
    for i in range(int(T/m.opt.timestep)):
        t=i*m.opt.timestep; m.opt.gravity[:]=np.asarray(f(t))*G; mujoco.mj_step(m,d)
        u=(d.qpos[qa:qa+3]-p0)/M; mx=np.maximum(mx,abs(u))
        if nap: nang=max(nang,d.qpos[m.jnt_qposadr[j]]/M)
        if abs(u).max()>6: roi=t; break
    if roi is None:
        m.opt.gravity[:]=(0,0,-G)
        for _ in range(8000): mujoco.mj_step(m,d)
    c=(d.qpos[qa:qa+3]-p0)/M
    return ten,ep,mx.round(2),c.round(2),round(nang,2),roi
D=dict(xuong=(0,0,-1),len=(0,0,1),ngang_x=(1,0,0),ngang_y=(0,1,0),cheo=(.577,.577,.577))
def xung(h,a,t0=.011):
    h=np.array(h,float); return lambda t:np.array([0,0,-1.])+(h*a*np.sin(np.pi*t/t0) if t<t0 else 0)
def huong(h): return lambda t:np.array(h,float)
def rung(grms,seed=0):
    r=np.random.default_rng(seed); f=np.linspace(5,200,60); ph=r.uniform(0,6.283,(3,60)); A=grms*np.sqrt(2/60)
    return lambda t:np.array([0,0,-1.])+(A*np.sin(2*np.pi*f*t+ph)).sum(1)
def lat(T): return lambda t:np.array([0,np.sin(2*np.pi*t/T),-np.cos(2*np.pi*t/T)])
def viec(k):
    loai,a,ep=k
    if loai=="up": return chay("lật úp 1 s",ep,huong((0,0,1)),1.)
    if loai=="canh": return chay("dựng đứng 1 s",ep,huong((1,0,0)),1.)
    if loai=="quay": return chay("quay 360 độ trong 1 s",ep,lat(1.),1.)
    if loai=="rung": return chay(f"rung ngẫu nhiên {a} g rms 5-200 Hz",ep,rung(a),1.5)
    if loai=="nghieng": return chay(f"KHÔNG nắp, nghiêng {a} độ",ep,huong((0,np.sin(np.radians(a)),-np.cos(np.radians(a)))),.5,False)
    return chay(f"sốc {a} g / 11 ms hướng {loai}",ep,xung(D[loai],a),.06)
GOC=dict(k=lambda t:0.,lat=lambda t:t/3*360,mo=lambda t:min(90,t/1.5*90))
def nghieng(t): a=np.radians(GOC["mo"](t)); return np.array([0,np.sin(a),-np.cos(a)])
def ghi(a):
    """Ghi quỹ đạo cho trình xem web."""
    ten,T,nap,N,gk=a; F=dict(lat=lat(3.),rung=rung(3),soc=xung((0,0,1),30),ngang=xung((0,1,0),30),mo=nghieng)[ten]; goc=GOC[gk]
    m,_=model(EP0,nap); d=mujoco.MjData(m); j=m.jnt_qposadr[mujoco.mj_name2id(m,3,"tam")] if nap else None
    q=m.jnt_qposadr[m.body_jntadr[mujoco.mj_name2id(m,1,"chip")]]
    if nap: d.qpos[j]=EP0*M
    m.opt.gravity[:]=(0,0,-9.81)
    for _ in range(4000): mujoco.mj_step(m,d)
    n=int(T/m.opt.timestep); Q=[]; b=max(1,n//N)
    for i in range(n):
        t=i*m.opt.timestep
        if i%b==0: Q.append([round(float(v)/M,3) for v in d.qpos[q:q+3]]+[round(float(v),5) for v in d.qpos[q+3:q+7]]+[round(float(d.qpos[j]/M),3) if nap else 0,round(goc(t),2)])
        m.opt.gravity[:]=np.asarray(F(t))*9.81; mujoco.mj_step(m,d)
        if abs(d.qpos[q:q+3]).max()/M>70: break
    return ten,dict(T=round(i*m.opt.timestep,4),k=Q)
if __name__=="__main__":
    import json
    from cfg import OUT
    v=[(l,0,e) for l in("up","canh","quay") for e in(EP0,LO)]+[("rung",a,e) for a in(1.5,3) for e in(EP0,LO)]
    v+=[(h,a,EP0) for a in(15,30,50) for h in D]+[(h,30,LO) for h in("len","cheo")]+[("nghieng",a,EP0) for a in(40,60,75,90)]
    V=[("lat",3.,True,120,"lat"),("rung",.5,True,400,"k"),("soc",.09,True,240,"k"),("ngang",.06,True,240,"k"),("mo",2.6,False,300,"mo")]
    with PP(max(1,min(6,(os.cpu_count() or 2)-1))) as p:
        ph=[p.submit(ghi,x) for x in V]; R=list(p.map(viec,v)); phim=dict(x.result() for x in ph)
    B=[dict(case=r[0],preload=r[1],max_move=r[2].tolist(),final_offset=r[3].tolist(),pad_lift=r[4],escaped=r[5] is not None) for r in R]
    for b in B: print(f"  {b['case']:36s} preload={b['preload']:.2f} max={b['max_move']} final={b['final_offset']} {'ESCAPED' if b['escaped'] else ''}")
    json.dump(phim,open(os.path.join(OUT,"motion.json"),"w"),separators=(",",":"))
    co=[b for b in B if "KHÔNG" not in b["case"]]; tinh_=[b for b in co if b["preload"]==EP0 and "1 s" in b["case"]]
    lech=max(max(map(abs,b["final_offset"])) for b in co); nang=max(b["pad_lift"] for b in co)
    save("sim",dict(cases=B,gates={
      "covered_escapes":sum(b["escaped"] for b in co),"seat_offset_mm":lech,
      "static_flip_movement_mm":max(max(b["max_move"]) for b in tinh_),"pad_to_upper_balls_mm":round(K.HO_BI-nang,2)}))
