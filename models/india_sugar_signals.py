"""India 2026/27 sugar: production read from the crush (early start and ethanol basis stripped out) next to what
Indian prices and policy say: import break-even for ICE No. 11, the monthly sales quota, dealer stock limits and the
government's own balance. Also the Centre-South endgame checkpoints. Output goes to world.json['india']['signals'].

Inputs: data/sugar/manual/india_crush_history.csv (+ india_crush_auto.csv), india_season_finals.csv,
india_balance_inputs.csv, india_stock_limits.csv, industry_views.csv, the parity/quota/history blocks built in
models/sugar_world.py, and sugar/data/mapa_fortnight.csv for Brazil.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MAN = ROOT / "data" / "sugar" / "manual"
LB_T = 22.0462          # (c/lb) x 22.0462 = USD/t


def rd(v, n=1):
    return None if v is None or (isinstance(v, float) and v != v) else round(float(v), n)


def _hist():
    import india_crush
    return india_crush.load_history()


def _at(H, season, reg, d):
    """Season-to-date sugar at date d, interpolated between releases (None outside the range)."""
    s = H[(H.season == season) & (H.region == reg)].sort_values("as_of")
    if s.empty:
        return None
    x = pd.to_datetime(s.as_of).map(pd.Timestamp.toordinal).values
    t = pd.Timestamp(d).toordinal()
    if t < x.min() or t > x.max():
        return None
    return float(np.interp(t, x, s.sugar_lakh_t.values))


def _views():
    p = MAN / "industry_views.csv"
    if not p.exists():
        return {}, None
    V = pd.read_csv(p)
    return {(r.topic, r.key): r for r in V.itertuples()}, V


def production(H, B, crush):
    """Headline y/y, then y/y with both distortions removed: ethanol (last season's numbers are net of diversion,
    this season's are gross) and Maharashtra's early start (compared at the same number of days since its start)."""
    import india_crush
    F, fin, mh0 = india_crush.load_finals()
    cur, prev = "2026/27", "2025/26"
    s = H[(H.season == cur) & (H.region == "IN")].sort_values("as_of")
    if s.empty:
        return None
    d = pd.Timestamp(s.as_of.iloc[-1])
    now_in = float(s.sugar_lakh_t.iloc[-1])
    now_mh = _at(H, cur, "MH", d)
    ya = d - pd.DateOffset(years=1)
    ya_in, ya_mh = _at(H, prev, "IN", ya), _at(H, prev, "MH", ya)
    m0c, m0p = pd.Timestamp(mh0.get(cur)), pd.Timestamp(mh0.get(prev))
    tau = (d - m0c).days
    ya_mh_tau = _at(H, prev, "MH", m0p + pd.Timedelta(days=tau))
    div = float(B.loc["diversion_last_season", "mid"]) if "diversion_last_season" in B.index else 32.42
    fin_prev_net = float(crush["projection"]["last_season_final"]) if crush else 279.71
    fin_prev_gross = fin_prev_net + div
    g = fin_prev_gross / fin_prev_net                        # net -> gross for last season, season average
    out = {"as_of": str(d.date()), "to_date": rd(now_in, 2), "year_ago_net": rd(ya_in, 2),
           "yoy_headline_pct": rd(100 * (now_in / ya_in - 1)) if ya_in else None,
           "year_ago_gross": rd(ya_in * g, 1) if ya_in else None,
           "yoy_gross_pct": rd(100 * (now_in / (ya_in * g) - 1)) if ya_in else None,
           "mh_start": str(m0c.date()), "mh_start_prev": str(m0p.date()), "mh_days": tau, "mh_early_days": (m0p - pd.Timestamp(m0p.year, m0c.month, m0c.day)).days,
           "mh_now": rd(now_mh, 2), "mh_prev_same_days": rd(ya_mh_tau, 2), "mh_prev_same_date": rd(ya_mh, 2),
           "last_final_net": rd(fin_prev_net, 2), "last_final_gross": rd(fin_prev_gross, 2), "diversion_last": div}
    if now_mh is not None and ya_mh_tau is not None and ya_in is not None and ya_mh is not None:
        rest_now, rest_prev = now_in - now_mh, ya_in - ya_mh
        lfl_now, lfl_prev = now_in, (ya_mh_tau + rest_prev) * g
        r = lfl_now / lfl_prev
        out.update({"rest_now": rd(rest_now, 2), "rest_prev": rd(rest_prev, 2),
                    "mh_lfl_pct": rd(100 * (now_mh / (ya_mh_tau * g) - 1)), "rest_lfl_pct": rd(100 * (rest_now / (rest_prev * g) - 1)),
                    "lfl_prev_gross": rd(lfl_prev, 1), "yoy_lfl_pct": rd(100 * (r - 1)),
                    "crush_implied": rd(fin_prev_gross * r, 1)})
    # fortnightly pace (lakh t a day) and the slowdown check against last season's gross pace, same calendar window
    pts = list(zip(pd.to_datetime(s.as_of), s.sugar_lakh_t.astype(float)))
    pace = []
    for (d0, v0), (d1, v1) in zip(pts[:-1], pts[1:]):
        n = (d1 - d0).days
        if n <= 0:
            continue
        p0, p1 = _at(H, prev, "IN", d0 - pd.DateOffset(years=1)), _at(H, prev, "IN", d1 - pd.DateOffset(years=1))
        ly = (p1 - p0) / n * g if p0 is not None and p1 is not None else None
        pace.append({"from": str(d0.date()), "to": str(d1.date()), "per_day": rd((v1 - v0) / n, 2), "ly_gross_per_day": rd(ly, 2),
                     "vs_ly_pct": rd(100 * ((v1 - v0) / n / ly - 1)) if ly else None})
    out["pace"] = pace[-4:]
    if len(pace) >= 2:
        a, b = pace[-2]["per_day"], pace[-1]["per_day"]
        vs = pace[-1]["vs_ly_pct"]
        out["slowdown"] = {"last": b, "previous": a, "vs_ly_pct": vs,
                           "flag": "slowing" if b < a * 0.97 or (vs is not None and vs < -8) else "no slowdown",
                           "next_release": "ISMA, season to 31 Dec (early January)"}
    return out


def prices(par, hist, V):
    """Import break-even for ICE No. 11 at today's Maharashtra S-grade, and the S-grade imports need at today's No. 11."""
    if not par or not par.get("domestic"):
        return None
    inp = par["inputs"]
    inr, sb = inp["usd_inr"], inp["sb_mar27_c_lb"]
    rows = hist["rows"] if hist else []
    mh_mid = rows[-1]["mh_rs"] if rows and rows[-1].get("mh_rs") else par["domestic"]["value"]
    # all-in cost from raw No. 11 to Indian ex-mill white (freight, port, refining, yield, finance, margin),
    # anchored on the industry rule of thumb in industry_views.csv
    k = V.get(("india", "import_rule_rs_t")), V.get(("india", "import_rule_c"))
    if not all(k):
        return None
    adder = float(k[0].value) / inr - float(k[1].value) * LB_T          # USD/t at today's rupee
    be = lambda rs_qtl: (rs_qtl * 10 / inr - adder) / LB_T
    need = lambda c: (c * LB_T + adder) * inr / 10
    gaps = [r["gap_sb"] for r in rows if r.get("gap_sb") is not None]
    gap = rows[-1].get("gap_sb") if rows else None
    pct = rd(100 * np.mean(np.array(gaps) <= gap), 0) if gaps and gap is not None else None
    lo, hi = V.get(("world", "fair_lo")), V.get(("world", "fair_hi"))
    grid = [{"sgrade_rs_t": s, "breakeven_c": rd(be(s / 10), 2)} for s in (48000, 50000, 52000, 54000)]
    return {"date": par["domestic"]["date"], "sb": sb, "inr": inr, "mh_s_low": par["domestic"]["value"], "mh_s_mid": mh_mid,
            "breakeven_c": rd(be(mh_mid), 2), "breakeven_c_low": rd(be(par["domestic"]["value"]), 2),
            "headroom_c": rd(be(mh_mid) - sb, 2), "sgrade_needed_rs_t": rd(need(sb) * 10, -2),
            "grid": grid, "gap_sb_c": gap, "gap_sb_pctile": pct, "gap_n": len(gaps),
            "fair_lo": float(lo.value) if lo else None, "fair_hi": float(hi.value) if hi else None,
            "read": ("open" if be(mh_mid) - sb > 0.5 else "at the margin" if be(mh_mid) - sb > -0.5 else "shut")}


def policy(quota, B):
    out = {}
    if quota and quota.get("latest"):
        L = quota["latest"]
        gc = float(B.loc["govt_consumption", "mid"]) / 12 if "govt_consumption" in B.index else None
        out["quota"] = {"month": L["month"], "quota": L["quota"], "yoy": L.get("yoy"), "mom": L.get("mom"),
                        "vs_desk_cons_pct": L.get("vs_cons_pct"), "vs_govt_cons_pct": rd(100 * (L["quota"] / gc - 1)) if gc else None,
                        "rule": L.get("rule"), "pacing": "DFPD ordered 45% sold by 15 Dec after slow mill selling early in the month (7 Dec)",
                        "pacing_url": "https://www.chinimandi.com/sugar-mills-must-sell-45-of-december-quota-by-december-15-dfpd/"}
    p = MAN / "india_stock_limits.csv"
    if p.exists():
        S = pd.read_csv(p).fillna("")
        d = S[S.holder == "dealers"].sort_values("effective")
        out["stock_limits"] = S.to_dict("records")
        if len(d) >= 2:
            a, b = d.iloc[-2], d.iloc[-1]
            out["stock_limit_now"] = {"limit_qtl": int(b.limit_qtl), "days": int(b.holding_days), "valid_to": b.valid_to, "prev_qtl": int(a.limit_qtl), "prev_days": int(a.holding_days),
                                      "direction": "eased" if b.limit_qtl > a.limit_qtl or b.holding_days > a.holding_days else "tightened" if b.limit_qtl < a.limit_qtl else "unchanged",
                                      "url": b.url, "effective": b.effective}
    if "govt_production" in B.index:
        g = lambda k, c="mid": float(B.loc[k, c])
        op, P, C = g("govt_opening"), g("govt_production"), g("govt_consumption")
        out["govt"] = {"production": P, "consumption": C, "opening": op, "closing_no_imports": rd(op + P - C),
                       "closing_months": rd(12 * (op + P - C) / C, 1), "import_target_lo": g("govt_import_target", "low"),
                       "import_target_hi": g("govt_import_target", "high"), "arrived": g("imports_arrived"),
                       "date": B.loc["govt_production", "as_of"], "url": B.loc["govt_production", "url"]}
    return out


def scenarios(B, crush, prod):
    g = lambda k, c="mid": float(B.loc[k, c])
    op, C, n, ex = g("opening_stock"), g("consumption"), g("closing_norm_months"), g("exports")
    gc = g("govt_consumption") if "govt_consumption" in B.index else C
    mid = crush["projection"]["mid"] if crush else None
    cases = [("Like-for-like crush", prod.get("crush_implied") if prod else None), ("ISMA", crush["projection"]["isma"] if crush else None),
             ("Government", g("govt_production") if "govt_production" in B.index else None), ("Desk projection", mid), ("Industry high", 280.0)]
    out = []
    for name, P in cases:
        if P is None:
            continue
        out.append({"case": name, "production": rd(P), "need_desk": rd(C + C * n / 12 + ex - op - P), "need_govt": rd(gc + gc * 2 / 12 + ex - op - P),
                    "close_no_imports_months": rd(12 * (op + P - C - ex) / C, 1)})
    # production above which the quota cargoes already contracted fill the desk's stock norm, so ex-mill should sit under parity
    com = g("trq_contracted")
    return {"rows": sorted(out, key=lambda r: r["production"]), "cons": C, "govt_cons": gc, "norm_months": n, "opening": op,
            "price_ceiling_production": rd(C + C * n / 12 + ex - op - com)}


def brazil(V):
    p = ROOT / "sugar" / "data" / "mapa_fortnight.csv"
    if not p.exists():
        return None
    m = pd.read_csv(p)
    t = m[(m.region == "Centro-Sul") & (m.uf == "TOTAL")].sort_values("end")
    if t.empty:
        return None
    last, prev = t.iloc[-1], t.iloc[-2] if len(t) > 1 else None
    v = lambda k: float(V[("brazil", k)].value) if ("brazil", k) in V else None
    sofar = float(last.sugar_t) / 1e6
    fort = (sofar - float(prev.sugar_t) / 1e6) if prev is not None and prev.safra == last.safra else None
    return {"safra": last.safra, "to": last.end, "sugar_mt": rd(sofar, 2), "last_fortnight_mt": rd(fort, 2),
            "range_lo": v("cs_low"), "range_hi": v("cs_high"), "dec1_hi": v("dec1_hi"), "dec1_lo": v("dec1_lo"),
            "left_lo": rd(v("cs_low") - sofar, 2) if v("cs_low") else None, "left_hi": rd(v("cs_high") - sofar, 2) if v("cs_high") else None,
            "next": "UNICA and MAPA first-half December (late December)",
            "text": ("Industry estimates put the Centre-South at 37.5–38.4 Mt and rule out anything above 38.5 Mt after mills closed early for lack of dry "
                     "windows in the first half of December. First-half December sugar of 0.5 Mt or more makes about 38.0 Mt likely; 0.3 Mt or less narrows it to 37.5–37.9 Mt.")}


def read(prod, pr, pol, sc):
    """Plain-language lines for the page and the Outlook tab."""
    L = []
    if prod and prod.get("yoy_lfl_pct") is not None:
        L.append(f"Sugar made to {prod['as_of']} is {prod['to_date']:.2f} lakh t, {prod['yoy_headline_pct']:+.0f}% on the year. "
                 f"Last season's figures are net of ethanol diversion and Maharashtra started {prod['mh_early_days']} days earlier this year; "
                 f"with both removed the crush is {prod['yoy_lfl_pct']:+.0f}% on the year (Maharashtra {prod['mh_lfl_pct']:+.0f}% at the same days since start, rest of India {prod['rest_lfl_pct']:+.0f}% by date), "
                 f"which scales last season's {prod['last_final_gross']:.0f} lakh t gross to about {prod['crush_implied']:.0f}.")
    if prod and prod.get("slowdown"):
        s = prod["slowdown"]
        L.append(f"Crush pace {s['last']:.2f} lakh t a day in the last fortnight against {s['previous']:.2f} the fortnight before"
                 + (f" and {s['vs_ly_pct']:+.0f}% against last season's gross pace in the same weeks" if s.get("vs_ly_pct") is not None else "") + f": {s['flag']}.")
    if pr:
        L.append(f"At Maharashtra S-grade Rs {pr['mh_s_mid'] * 10:,.0f}/t imports break even with No. 11 at about {pr['breakeven_c']:.2f}¢ against {pr['sb']:.2f}¢: the import window is {pr['read']}. "
                 f"Imports need S-grade near Rs {pr['sgrade_needed_rs_t']:,.0f}/t at today's No. 11.")
    if pol.get("govt"):
        g = pol["govt"]
        L.append(f"The government puts output at {g['production'] / 10:.1f} Mt against consumption of {g['consumption'] / 10:.1f} Mt, leaving {g['closing_no_imports'] / 10:.1f} Mt at end-September without imports, and wants {g['import_target_lo'] / 10:.0f}–{g['import_target_hi'] / 10:.0f} Mt imported; {g['arrived'] / 10:.2f} Mt has arrived.")
    if pol.get("stock_limit_now"):
        s = pol["stock_limit_now"]
        L.append(f"Dealer stock limits {s['direction']} to {s['limit_qtl']:,} quintals for {s['days']} days (from {s['prev_qtl']:,} and {s['prev_days']}) to {s['valid_to']}.")
    return L


def build(par, crush, quota, hist):
    B = pd.read_csv(MAN / "india_balance_inputs.csv").set_index("item")
    H = _hist()
    V, _ = _views()
    prod = production(H, B, crush)
    pr = prices(par, hist, V)
    pol = policy(quota, B)
    sc = scenarios(B, crush, prod)
    br = brazil(V)
    lo, hi = V.get(("india", "production_low")), V.get(("india", "production_high"))
    return {"production": prod, "prices": pr, "policy": pol, "scenarios": sc, "brazil": br, "lines": read(prod, pr, pol, sc),
            "industry": {"india_lo": float(lo.value) if lo else None, "india_hi": float(hi.value) if hi else None, "source": "Industry estimates", "as_of": lo.as_of if lo else None},
            "variables": ["ISMA season-to-date sugar by state and mills operating", "Maharashtra crushing start dates", "sugar diverted to ethanol last season",
                          "Maharashtra S/30 ex-mill (ChiniMandi)", "ICE No. 11 March", "USD/INR", "DFPD monthly sales quota", "DFPD dealer stock limits",
                          "Government and ISMA balance figures", "MAPA Centre-South fortnightly sugar", "industry estimates (cited as such)"]}


if __name__ == "__main__":
    import json, sys
    sys.path.insert(0, str(ROOT / "models"))
    W = json.load(open(ROOT / "data/sugar/world.json"))["india"]
    print(json.dumps(build(W["parity"], W["crush"], W["quota"], W["history"]), indent=1, default=str))
