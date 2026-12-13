"""India 2026/27 import scenarios (Sugar > India): history, market-implied read, scenario matrices, timing and the No. 11 read.

Policy (from 12 Dec 2026): duty-free raws with no quantity cap. Two routes: the 10 lakh t TRQ (to 31 Mar 2027) and DGFT
Registration Certificates (Bills of Entry to 31 Jul 2027, first come first served, RC valid two months; mills/refineries with
own refining, ISEC, bulk consumers with a toll-refining agreement); refined sugar from imported raws sold at home by 31 Oct 2027.
So imports beyond the quota no longer need a policy step: they come in whenever ex-mill covers landed raws plus the hurdle.

Inputs
  data/sugar/manual/india_stock_history.csv   season balances 2000/01 on (opening, production, imports raw/white, consumption,
                                              exports, closing) and what followed the low-stock seasons
  data/sugar/manual/india_balance_inputs.csv  opening stock, consumption range, exports, TRQ size and use
  sugar/data/prices_contracts.csv             ICE No. 11 settlements (front contract, latest final settle)
  data/markets/closes.csv                     USD/INR (Yahoo INR=X)
  data/sugar/india_prices.csv                 ChiniMandi daily ex-mill quotes (Maharashtra S/30, Uttar Pradesh M/30)
build(proj) -> dict for world.json['india']['crush']['imports']; outputs and variable names only.
"""
import math
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MAN = ROOT / "data" / "sugar" / "manual"
LB_T = 22.0462
MCODE = {"F": 1, "G": 2, "H": 3, "J": 4, "K": 5, "M": 6, "N": 7, "Q": 8, "U": 9, "V": 10, "X": 11, "Z": 12}

# desk settings (not shown on the page)
HURDLE = {"low": 1150, "mid": 1350, "high": 1550}      # Rs/qtl raws -> white ex-mill; fallback only. build() replaces it with the
                                                        # market-implied cost: London white premium (No. 5 less No. 11, same month)
                                                        # + ocean freight and port on raws, so ex-mill white is compared like for like
BAND = 1000                                             # Rs/qtl over which remaining TRQ use goes 0 -> 100%
ELAST = 0.15
PIPE = 3.0                                              # lakh t a month India can land and refine (2009/10: ~34 lakh t raws in ~11 months)
FLOOR = 1.0                                             # months
MONSOON = {"good": 1.25, "normal": 1.75, "poor": 2.25}  # end-Sep-2027 months the government accepts
NY_LEVELS = [14, 17, 20, 23]
CUTOFF = pd.Timestamp("2027-02-15")                     # last contracting date for raws to land by 31 Mar 2027 (TRQ)
TRQ_END = pd.Timestamp("2027-03-31")
RC_END = pd.Timestamp("2027-07-31")                     # Bill of Entry deadline, RC route
RC_CUTOFF = pd.Timestamp("2027-06-15")                  # last contracting date for raws to land by 31 Jul 2027
SALE_BY = "2027-10-31"                                  # refined sugar from imported raws sold at home by this date

def rd(v, n=1):
    return None if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else round(float(v), n)


# ------------------------------------------------------------------ live inputs
def front_sb():
    p = pd.read_csv(ROOT / "sugar/data/prices_contracts.csv")
    p = p[p.symbol.str.match(r"^SB[FGHJKMNQUVXZ]\d{4}$")]
    last = p.date.max()
    live = p[p.date == last].copy()
    live["key"] = live.symbol.str[3:].astype(int) * 100 + live.symbol.str[2].map(MCODE)
    r = live.sort_values("key").iloc[0]
    return float(r.close), r.symbol, r.date


def usd_inr():
    c = pd.read_csv(ROOT / "data/markets/closes.csv", index_col=0, parse_dates=True)["INR=X"].dropna()
    c = c[(c > 40) & (c < 200)]
    return float(c.iloc[-1]), str(c.index[-1].date())


