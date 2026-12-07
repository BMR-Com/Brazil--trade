"""India cotton statistics collected from GUJCOT (pipelines/gujcot.py) -> india.json["gujcot"].

Summaries only: COCPC balance-sheet history and revisions, COCPC state crop estimates, kapas MSP, CCI procurement,
monthly raw-cotton trade, Gujarat spot (Shankar-6) history and Gujarat pressing. Units: lakh bales of 170 kg unless noted.
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
G = ROOT / "data/india/gujcot"
L2M = 170 / 217.7243 / 10   # lakh 170-kg bales -> million 480-lb bales (0.0781)
ITEMS = ["Opening Stock", "Crop", "Import", "Total Supply", "Mill Consumption", "S.S.I Consumption", "Non Textile Consumption", "Total Consumption", "Export", "Total Demand", "Closing Stock"]


def rd(x, n=1):
    try:
        return None if x is None or x != x else round(float(x), n)
    except Exception:
        return None


def csv(name):
    p = G / name
    return pd.read_csv(p) if p.exists() and p.stat().st_size > 50 else None


def balance():
    b = csv("balance_sheet.csv")
    if b is None: return None
    b["report_date"] = b.report_date.fillna("")
    latest = b.sort_values("report_date").groupby("season").report_date.max()
    hist = {}
    for s, d in latest.items():
        x = b[(b.season == s) & (b.report_date == d)].set_index("item").value
        hist[s] = {"report_date": d or None, **{k: rd(x.get(k), 2) for k in ITEMS}}
    # the desk's CAI collector (data/india/raw/cocpc_balance.json, 2010-11 on) carries the latest COCPC meeting;
    # GUJCOT matches it season for season but can be a revision behind, so CAI wins where both exist
    cai = ROOT / "data/india/raw/cocpc_balance.json"
    if cai.exists():
        M = {"Opening Stock": "opening_stock", "Crop": "crop", "Import": "import", "Mill Consumption": "mill_consumption", "S.S.I Consumption": "ssi_consumption",
             "Non Textile Consumption": "non_texttile_consumption", "Export": "export", "Closing Stock": "closing"}
        for s, v in json.loads(cai.read_text()).items():
            h = {k: rd(v.get(c), 2) for k, c in M.items()}
            h["Total Supply"] = rd((h["Opening Stock"] or 0) + (h["Crop"] or 0) + (h["Import"] or 0), 2)
            h["Total Consumption"] = rd((h["Mill Consumption"] or 0) + (h["S.S.I Consumption"] or 0) + (h["Non Textile Consumption"] or 0), 2)
            h["Total Demand"] = rd(h["Total Consumption"] + (h["Export"] or 0), 2)
            import re as _re
            mdt = _re.search(r"(\d{2})\.(\d{2})\.(\d{4})", v.get("remark") or "")
            h["report_date"] = f"{mdt.group(3)}-{mdt.group(2)}-{mdt.group(1)}" if mdt else (hist.get(s, {}).get("report_date"))
            h["src"] = "CAI"
            hist[s] = h
    seasons = sorted(hist)
    for s in seasons:
        h = hist[s]
        cons = (h.get("Total Consumption") or 0) + (h.get("Export") or 0)
        h["stocks_use_pct"] = rd(100 * h["Closing Stock"] / cons, 1) if h.get("Closing Stock") is not None and cons else None
    revs = {}
    for s in seasons[-3:]:
        x = b[b.season == s].pivot_table(index="report_date", columns="item", values="value", aggfunc="last").sort_index()
        revs[s] = [{"report_date": d or None, **{k: rd(r.get(k), 2) for k in ("Crop", "Import", "Total Consumption", "Export", "Closing Stock")}} for d, r in x.iterrows()]
    return {"history": {s: hist[s] for s in seasons}, "revisions": revs, "seasons": seasons}


FIXNAME = {"Andhara Pradesh": "Andhra Pradesh", "Karanataka": "Karnataka", "Tamilnadu": "Tamil Nadu", "Orissa": "Odisha"}


def crop_states_cai():
    """State table from the desk's CAI collector (COCPC area and production, newest season), when it is ahead of GUJCOT."""
    p = ROOT / "data/india/raw/cab_area_production.json"
    if not p.exists(): return None
    a = json.loads(p.read_text())
    ys = sorted(a, key=int)
    if len(ys) < 2: return None
    cur, prev = a[ys[-1]], a[ys[-2]]
    pv = {FIXNAME.get(r["state"], r["state"]): r for r in prev["rows"] if r["state"] != "TOTAL"}
    rows, tot, totp, area, areap = [], 0, 0, 0, 0
    for r in cur["rows"]:
        if r["state"] == "TOTAL": continue
        st = FIXNAME.get(r["state"], r["state"]); q = pv.get(st, {})
        rows.append({"state": st, "zone": r["zone"].title(), "area": rd(r["area"], 2), "prod": rd(r["prod"], 2), "yield": rd(r["yield"], 0),
                     "prod_prev": rd(q.get("prod"), 2), "area_prev": rd(q.get("area"), 2), "yield_prev": rd(q.get("yield"), 0), "prod_first": None})
        tot += r["prod"] or 0; totp += q.get("prod") or 0; area += r["area"] or 0; areap += q.get("area") or 0
    rows.append({"state": "Grand Total", "zone": "", "area": rd(area, 2), "prod": rd(tot, 2), "yield": rd(tot * 170 / area, 0) if area else None,
                 "prod_prev": rd(totp, 2), "area_prev": rd(areap, 2), "yield_prev": rd(totp * 170 / areap, 0) if areap else None, "prod_first": None})
    lab = lambda s: f"{s[:4]}-{s[:2]}{s[-2:]}" if len(s) == 7 else s
    return {"season": lab(cur["season"]), "report_date": "latest COCPC", "first_report": "latest COCPC", "prev_season": lab(prev["season"]), "prev_report": None, "rows": rows, "src": "CAI"}


