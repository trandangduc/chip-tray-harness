"""Nạp + kiểm cấu hình, chấm cổng, đóng dấu kết quả. Mọi bước đều đi qua đây."""
import glob, hashlib, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATES = json.load(open(os.path.join(ROOT, "harness", "gates.json")))
SOURCES = ("measured", "datasheet", "requirement", "assumed")
# khoá: (min, max). Thiếu khoá, thừa khoá hay ngoài dải -> dừng, không đoán.
SCHEMA = {
 "chip": dict(x=(20,80), y=(20,80), height_total=(1,10), ball_height=(.1,1.5), substrate_thickness=(.3,4), lid_size=(8,75), ball_field=(5,79), ball_pitch=(.3,2), balls_per_side=(3,120), ball_diameter=(.1,1.2), mass_g=(1,300)),
 "tray": dict(floor=(1.2,6), ball_clearance=(1,8), preload=(-.5,1.5), finger_width=(14,40), finger_gap=(16,40), wall_y=(3,15), corner_relief=(1,4), ledge_in=(.2,1.5), ledge_out=(.2,1.5), ledge_long=(8,60), pad_arm_width=(1.6,8), pad_slot=(.4,1.5), latch_thickness=(1.6,3.5), corner_radius=(1,12)),
 "material": dict(E_MPa=(500,5000), nu=(.2,.48), allow_stress_MPa=(5,80), density=(.9,2), friction=(.05,.5)),
 "tolerance_3sigma": dict(chip_height=(.02,1), print_height=(.05,1), chip_size=(.02,1), pocket_size=(.05,1), floor_warp=(.03,1), first_layer=(.03,1)),
 "print": dict(nozzle=(.2,1), layer=(.05,.4), first_layer=(.1,.5), perimeters=(2,10), bottom_solid_layers=(3,60), elephant_foot=(0,.5), brim=(0,20), bed_x=(100,600), bed_y=(100,600), temp=(180,300), bed_temp=(20,120)),
}
EXTRA = {"chip": {"source", "notes", "part", "evidence", "search_log"}, "tray": set(), "material": {"source"}, "tolerance_3sigma": {"source"}, "print": {"infill"}}

# Tìm gì cho từng số còn thiếu. In ra cho AI, không trông vào việc nó tự nhớ.
HINT = dict(x="package outline drawing, dimension D", y="package outline drawing, dimension E", height_total="package outline drawing, dimension A (does it include balls?)", ball_height="package outline drawing, A1 / standoff",
  substrate_thickness="package outline drawing, A2 minus lid, or side-view photo", lid_size="package outline drawing or a scaled top-view photo", ball_field="(balls_per_side - 1) x pitch + ball diameter", ball_pitch="package drawing, dimension e",
  balls_per_side="ball map / pinout", ball_diameter="package drawing, dimension b", mass_g="material declaration or distributor page")

def check_search(h, src):
    e = []; part = h.get("part"); log = h.get("search_log", []); ev = h.get("evidence", {})
    if not isinstance(part, str): return ['chip.part: give the manufacturer part number, or "" if there is no real part']
    for k, s in src.items():
        if s == "datasheet":
            v = ev.get(k, {})
            if not v.get("url") or len(v.get("quote", "")) < 12: e.append(f"chip.evidence.{k}: source is datasheet, so give url, page (PDF) and a verbatim quote of 12+ characters")
    thieu = [k for k in SCHEMA["chip"] if src.get(k) == "assumed"]
    tot = [x for x in log if isinstance(x, dict) and x.get("where") and len(x.get("result", "")) >= 10]
    if part and thieu and len({x["where"] for x in tot}) < 3:
        e.append(f"chip.search_log: {len(thieu)} values are assumed for a real part. Search the web first and log at least 3 different places as {{where, result}}. Still missing:")
        e += [f"    {k}: look for {HINT[k]}" for k in thieu]
        e.append(f'    try: "{part} package outline drawing", "{part} datasheet pdf mechanical", manufacturer site, web.archive.org copy, distributor pages, photos, same-package parts')
    return e

