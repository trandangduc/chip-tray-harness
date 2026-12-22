"""Mô hình khay 4 chip, tham số hoá bằng CadQuery. Đơn vị mm. Mọi số liệu lấy từ configs/*.json."""
import cadquery as cq
from cfg import C, OUT, save
_c, _t = C["chip"], C["tray"]
CX, CY, CH, BI, DE, NAP = _c["x"], _c["y"], _c["height_total"], _c["ball_height"], _c["substrate_thickness"], _c["lid_size"]
SAN, HO_BI, EP = _t["floor"], _t["ball_clearance"], _t["preload"]
NGON, KHE, LUI = _t["finger_width"], _t["finger_gap"], _t["corner_relief"]
MEP_T, MEP_N, R = _t["ledge_in"], _t["ledge_out"], _t["corner_radius"]
GD = _t["ledge_long"]                     # gờ đỡ dài
GN = CY/2-6.3-NGON/2                      # gờ đỡ ngắn hai bên hốc ngón tay (góc hở 6 mm)
YN = NGON/2+.3+GN/2                       # tâm gờ ngắn
PX, PY = CX/2+KHE/2, CY/2+_t["wall_y"]    # tâm ổ chip
W, L = 2*(PX+CX/2+17.5), 2*(PY+CY/2+9.4)
Z0 = SAN+HO_BI+BI                         # mặt dưới đế chip
H = SAN+HO_BI+CH-EP                       # bước chồng; nắp chip nhô EP để tấm ép có lực
KS, TAY = _t["pad_slot"], _t["pad_arm_width"]
TAM = min(CX, CY)/2-MEP_T-.35-2*KS-TAY    # nửa cạnh tấm ép

def box(x0,x1,y0,y1,z0,z1):
    return cq.Workplane("XY").box(x1-x0,y1-y0,z1-z0,centered=False).translate((x0,y0,z0))

def ke(w, dai, truc, dau):
    """Gờ đỡ: mặt vát 45 độ, chip chạm bằng đường mép. w=kích thước chip theo trục đỡ."""
    a = w/2
    pts = [(a+LUI+.6,SAN-.4),(a-MEP_T,SAN-.4),(a-MEP_T,Z0-MEP_T),(a+MEP_N,Z0+MEP_N),
           (a+MEP_N,H-1.2),(a+MEP_N+1.2,H),(a+LUI+.6,H)]
    s = cq.Workplane("XZ").polyline(pts).close().extrude(dai/2, both=True)
    return s.rotate((0,0,0),(0,0,1),{('x',1):0,('x',-1):180,('y',1):90,('y',-1):-90}[(truc,dau)])

# ---- CHỐT GÀI: lò xo nằm ngang, uốn trong mặt phẳng lớp in ----
KG, KT = 1.0, _t["latch_thickness"]                      # khe sau lò xo, bề dày lò xo
X0, XL = 6.0, W/2-37                     # gốc, đầu lò xo
YB = L/2-KG-KT                         # mặt thân khay sau lò xo
G30 = 0.577                            # mặt móc nghiêng 30 độ so với phương ngang
NG = 1.0                               # nấc ăn vào thân khay trên
def lo_xo():
    ht = H+4.4
    # mặt bên: đáy đầu lò xo vát 45 độ, chừa chỗ cho nấc khay dưới
    p = [(X0-1,0),(XL-10,0),(XL,10.0),(XL,ht),(XL-5,ht),(XL-5,H),(X0-1,H)]
    th = cq.Workplane("XZ",origin=(0,L/2,0)).polyline(p).close().extrude(KT)
    n = [(L/2-KT+.01,H+.3),(YB,H+.3+KG),(YB-NG,H+.3+KG+NG*G30),(YB-NG,H+2.65),(YB+.4,ht),(L/2-KT+.01,ht)]
    nac = cq.Workplane("YZ",origin=(XL-5,0,0)).polyline(n).close().extrude(5)
    prof = cq.Workplane("XZ",origin=(0,L/2+5,0)).polyline(p).close().extrude(20)
    # vát mép ngoài đỉnh chốt
    return th.union(nac.intersect(prof))
def ranh():
    e = .15                            # ép sẵn 0,15 để hết rơ
    zb = .3+KG+e
    n = [(YB+.5,zb-.5*G30),(YB-NG-.4,zb+(NG+.4)*G30),(YB-NG-.4,3.3),(YB+.5,3.3+NG+.9)]
    return cq.Workplane("YZ",origin=(XL-5.8,0,0)).polyline(n).close().extrude(6.6)
def guong(s):
    a = s.union(s.mirror("YZ")); return a.union(a.mirror("XZ"))

CHOT = [(W/2-9,L/2-12),(-W/2+9,L/2-12),(-W/2+9,-L/2+12),(W/2-9,-L/2+18)]   # 1 chốt lệch -> không lắp ngược được
def khe_san():
    """Khe cắt sàn: tấm ép vuông treo bằng 4 tay lò xo kiểu chong chóng."""
    a,b = TAM+KS, TAM+KS+TAY
    m = box(TAM,a,-(b+KS),TAM-4,-1,SAN+.01).union(box(b,b+KS,-(TAM-1),a,-1,SAN+.01))
    k = m
    for g in (90,180,270): k = k.union(m.rotate((0,0,0),(0,0,1),g))
    return k