def crop_states():
    c = csv("crop_estimate.csv")
    if c is None: return None
    c["report_date"] = c.report_date.fillna("")
    last = c.sort_values("report_date").groupby("season").report_date.max()
    first = c.sort_values("report_date").groupby("season").report_date.min()
    seasons = sorted(last.index)
    if not seasons: return None
    cur, prev = seasons[-1], (seasons[-2] if len(seasons) > 1 else None)
    pick = lambda s, d: c[(c.season == s) & (c.report_date == d)].set_index("state")
    A, P, F0 = pick(cur, last[cur]), (pick(prev, last[prev]) if prev else None), pick(cur, first[cur])
    rows = []
    for st, r in A.iterrows():
        if "total" in st.lower() and st != "Grand Total": continue
        p = P.loc[st] if P is not None and st in P.index else None
        f0 = F0.loc[st] if st in F0.index else None
        rows.append({"state": st, "zone": r.zone, "area": rd(r.area_lakh_ha, 2), "prod": rd(r.total_lakh_bales, 2), "yield": rd(r.yield_kg_ha, 0),
                     "prod_prev": rd(p.total_lakh_bales, 2) if p is not None else None, "area_prev": rd(p.area_lakh_ha, 2) if p is not None else None,
                     "yield_prev": rd(p.yield_kg_ha, 0) if p is not None else None, "prod_first": rd(f0.total_lakh_bales, 2) if f0 is not None else None})
    nat = c[c.state == "Grand Total"].sort_values("report_date").groupby("season").tail(1).set_index("season")
    series = {s: {"area": rd(r.area_lakh_ha, 2), "prod": rd(r.total_lakh_bales, 2), "yield": rd(r.yield_kg_ha, 0)} for s, r in nat.iterrows()}
    return {"season": cur, "report_date": last[cur], "first_report": first[cur], "prev_season": prev, "prev_report": last[prev] if prev else None, "rows": rows, "national": series}


def msp():
    m = csv("msp_kapas.csv")
    if m is None: return None
    pick = lambda pat: m[m.variety.str.contains(pat, case=False, na=False, regex=True)].groupby("season").msp_rs_qtl.max()
    s6, med = pick(r"Shankar-6"), pick(r"V-797")
    seasons = sorted(set(s6.index) | set(med.index))
    out = []
    for s in seasons:
        a = s6.get(s); p = s6.get(seasons[seasons.index(s) - 1]) if seasons.index(s) else None
        out.append({"season": s, "long_s6": rd(a, 0), "medium_v797": rd(med.get(s), 0), "chg_pct": rd(100 * (a / p - 1), 1) if a and p else None})
    return out


