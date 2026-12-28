"""China's textile demand: yarn output and textile and apparel exports (China Cotton Association monthly reports), factory profits
(statistics bureau) and cotton yarn trade (customs). Writes data/china/demand.json for the Cotton > China tab."""
import json, re
from datetime import date
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "data/china"; J = lambda p: json.loads((D / p).read_text()); MO = "January February March April May June July August September October November December".split()
S = lambda w: -1 if re.search("降|减|跌", w) else 1; age = lambda k: (date.today() - date(int(k[:4]), int(k[5:]), 28)).days; nm = lambda k: MO[int(k[5:]) - 1]
A, T, M = J("raw/cca_production_articles.json"), J("textile.json"), {}
for t, _, u in A["list"]:
    m = re.search(r"（\s*(20\d\d)年\s*(\d+)月）", t); b = re.sub(r"\s+", "", A["art"].get(u, {}).get("body", ""))
    if "形势月报" not in t or not m or not b: continue
    k = f"{m[1]}-{int(m[2]):02d}"; r = M.setdefault(k, {})
    x = re.search(r"纺织品服装出口(?:总)?额(?:为)?([\d.]+)亿美元，?同比(增长|增加|上升|下降|减少)([\d.]+)%", b); y = re.search(r"(?:全国|我国)纱产量([\d.]+)万吨，同比([^，。；\d]*)([\d.]+)%", b)
    if x: r.setdefault("exp", [float(x[1]) / 10, S(x[2]) * float(x[3])])
    if y: r.setdefault("yarn", [float(y[1]) * 10, S(y[2]) * float(y[3])])
M = {k: v for k, v in sorted(M.items()) if v}; R, t = [], []
def last(d): k = max(d) if d else None; return (k, d[k]) if k and age(k) <= 75 else (None, None)     # nothing older than about two and a half months is shown
ky, y = last({k: v["yarn"] for k, v in M.items() if "yarn" in v}); kx, x = last({k: v["exp"] for k, v in M.items() if "exp" in v}); kp, p = last(T["profits"]); ke, e = last(T["yarn_exp"]); ki, i = last(T["yarn_imp"])
w = lambda v, a="up", b="down": f"{a if v >= 0 else b} {abs(v):.0f}%" if abs(v) >= .95 else f"{a if v >= 0 else b} {abs(v):.1f}%"
if y: R.append(["Yarn spun, all fibres", f"{y[0] / 1000:.2f} million tonnes", nm(ky), y[1]])
if i: R.append(["Cotton yarn imports", f"{i[0]:.0f} thousand tonnes", nm(ki), i[1]]); R.append(["Cotton yarn imports, year so far", f"{i[2] / 1000:.2f} million tonnes", f"to {nm(ki)}", i[3]])
if e: R.append(["Cotton yarn exports", f"{e[0]:.0f} thousand tonnes", nm(ke), e[1]])
if x: R.append(["Textile and apparel exports", f"${x[0]:.1f} billion", nm(kx), x[1]])
if p: R.append(["Textile makers' profits", f"{p[0] / 10:.1f} billion yuan", f"to {nm(kp)}", p[1]]); R.append(["Apparel makers' profits", f"{p[2] / 10:.1f} billion yuan", f"to {nm(kp)}", p[3]])
if y and x: t.append(f"Exports are holding up better than spinning. Textile and apparel exports were {w(x[1])} on the year in {nm(kx)}, while Chinese mills spun {w(y[1], 'more yarn, up', 'less yarn, down')}." if x[1] > 0 > y[1] else f"Textile and apparel exports were {w(x[1])} on the year in {nm(kx)} and yarn output was {w(y[1])}.")
if i and y and i[1] > 5 and y[1] < 2: t.append(f"Imported yarn is filling the gap: {nm(ki)} arrivals were {w(i[1])}. That is demand for cotton grown and spun outside China, not for Chinese or imported lint.")
if p:
    P = T["profits"]; q = [k for k in sorted(P) if k < kp and k[:4] == kp[:4]]; a = P[q[-1]] if q else None
    t.append(f"Textile makers' profits are {w(p[1])} for the year to {nm(kp)}" + (f", {'slower' if p[1] < a[1] else 'faster'} than the {abs(a[1]):.1f}% {'gain' if a[1] >= 0 else 'fall'} to {nm(q[-1])}" if a else "") + f". Apparel makers' are {w(p[3])}." + (" Thin margins keep mills buying lint only as they need it." if p[3] < 0 else ""))
ks = [k for k in M if k >= f"{date.today().year - 1}-07"][-18:]
o = {"rows": R, "t": t, "m": ks, "yarn": [M[k].get("yarn", [None, None])[1] for k in ks], "exp": [(lambda v: v if v is None or k[5:] not in ("01", "02", "03") else None)(M[k].get("exp", [None, None])[1]) for k in ks]}
(D / "demand.json").write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":"))); print("\n".join(t)); [print(r) for r in R]