def khay():
    b = cq.Workplane("XY").rect(W,L).extrude(H).edges("|Z").fillet(R)
    b = b.faces("<Z").edges().chamfer(1.0).faces(">Z").edges().chamfer(0.8)
    for sx in (-1,1):
        for sy in (-1,1):
            x,y = sx*PX, sy*PY
            o = cq.Workplane("XY",origin=(x,y,SAN)).rect(CX+2*LUI,CY+2*LUI).extrude(H).edges("|Z").fillet(2)
            b = b.cut(o)
    for sy in (-1,1):                  # hốc ngón tay: khe giữa + 2 bên
        for x0,x1 in ((-KHE/2-3,KHE/2+3),(PX+CX/2-1,W/2-3),(-(W/2-3),-(PX+CX/2-1))):
            h = box(x0,x1,sy*PY-NGON/2,sy*PY+NGON/2,SAN,H+1).edges("|Z").fillet(2.5)
            b = b.cut(h)
    for sx in (-1,1):
        for sy in (-1,1):
            x,y = sx*PX, sy*PY
            for d in (-1,1):
                b = b.union(ke(CY,GD,'y',d).translate((x,y,0)))
                for t in (-1,1):       # 2 gờ ngắn 2 bên hốc ngón tay, cách góc 6 mm
                    b = b.union(ke(CX,GN,'x',d).translate((x,y+t*YN,0)))
            b = b.cut(khe_san().translate((x,y,0)))
            # dấu chân A1: tam giác chìm trên mặt khay
            tx,ty = x-CX/2-LUI-3.4, y+CY/2-9
            b = b.cut(cq.Workplane("XY",origin=(0,0,H-.6)).polyline([(tx-1.8,ty+2.2),(tx+2,ty+2.2),(tx-1.8,ty-1.6)]).close().extrude(2))
    b = b.cut(guong(box(X0,XL+11,YB,L/2+1,-1,H+1))).cut(guong(ranh())).union(guong(lo_xo()))
    for (x,y) in CHOT:                 # chốt côn + lỗ côn, trần lỗ vát 45 độ
        b = b.union(cq.Workplane("XY",origin=(x,y,H-.5)).circle(3.6).workplane(offset=4.0).circle(2.5).loft())
        lo = cq.Workplane("XY",origin=(x,y,-.01)).circle(3.85).workplane(offset=3.8).circle(2.8).loft()
        lo = lo.union(cq.Workplane("XY",origin=(x,y,3.78)).circle(2.8).workplane(offset=1.6).circle(1.2).loft())
        b = b.cut(lo)
    return b
def chip():
    z=SAN+HO_BI
    de = cq.Workplane("XY",origin=(0,0,z+BI)).rect(CX,CY).extrude(DE)
    nap = cq.Workplane("XY",origin=(0,0,z+BI+DE)).rect(NAP,NAP).extrude(CH-BI-DE).edges("|Z").fillet(2)
    bi = cq.Workplane("XY",origin=(0,0,z)).rect(_c["ball_field"],_c["ball_field"]).extrude(BI)   # khối bao vùng bi
    return de,nap,bi

def nhin_nho(f):
    """Diện tích mặt nhô dốc hơn 45 độ, bỏ mặt đáy."""
    import trimesh, numpy as np
    m = trimesh.load(f); n = m.face_normals; z = m.triangles_center[:,2]
    q = (n[:,2] < -np.cos(np.radians(44))) & (z > .05)
    return bool(m.is_watertight), round(float(m.area_faces[q].sum()),1)

if __name__ == "__main__":
    import os
    k = khay(); s = k.val(); bb = s.BoundingBox(); p = lambda f: os.path.join(OUT, f)
    V = lambda a,b: round(a.intersect(b).val().Volume(),3) if a.intersect(b).solids().size() else 0
    de,nap,bi = chip(); P = lambda c: c.translate((PX,PY,0)); tren = k.translate((0,0,H))
    can = [q.Volume() for q in k.intersect(tren).solids().vals()]
    cq.exporters.export(k,p("tray.step")); cq.exporters.export(k,p("tray.stl"),tolerance=.03,angularTolerance=.15)
    a = cq.Assembly(); a.add(k,name="tray_lower",color=cq.Color(.85,.82,.75)); a.add(tren,name="tray_upper",color=cq.Color(.95,.5,.2))
    for i,(sx,sy) in enumerate([(1,1),(1,-1),(-1,1),(-1,-1)]):
        for n,c,col in zip(("substrate","lid","balls"),(de,nap,bi),((.05,.4,.35),(.75,.75,.72),(.8,.8,.5))): a.add(c.translate((sx*PX,sy*PY,0)),name=f"chip{i}_{n}",color=cq.Color(*col))
    a.export(p("assembly.step"))
    kin,nho = nhin_nho(p("tray.stl")); so = k.solids().size(); ho = round(P(bi).val().distance(s),3)
    goc = round(min(CX/2-GD/2, CY/2-YN-GN/2),2); chan = round(H-(Z0+DE),2); cam = V(k,P(de))+V(k,P(nap))+V(k,P(bi))
    save("build", dict(size=[round(bb.xlen,2),round(bb.ylen,2),round(bb.zlen,2)], pitch_z=round(H,3), chip_pitch=[2*PX,2*PY],
      volume_cm3=round(s.Volume()/1000,1), pad_size=round(2*TAM,2), H=H, PX=PX, PY=PY, Z0=Z0, TAM=TAM, hard_stop=chan, gates={
      "solids": so, "watertight": int(kin and s.isValid()), "tray_chip_collision_mm3": cam, "ball_to_tray_mm": ho,
      "ledge_to_corner_mm": goc, "short_ledge_length_mm": round(GN,2), "pad_covers_lid_mm": round(TAM-NAP/2,2),
      "hard_stop_before_balls_mm": round(HO_BI-EP-chan,2), "stack_contact_zones": len(can), "stack_contact_max_mm3": round(max(can or [0]),2), "steep_overhang_mm2": nho}))