def cci(crop_hist):
    c = csv("cci_procurement.csv")
    if c is None: return None
    tot = c[c.state == "Total"].set_index("season").bales
    out = []
    for s, v in sorted(tot.items()):
        crop = (crop_hist or {}).get(s, {}).get("Crop")
        out.append({"season": s, "lakh": rd(v / 1e5, 2), "share_pct": rd(100 * v / 1e5 / crop, 1) if crop else None,
                    "telangana": rd(c[(c.season == s) & (c.state == "Telangana")].bales.sum() / 1e5, 2), "maharashtra": rd(c[(c.season == s) & (c.state == "Maharashtra")].bales.sum() / 1e5, 2)})
    return out


MON = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep"]


def trade():
    t = csv("trade_monthly.csv")
    if t is None: return None
    raw = t[t.hs == 5201] if t.hs.dtype != object else t[t.hs.astype(str) == "5201"]
    out = {}
    for flow in ("import", "export"):
        x = raw[raw.flow == flow]
        bys = {s: {m: rd(v / 1e5, 2) for m, v in zip(g.month, g.value)} for s, g in x.groupby("season")}
        seasons = sorted(bys)
        out[flow] = {"seasons": seasons, "monthly": {s: [bys[s].get(m) for m in MON] for s in seasons[-4:]},
                     "totals": {s: rd(sum(v for v in bys[s].values() if v is not None), 2) for s in seasons}}
    y = t[t["product"] == "cotton yarn"]
    out["yarn_export_kt"] = {s: rd(g.value.sum() / 1000, 0) for s, g in y[y.flow == "export"].groupby("season")}
    out["months"] = MON
    return out


def spot():
    s = csv("spot_daily.csv")
    if s is None or s.empty: return None
    s = s.dropna(subset=["s6"]).sort_values("date")
    s["date"] = pd.to_datetime(s.date)
    s["clb"] = s.apply(lambda r: r.s6 / r.usd_inr / 784.0 * 100 if r.usd_inr == r.usd_inr and r.usd_inr else None, axis=1)  # candy = 355.62 kg = 784 lb
    w = s.set_index("date").resample("W-FRI").last().dropna(subset=["s6"])
    last = s.iloc[-1]
    yago = s[s.date <= last.date - pd.Timedelta(days=365)]
    return {"first": str(s.date.iloc[0].date()), "last": str(last.date.date()), "n": len(s), "latest": {"date": str(last.date.date()), "s6": rd(last.s6, 0), "v797": rd(last.v797, 0),
            "mcx": rd(last.mcx_spot, 0), "usd_inr": rd(last.usd_inr, 2), "clb": rd(last.clb, 2),
            "s6_1y": rd(yago.s6.iloc[-1], 0) if len(yago) else None},
            "weekly": [{"d": str(d.date()), "s6": rd(r.s6, 0), "clb": rd(r.clb, 2), "v797": rd(r.v797, 0)} for d, r in w.iterrows()]}


def pressing():
    p = csv("gujarat_pressing.csv")
    if p is None or p.empty: return None
    tot = p[(p.region == "Total") & (p.variety == "All varieties")].set_index("month").sort_index()
    if tot.empty:
        tot = p[p.region == "Total"].groupby("month").last().sort_index()
    rows = [{"month": m, "cum_170": rd(r.cum_bales_170kg / 1e5, 2), "month_170": rd(r.month_bales_170kg / 1e5, 2)} for m, r in tot.iterrows()]
    return rows[-24:]


def build():
    if not G.exists(): return None
    try:
        st = json.loads((G / "status.json").read_text())
    except Exception:
        st = None
    B = balance()
    C = crop_states()
    CA = crop_states_cai()
    if CA and (not C or CA["season"] > C["season"]):
        CA["national"] = (C or {}).get("national")
        C = CA
    return {"balance": B, "crop": C, "msp": msp(), "cci": cci(B["history"] if B else None), "trade": trade(), "spot": spot(), "pressing": pressing(),
            "status": {"run": st.get("run"), "sections": {k: v.get("rows") for k, v in st.get("sections", {}).items()}} if st else None,
            "conv_lakh_to_m480": round(L2M, 5)}


if __name__ == "__main__":
    print(json.dumps(build(), indent=1)[:4000])
