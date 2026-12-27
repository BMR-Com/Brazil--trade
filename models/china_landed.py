"""China cotton: landed cost by duty route, stocks, import history and an import estimate -> data/china/landed.json (Cotton > China).
Cost (China National Cotton Information Center conversion): delivered price in cents x 22.0462 x customs rate = value P, yuan/t. Tariff quota: P x 1.01 x 1.09 + 200.
Extra quota, sliding duty: 280 yuan/t when P >= 14,000, below it rate = 9.0/P + 2.69% x P - 1 (P in yuan/kg, 3 decimals, max 40%). No quota: 40%. VAT 9% on price plus duty; 200 yuan port cost.
The customs rate is read back each day from the published Cotlook A price in cents and in yuan, and the sliding figure is checked against the published one.
Hand-kept facts (quotas, duties, reserve sales, a month the association's site has not posted yet) are in data/china/policy.json.
"""
import json, re
from pathlib import Path
import numpy as np, pandas as pd
D = Path(__file__).resolve().parent.parent / "data"; LB = 22.0462; RB_KT = .22426   # 1,000 running bales of US cotton in kt
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(); FULL = "January February March April May June July August September October November December".split(); MY = [8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6, 7]
J = lambda p: json.loads((D / p).read_text()); R = lambda x, n=0: None if x is None or x != x else round(float(x), n) if n else int(round(float(x)))
C = lambda v: f"{abs(v):,.0f}"; M2 = lambda v: f"{v / 100 + 1e-9:.2f}"; dm = lambda d: f"{int(d[8:])} {MON[int(d[5:7]) - 1]}"
POL = J("china/policy.json"); DU = POL["duty"]; PORT, VAT, US = DU["port_yuan"], 1 + DU["vat"], DU["us_extra"]


def slide(p): k = p / 1000; return .28 / k if k >= 14 else min(.40, round(9.0 / k + .0269 * k - 1, 3))
def land(c, fx, duty, extra=0.): p = c * LB * fx; d = (slide(p) if duty == "slide" else duty) + extra; return p * (1 + d) * VAT + PORT, d
def breakeven(y, fx, duty, extra=0.):
    lo, hi = 15., 400.
    for _ in range(60): m = (lo + hi) / 2; lo, hi = (m, hi) if land(m, fx, duty, extra)[0] < y else (lo, m)
    return lo


def gap_history(t):
    """Monthly China Cotton Index less the world price landed, at 1% and at 40% duty, from Sep 2013."""
    c = pd.DataFrame([[r[0], r[5]] for r in t["ccindex"] if len(r) > 5], columns=["d", "v"]); c = pd.to_numeric(c.set_index(pd.to_datetime(c.d)).v, errors="coerce").dropna(); c = c[~c.index.duplicated()].sort_index()
    a = pd.DataFrame([[r[0], r[1]] for r in t["cotlook"]], columns=["d", "v"]); a = pd.to_numeric(a.set_index(pd.to_datetime(a.d)).v, errors="coerce").dropna(); w = pd.read_csv(D / "enso/wb_prices.csv"); wi = pd.PeriodIndex(w.month.astype(str).str.replace("M", "-"), freq="M"); wb = pd.Series(pd.to_numeric(w["Cotton, A Index"], errors="coerce").values / 2.20462 * 100, wi)
    fx = pd.read_csv(D / "china/usdcny.csv", parse_dates=["date"]).set_index("date").close; m = lambda s: s.groupby(s.index.to_period("M")).mean()
    g = pd.DataFrame({"cc": m(c), "a": m(a).combine_first(wb), "fx": m(fx)}).dropna(); vat = [1.13 if p < pd.Period("2017-07") else 1.11 if p < pd.Period("2018-05") else 1.10 if p < pd.Period("2019-04") else 1.09 for p in g.index]
    v = g.a * LB * g.fx; g["q"] = g.cc - (v * 1.01 * vat + PORT); g["n"] = g.cc - (v * 1.40 * vat + PORT); return g, c


