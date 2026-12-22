"""Mở lại từng nguồn đã khai, kiểm câu trích có thật và có đúng con số. Không khớp -> số đó bị coi là giả định."""
import html, io, json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from cfg import C, OUT, PATH, ROOT, stamp
gon = lambda s: re.sub(r"[\s\u00ad]+", "", s.replace("×", "x").replace("–", "-").replace("−", "-")).lower()
def tai(u):
    if u.startswith("file:"):                       # tài liệu người dùng đưa, đặt trong evidence/
        p = os.path.realpath(os.path.join(ROOT, u[5:]))
        if not p.startswith(os.path.realpath(ROOT + "/evidence") + os.sep): raise ValueError("file: must be inside evidence/")
        return open(p, "rb").read()
    if not re.match(r"https?://", u): raise ValueError("source must be http(s):// or file:evidence/...")
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=45) as r: return r.read(60_000_000)
def chu(b, trang):
    if b[:1024].lstrip().startswith(b"%PDF"):
        import pypdf
        P = pypdf.PdfReader(io.BytesIO(b)).pages
        return "\n".join((p.extract_text() or "") for p in ([P[trang - 1]] if trang else P))
    t = b.decode("utf-8", "ignore"); t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    return html.unescape(re.sub(r"<[^>]+>", " ", t))
def kiem(k, v, e, kho):
    try:
        n = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", e["quote"])]
        if not any(abs(x - v) < 1e-6 for x in n): return f"quote does not contain the value {v}"
        b = kho[e["url"]]
        if isinstance(b, Exception): return f"cannot open source: {b}"
        return "" if gon(e["quote"]) in gon(chu(b, e.get("page"))) else "quote not found in the source" + (f", page {e['page']}" if e.get("page") else "")
    except Exception as x: return f"{type(x).__name__}: {x}"
if __name__ == "__main__":
    h = C["chip"]; E = h.get("evidence", {}); U = sorted({e["url"] for e in E.values()})
    def mo(u):
        try: return tai(u)
        except Exception as x: return x
    with ThreadPoolExecutor(6) as p: kho = dict(zip(U, p.map(mo, U)))
    R = {k: kiem(k, h[k], e, kho) for k, e in E.items() if k in h}
    for k, x in R.items(): print(f"  {'CONFIRMED' if not x else 'REJECTED'}  chip.{k}={h[k]}  {x}")
    json.dump(dict(stamp=stamp(PATH), checked=R), open(os.path.join(OUT, "evidence.json"), "w"), indent=1)
