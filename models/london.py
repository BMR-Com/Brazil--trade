"""London softs pages: data/london/{RC,C,W}.json from pipelines/london.py, the New York contracts and the desk's supply files.

Arbitrage: New York minus London in one unit, same-delivery pairs.
  RC  KC minus robusta, US cents a pound (KC December against London January)
  C   New York cocoa minus London cocoa in US$ a tonne at the day's GBPUSD
  W   London white minus New York raw, US$ a tonne (the white premium; London August against New York July)
The front pair is the nearest one at least 25 days from its delivery month.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent; D = ROOT / "data"; L = D / "london"
CODES = "FGHJKMNQUVXZ"; MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]; LB = 22.0462
CFG = {"RC": dict(ny="KC", pairs=[("H", "H", 0), ("K", "K", 0), ("N", "N", 0), ("U", "U", 0), ("Z", "F", 1)], dp=1, unit="¢/lb", cot="KC", big=5),
       "C": dict(ny="CC", pairs=[(m, m, 0) for m in "HKNUZ"], dp=0, unit="US$/t", cot="CC", big=100),
       "W": dict(ny="SB", pairs=[("H", "H", 0), ("K", "K", 0), ("N", "Q", 0), ("V", "V", 0)], dp=1, unit="US$/t", cot="SB", big=20)}
r = lambda v, n=2: None if v is None or not np.isfinite(v) else round(float(v), n)
rank = lambda v, past: r(100 * (sum(q < v for q in past) + .5 * sum(q == v for q in past)) / len(past), 0) if len(past) >= 5 else None
lab = lambda c, k: f"{MON[CODES.index(c[k])]} {c[k + 1:]}"


def wide(p): d = pd.read_csv(p, parse_dates=["date"]); return d[d.close > 0].pivot_table(index="date", columns="contract", values="close", aggfunc="last"), d


def arb(s, P, fx):
    c = CFG[s]; N = wide(D / f"contracts/{c['ny']}.csv")[0]; out = {}
    for y in range(2008, P.index[-1].year + 3):
        for a, b, dy in c["pairs"]:
            n, l = f"{c['ny']}{a}{y}", f"{s}{b}{y + dy}"
            if n not in N or l not in P: continue
            x = pd.concat([N[n], P[l]], axis=1, keys=["n", "l"]).dropna()
            if len(x) < 5: continue
            v = x.n - x.l / LB if s == "RC" else x.n - x.l * fx.reindex(x.index, method="ffill") if s == "C" else x.l - x.n * LB
            m = min(pd.Timestamp(y, CODES.index(a) + 1, 1), pd.Timestamp(y + dy, CODES.index(b) + 1, 1)); out[(m, n, l)] = v.dropna()
    return dict(sorted(out.items()))


def front(A):
    F = []; prev = pd.Timestamp("2000-01-01")
    for (m, n, l), v in A.items(): e = m - pd.Timedelta(days=25); F.append(v[(v.index > prev) & (v.index <= e)]); prev = max(prev, e)
    x = pd.concat(F).sort_index(); return x[~x.index.duplicated()]


def reversion(A, F):
    """When the front pair was in the top or bottom tenth of the past three years: change in a pair with 90+ days left over the next 60 sessions (entries 60 sessions apart)"""
    rk = F.rolling(750, min_periods=500).apply(lambda w: (w < w[-1]).mean(), raw=True); res = {"hi": [], "lo": []}; last = {"hi": -999, "lo": -999}
    for i, (d, q) in enumerate(rk.items()):
        k = "hi" if q >= .9 else "lo" if q <= .1 else None
        if not k or i - last[k] < 60: continue
        for (m, n, l), v in A.items():
            if (m - d).days >= 90 and d in v.index:
                w = v[d:]
                if len(w) > 60: res[k].append(w.iloc[60] - w.iloc[0]); last[k] = i
                break
    return {k: {"n": len(v), "back": sum(x < 0 for x in v) if k == "hi" else sum(x > 0 for x in v), "med": r(np.median(v), 1) if v else None} for k, v in res.items()}


def held(P, s, gap=45):
    """roll-adjusted daily returns of the nearest contract at least `gap` days from delivery"""
    k = len(s); cs = sorted([c for c in P if P[c].notna().sum() > 20], key=lambda c: (c[k + 1:], CODES.index(c[k]))); ms = [pd.Timestamp(int(c[k + 1:]), CODES.index(c[k]) + 1, 1) for c in cs]; R = P.pct_change(fill_method=None); out = {}
    for d in P.index:
        j = next((i for i, m in enumerate(ms) if (m - d).days >= gap), None)
        if j is not None: out[d] = R.at[d, cs[j]]
    return pd.Series(out)


def season_path(cur, past, now, dp):
    """cur: (delivery month, series); past: the same months in earlier years, newest first. Weeks before delivery: now, a year ago, the usual line and the middle 80 % of years."""
    W = range(-44, 2); at = lambda m, v, w: (lambda z: float(z.iloc[-1]) if len(z) and (m + pd.Timedelta(days=7 * w) - z.index[-1]).days < 8 else None)(v[:m + pd.Timedelta(days=7 * w)])
    m, v = cur; c = [at(m, v, w) if m + pd.Timedelta(days=7 * w) <= now + pd.Timedelta(days=6) else None for w in W]; G = [[at(a, b, w) for w in W] for a, b in past[:15]]; q = lambda f: [r(f(x), dp) if len(x := [g[i] for g in G if g[i] is not None]) >= 5 else None for i in range(len(W))]
    return {"d": [str((m + pd.Timedelta(days=7 * w)).date()) for w in W], "now": [r(x, dp) for x in c], "ly": [r(x, dp) for x in G[0]] if G else [], "med": q(np.median), "lo": q(lambda x: np.percentile(x, 10)), "hi": q(lambda x: np.percentile(x, 90)), "n": len(G)}


def price_season(R):
    """average roll-adjusted month since 2008, and the October to September path"""
    m = 100 * ((1 + R.fillna(0)).resample("ME").prod() - 1); m = m[m.index <= R.index[-1] + pd.offsets.MonthEnd(0)]; full = m[:-1] if R.index[-1] < m.index[-1] - pd.Timedelta(days=4) else m; g = full.groupby(full.index.month)
    x = (1 + R.fillna(0)).cumprod().resample("W-FRI").last(); P = {}
    for y in range(R.index[0].year, R.index[-1].year + 1):
        z = x[f"{y}-10-01":f"{y + 1}-09-30"]
        if len(z) and (len(z) > 48 or y == R.index[-1].year or (y == R.index[-1].year - 1 and R.index[-1].month < 10)): P[y] = [100 * (v / z.iloc[0] - 1) for v in z][:52]
    cy = max(P); H = [v for y, v in P.items() if y != cy and len(v) > 48][-15:]; q = lambda f: [r(f([h[i] for h in H if i < len(h)]), 1) for i in range(52)]; d0 = pd.Timestamp(cy, 10, 1)
    return {"avg": [r(v, 1) for v in g.mean()], "med": [r(v, 1) for v in g.median()], "up": [int((a > 0).sum()) for _, a in g], "n": [len(a) for _, a in g], "path": {"season": f"{cy}/{str(cy + 1)[2:]}", "d": [str((d0 + pd.Timedelta(days=7 * i)).date()) for i in range(52)], "now": [r(v, 1) for v in P[cy]], "med": q(np.median), "lo": q(lambda a: np.percentile(a, 20)), "hi": q(lambda a: np.percentile(a, 80)), "n": len(H)}}


def by_week(x):
    """weekly series by calendar week: this year, last year, five-year range and average"""
    y = x.index[-1].year; w = lambda q: x[str(q)].groupby(x[str(q)].index.isocalendar().week.clip(upper=52)).last(); B = [w(q) for q in range(y - 5, y)]; f = lambda g: [r(g(v), 0) if (v := [b.get(i) for b in B if b.get(i) is not None]) else None for i in range(1, 53)]
    c = w(y); l = B[-1]; return {"d": [str((pd.Timestamp(y, 1, 4) + pd.Timedelta(days=7 * i)).date()) for i in range(52)], "now": [r(c.get(i), 0) for i in range(1, 53)], "ly": [r(l.get(i), 0) for i in range(1, 53)], "avg": f(np.mean), "lo": f(min), "hi": f(max)}


def main():
    O = pd.read_csv(L / "ohlc.csv", parse_dates=["date"]); fx = O[O.symbol == "GBPUSD"].set_index("date").close; cot = pd.read_csv(L / "cot.csv", parse_dates=["date"]); certs = pd.read_csv(L / "certs.csv", parse_dates=["date"])
    for s, c in CFG.items():
        P, raw = wide(L / f"contracts_{s}.csv"); now = P.index[-1]; k = len(s); live = [x for x in P.columns if P[x].notna().sum() and (now - P[x].last_valid_index()).days < 7]; live.sort(key=lambda x: (x[k + 1:], CODES.index(x[k])))
        ago = lambda x, d: (lambda z: z.iloc[-1] if len(z) else np.nan)(P[x][:now - pd.Timedelta(days=d)].dropna().tail(1)); vol = raw[raw.date == now].set_index("contract").volume
        curve = [{"c": lab(x, k), "px": r(P[x].dropna().iloc[-1], 1), "w": r(P[x].dropna().iloc[-1] - ago(x, 7), 1), "m": r(P[x].dropna().iloc[-1] - ago(x, 30), 1), "vol": int(vol.get(x, 0))} for x in live if (pd.Timestamp(int(x[k + 1:]), CODES.index(x[k]) + 1, 1) - now).days > 3][:8]
        lead = max(live[:4], key=lambda x: vol.get(x, 0)); nxt = [x for x in live if live.index(x) > live.index(lead)][:1]; sp = []
        for a, b in zip(live[:5], live[1:6]):
            v = (P[a] - P[b]).dropna(); past = []; rel = []; S0 = []; dm = lambda q: pd.Timestamp(int(q[k + 1:]), CODES.index(q[k]) + 1, 1)
            for y in range(1, 20):
                a2, b2 = f"{a[:k + 1]}{int(a[k + 1:]) - y}", f"{b[:k + 1]}{int(b[k + 1:]) - y}"
                if a2 in P and b2 in P: S0.append((dm(a2), (P[a2] - P[b2]).dropna())); z = S0[-1][1][:now - pd.DateOffset(years=y)]; rel += [z.iloc[-1] / P[a2][z.index[-1]]] if len(z) and (now - pd.DateOffset(years=y) - z.index[-1]).days < 10 else []; past += [z.iloc[-1]] if len(z) and (now - pd.DateOffset(years=y) - z.index[-1]).days < 10 else []
            if len(v): sp.append({"s": f"{lab(a, k)} less {lab(b, k)}", "v": r(v.iloc[-1], 1), "w": r(v.iloc[-1] - v[:now - pd.Timedelta(days=7)].iloc[-1], 1) if len(v[:now - pd.Timedelta(days=7)]) else None, "avg": r(np.median(past), 1) if len(past) >= 5 else None, "hi": sum(q < v.iloc[-1] for q in past), "n": len(past), "pct": rank(v.iloc[-1], past), "pctrel": rank(v.iloc[-1] / P[a].dropna().iloc[-1], rel), "path": season_path((dm(a), v), S0, now, 1)})
        x = O[O.symbol == s].set_index("date"); y3 = x[now - pd.DateOffset(years=6):].close; f = x.close; hi, lo = f[now - pd.DateOffset(years=1):].max(), f[now - pd.DateOffset(years=1):].min()
        A = arb(s, P, fx); F = front(A); tail = F[now - pd.DateOffset(years=5):]; rev = reversion(A, F); pairs = []
        for (m, n, l), v in A.items():
            if (m - now).days < 5 or (now - v.index[-1]).days > 7: continue
            past = []
            for (m2, n2, l2), v2 in A.items():
                if n2[:3] == n[:3] and m2 < m: z = v2[:m2 - (m - now)]; past += [float(z.iloc[-1])] if len(z) and (m2 - (m - now) - z.index[-1]).days < 10 else []
            pairs.append({"p": f"{lab(n, 2)}" + ("" if n[2] == l[k] else f" / {lab(l, k)}"), "v": r(v.iloc[-1], c["dp"]), "w": r(v.iloc[-1] - v[:now - pd.Timedelta(days=7)].iloc[-1], c["dp"]), "avg": r(np.median(past), c["dp"]) if len(past) >= 5 else None, "hi": sum(q < v.iloc[-1] for q in past), "n": len(past), "pct": rank(v.iloc[-1], past), "path": season_path((m, v), [(m2, v2) for (m2, n2, _), v2 in reversed(A.items()) if n2[:3] == n[:3] and m2 < m], now, c["dp"])})
        near = []; ks = sorted([q for q in P if P[q].notna().sum() > 20], key=lambda q: (q[k + 1:], CODES.index(q[k]))); prev = pd.Timestamp("2000-01-01")
        for a, b in zip(ks, ks[1:]): e = pd.Timestamp(int(a[k + 1:]), CODES.index(a[k]) + 1, 1) - pd.Timedelta(days=25); v = 100 * (P[a] / P[b] - 1).dropna(); near.append(v[(v.index > prev) & (v.index <= e)]); prev = e
        near = pd.concat(near); near = near[~near.index.duplicated()].sort_index(); n5 = near[now - pd.DateOffset(years=5):]; nw = near.resample("W-FRI").last().dropna(); R = held(P, s)
        wk = F.resample("W-FRI").last().dropna(); px = y3.resample("W-FRI").last().dropna()
        g = cot[cot.sym == s].set_index("date"); mm = g.mm_l - g.mm_s; pr = g.prod_l - g.prod_s; ny = pd.read_csv(D / f"cot/{c['cot']}_fo.csv", parse_dates=["report_date_as_yyyy_mm_dd"]).set_index("report_date_as_yyyy_mm_dd"); nl = [q for q in ny.columns if q.startswith("m_money_positions_long")][0]; ns = [q for q in ny.columns if q.startswith("m_money_positions_short")][0]; nm = (ny[nl] - ny[ns]).astype(float); no = ny["open_interest_all"].astype(float)
        p3 = lambda z: r(100 * (z[z.index[-1] - pd.DateOffset(years=3):] < z.iloc[-1]).mean(), 0); pa = lambda z: r(100 * (z < z.iloc[-1]).mean(), 0); nyl = ny[[q for q in ny.columns if q.startswith("prod_merc_positions_long")][0]].astype(float)
        g3 = mm[mm.index[-1] - pd.DateOffset(years=3):]; share, nshare = 100 * mm / g.oi, 100 * nm / no; w2 = share
        C = {"date": str(g.index[-1].date()), "mm": int(mm.iloc[-1]), "mm_w": int(mm.iloc[-1] - mm.iloc[-2]), "mm_l": int(g.mm_l.iloc[-1]), "mm_s": int(g.mm_s.iloc[-1]), "prod": int(pr.iloc[-1]), "prod_w": int(pr.iloc[-1] - pr.iloc[-2]), "oi": int(g.oi.iloc[-1]), "oi_w": int(g.oi.iloc[-1] - g.oi.iloc[-2]), "share": r(share.iloc[-1], 1), "pct3": r(100 * (g3 < g3.iloc[-1]).mean(), 0), "pctall": r(100 * (share < share.iloc[-1]).mean(), 0), "since": str(g.index[0].year), "cov": int(g.prod_l.iloc[-1]), "cov_w": int(g.prod_l.iloc[-1] - g.prod_l.iloc[-2]), "cov_pct3": p3(g.prod_l), "cov_pct": pa(g.prod_l), "hed": int(g.prod_s.iloc[-1]), "hed_w": int(g.prod_s.iloc[-1] - g.prod_s.iloc[-2]), "hed_pct3": p3(g.prod_s), "hed_pct": pa(g.prod_s), "cov_season": by_week(g.prod_l), "hed_season": by_week(g.prod_s), "mm_season": by_week(mm), "ny_cov": int(nyl.iloc[-1]), "ny_cov_pct3": p3(nyl),
             "all": {"d": [str(i.date()) for i in g.index], "mm": mm.astype(int).tolist(), "cov": g.prod_l.astype(int).tolist(), "hed": g.prod_s.astype(int).tolist(), "oi": g.oi.astype(int).tolist(), "ml": g.mm_l.astype(int).tolist(), "ms": g.mm_s.astype(int).tolist()},
             "ny": int(nm.iloc[-1]), "ny_date": str(nm.index[-1].date()), "ny_share": r(nshare.iloc[-1], 1), "ny_pct3": r(100 * (nm[nm.index[-1] - pd.DateOffset(years=3):] < nm.iloc[-1]).mean(), 0),
             "chart": {"d": [str(i.date()) for i in w2.index], "l": [r(v, 1) for v in w2], "n": [r(v, 1) for v in nshare.reindex(w2.index, method="nearest")]}}
        lowest = mm[mm <= mm.iloc[-1]].index[:-1]; C["low_since"] = str(lowest[-1].date()) if len(lowest) else None
        o = {"built": str(pd.Timestamp.now().date()), "asof": str(now.date()), "lead": lab(lead, k), "px": r(P[lead].dropna().iloc[-1], 1), "wk": r(100 * (P[lead].dropna().iloc[-1] / ago(lead, 7) - 1), 1), "mo": r(100 * (P[lead].dropna().iloc[-1] / ago(lead, 30) - 1), 1), "hi52": r(hi, 1), "lo52": r(lo, 1), "fx": r(fx.iloc[-1], 4),
             "curve": curve, "spreads": sp, "season": price_season(R), "near": {"now": r(near.iloc[-1], 1), "pct5": r(100 * (n5 < near.iloc[-1]).mean(), 0), "d": [str(i.date()) for i in nw.index], "v": [r(v, 2) for v in nw]}, "price": {"d": [str(i.date()) for i in px.index], "v": [r(v, 1) for v in px]},
             "arb": {"unit": c["unit"], "dp": c["dp"], "now": r(F.iloc[-1], c["dp"]), "date": str(F.index[-1].date()), "w": r(F.iloc[-1] - F[:F.index[-1] - pd.Timedelta(days=7)].iloc[-1], c["dp"]), "pct5": r(100 * (tail < F.iloc[-1]).mean(), 0), "med5": r(tail.median(), c["dp"]), "lo5": r(tail.min(), c["dp"]), "hi5": r(tail.max(), c["dp"]), "pairs": pairs[:6], "rev": rev, "d": [str(i.date()) for i in wk.index], "v": [r(v, c["dp"]) for v in wk]}, "cot": C}
        k3 = F.rolling(750, min_periods=500).rank(pct=True).iloc[-1]; o["arb"]["pct3"] = r(100 * k3, 0)
        q = certs[certs.sym == s].sort_values("date")
        if len(q): o["certs"] = {"rows": [[str(d.date()), v] for d, v in zip(q.date, q.value)]}
        if s == "RC":
            i = pd.read_csv(ROOT / "coffee/data/ico_certified_stocks.csv").drop_duplicates("stock_month", keep="last").sort_values("stock_month"); o["certs"]["month"] = {"m": i.stock_month.tolist(), "lots": [round(v * 1e6 * 60 / 1e4) for v in i.london_bags_millions], "ny": [r(v, 2) for v in i.new_york_bags_millions]}
            p = pd.read_csv(ROOT / "coffee/data/psd_coffee.csv"); y = int(p.Market_Year.max()); z = p[p.Attribute_Description == "Robusta Production"].pivot_table(index="Country_Name", columns="Market_Year", values="Value", aggfunc="sum") / 1000; W = z.sum(); T = z.sort_values(y, ascending=False).head(8)
            e = p[p.Attribute_Description == "Bean Exports"].pivot_table(index="Country_Name", columns="Market_Year", values="Value", aggfunc="sum") / 1000
            o["sd"] = {"kind": "RC", "years": [y - 2, y - 1, y], "rows": [{"c": n, "v": [r(v, 1) for v in T.loc[n, [y - 2, y - 1, y]]], "sh": round(100 * T.loc[n, y] / W[y])} for n in T.index], "world": [r(W[q], 1) for q in (y - 2, y - 1, y)], "hist": {"y": [int(q) for q in W.index if q >= y - 15], "v": [r(W[q], 1) for q in W.index if q >= y - 15]}, "vn_exp": [r(e.loc["Vietnam", q], 1) for q in (y - 2, y - 1, y)],
                       "stocks": [r(p[(p.Attribute_Description == "Ending Stocks") & (p.Market_Year == q)].Value.sum() / 1000, 1) for q in (y - 2, y - 1, y)], "use": [r(p[(p.Attribute_Description == "Domestic Consumption") & (p.Market_Year == q)].Value.sum() / 1000, 1) for q in (y - 2, y - 1, y)]}
        elif s == "W":
            p = pd.read_csv(ROOT / "sugar/data/psd_sugar.csv"); y = int(p.Market_Year.max()); pv = lambda a: p[p.Attribute_Description == a].pivot_table(index="Country_Name", columns="Market_Year", values="Value", aggfunc="sum") / 1000; X, I = pv("Refined Exp.(Raw Val)"), pv("Refined Imp.(Raw Val)"); f3 = [y - 2, y - 1, y]
            t = lambda Z: [{"c": n, "v": [r(v, 2) for v in Z.loc[n, f3]], "sh": round(100 * Z.loc[n, y] / Z[y].sum())} for n in Z.sort_values(y, ascending=False).head(8).index]; ws = lambda a: [r(pv(a)[q].sum(), 1) for q in f3]
            o["sd"] = {"kind": "W", "years": f3, "rows": t(X), "imp": t(I), "world": [r(X[q].sum(), 1) for q in f3], "hist": {"y": [int(q) for q in X.columns if q >= y - 15], "v": [r(X[q].sum(), 1) for q in X.columns if q >= y - 15]}, "prod": ws("Production"), "use": ws("Human Dom. Consumption"), "stocks": ws("Ending Stocks")}
            h = json.loads((D / "sugar/deliveries/ws_history.json").read_text())["expiries"]; o["deliv"] = [{"m": q["label"], "lots": r(q["lots"], 0), "t": r(q["tonnes"], 0), "o": q["origins"], "from": ", ".join(z["firm"] for z in q["deliverers"][:3]), "to": ", ".join(z["firm"] for z in q["receivers"][:3])} for q in h if q["lots"]][:10]
        else:
            z = pd.read_csv(D / "enso/fao_yield.csv"); z = z[(z.Item == "Cocoa beans") & (z.Element == "Production")]; y = int(z.Year.max()); z = z[~z.Area.str.contains("World|Africa|America|Asia|Oceania|countries|income|Net Food|China, main", regex=True) | z.Area.isin(["South Africa"])]; T = z.pivot_table(index="Area", columns="Year", values="Value", aggfunc="sum") / 1000; W = T.sum()
            I = json.loads((D / "cocoa/icco.json").read_text())["releases"]; bal = {}; [bal.__setitem__(q["season"], q) for q in I]; G = json.loads((D / "consumers/cocoa.json").read_text())["grinds"]; eu = next(q for q in G if q["region"] == "Europe")
            o["sd"] = {"kind": "C", "years": [y - 2, y - 1, y], "rows": [{"c": n, "v": [r(v, 0) for v in T.loc[n, [y - 2, y - 1, y]]], "sh": round(100 * T.loc[n, y] / W[y])} for n in T.sort_values(y, ascending=False).head(8).index], "world": [r(W[q], 0) for q in (y - 2, y - 1, y)], "bal": [bal[q] for q in sorted(bal)][-4:], "eu": {"q": eu["quarters"][-12:], "v": [r(v / 1000, 1) for v in eu["tonnes"][-12:]]}}
        (L / f"{s}.json").write_text(json.dumps(o, ensure_ascii=False, default=float, separators=(",", ":"))); print(s, json.dumps({q: o[q] for q in ("px", "lead", "wk", "mo", "curve", "spreads")}, default=float)[:900]); print("   arb", {q: v for q, v in o["arb"].items() if q not in ("d", "v")}); print("   cot", {q: v for q, v in C.items() if q != "chart"}); print("   sd", json.dumps(o["sd"], default=float)[:900])


if __name__ == "__main__": main()