def domestic():
    q = pd.read_csv(ROOT / "data/sugar/india_prices.csv", parse_dates=["date"])
    q["mid"] = (q.lo + q.hi) / 2
    out = {}
    for k, st, g in (("mh", "Maharashtra", "S/30"), ("up", "Uttar Pradesh", "M/30")):
        s = q[(q.state == st) & (q.grade == g)].groupby("date").mid.mean().sort_index()
        if not len(s):
            continue
        d = s.index[-1]
        ago = lambda days: float(s.loc[:d - pd.Timedelta(days=days)].iloc[-1]) if len(s.loc[:d - pd.Timedelta(days=days)]) else None
        hi12 = s.loc[d - pd.Timedelta(days=365):]
        out[k] = {"label": f"{st} {g}", "value": rd(s.iloc[-1], 0), "date": str(d.date()), "w4": rd(ago(28), 0), "w12": rd(ago(84), 0),
                  "peak": rd(hi12.max(), 0), "peak_date": str(hi12.idxmax().date()), "low": rd(hi12.min(), 0), "low_date": str(hi12.idxmin().date()),
                  "url": q[(q.state == st) & (q.date == d)].url.iloc[0]}
    return out


# ------------------------------------------------------------------ history
def history():
    H = pd.read_csv(MAN / "india_stock_history.csv", dtype={"season": str})
    H["months"] = H.closing / H.consumption * 12
    m = H.months
    stress = H[H.months < 2.5]
    stats = {"min_months": rd(m.min(), 2), "min_months_season": H.loc[m.idxmin(), "season"],
             "min_closing": rd(H.closing.min()), "min_closing_season": H.loc[H.closing.idxmin(), "season"],
             "q1_months": rd(m.quantile(0.25), 2), "median_months": rd(m.median(), 2), "stress_median_months": rd(stress.months.median(), 2),
             "n": len(H), "first": H.season.iloc[0], "last": H.season.iloc[-1],
             "max_imports": rd(H.imports.max()), "max_imports_season": H.loc[H.imports.idxmax(), "season"]}
    rows = [{"season": r.season, "closing": rd(r.closing), "months": rd(r.months, 1), "imports": rd(r.imports), "raw": rd(r.raw_imports), "white": rd(r.white_imports),
             "production": rd(r.production), "consumption": rd(r.consumption), "next": r.next if isinstance(r.next, str) else "",
             "rank_months": int((m < r.months).sum()) + 1} for r in H.itertuples()]
    return H, stats, rows


# ------------------------------------------------------------------ scenario cell
def parity(ny, inr):
    return ny * LB_T * inr / 10                     # Rs/qtl, zero duty, before freight and refining


def use_share(gap, h):
    return float(np.clip((gap - (h - BAND / 2)) / BAND, 0, 1))


def cell(P, months, ny, ctx, h=None):
    """Likely imports for one case. Duty-free imports have no cap since 12 Dec 2026, so the marginal cargo sets the Indian
    price: when ex-mill covers landed raws plus the hurdle, competition pulls ex-mill to that level and imports fill the
    stock target; when it does not, ex-mill must first rise to it (rationing a little demand). Already-contracted TRQ
    cargoes arrive regardless. Capped by what India can land and refine before 31 Jul 2027 and by the record season."""
    h = h or HURDLE["mid"]
    O, C, X, D0, com, cap = ctx["O"], ctx["C"], ctx["X"], ctx["D0"], ctx["com"], ctx["cap"]
    d_pay = parity(ny, ctx["inr"]) + h
    cons = lambda d: C * (1 - ELAST * max(0.0, d - D0) / D0)
    req = lambda d: cons(d) * (1 + months / 12) + X - O - P
    if D0 >= d_pay:                          # pays now: imports flow and ex-mill heads to import parity
        likely, d_at = max(req(D0), com), d_pay
    elif req(D0) <= com:                     # contracted cargoes are enough; no price rise needed
        likely, d_at = com, D0
    else:                                    # ex-mill must rise to parity before more cargoes are booked
        likely, d_at = max(req(d_pay), com), d_pay
    if likely > cap:                         # more than India can land: price rations demand instead
        tgt = (cap + O + P - X) / (1 + months / 12)
        d_at = max(d_at, D0 * (1 + (1 - tgt / C) / ELAST))
        likely = cap
    likely = max(0.0, likely)
    c2 = cons(d_at)
    return {"likely": rd(likely), "requirement": rd(req(D0)), "beyond_trq": rd(max(0.0, likely - ctx["quota"])), "domestic_needed": rd(d_at, 0),
            "pays_now": bool(D0 >= d_pay), "closing_months": rd(12 * (O + P + likely - c2 - X) / c2, 1)}