def reports():
    """Stocks, inspections and yarn from the association's monthly reports, plus the hand-kept month."""
    a = J("china/raw/cca_production_articles.json"); out = {}; S = lambda w: -1 if re.search("减|降|跌|低", w) else 1
    for t, _, u in a["list"]:
        m = re.search(r"（\s*(20\d\d)年\s*(\d+)月）", t); b = re.sub(r"\s+", "", a["art"].get(u, {}).get("body", ""))
        if "形势月报" not in t or not m or not b: continue
        k = f"{m[1]}-{int(m[2]):02d}"; r = {}
        if k in out: continue
        for n, h in (("com", r"全国棉花商业库存"), ("mill", r"棉花工业库存(?:量为|量)?")):
            x = re.search(h + r"([\d.]+)万吨([^。；]*)", b)
            if not x: continue
            v = float(x[1]); r[n] = v; q = re.search(r"([高低])于去年同期([\d.]+)万吨", x[2]) or re.search(r"同比(增加|减少|高|低)([\d.]+)万吨", x[2]); p = re.search(r"同比(增长|增加|减少|下降)([\d.]+)%", x[2])
            r[n + "_ly"] = round(v - S(q[1]) * float(q[2]), 1) if q else round(v / (1 + S(p[1]) * float(p[2]) / 100), 1) if p else None
            z = re.search(r"环比(增长|增加|减少|下降)([\d.]+)%", x[2]); r[n + "_pm"] = round(v / (1 + S(z[1]) * float(z[2]) / 100), 1) if z else None
        x = re.search(r"检验重量([\d.]+)万吨", b); r["insp"] = float(x[1]) if x else None
        x = re.search(r"(?<!进口)32支纯棉纱(?:月)?均价(?:为)?([\d.]+)元", b); r["yarn"] = float(x[1]) if x else None
        x = re.search(r"(?:当月|\d+月)(?:我国|全国)纱产量([\d.]+)万吨，同比([^，。；\d]*)([\d.]+)%", b); r["yarn_out"], r["yarn_out_yoy"] = (float(x[1]), S(x[2]) * float(x[3])) if x else (None, None); out[k] = r
    for k, v in POL.get("reported", {}).items(): out.setdefault(k, {n: x for n, x in v.items() if n != "src"})
    for k in list(out):   # last year's figures quoted in a report fill months the archive lacks
        y, m = int(k[:4]), k[5:]; ly = out.setdefault(f"{y - 1}-{m}", {}); [ly.setdefault(n, out[k][n + "_ly"]) for n in ("com", "mill") if out[k].get(n + "_ly")]
        p = pd.Period(k) - 1; pm = out.setdefault(str(p), {}); out[k].get("com_pm") and pm.get("com") is None and pm.update(com=out[k]["com_pm"])
    return dict(sorted(out.items()))


def wasde():
    """USDA's estimates by month: the local copy, else the BMR-Com repo that collects them (the file is not stored in this repo)."""
    if (D / "wasde/json/Cotton.json").exists(): return J("wasde/json/Cotton.json")
    import time, requests
    for i in range(4):
        r = requests.get("https://raw.githubusercontent.com/BMR-Com/wasde-analytics/main/data/Cotton.json", timeout=60)
        if r.ok: return r.json()
        time.sleep(10 * (i + 1))
    r.raise_for_status()


