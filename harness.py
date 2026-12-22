#!/usr/bin/env python3
"""Khay chip: dựng -> độ bền -> lật/rung/sốc -> cắt lớp -> báo cáo + trang 3D.

  python harness.py all [--config F]        chạy hết
  python harness.py build|fem|sim|print     chạy một bước (sim cần fem trước)
  python harness.py evidence                mở lại nguồn, đối chiếu câu trích
  python harness.py report                  chấm lại từ kết quả đã có
  python harness.py record TEST pass|fail "ghi chú"   ghi một phép thử vật lý NGƯỜI đã làm
  python harness.py release                 chỉ cho phát hành khi đủ đo thật + thử thật
  python harness.py web [--port 8000]       mở trang 3D ở máy này

Kết luận: FAIL · INCOMPLETE · SIMULATED_ONLY (đạt trên máy tính) · VERIFIED (đủ đo và thử thật).
Mã thoát: 0 SIMULATED_ONLY/VERIFIED · 1 FAIL · 2 lỗi hoặc INCOMPLETE · 3 release bị từ chối."""
import argparse, base64, datetime, json, os, subprocess, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__)); H = ROOT + "/harness"; sys.path.insert(0, H); os.environ.pop("TRAY_CONFIG", None)
import cfg as K
PY = next((p for p in (ROOT + "/.venv/bin/python", ROOT + "/.venv/Scripts/python.exe") if os.path.exists(p)), sys.executable)
BUOC = {"build": "model.py", "fem": "fem.py", "sim": "motion.py", "print": "slicing.py"}
rd = lambda p: json.load(open(p, encoding="utf-8"))
def wr(p, t): open(p, "w", encoding="utf-8").write(t)

def cham(cp, c, out):
    st = K.stamp(cp); R = {}; cu = []; req = rd(ROOT + "/requirements.json"); req.pop("_doc", None)
    for k in BUOC:
        if os.path.exists(f"{out}/{k}.json"):
            d = rd(f"{out}/{k}.json")
            if d.get("stamp") == st: R[k] = d
            else: cu.append(k)
    G = {f"{k}.{g}": x for k, v in R.items() for g, x in v["gates"].items()}; co = {f"{k}.{g}" for k, v in K.GATES.items() for g in v}
    lech = [f"{r} -> {g}" for r, v in req.items() for g in v["gates"] if g not in co] + [f"gate not tied to any requirement: {g}" for g in co if not any(g in v["gates"] for v in req.values()) ]
    if lech: sys.exit("requirements.json does not match gates.json:\n  " + "\n  ".join(lech))
    ph = os.path.join(ROOT, "physical", c["name"] + ".json"); P = rd(ph) if os.path.exists(ph) else {}
    hop = K.hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:16]
    P = {k: v for k, v in P.items() if v["config"] == hop}                    # đổi thiết kế thì phép thử cũ hết hiệu lực
    can = sorted({t for v in req.values() for t in v["physical"]}); ef = out + "/evidence.json"; ev = rd(ef) if os.path.exists(ef) else {}; ck = ev.get("checked") if ev.get("stamp") == st else None; gd = K.assumed(c, ck)
    truot = [g for g, x in G.items() if not x[0]] + [f"physical.{t}" for t in can if P.get(t, {}).get("result") == "fail"]
    thieu = [k for k in BUOC if k not in R]; chua = [t for t in can if t not in P]
    kl = "FAIL" if truot else "INCOMPLETE" if thieu else "SIMULATED_ONLY" if gd or chua else "VERIFIED"
    return dict(config=c["name"], verdict=kl, failed=truot, missing=thieu, stale=cu, assumed=gd, physical_missing=chua, physical=P, stamp=st, config_hash=hop,
        requirements={r: "FAIL" if any(not G[g][0] for g in v["gates"] if g in G) else "NOT RUN" if any(g not in G for g in v["gates"]) else "simulated; needs physical: " + ", ".join(t for t in v["physical"] if t in chua) if any(t in chua for t in v["physical"]) else "ok" for r, v in req.items()}, results=R)