# ------------------------------------------------------------------ public output
def build(proj):
    if not proj:
        return None
    B = pd.read_csv(MAN / "india_balance_inputs.csv").set_index("item")
    g = lambda k, c="mid": float(B.loc[k, c])
    H, st, hist_rows = history()
    ny, sym, ny_date = front_sb()
    inr, inr_date = usd_inr()
    dom = domestic()
    D0 = dom["mh"]["value"]
    quota, used = g("trq_quota"), g("trq_used")
    com = g("trq_contracted") if "trq_contracted" in B.index else used
    left = quota - used
    today = pd.Timestamp(date.today())
    tf = float(np.clip((CUTOFF - today).days / 60, 0, 1))
    m_boe = max(0.0, (RC_END - today).days / 30.4)          # months of arrivals left under the RC route
    cap_window = used + PIPE * m_boe
    cap = min(st["max_imports"], max(com, cap_window))
    ctx = {"O": g("opening_stock"), "C": g("consumption"), "X": g("exports"), "inr": inr, "D0": D0, "left": left, "cap": cap,
           "tf": tf, "com": com, "quota": quota}
    crops = [("low", "Desk low", proj["low"]), ("mid", "Desk mid", proj["mid"]), ("isma", "ISMA", proj["isma"]), ("high", "Desk high", proj["high"])]
    crops = [c for c in crops if c[2]]

    par = parity(ny, inr)
    gap = D0 - par
    be = (D0 - HURDLE["mid"]) * 10 / inr / LB_T
    be_lo, be_hi = (D0 - HURDLE["high"]) * 10 / inr / LB_T, (D0 - HURDLE["low"]) * 10 / inr / LB_T
    R = pd.read_csv(MAN / "india.csv", dtype=str).fillna("")
    dv = [float(r.value) for r in R.itertuples() if r.item.startswith("Normal import duty")]
    duty = dv[0] if dv else 100.0
    ctx["duty"] = duty
    full_duty = parity(ny, inr) * (1 + duty / 100)
    W5 = None
    try:
        w = pd.read_csv(ROOT / "sugar/data/prices_contracts.csv")
        w = w[w.symbol.str.match(r"^WH\d{4}$|^W[FGHJKMNQUVXZ]\d{4}$")]
        if len(w):
            lw = w[w.date == w.date.max()].copy()
            lw["key"] = lw.symbol.str[-4:].astype(int) * 100 + lw.symbol.str[-5].map(MCODE)
            W5 = float(lw.sort_values("key").close.iloc[0])
    except Exception:
        pass
    white_full = W5 * inr * (1 + duty / 100) / 10 if W5 else None
    # like for like: ex-mill is white sugar, so raws are put on a white basis with the world's own refining price
    fr = {k: g("raw_freight_usd", k) for k in ("low", "mid", "high")} if "raw_freight_usd" in B.index else {"low": 30.0, "mid": 40.0, "high": 50.0}
    ny_t = ny * LB_T                                        # $/t raws (¢/lb x 22.0462)
    wp = (W5 - ny_t) if W5 else None                        # London white premium, $/t
    if wp is not None:
        HURDLE.update({"low": (wp + fr["low"]) * inr / 10, "mid": (wp + fr["mid"]) * inr / 10, "high": (wp + fr["high"]) * inr / 10})
    exmill_usd = D0 * 10 / inr
    white_basis = {"exmill_usd": rd(exmill_usd, 0), "raw_usd": rd(ny_t, 0), "white_premium_usd": rd(wp, 0) if wp is not None else None,
                   "freight_usd": fr, "london_white_usd": rd(W5, 0) if W5 else None,
                   "raw_white_equiv_usd": rd(ny_t + (wp or 0) + fr["mid"], 0), "raw_white_equiv_rs": rd(par_ := parity(ny, inr) + HURDLE["mid"], 0),
                   "margin_usd": rd(exmill_usd - ny_t - (wp or 0) - fr["mid"], 0) + 0.0, "margin_rs": rd(D0 - par_, 0) + 0.0,
                   "margin_range_usd": [rd(exmill_usd - ny_t - (wp or 0) - fr["high"], 0), rd(exmill_usd - ny_t - (wp or 0) - fr["low"], 0)],
                   "london_landed_rs": rd((W5 + fr["mid"]) * inr / 10, 0) if W5 else None,
                   "white_vs_white_usd": rd(exmill_usd - W5 - fr["mid"], 0) + 0.0 if W5 else None,
                   "india_premium_usd": rd(exmill_usd - ny_t, 0)}
    be = (D0 - HURDLE["mid"]) * 10 / inr / LB_T
    be_lo, be_hi = (D0 - HURDLE["high"]) * 10 / inr / LB_T, (D0 - HURDLE["low"]) * 10 / inr / LB_T

    # arrivals by 31 Mar 2027 (TRQ and early RC cargoes) given today's margin; the rest lands Apr-Jul under RC
    m_mar = max(0.0, (TRQ_END - today).days / 30.4)
    def by_march(likely, h):
        return min(likely, max(com, used + PIPE * m_mar * use_share(gap, HURDLE[h])))
    trq = {"low": rd(min(quota, max(com, used))), "likely": rd(min(quota, max(com, used + left * use_share(gap, HURDLE["mid"]) * tf))),
           "high": rd(quota)}

    # matrices
    cur = round(ny, 2)
    mon = [{"crop": lab, "production": rd(P), "cells": {m: cell(P, MONSOON[m], ny, ctx) for m in MONSOON}} for k, lab, P in crops]
    nys = sorted(set(NY_LEVELS + [cur]))
    nyt = [{"crop": lab, "production": rd(P), "cells": [dict(cell(P, MONSOON["normal"], x, ctx), ny=x) for x in nys]} for k, lab, P in crops]
    ny_rows = [{"ny": x, "current": x == cur, "raw_trq": rd(parity(x, inr), 0), "raw_full_duty": rd(parity(x, inr) * (1 + duty / 100), 0),
                "gap": rd(D0 - parity(x, inr), 0), "pays": D0 - parity(x, inr) >= HURDLE["mid"],
                "domestic_needed": rd(parity(x, inr) + HURDLE["mid"], 0)} for x in nys]
    levels = [("Pre-crush floor", FLOOR, None), (f"Historical minimum ({st['min_months_season']})", st["min_months"], None),
              ("Median of low-stock seasons", st["stress_median_months"], None), ("2.5-month norm", 2.5, None),
              (f"Low quartile {st['first']}–{st['last']}", st["q1_months"], None), (f"Median {st['first']}–{st['last']}", st["median_months"], None)]
    levels = sorted(levels, key=lambda x: x[1])
    stk = [{"crop": lab, "production": rd(P), "cells": [cell(P, m, ny, ctx) for _, m, _ in levels]} for k, lab, P in crops]
    stock_cols = [{"label": l, "months": rd(m, 2), "lakh_t": rd(ctx["C"] * m / 12)} for l, m, _ in levels]

    base = next(r for r in mon if r["crop"] == "ISMA") if any(r["crop"] == "ISMA" for r in mon) else mon[1]
    midr = next(r for r in mon if r["crop"] == "Desk mid")
    lk, lk_mid = base["cells"]["normal"], midr["cells"]["normal"]
    norm_req = cell(base["production"], 2.5, ny, ctx)["requirement"]
    norm_req_mid = cell(midr["production"], 2.5, ny, ctx)["requirement"]
    rng = [c["likely"] for r in mon if r["crop"] in ("Desk mid", "ISMA") for c in r["cells"].values()]

    # market-implied read
    close_imp = lambda P, I: ctx["O"] + P + I - ctx["C"] - ctx["X"]
    Pi = proj["isma"] or proj["mid"]
    c_ok = (ctx["O"] + Pi + com - ctx["X"]) / (1 + MONSOON["good"] / 12)
    mh, up = dom["mh"], dom.get("up")
    trend = (mh["value"] - mh["w4"]) if mh.get("w4") else None
    d_pay_now = par + HURDLE["mid"]
    gap = D0 - par
    implied = {
        "domestic": mh, "domestic_up": up, "trend_4w": rd(trend, 0), "trend_4w_pct": rd(100 * trend / mh["w4"], 1) if trend is not None else None,
        "vs_12w_pct": rd(100 * (mh["value"] / mh["w12"] - 1), 1) if mh.get("w12") else None,
        "ny": cur, "ny_contract": sym, "ny_date": ny_date, "inr": rd(inr, 2), "inr_date": inr_date,
        "raw_trq": rd(par, 0), "gap": rd(gap, 0), "white_basis": white_basis, "raw_full_duty": rd(full_duty, 0), "duty_pct": duty, "white_full_duty": rd(white_full, 0) if white_full else None,
        "breakeven_ny": rd(be, 1), "breakeven_ny_range": [rd(be_lo, 1), rd(be_hi, 1)], "import_ceiling_rs": rd(d_pay_now, 0),
        "c_per_rs100": rd(100 * 10 / inr / LB_T, 2), "c_per_inr": rd(be / inr, 2),
        "trq_used": used, "trq_used_date": B.loc["trq_used", "as_of"], "trq_quota": quota, "trq_contracted": com,
        "trq_contracted_date": B.loc["trq_contracted", "as_of"] if "trq_contracted" in B.index else None,
        "rc_end": str(RC_END.date()), "rc_cutoff": str(RC_CUTOFF.date()), "sale_by": SALE_BY, "cap": rd(cap), "pipe": PIPE,
        "closing_trq_only_isma": rd(close_imp(Pi, com)), "closing_trq_only_isma_months": rd(12 * close_imp(Pi, com) / ctx["C"], 1),
        "closing_trq_only_mid": rd(close_imp(proj["mid"], com)), "closing_trq_only_mid_months": rd(12 * close_imp(proj["mid"], com) / ctx["C"], 1),
        "consumption_ceiling_good_monsoon": rd(c_ok), "consumption": ctx["C"], "consumption_range": [g("consumption", "low"), g("consumption", "high")],
        "opening": ctx["O"]}
    pays = gap >= HURDLE["mid"]
    sig = "rising" if trend and trend > 0.02 * mh["w4"] else "easing" if trend and trend < -0.02 * mh["w4"] else "flat"
    implied["read"] = (
        f"Domestic ex-mill ({mh['label']}) is Rs {mh['value']:,.0f}/qtl, {sig} over four weeks ({implied['trend_4w_pct']:+.1f}%) and Rs {mh['peak'] - mh['value']:,.0f} below the {mh['peak_date'][:7]} peak. "
        f"On a like-for-like white basis, ex-mill is ${white_basis['exmill_usd']:,.0f}/t against No. 11 raws at ${white_basis['raw_usd']:,.0f}/t: India pays ${white_basis['india_premium_usd']:,.0f}/t over raws for white sugar. "
        f"Turning imported raws into white costs the world's refining price, the London white premium (${white_basis['white_premium_usd']:,.0f}/t), plus ocean freight and port (about ${fr['mid']:.0f}/t), "
        f"so refined sugar from duty-free raws costs about Rs {white_basis['raw_white_equiv_rs']:,.0f}/qtl and the margin over ex-mill is about ${white_basis['margin_usd']:,.0f}/t (${white_basis['margin_range_usd'][0]:,.0f} to ${white_basis['margin_range_usd'][1]:,.0f} on freight): "
        f"imports {'pay, thinly,' if white_basis['margin_usd'] >= 0 else 'do not pay'} below about {be:.1f}¢ No. 11 (current {cur:.2f}¢). "
        f"With no quantity cap since 12 December, that level is now a ceiling for Indian prices rather than a trigger for a policy step: ex-mill much above about Rs {d_pay_now:,.0f}/qtl draws cargoes until it falls back. "
        f"About {com:g} lakh t has been contracted under the quota ({used:g} shipped by {B.loc['trq_used', 'as_of']}); if only that arrives, ISMA's crop and {ctx['C']:g} lakh t of consumption end September 2027 at about {implied['closing_trq_only_isma']:.0f} lakh t ({implied['closing_trq_only_isma_months']:.1f} months), "
        f"so more cargoes are needed and the Apr–Jul window, when the crush is over, is where they land.")

    base_c = lk
    bm = by_march(lk["likely"], "mid")
    parts = {"by_march": rd(bm), "apr_jul": rd(max(0.0, lk["likely"] - bm)), "beyond_quota": rd(max(0.0, lk["likely"] - quota)),
             "contracted": rd(com)}
    most = (f"Most likely: about {lk['likely']:.0f} lakh t of imports in 2026/27 (ISMA crop, normal 2027 monsoon, No. 11 at {cur:.2f}¢): "
            f"about {bm:.0f} lakh t landed by 31 March (mostly the {com:g} lakh t already contracted under the quota) and about {parts['apr_jul']:.0f} lakh t in April–July under registration certificates, "
            f"with Indian ex-mill held near import parity (about Rs {lk['domestic_needed']:,.0f}/qtl at today's No. 11). "
            f"On the desk's mid crop, about {lk_mid['likely']:.0f} lakh t. Range across monsoon cases for the ISMA and desk-mid crops: {min(rng):.0f} to {max(rng):.0f} lakh t. "
            f"Reaching the 2.5-month norm would need {max(norm_req, 0):.0f} lakh t ({max(norm_req_mid, 0):.0f} on the desk mid crop); India can land at most about {cap:.0f} lakh t by 31 July.")

    # what it means for No. 11
    try:
        p = pd.read_csv(ROOT / "sugar/data/psd_sugar.csv")
        e = p[p.Attribute_Description == "Exports"].groupby("Market_Year").Value.sum()
        wy = int(e.index.max()); wexp = float(e.loc[wy]) / 100      # thousand t -> lakh t
    except Exception:
        wy, wexp = None, None
    ex_last = float(H.exports.iloc[-1]); ex_max = float(H.exports.max()); ex_max_s = H.loc[H.exports.idxmax(), "season"]
    isma_ny = next((r for r in nyt if r["crop"] == "ISMA"), nyt[0])
    curve = [{"ny": c["ny"], "likely": c["likely"], "domestic": c["domestic_needed"]} for c in isma_ny["cells"]]
    no11 = {"swing_vs_last": rd(lk["likely"] + ex_last), "exports_last": rd(ex_last), "last_season": H.season.iloc[-1],
            "exports_peak": rd(ex_max), "exports_peak_season": ex_max_s, "swing_vs_peak": rd(lk["likely"] + ex_max),
            "world_exports": rd(wexp, 0) if wexp else None, "world_year": wy, "share_world": rd(100 * lk["likely"] / wexp, 1) if wexp else None,
            "curve": curve,
            "read": (f"India's imports respond to the No. 11 price instead of a fixed quota: at today's ex-mill they pay below about {be:.1f}¢, so Indian buying firms when New York trades under that level and thins above it, "
                     f"a soft floor rather than a ceiling. The level moves with Indian prices (each Rs 100/qtl on ex-mill shifts it about {implied['c_per_rs100']:.2f}¢) and the rupee (each 1 rupee weaker lowers it about {implied['c_per_inr']:.2f}¢); "
                     f"ex-mill has fallen through the crush, which has already pulled the level down. "
                     f"Against last season India's net trade swings by about {lk['likely'] + ex_last:.0f} lakh t ({lk['likely']:.0f} imported, {ex_last:.0f} no longer exported)"
                     + (f", about {100 * lk['likely'] / wexp:.1f}% of world exports ({wy} USDA)" if wexp else "")
                     + f"; against the {ex_max_s} export peak the swing is {lk['likely'] + ex_max:.0f} lakh t. "
                     f"Timing matters for spreads: April–July cargoes are Brazil's early new-crop raws, priced off May and July, so the RC window puts the demand on those months; it ends with Bills of Entry on 31 July and sale by {SALE_BY[:7]}, so it does not support October unless it is extended for 2027/28.")}

    hist_show = [r for r in hist_rows if r["months"] < 2.5 or r["imports"] and r["imports"] >= 4 or r["season"] >= "2021/22"]
    return {"as_of": str(today.date()), "most_likely": most, "likely": lk["likely"], "likely_mid_crop": lk_mid["likely"], "range": [rd(min(rng)), rd(max(rng))],
            "parts": parts, "norm_requirement": rd(max(norm_req, 0)), "norm_requirement_mid": rd(max(norm_req_mid, 0)),
            "trq": dict(trq, used=used, quota=quota, deadline="2027-03-31", contracted=com), "implied": implied, "no11": no11,
            "history": {"rows": hist_show, "stats": st, "source": "ChiniMandi statistics (ISMA, reconciled with government data); Lok Sabha answers for the raw/white split; ISMA for 2025/26",
                        "url": "https://www.chinimandi.com/statistics/statement-showing-sugar-stocks-production-consumption-export-of-sugar/"},
            "monsoon": {"targets": MONSOON, "rows": mon}, "ny": {"rows": nyt, "levels": ny_rows, "monsoon": "normal"},
            "stock": {"cols": stock_cols, "rows": stk},
            "variables": ["Opening stock 1 Oct 2026 (ISMA) and consumption range (ISMA, government, last season's balance)",
                          "2026/27 production: desk projection low / mid / high and ISMA's first estimate",
                          "End-September 2027 stock by 2027 monsoon outcome, and the stock history 2000/01 on",
                          f"ICE No. 11 front contract ({sym}, latest settlement), USD/INR (Yahoo), Maharashtra S/30 ex-mill (ChiniMandi)",
                          "London No. 5 white premium over No. 11 (same month) as the market price of refining; ocean freight and port on raws (desk assumption until a quoted series is added)",
                          "Duty-free raw TRQ size, contracted and shipped tonnage, deadline (DGFT); Registration Certificate route to 31 Jul 2027 (DGFT, 12 Dec 2026); basic duty outside both",
                          "India's monthly capacity to land and refine raws, and the highest imports in any season since 2000/01, as ceilings",
                          "World sugar exports (USDA PSD) for scale"]}


if __name__ == "__main__":
    import json, india_crush
    b = india_crush.build()
    print(json.dumps(build(b["projection"]), indent=1, default=str)[:6000])
