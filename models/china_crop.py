"""China cotton crop from the national inspection count. Reads data/china/inspections_history.json, adds new counts found in the
China Cotton Association's reports, and writes data/china/crop.json for the Cotton > China tab.
Late in the season the cotton still to be inspected is a stable multiple of the recent daily pace. The multiple comes from past
seasons at the same time of year, for a three-week and a one-week pace; the estimate is the average of the two."""
import json, re
from datetime import date, timedelta
from pathlib import Path
import numpy as np

D = Path(__file__).resolve().parent.parent / "data"
P = D / "china/inspections_history.json"
H = json.loads(P.read_text())
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
od = lambda s: date.fromisoformat(s).toordinal()
base = lambda s: date(int(s), 9, 1).toordinal()


def add_new():
    """Counts quoted in association articles: 'to M月D日 ... 检验重量 X 万吨'. A count is kept only if it fits between its neighbours."""
    f = D / "china/raw/cca_production_articles.json"
    n = 0
    for a in (json.loads(f.read_text())["art"].values() if f.exists() else []):
        b = re.sub(r"\s+", "", a.get("body", "")); y = re.search(r"(20\d\d)年(\d{1,2})月(\d{1,2})日", b)
        m = re.search(r"截[至止](?:到)?(\d{1,2})月(\d{1,2})日[^。]{0,60}?公证检验[^。]{0,12}?检验重量(?:约|达)?([\d.]+)万吨", b)
        if not m:
            m = re.search(r"截止到20\d\d年(\d{1,2})月(\d{1,2})日24点.{0,80}?公证检验.{0,40}?检验重量([\d.]+)万吨", b)
        if not (m and y): continue
        yr = int(y[1]) - (int(m[1]) > int(y[2]))
        try: d = date(yr, int(m[1]), int(m[2]))
        except ValueError: continue
        s, v = str(yr if d.month >= 9 else yr - 1), float(m[3]); pts = H["points"].setdefault(s, []); ds = d.isoformat()
        if any(x[0] == ds for x in pts): continue
        lo = max([x[1] for x in pts if x[0] < ds], default=0); hi = min([x[1] for x in pts if x[0] > ds], default=1000)
        if lo <= v <= hi: pts.append([ds, v]); pts.sort(); n += 1
    if n:
        q = lambda v: json.dumps(v, ensure_ascii=False)
        P.write_text("{\n" + ",\n".join(f' "{k}": {q(v)}' for k, v in H.items() if k != "points") + ',\n "points": {\n' + ",\n".join(f'  "{k}": {q(v)}' for k, v in sorted(H["points"].items())) + "\n }\n}\n")
    return n


def multiples(day, wlo, whi, near, want):
    """Cotton left divided by daily pace, one value per past season, nearest reading to this day of the season."""
    out = {}
    for s, pts in H["points"].items():
        if s == max(H["points"]) or s not in H["final"]: continue
        c = [(abs(od(b[0]) - base(s) - day) + abs(od(b[0]) - od(a[0]) - want) / 2, (H["final"][s] - b[1]) / ((b[1] - a[1]) / (od(b[0]) - od(a[0])))) for i, b in enumerate(pts) for a in pts[:i]
             if wlo <= od(b[0]) - od(a[0]) <= whi and abs(od(b[0]) - base(s) - day) <= near and b[1] > a[1]]
        if c: out[s] = min(c)[1]
    return out


def pace(pts, days):
    e, v = od(pts[-1][0]), pts[-1][1]; a = min(pts[:-1], key=lambda x: abs(e - od(x[0]) - days)); return (v - a[1]) / (e - od(a[0]))


