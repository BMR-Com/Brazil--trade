"""Cocoa production model, West Africa first (Cocoa > Production). One number per origin, refined through the season:

1. Before arrivals (to about November): last season's crop and dry-season rain (Ivory Coast only; rain has not predicted
   Ghana's crop, so Ghana carries the middle of published forecasts).
2. Main crop (October-March, Ivory Coast): port arrivals since 1 October against past seasons at the same date (hard
   data), like the ginnings step of the cotton model.
3. Mid-crop (April-September, Ivory Coast): set by November-February rain, when its flowers open and its pods fill.
   Daily TAMSAT rain; days still to come are taken as normal, with dry and wet cases.

In:  data/cocoa/model/{arrivals,main_crop,production,forecasts,farm_prices,chirps}.csv, tamsat_daily.csv.gz, wx/*.csv.gz, data/cocoa/icco.json
Out: data/cocoa/model/forecast.json (outputs and variable names only). `--eval` prints past-season checks and writes nothing.
"""
from pathlib import Path
import json, sys
from datetime import date, datetime, timezone
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "cocoa" / "model"
W = {"CI": dict(ci_sou=.25, ci_dal=.18, ci_gag=.17, ci_man=.18, ci_spe=.12, ci_abe=.10),
     "GH": dict(gh_wn=.35, gh_as=.22, gh_ah=.18, gh_ea=.25), "NG": dict(ng_on=.7, ng_cr=.3), "CM": dict(cm_sw=.5, cm_ce=.5), "EC": dict(ec_lr=.6, ec_gu=.4)}
NAMES = {"CI": "Ivory Coast", "GH": "Ghana", "NG": "Nigeria", "CM": "Cameroon", "EC": "Ecuador"}
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
rd = lambda v, n=0: None if v is None or not np.isfinite(v) else round(float(v), n) if n else int(round(float(v)))


def rain(cc):
    """Monthly rain by origin: CHIRPS where published, NASA POWER anomaly on the CHIRPS normal for the newest months."""
    c = pd.read_csv(D / "chirps.csv"); c["p"] = pd.PeriodIndex(c.month, freq="M")
    ch, pw = 0, 0
    for k, w in W[cc].items():
        ch = ch + c[c.point == k].set_index("p").rain_mm * w
        q = pd.read_csv(D / "wx" / f"{k}.csv.gz", index_col=0, parse_dates=True).rain
        pw = pw + q * w
    base = lambda s: (lambda z: z.groupby(z.index.month).mean())(s[(s.index.year >= 1991) & (s.index.year <= 2020)])
    pm = pw.groupby(pw.index.to_period("M")).sum(); nc, np_ = base(ch), base(pm); last = pw.index.max()
    pct = (100 * (ch / ch.index.month.map(nc).values - 1)).dropna(); mm = ch.dropna().copy()
    for p in pm.index[pm.index > ch.dropna().index.max()]:
        n = np_[p.month]
        if p == last.to_period("M") and last.day < last.days_in_month:      # part month: same days in past years
            n = np.mean([pw.loc[f"{y}-{p.month:02d}-01":f"{y}-{p.month:02d}-{last.day:02d}"].sum() for y in range(1991, 2021)])
            if last.day < 10: continue
        pct[p] = 100 * (pm[p] / n - 1); mm[p] = nc[p.month] * (1 + pct[p] / 100)
    return mm, pct, nc, last, str(ch.dropna().index.max())


def check():
    """Second reading: Ivory Coast rain over the last 90 days against normal, from the desk's ERA5 weather file."""
    try:
        W5 = json.loads((ROOT / "data/geo/weather.json").read_text())["regions"]
        g = [r for r in W5 if "cocoa" in (r.get("commodities") or []) and "Ivoire" in r["name"] and r.get("r90_n")]
        return {"pct90": rd(100 * (sum(r["r90"] for r in g) / sum(r["r90_n"] for r in g) - 1)), "to": g[0]["data_through"]}
    except Exception:
        return None


class DryRain:
    """November-February rain over the Ivorian cocoa belt (TAMSAT daily, 2001-2020 normal)."""
    def __init__(self):
        T = pd.read_csv(D / "tamsat_daily.csv.gz", parse_dates=["day"]); T = T[T.cc == "CI"]
        self.p = T.pivot(index="day", columns="cell", values="mm").mean(axis=1); q = self.p[(self.p.index.year >= 2001) & (self.p.index.year <= 2020)]
        self.n = {(m, d): q[(q.index.month == m) & (q.index.day == d)].mean() for m in (11, 12, 1, 2) for d in range(1, 32) if (m, d) in set(zip(q.index.month, q.index.day)) and (m, d) != (2, 29)}
        self.tot = sum(self.n.values()); self.last = self.p.index.max()

    def pct(self, S, rest=0.0, until=None):
        """% against normal; days not yet seen (or after `until`) run `rest` % off normal."""
        t = 0.0
        for (m, d), n in self.n.items():
            day = pd.Timestamp(S - 1 if m > 10 else S, m, d); v = self.p.get(day, np.nan)
            t += n * (1 + rest / 100) if np.isnan(v) or (until is not None and day > until) else v
        return 100 * (t / self.tot - 1)

    def seen(self, S):
        return sum(n for (m, d), n in self.n.items() if pd.Timestamp(S - 1 if m > 10 else S, m, d) <= self.last) / self.tot