def by_origin(asof, cur, lead, f, fx, cc):
    """Cost by origin from the newest Chinese port offers (45 days) and USDA's monthly US quote delivered Far East; basis restated on the lead contract."""
    pf, uf = D / "cotton/basis/china_port.csv", D / "cotton/basis/usda_fe.csv"; rows, code = [], {"03": "H", "05": "K", "07": "N", "12": "Z"}
    if not pf.exists() or not uf.exists(): return None
    P = pd.read_csv(pf, dtype={"contract": str}); P["mid"] = (P.lo + P.hi) / 2; P = P[P["where"] == "port"]
    def add(n, b, d, e, src): c = f + b; y = land(c, fx, .01, e)[0]; rows.append({"n": n, "b": R(b, 2), "d": d, "src": src, "cnf": R(c, 2), "y": R(y), "spot": R(cc - y), "be": R(breakeven(cc, fx, .01, e) - b, 1)})
    last = sorted(P[P.origin == "Brazil"].crop.dropna().unique())[-2:]
    for n, m in [(f"Brazil {y} crop, M 1-5/32", (P.origin == "Brazil") & (P.crop == y) & (P.grade == "M 1-5/32")) for y in last[::-1]] + [("Australia, SM 1-5/32", (P.origin == "Australia") & (P.grade == "SM 1-5/32"))]:
        q = P[m].sort_values("date")
        if len(q) and (pd.Timestamp(asof) - pd.Timestamp(q.date.iloc[-1])).days <= 45:
            r = q.iloc[-1]; k = str(r.contract); t = f"CT{code[k[2:]]}20{k[:2]}" if len(k) == 4 and k[2:] in code else lead
            add(n, r.mid + (float(cur[t]) - f if t in cur.index else 0), r.date, 0, "port")
    # US: USDA's daily spot price of 31-3-36 in the Memphis and eastern markets, plus the gap to USDA's delivered Far East quote in its latest month;
    # Texas from USDA's latest discount to Memphis. Tested on consecutive months the last gap misses by about 2 cents, less than an average of three.
    U = pd.read_csv(uf).set_index("month"); X = pd.read_csv(D / "cotton/spot_basis.csv"); X = X[X.market.isin(["Southeast", "North Delta", "South Delta"]) & (X.date >= "2025-08")]
    spot = X.groupby("date").base_31_3_36.mean().dropna(); me = pd.to_numeric(U.memphis_eastern, errors="coerce").dropna(); gap = (me - spot.groupby(spot.index.str[:7]).mean()).dropna()
    if len(gap) and len(spot) and (pd.Timestamp(asof) - pd.Timestamp(gap.index[-1] + "-28")).days <= 75 and (pd.Timestamp(asof) - pd.Timestamp(spot.index[-1])).days <= 10:
        day = spot.index[-1]; b = next(x for x in J("technicals/CT.json")["series"] if x["ticker"] == lead)["bars"]; fd = next((x[4] if len(x) > 4 else x[1] for x in b[::-1] if x[0] <= day), f)
        disc = float((me - pd.to_numeric(U.memphis_orleans_texas, errors="coerce")).dropna().iloc[-1]); fe = spot.iloc[-1] + gap.iloc[-1]
        add("US Memphis/Eastern, M 1-1/8", fe - fd, day, US, "usda"); add("US Texas, M 1-1/8", fe - disc - fd, day, US, "usda")
    bars = next(x for x in J("technicals/CT.json")["series"] if x["ticker"] == "cont")["bars"]; ice = {x[0]: x[4] if len(x) > 4 else x[1] for x in bars}
    g = gap.reindex(sorted(set(spot.index.str[:7]))).ffill(); us = [(d, v + g[d[:7]] - ice[d]) for d, v in spot.items() if d in ice and pd.notna(g[d[:7]])]
    us = [[d, R(v, 2)] for i, (d, v) in enumerate(us) if i == len(us) - 1 or pd.Timestamp(d).week != pd.Timestamp(us[i + 1][0]).week]      # last day of each week
    ser = lambda org, g: [[d, R(x, 2)] for d, x in P[(P.origin == org) & (P.grade == g)].groupby("date").mid.min().items()]
    return {"rows": rows, "s": {"Brazil M 1-5/32, China port": ser("Brazil", "M 1-5/32"), "Australia SM 1-5/32, China port": ser("Australia", "SM 1-5/32"), "US Memphis/Eastern, Far East": us}}