def check(c):
    e = []
    if not str(c.get("name", "")).replace("-", "").replace("_", "").isalnum(): e.append("name: letters, digits, - and _ only")
    for s, keys in SCHEMA.items():
        d = c.get(s, {})
        for k, (lo, hi) in keys.items():
            v = d.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)): e.append(f"{s}.{k}: missing or not a number")
            elif not lo <= v <= hi: e.append(f"{s}.{k}={v}: outside {lo}..{hi}")
        e += [f"{s}.{k}: unknown key" for k in d if k not in keys and k not in EXTRA[s]]
    src = c.get("chip", {}).get("source", {})
    for k in SCHEMA["chip"]:
        if src.get(k) not in SOURCES: e.append(f"chip.source.{k}: must be one of {SOURCES}")
    e += check_search(c.get("chip", {}), src)
    for s in ("material", "tolerance_3sigma"):
        if c.get(s, {}).get("source") not in SOURCES: e.append(f"{s}.source: must be one of {SOURCES}")
    if not e:
        h, t = c["chip"], c["tray"]
        if h["height_total"] <= h["ball_height"] + h["substrate_thickness"]: e.append("chip: height_total must exceed ball_height + substrate_thickness")
        if h["ball_field"] >= min(h["x"], h["y"]): e.append("chip: ball_field must be smaller than the body")
        if t["ledge_in"] >= (min(h["x"], h["y"]) - h["ball_field"]) / 2: e.append("tray.ledge_in reaches the balls")
        if h["lid_size"] > min(h["x"], h["y"]): e.append("chip: lid_size larger than the body")
    return e

def assumed(c, checked=None):
    """Số giả định, cộng số khai datasheet mà chưa mở nguồn đối chiếu được."""
    s = c["chip"]["source"]; ck = checked or {}
    return [f"chip.{k}" for k in SCHEMA["chip"] if s[k] == "assumed"] + [f"chip.{k} (source not confirmed)" for k in SCHEMA["chip"] if s[k] == "datasheet" and ck.get(k, "x")] + [s for s in ("material", "tolerance_3sigma") if c[s]["source"] == "assumed"]

def stamp(path):
    """Dấu vân tay cấu hình + mã nguồn: kết quả cũ hơn mã/cấu hình hiện tại là vô hiệu."""
    h = hashlib.sha256(json.dumps(json.load(open(path, encoding="utf-8")), sort_keys=True).encode())
    for f in sorted(glob.glob(os.path.join(ROOT, "harness", "*.py")) + [os.path.join(ROOT, "harness", "gates.json")]): h.update(open(f, "rb").read())
    return h.hexdigest()[:16]

def judge(part, vals):
    """Ngưỡng chỉ nằm ở gates.json. Bước trả thiếu hoặc thừa một cổng là lỗi, không lặng lẽ bỏ qua."""
    g = GATES[part]
    if set(g) != set(vals): raise SystemExit(f"{part}: gate mismatch {set(g) ^ set(vals)}")
    op = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, "==": lambda a, b: a == b}
    return {k: [bool(v == v and op[g[k][0]](v, g[k][1])), v, f"{g[k][0]} {g[k][1]}"] for k, v in vals.items()}

if "TRAY_CONFIG" in os.environ:
    PATH = os.environ["TRAY_CONFIG"]; C = json.load(open(PATH, encoding="utf-8"))
    _e = check(C)
    if _e: raise SystemExit("Config invalid:\n  " + "\n  ".join(_e))
    OUT = os.path.join(ROOT, "out", C["name"]); os.makedirs(OUT, exist_ok=True)

def save(part, data):
    data["gates"] = judge(part, data["gates"]); data["stamp"] = stamp(PATH)
    json.dump(data, open(os.path.join(OUT, part + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, (ok, v, need) in data["gates"].items(): print(f"  {'PASS' if ok else 'FAIL'}  {k}: {v}  (need {need})")

def load(part):
    p = os.path.join(OUT, part + ".json")
    d = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    return d if d and d.get("stamp") == stamp(PATH) else None
