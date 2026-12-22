"""Cắt lớp bằng PrusaSlicer rồi soi G-code. Không có slicer -> bước này là SKIPPED, không phải đạt."""
import collections, glob, math, os, re, shutil, subprocess, sys
from cfg import C, OUT, ROOT, save
P = C["print"]
def tim():
    b = os.environ.get("PRUSA_SLICER") or shutil.which("prusa-slicer") or shutil.which("PrusaSlicer")
    x = glob.glob(ROOT + "/tools/slicer/squashfs-root/usr/bin/bin/prusa-slicer")
    m = "/Applications/PrusaSlicer.app/Contents/MacOS/PrusaSlicer"
    return b or (x[0] if x else m if os.path.exists(m) else None)
def cat(b):
    g = os.path.join(OUT, "tray.gcode"); env = dict(os.environ)
    if ROOT in b: env["LD_LIBRARY_PATH"] = ":".join([os.path.join(ROOT, "tools/glu"), b.split("/usr/bin")[0] + "/usr/lib", env.get("LD_LIBRARY_PATH", "")])
    bx, by = P["bed_x"], P["bed_y"]
    a = [b, "--export-gcode", "--gcode-comments", "--filament-type", "PETG", "--filament-diameter", "1.75", "--filament-density", C["material"]["density"], "--temperature", P["temp"], "--bed-temperature", P["bed_temp"],
         "--nozzle-diameter", P["nozzle"], "--layer-height", P["layer"], "--first-layer-height", P["first_layer"], "--perimeters", P["perimeters"], "--fill-density", P["infill"], "--fill-pattern", "gyroid",
         "--bottom-solid-layers", P["bottom_solid_layers"], "--elefant-foot-compensation", P["elephant_foot"], "--brim-width", P["brim"], "--bed-shape", f"0x0,{bx}x0,{bx}x{by},0x{by}", "--center", f"{bx/2:g},{by/2:g}", "--output", g, os.path.join(OUT, "tray.stl")]
    r = subprocess.run([str(i) for i in a], env=env, capture_output=True, text=True, timeout=400)
    if r.returncode or not os.path.exists(g): sys.exit("Slicer lỗi:\n" + (r.stdout + r.stderr)[-1500:])
    return g
if __name__ == "__main__":
    b = tim()
    if not b: print("  SKIPPED  không tìm thấy PrusaSlicer (xem README: ./setup.sh --slicer, hoặc đặt PRUSA_SLICER)"); sys.exit(3)
    t = ""; x = y = 0.; S = collections.Counter(); T = open(cat(b), encoding="utf-8", errors="ignore").read()
    for l in T.splitlines():
        if l.startswith(";TYPE:"): t = l[6:].strip()
        elif l.startswith("G1 "):
            d = {k: float(v) for k, v in re.findall(r"([XYE])(-?[\d.]+)", l.split(";")[0])}
            nx, ny = d.get("X", x), d.get("Y", y)
            if d.get("E", 0) > 0: S[t] += math.hypot(nx - x, ny - y)
            x, y = nx, ny
    f = lambda p: (re.search(p, T) or [None, "?"])[1]
    sup = sum(v for k, v in S.items() if "upport" in k); treo = S["Overhang perimeter"]
    save("print", dict(weight_g=f(r"; filament used \[g\] = ([\d.]+)"), time=f(r"normal mode\) = (.+)"), toolpath_mm={k: round(v) for k, v in S.items()}, gates={
        "support_toolpath_mm": round(sup), "overhang_perimeter_mm": round(treo)}))