def at(A, S, doy):
    """Arrivals of season S at `doy` days after 1 October, straight line between the two nearest readings (max 45 days apart)."""
    g = A[A.season_end == S].sort_values("d"); lo, hi = g[g.d <= doy], g[g.d >= doy]
    if lo.empty or hi.empty: return None
    a, b = lo.iloc[-1], hi.iloc[0]
    if b.d - a.d > 45: return None
    return float(a.cum_kt) if a.d == b.d else float(a.cum_kt + (b.cum_kt - a.cum_kt) * (doy - a.d) / (b.d - a.d))


def pace(T, c):
    """Mean of two readings: past share of the crop in by this date, and past tonnage still to come."""
    return 0.5 * c * (T.f / T.c).median() + 0.5 * (c + (T.f - T.c).median())


def pace_table(A, P, doy, skip=None):
    r = {S: at(A, S, doy) for S in P.index if S != skip}
    T = pd.DataFrame({"c": pd.Series(r, dtype=float)}).dropna(); T["f"] = P.reindex(T.index); return T.dropna()


def loo(T):
    return pd.Series({i: T.f[i] / pace(T.drop(i), T.c[i]) for i in T.index})     # actual / predicted


def crops(A, P, DR, S, doy, c, skip=None, until=None, rest=0.0):
    """Ivory Coast main crop and mid-crop for season S from arrivals `c` on day `doy`. skip: season left out (checks)."""
    K = pd.read_csv(D / "main_crop.csv").set_index("season_end").main_kt; F = pd.DataFrame({"f": K}); F["mid"] = P.reindex(F.index) - F.f
    F["rain"] = [DR.pct(i) for i in F.index]; F = F.drop([i for i in (S, skip) if i in F.index]).dropna()
    b = np.polyfit(F.rain, F.mid, 1); r = DR.pct(S, rest, until); mid = max(150.0, float(np.polyval(b, r)))
    if doy >= 182:
        m = at(A, S, 182); return m, mid, [m, m], r
    T = pd.DataFrame({"c": pd.Series({i: at(A, i, doy) for i in F.index}, dtype=float), "f": F.f}).dropna()
    return pace(T, c), mid, sorted([c * (T.f / T.c).median(), c + (T.f - T.c).median()]), r