def main():
    print("new counts", add_new())
    S = max(H["points"]); L = str(int(S) - 1); pts = H["points"][S]; dt, cum = pts[-1]; day = od(dt) - base(S)
    at = lambda s, d: float(np.interp(d, [od(x[0]) - base(s) for x in H["points"][s]], [x[1] for x in H["points"][s]]))
    k3, k1 = multiples(day, 18, 32, 8, 21), multiples(day, 5, 11, 14, 7); r3, r1 = pace(pts, 21), pace(pts, 7)
    if len(k3) < 3 or len(k1) < 2: print("too few past readings at this date; estimate kept as it was"); return
    m3, m1 = float(np.median(list(k3.values()))), float(np.median(list(k1.values())))
    est = cum + (m3 * r3 + m1 * r1) / 2; lo = cum + min(k1.values()) * r1; hi = cum + max(k3.values()) * r3; lo, hi = min(lo, hi), max(lo, hi)
    # test: each past season from its own reading nearest this date, multiples from the other seasons
    bt = {}
    for s in k3:
        q = min((x for x in H["points"][s][1:] if abs(od(x[0]) - base(s) - day) <= 8), key=lambda x: abs(od(x[0]) - base(s) - day), default=None)
        if not q: continue
        sub = [x for x in H["points"][s] if x[0] <= q[0]]; e = q[1] + float(np.median([v for t, v in k3.items() if t != s])) * pace(sub, 21); bt[s] = round(100 * (e / H["final"][s] - 1), 1)
    nxt = date.fromordinal(od(dt) + 14); f = [(at(s, day + 14) - at(s, day)) / (H["final"][s] - at(s, day)) for s in k3]; g = float(np.median(f)); r = lambda v: round(v / 100, 2)
    T = {t["season"]: t for t in json.loads((D / "china/cotton.json").read_text())["estimates"]["table"]}; a, b = T.get(int(L), {}), T.get(int(S), {}); M = H.get("monitor", {}); ag = []
    for n, x, y in (("Desk estimate", H["final"][L] * 10, est * 10), ("National cotton market monitoring system", M.get(L, 0) * 10, M.get(S, 0) * 10), ("USDA", a.get("usda"), b.get("usda")),
                    ("China Cotton Association", a.get("cca_final"), b.get("cca_final") or b.get("last_survey")), ("National Bureau of Statistics", a.get("nbs"), b.get("nbs"))):
        if x and y: ag.append([n, round(x / 1000, 2), round(y / 1000, 2), round(100 * (y / x - 1), 1)])
    ly = at(L, day); chg = 100 * (est / H["final"][L] - 1); u = next((z for z in ag if z[0] == "USDA"), None); nb = next((z for z in ag if "Statistics" in z[0]), None); dm = lambda s: f"{int(s[8:])} {MON[int(s[5:7]) - 1]}"
    ma, mb = f"{int(S)}/{(int(S) + 1) % 100:02d}", f"{int(L)}/{int(S) % 100:02d}"
    t = [f"China will inspect about {r(est):.2f} million tonnes of {ma} cotton, {abs(chg):.0f}% {'less' if chg < 0 else 'more'} than last season's {r(H['final'][L]):.2f} million. The range is {r(lo):.2f} to {r(hi):.2f} million."]
    up = cum > ly
    t.append(f"By {dm(dt)} the count was {r(cum):.2f} million, {abs(100 * (cum / ly - 1)):.0f}% {'ahead of' if up else 'behind'} last season on the same date." + (f" That lead is timing, not size. Picking finished early, and the daily pace has already dropped to {r1 * 10:.0f} thousand tonnes from {pace([x for x in H['points'][L] if od(x[0]) - base(L) <= day], 7) * 10:.0f} thousand a year ago." if up and chg < 0 else ""))
    tw = H.get("twice", {}).get(L); d2 = 100 * (est / (H["final"][L] - tw) - 1) if tw else chg
    if tw: t.append(f"Traders think {tw / 100:.1f} million tonnes or so was inspected twice last season. Without it the crop is down {abs(d2):.0f}% to {abs(chg):.0f}%." if d2 < 0 else "Part of last season's count was inspected twice, so the crop itself is little changed.")
    if u and u[3] < 0 and chg < 0: t.append(f"USDA shows a {abs(u[3]):.0f}% cut" + (", which fits. The count gives it no reason to change its number." if min(chg, d2) - .7 <= u[3] <= max(chg, d2) + .7 else f", {'less' if u[3] > max(chg, d2) else 'more'} than the count suggests, so its number may have to come {'down' if u[3] > max(chg, d2) else 'up'}.") + (f" The statistics bureau shows a crop only {abs(nb[3]):.0f}% smaller, but its {L} figure was {H['final'][L] / 100 - nb[1]:.1f} million tonnes below the cotton actually inspected." if nb and nb[3] < 0 and H["final"][L] / 100 - nb[1] > .4 else ""))
    chk = [r(cum + g * (v - cum)) for v in (lo, est, hi)]
    t.append(f"Next check: about {chk[1]:.2f} million inspected by {nxt.day} {MON[nxt.month - 1]} keeps the estimate. More than {chk[2]:.2f} million points to a crop above {r(hi):.2f}; less than {chk[0]:.2f} million points to one below {r(lo):.2f}.")
    ser = {s: [[od(x[0]) - base(s), r(x[1])] for x in H["points"][s] if od(x[0]) - base(s) <= 170] for s in sorted(H["points"])[-4:]}
    o = {"season": ma, "last": mb, "date": dt, "cum": r(cum), "est": r(est), "lo": r(lo), "hi": r(hi), "chg": round(chg, 1), "t": t, "ag": ag, "series": ser, "day": day}
    (D / "china/crop.json").write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
    print("\n".join(t)); print(ag); print("pace", round(r3, 2), round(r1, 2), "multiples", {s: round(v, 1) for s, v in k3.items()}, {s: round(v, 1) for s, v in k1.items()}, "test misses %", bt, "share method", round(cum / np.median([at(s, day) / H["final"][s] for s in k3])))


if __name__ == "__main__":
    main()
