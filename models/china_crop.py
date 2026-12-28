"""China cotton crop, one number refined in stages. Writes data/china/crop.json for the Cotton > China tab.
1 area (four sources) x yield from Xinjiang heat; 2 the inspection count read on this season's harvest calendar (when farmers had sold
half their cotton); 3 what the recent daily pace leaves to come. Each stage is replayed on past seasons and weighted by its misses.
Reads data/china/{inspections_history.json, xj_weather.csv, cotton.json}; adds new counts from the China Cotton Association's reports."""
import json, re
from datetime import date
from pathlib import Path
import numpy as np, pandas as pd

D = Path(__file__).resolve().parent.parent / "data"
P = D / "china/inspections_history.json"
H = json.loads(P.read_text()); F = H["final"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WT = {"Aksu": .28, "Kashgar": .16, "Korla": .13, "Shihezi": .17, "Kuitun": .14, "Changji": .06, "Bole": .06}   # share of Xinjiang cotton, approximate
od = lambda s: date.fromisoformat(s).toordinal()
base = lambda s: date(int(s), 9, 1).toordinal()
rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
dm = lambda s: f"{int(s[8:])} {MON[int(s[5:7]) - 1]}"


def add_new():
    """Counts quoted in association articles. A count is kept only if it fits between its neighbours."""
    f = D / "china/raw/cca_production_articles.json"; n = 0
    for a in (json.loads(f.read_text())["art"].values() if f.exists() else []):
        b = re.sub(r"\s+", "", a.get("body", "")); y = re.search(r"(20\d\d)年(\d{1,2})月(\d{1,2})日", b)
        m = re.search(r"截[至止](?:到)?(\d{1,2})月(\d{1,2})日[^。]{0,60}?公证检验[^。]{0,12}?检验重量(?:约|达)?([\d.]+)万吨", b) or \
            re.search(r"截止到20\d\d年(\d{1,2})月(\d{1,2})日24点.{0,80}?公证检验.{0,40}?检验重量([\d.]+)万吨", b)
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


# ---- count: harvest calendar and pace
XY = lambda s: ([od(x[0]) - base(s) for x in H["points"][s]], [x[1] for x in H["points"][s]])
at = lambda s, d: float(np.interp(d, *XY(s)))


def half_sold(C):
    """Day of the season by which Xinjiang farmers had sold half their cotton (association surveys)."""
    o = {}
    for s, v in C["progress"]["series"]["xinjiang_sell"].items():
        x, y = [p[0] for p in v], [p[1] for p in v]
        if y[0] < 50 <= y[-1]: o[s] = float(np.interp(50, y, x))
    return o


def by_calendar(s, day, pool, h):
    """Season total if the share inspected follows past seasons, moved by half the gap in harvest timing (gin capacity absorbs the rest)."""
    return at(s, day) / float(np.mean([at(p, day - .5 * (h[s] - h[p])) / F[p] for p in pool]))


def pace_to(s, day, win):
    e = od_last(s, day); pts = [x for x in H["points"][s] if od(x[0]) - base(s) <= e]; b = pts[-1]; a = min(pts[:-1], key=lambda x: abs(od(b[0]) - od(x[0]) - win))
    n = od(b[0]) - od(a[0]); return (b[1] - a[1]) / n, b[1], n


def od_last(s, day):
    """The reading nearest to this day of the season."""
    return min((od(x[0]) - base(s) for x in H["points"][s][1:]), key=lambda d: abs(d - day))


def by_pace(s, day, pool, win, wlo, whi, near):
    def mult(p):
        c = [(abs(od(b[0]) - base(p) - day) + abs(od(b[0]) - od(a[0]) - win) / 2, (F[p] - b[1]) / ((b[1] - a[1]) / (od(b[0]) - od(a[0])))) for i, b in enumerate(H["points"][p]) for a in H["points"][p][:i]
             if wlo <= od(b[0]) - od(a[0]) <= whi and abs(od(b[0]) - base(p) - day) <= near and b[1] > a[1]]
        return min(c)[1] if c else None
    m = [v for v in map(mult, pool) if v]
    if len(m) < 2: return None
    r, c, n = pace_to(s, day, win); return c + float(np.median(m)) * r if wlo <= n <= whi else None


# ---- yield from summer heat
def heat():
    d = pd.read_csv(D / "china/xj_weather.csv", parse_dates=["d"]); d["w"] = d.p.map(WT); d["y"] = d.d.dt.year; j = d[d.d.dt.month.isin([7, 8])]; s = d[d.d.dt.month.isin([4, 5])]
    g = lambda x, v: (v * x.w).groupby(x.y).sum() / x.w.groupby(x.y).sum()
    return pd.DataFrame({"tm": g(j, j.tmax), "hot": 62 * g(j, (j.tmax >= 37).astype(float)), "spr": g(s, s.tmax)})


def yield_chg(W, year, drop=()):
    """Change in Xinjiang yield, %, from the change in summer heat: average of two one-variable fits on official yields."""
    y = pd.Series({int(k): v for k, v in H["yield_xj"].items()}); c = 100 * y.pct_change(); X = W.diff(); u = [i for i in c.dropna().index if i < int(max(H["points"])) and i not in drop and i != year]
    return float(np.mean([np.polyval(np.polyfit(X.loc[u, k], c[u], 1), X.loc[year, k]) for k in ("tm", "hot")]))


def main():
    print("new counts", add_new())
    C = json.loads((D / "china/cotton.json").read_text()); W = heat(); h = half_sold(C)
    S = max(H["points"]); L = str(int(S) - 1); y = int(S); dt, cum = H["points"][S][-1]; day = od(dt) - base(S); pool = [s for s in H["points"] if s in F and s != S and s in h]
    if not 85 <= day <= 165 or S not in h: print("outside the window; estimate kept"); return

    def stages(s, others):
        ar = np.median(list(H["area_chg_pct"][s].values())) if s in H["area_chg_pct"] else 100 * (H["area_xj"][s] / H["area_xj"][str(int(s) - 1)] - 1); yc = yield_chg(W, int(s)); pv = str(int(s) - 1)
        a = (F[pv] - H.get("twice", {}).get(pv, 0)) * (1 + ar / 100) * (1 + yc / 100); q = day if s == S else od_last(s, day)
        pc = [v for v in (by_pace(s, q, others, 21, 18, 32, 8), by_pace(s, q, others, 7, 5, 11, 14)) if v]
        return {"crop": a, "cal": by_calendar(s, q, others, h), "pace": float(np.mean(pc)) if pc else None}, float(ar), yc
    miss = {k: {} for k in ("crop", "cal", "pace")}; past = {}
    for s in pool:
        past[s] = stages(s, [p for p in pool if p != s])[0] if str(int(s) - 1) in F else None
        for k, v in (past[s] or {}).items():
            if v: miss[k][s] = 100 * (v / F[s] - 1)
    now, ar, yc = stages(S, pool); sd = {k: max(2.5, rms(list(miss[k].values()))) for k in miss if miss[k] and now[k]}
    if len(sd) < 3: print("a stage is missing; estimate kept"); return
    comb = lambda v: sum(v[k] / sd[k] ** 2 for k in sd if v[k]) / sum(1 / sd[k] ** 2 for k in sd if v[k])
    est = comb(now); bt = {s: round(100 * (comb(v) / F[s] - 1), 1) for s, v in past.items() if v}; e = max(3.5, max(abs(x) for x in bt.values()) if bt else 5); lo, hi = max(cum, est * (1 - e / 100)), est * (1 + e / 100)

    r = lambda v: round(v / 100, 2); M = H.get("monitor", {}); T = {t["season"]: t for t in C["estimates"]["table"]}; a, b = T.get(int(L), {}), T.get(y, {}); ag = []
    tw = H.get("twice", {}).get(L, 0); g1, g2 = 100 * (est / F[L] - 1), 100 * (est / (F[L] - tw) - 1)
    for n, x, z in (("Desk estimate", F[L] * 10, est * 10), ("National cotton market monitoring system", M.get(L, 0) * 10, M.get(S, 0) * 10), ("USDA", a.get("usda"), b.get("usda")),
                    ("China Cotton Association", a.get("cca_final"), b.get("cca_final") or b.get("last_survey")), ("National Bureau of Statistics", a.get("nbs"), b.get("nbs"))):
        if x and z: ag.append([n, round(x / 1000, 2), round(z / 1000, 2), round(100 * (z / x - 1), 1)])
    ma, mb = f"{y}/{(y + 1) % 100:02d}", f"{L}/{y % 100:02d}"; hd = lambda s: (lambda d: f"{d.day} {MON[d.month - 1]}")(date.fromordinal(base(s) + round(h[s]))); lead = h[L] - h[S]
    rk = int((W.tm > W.tm[y]).sum()) + 1; r1, r1l = pace_to(S, day, 7)[0], pace_to(L, day, 7)[0]; ud = lambda v: f"{abs(v):.0f}% {'smaller' if v < 0 else 'larger'}"; ac = H["area_chg_pct"].get(S, {})
    rows = [["Area", f"{abs(ar):.0f}% {'less' if ar < 0 else 'more'} land than last year, the middle of four sources" + (f" that run from {min(ac.values()):+.1f}% to {max(ac.values()):+.1f}%" if ac else ""), None],
            ["Weather and yield", f"{'Hottest' if rk == 1 else f'{rk}th hottest'} July and August in Xinjiang since {W.index[0]}: highs averaged {W.tm[y]:.1f}°C and {W.hot[y]:.0f} days passed 37°C, against {W.hot[y - 1]:.0f} last year. Points to a yield {abs(yc):.0f}% {'lower' if yc < 0 else 'higher'}", r(now["crop"])],
            ["Harvest start and speed", f"Farmers had sold half their cotton by {hd(S)}, {abs(lead):.0f} days {'earlier' if lead > 0 else 'later'} than last year. {r(cum):.2f} million tonnes were inspected by {dm(dt)}, {abs(100 * (cum / at(L, day) - 1)):.0f}% {'more' if cum > at(L, day) else 'less'} than a year earlier", r(now["cal"])],
            ["Pace now", f"{r1 * 10:.0f} thousand tonnes a day against {r1l * 10:.0f} thousand a year ago" + (", and some gins have finished" if r1 < .8 * r1l else ""), r(now["pace"])]]
    nb = next((z for z in ag if "Statistics" in z[0]), None); u = next((z for z in ag if z[0] == "USDA"), None)
    t = [f"The desk puts China's {ma} cotton at {r(est):.2f} million tonnes, in a range of {r(lo):.2f} to {r(hi):.2f} million. Last season {r(F[L]):.2f} million was inspected" + (f", of which traders think {tw / 100:.1f} million or so was counted twice. On that basis the crop is {abs(g2):.0f}% to {abs(g1):.0f}% smaller." if tw and g1 < 0 and g2 < 0 else f", so the crop is {ud(g1)}."),
         ("The early lead in the count is mostly timing. Heat brought the crop on early, farmers sold quickly, and the daily pace has now fallen well below last year's." if cum > at(L, day) and r1 < r1l and lead > 2 else "The count is running close to its usual calendar.")]
    if u:
        x = sorted((g1, g2)); t.append(f"USDA shows a {abs(u[3]):.0f}% {'cut' if u[3] < 0 else 'rise'}, " + ("within or close to that. There is no case here for a lower number." if x[0] - 1 <= u[3] <= x[1] + 1 else f"{'deeper' if u[3] < x[0] else 'smaller'} than this evidence supports.") + (f" The statistics bureau shows {abs(nb[3]):.0f}% less, but its {L} figure was {F[L] / 100 - nb[1]:.1f} million tonnes below the cotton inspected." if nb and nb[3] < 0 and F[L] / 100 - nb[1] > .4 else ""))
    nx = date.fromordinal(od(dt) + 14); g = float(np.median([(at(s, day + 14) - at(s, day)) / (F[s] - at(s, day)) for s in pool])); k = [r(cum + g * (v - cum)) for v in (lo, est, hi)]
    t.append(f"Next check: about {k[1]:.2f} million inspected by {nx.day} {MON[nx.month - 1]} keeps the estimate. Above {k[2]:.2f} million the crop is likely over {r(hi):.2f}; below {k[0]:.2f} million it is likely under {r(lo):.2f}.")
    ser = {s: [[od(x[0]) - base(s), r(x[1])] for x in H["points"][s] if od(x[0]) - base(s) <= 170] for s in sorted(H["points"])[-4:]}
    o = {"season": ma, "last": mb, "date": dt, "cum": r(cum), "est": r(est), "lo": r(lo), "hi": r(hi), "chg": round(g1, 1), "t": t, "rows": rows, "ag": ag, "series": ser, "day": day, "heat": {"y": [int(i) for i in W.index], "d": [round(v, 1) for v in W.hot]}}
    (D / "china/crop.json").write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
    print("\n".join(t)); [print(x) for x in rows + ag]
    print("half sold", {s: round(v) for s, v in h.items()}, "area", round(ar, 2), "yield", round(yc, 2), "stages", {k: round(v) for k, v in now.items()}, "\nmisses", {k: {s: round(x, 1) for s, x in v.items()} for k, v in miss.items()}, "sd", {k: round(v, 1) for k, v in sd.items()}, "combined test", bt)


if __name__ == "__main__":
    main()