def main():
    A = pd.read_csv(D / "arrivals.csv", parse_dates=["date"]); A["d"] = [(d - pd.Timestamp(s - 1, 10, 1)).days for d, s in zip(A.date, A.season_end)]
    PR = pd.read_csv(D / "production.csv"); FC = pd.read_csv(D / "forecasts.csv"); P = {c: g.set_index("season_end").kt for c, g in PR.groupby("cc")}
    S = int(A.season_end.max()); cur = A[A.season_end == S].sort_values("d").iloc[-1]; doy, c = int(cur.d), float(cur.cum_kt)
    R = {k: rain(k) for k in W}; mm, pct, nc, last, firm = R["CI"]
    T = pace_table(A, P["CI"], doy, S)
    DR = DryRain(); P1 = P["CI"]
    if "--eval" in sys.argv:
        for q, md in ((doy, (12, 17)), (85, (12, 25)), (130, (2, 8)), (182, (2, 28))):
            e = {}
            for i in T.index:
                x = at(A, i, q)
                if x: m, d_, _, _ = crops(A, P1, DR, i, q, x, skip=i, until=pd.Timestamp(i - 1 if md[0] > 10 else i, *md)); e[i] = 100 * ((m + d_) / P1[i] - 1)
            e = pd.Series(e); print(f"day {q}: n={len(e)} median {e.abs().median():.1f}% mean {e.abs().mean():.1f}% range {e.min():.0f}..{e.max():.0f} over/under {(e>0).sum()}/{(e<0).sum()}", e.round(1).to_dict())
        return
    run = lambda rest: crops(A, P1, DR, S, doy, c, rest=rest)
    mainc, mid_, br, har = run(0.0); ci = mainc + mid_; done = DR.seen(S)
    cases = [{"case": n, "rain_pct": v, "mid": rd(run(v)[1], -1), "kt": rd(mainc + run(v)[1], -1)} for n, v in (("Dry (40% short from here)", -40), ("Normal from here", 0), ("Wet (30% above from here)", 30))]
    lo, hi = br[0] + run(-40.0)[1], br[1] + run(30.0)[1]
    f = FC[FC.season_end == S]; mid = lambda cc: (lambda g: float(((g.low.fillna(g.high) + g.high) / 2).median()) if len(g) else None)(f[(f.cc == cc)])
    rng = lambda cc: [rd(f[f.cc == cc].low.min()), rd(f[f.cc == cc].high.max())]
    prev = {"CI": float(P["CI"][S - 1]), "GH": float(P["GH"][S - 1]), "NG": 355.0}
    orig = [{"cc": "CI", "name": NAMES["CI"], "kt": rd(ci, -1), "low": rd(lo, -1), "high": rd(hi, -1), "prev": rd(prev["CI"]), "basis": "Desk model: port arrivals and dry-season rain"}]
    for k in ("GH", "NG", "CM", "EC"):
        orig.append({"cc": k, "name": NAMES[k], "kt": 5 * round(mid(k) / 5), "low": rng(k)[0], "high": rng(k)[1], "prev": rd(prev.get(k)) if prev.get(k) else None, "basis": "Middle of published forecasts"})
    for o in orig: o["chg_pct"] = rd(100 * (o["kt"] / o["prev"] - 1)) if o.get("prev") else None
    I = json.loads((ROOT / "data/cocoa/icco.json").read_text())["releases"]; L = [r for r in I if r["season"] == f"{S-2}/{str(S-1)[2:]}"]
    world = None
    if L:
        L = L[-1]; ch = sum(o["kt"] - o["prev"] for o in orig if o.get("prev"))
        w = lambda x: {"production": rd(L["production"] + x, -1), "balance": rd((L["production"] + x) * .99 - L["grindings"], -1)}
        world = {"base_season": L["season"], "base_production": L["production"], "grindings": L["grindings"], "stocks": L["stocks"], "mid": w(ch), "low": w(ch - (orig[0]["kt"] - orig[0]["low"])), "high": w(ch + orig[0]["high"] - orig[0]["kt"])}
    K = pd.read_csv(D / "main_crop.csv").set_index("season_end").main_kt
    MH = [{"season": f"{i-1}/{str(i)[2:]}", "rain": rd(DR.pct(i)), "mid": rd(P1[i] - K[i])} for i in K.index]
    # chart: this season, last season, average share-of-crop curve
    lines = {str(s): [[int(r.d), float(r.cum_kt)] for r in A[A.season_end == s].sort_values("d").itertuples()] for s in (S - 2, S - 1, S)}
    hist = [{"season": f"{s-1}/{str(s)[2:]}", "ci": rd(P["CI"].get(s, np.nan)), "gh": rd(P["GH"].get(s, np.nan))} for s in range(2008, S)]
    tab = {}
    for k, (m_, p_, n_, l_, f_) in R.items():
        ix = p_.index[p_.index >= pd.Period(f"{S-1}-01", "M")]; tab[k] = {"name": NAMES[k], "pct": [[str(i), rd(p_[i])] for i in ix]}
    ly = at(A, S - 1, doy); avg = T.c[T.index >= S - 5].mean()
    out = {"built": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "season": f"{S-1}/{str(S)[2:]}", "arrivals": {"date": str(cur.date.date()), "kt": c, "last_year": rd(ly), "vs_ly_pct": rd(100 * (c / ly - 1)), "avg5": rd(avg), "vs_avg5_pct": rd(100 * (c / avg - 1)), "day": doy, "slowest": bool(c < T.c.min())},
           "origins": orig, "cases": cases, "world": world, "lines": lines, "history": hist, "rain": tab, "rain_through": str(last.date()), "rain_firm_to": firm, "rain_check": check(), "crops": {"main": rd(mainc, -1), "main_range": [rd(br[0], -1), rd(br[1], -1)], "mid": rd(mid_, -1), "main_last": rd(at(A, S - 1, 182)), "mid_last": rd(P1[S - 1] - at(A, S - 1, 182))},
           "dry_season": {"pct": rd(har), "share_in": rd(100 * done), "last_season": rd(DR.pct(S - 1)), "to": str(DR.last.date())},
           "mid_history": MH, "farm_prices": json.loads(pd.read_csv(D / "farm_prices.csv").to_json(orient="records")),
           "forecasts": json.loads(f.drop(columns="season_end").to_json(orient="records")),
           "variables": ["Ivory Coast port arrivals since 1 October, against past seasons at the same date", "Past Ivory Coast and Ghana crops (FAO, ICCO, COCOBOD)", "Monthly rain in 16 growing areas of Ivory Coast, Ghana, Nigeria, Cameroon and Ecuador (CHIRPS, NASA POWER)", "November to February rain (TAMSAT), ahead of the April–September mid-crop", "Published crop forecasts for the other origins", "ICCO world production and grindings"]}
    fn = D / "forecast.json"; old = json.loads(fn.read_text()) if fn.exists() else {}
    tr = [x for x in old.get("track", []) if x["arrivals_to"] != str(cur.date.date())]; tr.append({"arrivals_to": str(cur.date.date()), "ci": rd(ci, -1), "low": rd(lo, -1), "high": rd(hi, -1)})
    out["track"] = sorted(tr, key=lambda x: x["arrivals_to"])[-60:]
    fn.write_text(json.dumps(out, ensure_ascii=False, indent=1)); print(json.dumps({k: out[k] for k in ("season", "arrivals", "origins", "cases", "world", "dry_season")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