def main():
    t = J("china/raw/cca_tables.json"); a = t["cotlook"][0]; fx = (float(a[3]) - PORT) / (1.01 * VAT) / LB / float(a[1]); chk = land(float(a[1]), fx, "slide")[0]; assert abs(chk - float(a[4])) < 5, ("sliding formula does not reproduce the published figure", chk, a)
    cc, asof = t["quotes"]["cc3128"]; m, md = t["quotes"]["fcindex_m"]; z = J("china/zce.json"); ct = pd.read_csv(D / "contracts/CT.csv"); ld = ct.date.max(); cur = ct[ct.date == ld].set_index("contract").close; K = J("china/cotton.json")
    yr = int(ld[:4]); lead = next(c for c in (f"CTZ{yr}", f"CTH{yr + 1}", f"CTK{yr + 1}", f"CTN{yr + 1}", f"CTZ{yr + 1}") if c in cur.index and pd.Timestamp(int(c[3:]), {"H": 3, "K": 5, "N": 7, "Z": 12}[c[2]], 1) > pd.Timestamp(ld) + pd.Timedelta(days=20)); f = float(cur[lead]); lm = FULL[{"H": 3, "K": 5, "N": 7, "Z": 12}[lead[2]] - 1]; zy = z["z"]; zm = {"F": "January", "H": "March", "K": "May", "N": "July", "U": "September", "X": "November"}[z["contract"][2]]

    # ---- 1. cost by route, average import quality (FC Index M)
    ny = int(asof[:4]) + 1; nx = POL["next"]; ex = POL["extra_quota_kt"].get(asof[:4]); vol = f"{nx['tariff_quota_kt'] if asof[:4] == str(nx['year']) else POL['tariff_quota_kt']:,} kt a year"
    def row(n, v, duty, extra=0.): y, d = land(m, fx, duty, extra); return {"n": n, "vol": v, "d": R(100 * d, 1), "y": R(y), "spot": R(cc - y), "fut": R(zy - y), "be": R(breakeven(cc, fx, duty, extra) - (m - f), 1), "bef": R(breakeven(zy, fx, duty, extra) - (m - f), 1)}
    waiver = asof <= DU["us_waiver_end"]; w1 = row("US cotton in the quota", "10% extra duty", DU["in_quota"], US); w2 = row(f"US cotton without a waiver", "a further 25%", DU["in_quota"], US + DU["us_301"])
    routes = [row("Tariff quota", vol, DU["in_quota"]), row("Extra quota, sliding duty", (f"{ex} kt in {asof[:4]}, processing trade" if ex else "none announced yet"), "slide"), w1, w2, row("No quota", "no limit", DU["no_quota"])]
    q, no = routes[0], routes[-1]; o = {"asof": asof, "px_date": md, "ny_date": ld, "cc": R(cc), "z": R(zy), "zm": zm, "fut": R(f, 2), "lead": lm, "m": m, "routes": routes, "policy_date": POL["as_of"], "bond": R(m * LB * fx + PORT)}
    o["orig"] = by_origin(asof, cur, lead, f, fx, cc)

    # ---- 2. price gap by month
    g, c = gap_history(t); o["gap"] = {"d": [str(p) for p in g.index], "q": [R(v) for v in g.q], "n": [R(v) for v in g.n]}; now = g.q.iloc[-1]; prev = g.q.iloc[:-1]; last_low = next((p for p in reversed(prev.index) if prev[p] <= now), None); op = [p for p in g.index if g.n[p] > 0]; ytd = g.q[str(g.index[-1].year)].mean()

    # ---- 3. stocks, and what is still to come this season
    S = reports(); T = [k for k, v in S.items() if v.get("com") and v.get("mill")]; k = T[-1]; s = S[k]; ky = f"{int(k[:4]) - 1}{k[4:]}"; l = S[ky]; mth = int(k[5:]); seas = {}
    for p, v in S.items():
        y, mm = int(p[:4]), int(p[5:]); y0 = y if mm >= 8 else y - 1; seas.setdefault(f"{y0}/{(y0 + 1) % 100:02d}", [None] * 12)[MY.index(mm)] = v.get("com")
    seas = {n: v for n, v in seas.items() if sum(x is not None for x in v) >= 2}; o["stock"] = {"month": k, "m": [MON[i - 1] for i in MY], "s": seas, "com": s["com"], "com_ly": l["com"], "mill": s["mill"], "mill_ly": l["mill"]}
    im = K["imports"]["cumulative"]["cotton"]["my"]; mys = sorted(im); cy, py = mys[-1], mys[-2]; cum = {n: pd.Series(im[n], dtype=float).interpolate(limit_area="inside") for n in mys}; last = cum[cy].last_valid_index(); done = float(cum[cy][last])
    bal = {b["season"]: b for b in K["estimates"]["balance"]}; y0 = int(cy[:4])

    # ---- 4. import estimate for the season: pace, seasons with a like price gap plus unshipped US sales; tested on past seasons
    H = {n: cum[n] for n in mys[:-1] if cum[n].notna().iloc[-1]}; gm = MY[last] % 12 + 1; gp = lambda n: g.q.get(pd.Period(year=int(n[:4]) + (0 if gm >= 8 else 1), month=gm, freq="M"), np.nan)
    share = {n: v[last] / v.iloc[-1] for n, v in H.items()}; later = {n: v.iloc[-1] / v[last] - 1 for n, v in H.items()}; esr = next(x for x in J("grains/derived/esr_brief.json")["commodities"] if x["key"] == "cotton"); ch = next(x for x in esr["countries"] if x["c"] == "China"); us_left = ch["outst"] * RB_KT; us_norm = ch["outst_ly"] * RB_KT
    def like(n, pool): return float(np.mean([later[x] for x in sorted(pool, key=lambda x: abs(gp(x) - gp(n)))[:2]]))
    W = wasde()["data"]; usda = K["imports"]["usda_check"]["imports"]["usda_kt"]; fm = W[f"China||Imports||{cy}"][-1]["forecastMonth"]; miss = {}   # how far USDA's figure of the same month ended from the final one
    for n in range(2013, y0):
        v = W.get(f"China||Imports||{n}/{(n + 1) % 100:02d}") or []; e = [r["value"] for r in v if r["forecastMonth"] == fm and r["forecastYear"] == (n if fm >= 5 else n + 1)]
        if e and gp(str(n)) == gp(str(n)): miss[n] = v[-1]["value"] / e[-1] - 1
    near = lambda x, pool: float(np.median([miss[n] for n in sorted(pool, key=lambda n: abs(gp(str(n)) - x))[:5]])); r5 = lambda v: int(50 * round(v / 50)); rs = POL["reserve_last_sale"]["imported_kt"]
    pace = done / np.median(list(share.values())); al = done * (1 + like(cy, H)) + max(0, us_left - us_norm); adj = usda * (1 + near(gp(cy), miss)); base = (pace + al + adj) / 3; bt = {}
    for n, v in H.items():
        q0 = int(n[:4]); u = [r["value"] for r in W[f"China||Imports||{n}"] if r["forecastMonth"] == fm and r["forecastYear"] == (q0 if fm >= 5 else q0 + 1)][-1] * 217.724; O = [x for x in H if x != n]
        bt[n] = (round(100 * ((v[last] / np.median([share[x] for x in O]) + v[last] * (1 + like(n, O)) + u * (1 + near(gp(n), [x for x in miss if x != q0]))) / 3 / v.iloc[-1] - 1)), round(100 * (u / v.iloc[-1] - 1)))
    o["est"] = {"my": cy, "to": MON[MY[last] - 1], "done": R(done), "done_ly": R(cum[py][last]), "pace": r5(pace), "like": r5(al), "adj": r5(adj), "base": r5(base), "lo": r5(base * .8), "hi": r5(base * 1.2), "state": r5(base + rs), "state_hi": r5(base + rs + 100), "usda": R(usda), "cca": R(bal[y0]["imp"] * 10), "us_left": R(us_left), "us_commit": R(ch["commit"] * RB_KT), "need": R(usda - done), "ly_rest": R(cum[py].iloc[-1] - cum[py][last]), "us_week": esr["week"]}
    ys = sorted(int(y) for y in POL["extra_quota_kt"]); yi = {r["year"]: r["kt"] for r in K["imports"]["cotton_cca_yearly"]}; o["years"] = {"y": ys, "kt": [R(yi.get(y)) for y in ys], "quota": [POL["tariff_quota_kt"] + POL["extra_quota_kt"][str(y)] for y in ys], "part": MON[K["imports"]["cotton"]["last_month"] - 1]}

    # the season's cotton still to come, from the stock month to end-July
    if mth in (9, 10, 11, 12, 1, 2, 3, 4, 5) and bal.get(y0) and bal.get(y0 - 1):
        i = MY.index(mth); ins = s.get("insp") and l.get("insp"); left = max(0, bal[y0]["prod"] - s["insp"]) if ins else 0; left_l = max(0, bal[y0 - 1]["prod"] - l["insp"]) if ins else 0; imp_l = (cum[py].iloc[-1] - cum[py][i]) / 10; imp = (base - float(cum[cy][min(i, last)])) / 10; A = s["com"] + s["mill"]; Al = l["com"] + l["mill"]; jl = S.get(f"{y0}-07", {}); end_l = (jl.get("com") or 0) + (jl.get("mill") or 0); use = Al + left_l + imp_l + POL["reserve_last_sale"].get("by_31_jul", 0) / 10 - end_l; tot, tot_l = A + left + imp, Al + left_l + imp_l
        o["sup"] = {"rows": [["Commercial stocks", s["com"], l["com"]], ["Mill stocks", s["mill"], l["mill"]], ["Crop still to be ginned and graded", R(left, 1), R(left_l, 1)], ["Imports to July, desk estimate", R(imp, 1), R(imp_l, 1)], ["Total to July", R(tot, 1), R(tot_l, 1)]], "end": R(tot - use, 1), "end_l": R(end_l, 1), "brk": R(100 * ((tot - end_l) / use - 1), 1)}

    # ---- 5. yarn
    y = pd.Series(sum([v for _, v in sorted(K["imports"]["yarn"]["monthly_kt"].items())], []), dtype=float); y.index = pd.period_range(f"{min(K['imports']['yarn']['monthly_kt'])}-01", periods=len(y), freq="M"); y = y.interpolate(limit_area="inside").dropna(); y3 = y.rolling(3).mean(); g3 = g.q.rolling(3).mean().shift(2); j = pd.concat([y3, g3], axis=1, keys=["y", "g"]).dropna(); b = np.polyfit(j.g, j.y, 1); cm = g.cc; ym = {p: v["yarn"] for p, v in S.items() if v.get("yarn")}; yk = [p for p in sorted(ym) if pd.Period(p) in cm.index]
    o["yarn"] = {"now": R(y3.iloc[-1]), "at_gap": R(np.polyval(b, now)), "d": yk, "y": [R(ym[p]) for p in yk], "c": [R(cm[pd.Period(p)]) for p in yk], "out": s.get("yarn_out"), "out_yoy": s.get("yarn_out_yoy"), "m": k}

    # ---- the words
    G = lambda v: f"{C(v)} yuan {'under' if v >= 0 else 'over'}"
    o["t_cost"] = [f"Average foreign cotton costs {q['y']:,} yuan a tonne landed inside the tariff quota. That is {G(q['spot'])} China's spot price and {G(q['fut'])} the {zm} Zhengzhou contract." + (" A mill with quota still gains against local cotton; a trader hedging on Zhengzhou does not." if q["spot"] > 0 > q["fut"] else " It pays on both measures." if q["fut"] > 0 else " It pays on neither."),
                   f"Without quota the duty is 40% and the cost {no['y']:,} yuan, {C(no['spot'])} {'above' if no['spot'] < 0 else 'below'} spot. {lm} New York would have to trade at {no['be']:.0f}¢ for that to pay.",
                   f"US cotton carries 10% more duty, so {lm} New York has to be about {q['be'] - w1['be']:.0f}¢ lower than for other origins of the same quality." + (f" Waivers from a further 25% end on {dm(DU['us_waiver_end'])}; without them US cotton costs {w2['y']:,}." if waiver else "")]
    side = "narrowest" if last_low is not None and (g.index[-1] - last_low).n > 3 else "narrow" if now < ytd * .7 else "wide" if now > ytd * 1.3 else "average"
    o["t_gap"] = f"The gap inside the quota averages {now:,.0f} yuan this month against {ytd:,.0f} for the year" + (f", the {'narrowest' if side == 'narrowest' else 'lowest'} since {FULL[last_low.month - 1]} {last_low.year}" if side == "narrowest" else "") + f". Imports on full duty last paid in {FULL[op[-1].month - 1]} {op[-1].year}."
    ds, dt = 100 * (s["com"] / l["com"] - 1), (o.get("sup") or {}).get("rows", [[0, 1, 1]])[-1]; tt = 100 * (dt[1] / dt[2] - 1); mn = FULL[mth - 1]
    o["t_stock"] = [f"Commercial stocks were {M2(s['com'])} million tonnes at the end of {mn}, {C(ds)}% {'more' if ds > 0 else 'less'} than a year earlier. Mills held {M2(s['mill'])} million, {C(100 * (s['mill'] / l['mill'] - 1))}% {'more' if s['mill'] > l['mill'] else 'less'}."]
    if o.get("sup"):
        u = o["sup"]; o["t_stock"] += [("But " if ds > 5 and tt < 3 else "") + f"{'less' if u['rows'][2][1] < u['rows'][2][2] else 'more'} crop is still to be ginned and {'fewer' if u['rows'][3][1] < u['rows'][3][2] else 'more'} imports are due. Counting both, the cotton available to July is {'about the same as' if abs(tt) < 1.5 else f'{C(tt)}% ' + ('more' if tt > 0 else 'less') + ' than'} last season.", f"If mills use what they used last season, stocks end July at {M2(u['end'])} million tonnes against {M2(u['end_l'])} million. " + (f"Use would have to fall more than {C(u['brk'])}% to leave more cotton than last year." if u["brk"] < 0 else f"Stocks end higher unless use grows more than {C(u['brk'])}%.")]
        yk1 = str(pd.Period(k) - 1); yp, yq, yl = s.get("yarn"), S.get(yk1, {}).get("yarn"), l.get("yarn")
        if yp and yq and yl and s.get("yarn_out"): o["t_stock"].append(f"Demand is soft rather than collapsing. Mills spun {M2(s['yarn_out'])} million tonnes of yarn in {mn}, {C(s['yarn_out_yoy'])}% {'less' if s['yarn_out_yoy'] < 0 else 'more'} than a year earlier. Cotton yarn averaged {yp:,.0f} yuan, {C(100 * (yp / yq - 1))}% {'lower' if yp < yq else 'higher'} on the month and {C(100 * (yp / yl - 1))}% {'lower' if yp < yl else 'higher'} on the year." if -4 < s["yarn_out_yoy"] < 0 else f"Mills spun {M2(s['yarn_out'])} million tonnes of yarn in {mn}, {C(s['yarn_out_yoy'])}% {'less' if s['yarn_out_yoy'] < 0 else 'more'} than a year earlier. Cotton yarn averaged {yp:,.0f} yuan, {C(100 * (yp / yq - 1))}% {'lower' if yp < yq else 'higher'} on the month and {C(100 * (yp / yl - 1))}% {'lower' if yp < yl else 'higher'} on the year.")
        o["stock_read"] = "early crop, slow sales" if ds > 10 and abs(tt) < 3 else "surplus" if tt >= 3 else "tighter" if tt <= -3 else "balanced"
    e = o["est"]; o["t_est"] = [f"Desk estimate for {cy}: {e['base'] / 1000:.2f} million tonnes ({e['lo'] / 1000:.2f} to {e['hi'] / 1000:.2f}), against {usda / 1000:.2f} at USDA. China took {e['done']} thousand from August to {FULL[MY[last] - 1]}, {C(100 * (e['done'] / e['done_ly'] - 1))}% {'less' if e['done'] < e['done_ly'] else 'more'} than a year earlier. USDA needs {e['need']:,} thousand more by July; last season, with a far wider gap, the same months brought {e['ly_rest']:,}." if ytd > now * 1.5 else f"Desk estimate for {cy}: {e['base'] / 1000:.2f} million tonnes ({e['lo'] / 1000:.2f} to {e['hi'] / 1000:.2f}), against {usda / 1000:.2f} at USDA. USDA needs {e['need']:,} thousand more by July; the same months brought {e['ly_rest']:,} last season.",
                                f"The state can change that. China has {e['us_left']} thousand tonnes of US cotton bought and not yet shipped, {'at prices that lose money for a mill' if w1['spot'] < 0 else 'which a mill with quota can use at a gain'}. If the reserve also replaces the {rs} thousand of imported cotton it sold last summer, imports reach {e['state'] / 1000:.1f} to {e['state_hi'] / 1000:.1f} million.",
                                "Past surges came from policy. In 2012 China took 5.1 million tonnes while the state bought at a high fixed price, issued 2.4 million of extra quota and imported for its own reserve. In 2024 it took 2.6 million while the reserve restocked. Quota sets how much cotton comes in; a wide price gap mostly brings in yarn.",
                                f"Yarn imports follow the gap by about two months. They ran at {o['yarn']['now']} thousand tonnes a month in the last three; this month's gap points to about {o['yarn']['at_gap']}."]
    (D / "china/landed.json").write_text(json.dumps(o, separators=(",", ":"), ensure_ascii=False))
    print(json.dumps({x: v for x, v in o.items() if x not in ("gap", "stock", "years", "yarn")}, indent=0, ensure_ascii=False)); print("yarn", {x: o["yarn"][x] for x in ("now", "at_gap", "out", "out_yoy")}, "| share by", MON[MY[last] - 1], {n: round(v, 2) for n, v in share.items()}, "later", {n: round(v, 2) for n, v in later.items()}, "gap", {n: R(gp(n)) for n in list(H) + [cy]}, "| past misses %, method and USDA", bt); print("years", o["years"]); print("stock", o["stock"])


if __name__ == "__main__": main()