def bao_cao(cp, c, out):
    T = cham(cp, c, out); R = T["results"]; wr(out + "/result.json", json.dumps(T, ensure_ascii=False, indent=1))
    d = [f"# {c['name']}: {T['verdict']}", ""]
    if T["failed"]: d += ["**Failed:** " + ", ".join(T["failed"]), ""]
    if T["missing"]: d += ["**Not run or stale:** " + ", ".join(T["missing"]), ""]
    d += ["**Assumed, not measured:** " + (", ".join(T["assumed"]) or "none"), "", "**Physical tests still needed:** " + (", ".join(T["physical_missing"]) or "none"), "", "## Requirements", "", "| Requirement | State |", "|---|---|"] + [f"| {a} | {b} |" for a, b in T["requirements"].items()]
    h = c["chip"]; d += ["", "## Where the chip numbers come from", "", "| Value | | Source | Evidence |", "|---|---|---|---|"]
    for k in K.SCHEMA["chip"]: x = h.get("evidence", {}).get(k, {}); d.append(f"| {k} | {h[k]} | {h['source'][k]} | {(x.get('url', '') + (' p.' + str(x['page']) if x.get('page') else '') + ': ' + x.get('quote', '')).replace('|', '/') if x else ''} |")
    if h.get("search_log"): d += ["", "Searched:", ""] + [f"- {x['where']}: {x['result']}" for x in h["search_log"]]
    d += ["", "## Gates", "", "| Gate | Result | Value | Need |", "|---|---|---|---|"] + [f"| {k}.{g} | {'PASS' if x[0] else '**FAIL**'} | {x[1]} | {x[2]} |" for k, v in R.items() for g, x in v["gates"].items()]
    if "fem" in R: d += ["", "## If an assumption is wrong", "", "| Case | Hold N | Worst hold N | Latch safety | Holds contact up to g | |", "|---|---|---|---|---|---|"] + ["| " + " | ".join(str(x) for x in w.values()) + " |" for w in R["fem"]["what_if"]]
    if "sim" in R: d += ["", "## Motion cases", "", "| Case | Preload mm | Max move xyz mm | Escaped |", "|---|---|---|---|"] + [f"| {b['case']} | {b['preload']} | {b['max_move']} | {'YES' if b['escaped'] else 'no'} |" for b in R["sim"]["cases"]]
    d += ["", "## Not simulated", "", "Whole stack dropped on a hard floor, layer splitting, print warping, creep over months, ESD."]
    wr(out + "/report.md", "\n".join(d) + "\n")
    if all(k in R for k in ("build", "fem", "sim")):
        js = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        wr(out + "/data.js", f"window.CFG={js(c)};window.KQ={js(T)};window.PHIM={open(out+'/motion.json').read()};window.KHAY_STL=\"{base64.b64encode(open(out+'/tray.stl','rb').read()).decode()}\";")
        wr(out + "/index.html", open(ROOT + "/web/index.html", encoding="utf-8").read())
    print(f"\n{T['verdict']}"); [print("  failed:", x) for x in T["failed"]]
    if T["missing"]: print("  not run or stale:", ", ".join(T["missing"]))
    print("  assumed:", ", ".join(T["assumed"]) or "none"); print("  physical tests missing:", ", ".join(T["physical_missing"]) or "none"); print(f"  report: {out}/report.md")
    return T

def chay(ks, cp, out):
    """Chạy song song các bước độc lập; in log theo thứ tự."""
    e = dict(os.environ, TRAY_CONFIG=cp, PYTHONIOENCODING="utf-8", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    if os.path.isdir(ROOT + "/tools/glu"): e["LD_LIBRARY_PATH"] = ROOT + "/tools/glu:" + e.get("LD_LIBRARY_PATH", "")
    ps = []
    for k in ks:
        if os.path.exists(f"{out}/{k}.json"): os.remove(f"{out}/{k}.json")
        ps.append((k, time.time(), subprocess.Popen([PY, {**BUOC, "evidence": "evidence.py"}[k]], cwd=H, env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")))
    loi = False
    for k, t, p in ps:
        o = p.communicate()[0]; print(f"\n== {k}  ({time.time()-t:.0f}s)\n" + "\n".join(l for l in o.splitlines() if "C_CONTIGUOUS" not in l), flush=True)
        if p.returncode and not (k == "print" and p.returncode == 3): loi = True; print(f"  step {k} crashed, code {p.returncode}")
    return loi

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("cmd", choices=["all", "report", "record", "release", "web", "evidence", *BUOC]); a.add_argument("rest", nargs="*"); a.add_argument("--config", default=ROOT + "/configs/fbga2597.json"); a.add_argument("--port", type=int, default=8000)
    a = a.parse_args(); cp = os.path.abspath(a.config); c = rd(cp); e = K.check(c)
    if e: print("Config invalid:\n  " + "\n  ".join(e)); return 2
    out = f"{ROOT}/out/{c['name']}"; os.makedirs(out, exist_ok=True)
    if a.cmd == "web": print(f"http://127.0.0.1:{a.port}"); return subprocess.call([PY, "-m", "http.server", str(a.port), "--bind", "127.0.0.1", "--directory", out])
    if a.cmd == "record":
        q = rd(ROOT + "/requirements.json"); q.pop("_doc", None); ten = sorted({t for v in q.values() for t in v["physical"]})
        if len(a.rest) != 3 or a.rest[0] not in ten or a.rest[1] not in ("pass", "fail") or len(a.rest[2]) < 10: print(f'Usage: record <{"|".join(ten)}> <pass|fail> "who, how many times, what was seen"'); return 2
        os.makedirs(ROOT + "/physical", exist_ok=True); f = f"{ROOT}/physical/{c['name']}.json"; P = rd(f) if os.path.exists(f) else {}
        P[a.rest[0]] = dict(result=a.rest[1], note=a.rest[2], date=str(datetime.date.today()), config=K.hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:16]); wr(f, json.dumps(P, ensure_ascii=False, indent=1))
    loi = False
    if a.cmd == "all": loi = chay(["evidence", "build"], cp, out) or chay(["fem", "print"], cp, out) or chay(["sim"], cp, out)
    elif a.cmd in BUOC or a.cmd == "evidence": loi = chay([a.cmd], cp, out)
    T = bao_cao(cp, c, out)
    if a.cmd == "release":
        if T["verdict"] != "VERIFIED": print("\nRELEASE REFUSED: measure every assumed value and record every physical test first."); return 3
        print("\nRELEASE OK")
    return 2 if loi else {"FAIL": 1, "INCOMPLETE": 2}.get(T["verdict"], 0)
if __name__ == "__main__": sys.exit(main())
