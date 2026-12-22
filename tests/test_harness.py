"""Bộ thử chính cái harness: thiết kế hỏng PHẢI bị bắt, kết quả cũ/thiếu PHẢI bị từ chối.
  python tests/test_harness.py          nhanh, vài giây
  python tests/test_harness.py --slow   dựng thêm các thiết kế cố ý hỏng (khoảng 1 phút)"""
import copy, hashlib, json, os, shutil, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R, R + "/harness"]
import cfg as K, harness as H
G = json.load(open(R + "/configs/fbga2597.json", encoding="utf-8")); n = [0, 0]
def ok(ten, x): n[0 if x else 1] += 1; print(("ok    " if x else "HỎNG  ") + ten)
def sua(**kv):
    c = copy.deepcopy(G)
    for k, v in kv.items(): a, b = k.split("__"); c[a][b] = v
    return c
# Đổi ngưỡng là quyết định của con người: sửa gates.json thì phải sửa cả dấu này và nói rõ lý do trong commit.
KHOA = "d4ad153bd2030d4f"
ok("gates.json chưa bị nới", hashlib.sha256(json.dumps(K.GATES, sort_keys=True).encode()).hexdigest()[:16] == KHOA)
ok("cấu hình gốc hợp lệ", not K.check(G))
ok("chặn thiếu khoá", any("mass_g" in e for e in K.check({**G, "chip": {k: v for k, v in G["chip"].items() if k != "mass_g"}})))
ok("chặn khoá lạ", any("unknown" in e for e in K.check(sua(tray__flor=2))))
ok("chặn trị vô lý (nhầm đơn vị)", bool(K.check(sua(chip__x=5.25))))
ok("chặn số không khai nguồn", bool(K.check(sua(chip__source={}))))
ok("chặn gờ đỡ chạm vùng bi", any("balls" in e for e in K.check(sua(tray__ledge_in=1.0))))
ok("chặn ghi datasheet mà không có bằng chứng", any("evidence.mass_g" in e for e in K.check(sua(chip__source={**G["chip"]["source"], "mass_g": "datasheet"}))))
ok("chặn giả định khi chưa tìm trên mạng", any("Search the web first" in e for e in K.check(sua(chip__search_log=[]))))
ok("nguồn chưa đối chiếu được thì vẫn là giả định", any("ball_pitch" in x for x in K.assumed(G)) and not any("ball_pitch" in x for x in K.assumed(G, {"ball_pitch": ""})))
os.environ["TRAY_CONFIG"] = R + "/configs/fbga2597.json"; import importlib; importlib.reload(K); import evidence as EV; del os.environ["TRAY_CONFIG"]
kho = {"u": b"<p>Body 52.5 x 52.5 mm,\n1-mm ball pitch</p>"}
ok("trích đúng thì nhận", EV.kiem("ball_pitch", 1.0, dict(url="u", quote="1-mm ball pitch"), kho) == "")
ok("trích bịa thì loại", "not found" in EV.kiem("mass_g", 40, dict(url="u", quote="Weight: 40 g typical"), kho))
ok("trích thật nhưng khác số thì loại", "does not contain" in EV.kiem("ball_pitch", .8, dict(url="u", quote="1-mm ball pitch"), kho))
v = {k: x[1] for k, x in K.GATES["sim"].items()}
ok("cổng: đúng ngưỡng thì đạt", all(x[0] for x in K.judge("sim", v).values()))
ok("cổng: chip rơi ra thì trượt", not K.judge("sim", {**v, "covered_escapes": 1})["covered_escapes"][0])
ok("cổng: NaN thì trượt", not K.judge("sim", {**v, "seat_offset_mm": float("nan")})["seat_offset_mm"][0])
try: K.judge("sim", {"covered_escapes": 0}); x = False
except SystemExit: x = True
ok("cổng: bước giấu bớt kết quả thì lỗi", x)
# chấm điểm bằng kết quả giả lập trong thư mục tạm
c = sua(); c["name"] = "tu_kiem"; cp = R + "/out/tu_kiem.json"; o = R + "/out/tu_kiem"; os.makedirs(o, exist_ok=True); json.dump(c, open(cp, "w"))
def gia(st):
    for b, g in K.GATES.items(): json.dump(dict(stamp=st, gates=K.judge(b, {k: x[1] for k, x in g.items()})), open(f"{o}/{b}.json", "w"))
gia(K.stamp(cp)); ok("đạt hết mô phỏng vẫn chỉ là SIMULATED_ONLY", H.cham(cp, c, o)["verdict"] == "SIMULATED_ONLY")
gia("cu"); ok("kết quả cũ bị bỏ -> INCOMPLETE", H.cham(cp, c, o)["verdict"] == "INCOMPLETE")
shutil.rmtree(o); os.remove(cp)
r = subprocess.run([sys.executable, R + "/harness.py", "release"], capture_output=True, text=True)
ok("release bị từ chối khi chưa đo/thử thật", r.returncode == 3 or "VERIFIED" in r.stdout and "REFUSED" not in r.stdout)
if "--slow" in sys.argv:
    ca = [("goc", sua(tray__ledge_long=48.), "build.ledge_to_corner_mm"), ("bi", sua(tray__ball_clearance=2.), "build.hard_stop_before_balls_mm"), ("nap", sua(chip__lid_size=43.), "build.pad_covers_lid_mm"), ("ngon", sua(tray__finger_width=34.), "build.short_ledge_length_mm"),
          ("long", sua(tray__preload=-.3), "fem.loose_chip_percent"), ("cung", sua(tray__floor=5.), "fem.worst_hold_force_N")]
    P = []
    for t, c, g in ca:
        c["name"] = "hong_" + t; f = f"{R}/out/hong_{t}.json"; json.dump(c, open(f, "w")); P.append((t, g, f, subprocess.Popen([sys.executable, R + "/harness.py", g.split(".")[0], "--config", f], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    for t, g, f, p in P:
        s = p.communicate()[0]; ok(f"thiết kế hỏng '{t}' bị bắt ở {g}", p.returncode == 1 and "failed: " + g in s)
        if n[1] and p.returncode != 1: print(s[-800:])
        shutil.rmtree(f[:-5], ignore_errors=True); os.remove(f)
print(f"{n[0]} đạt, {n[1]} hỏng"); sys.exit(bool(n[1]))
