#!/usr/bin/env python3
"""Inputs for the Options pricer > Trade idea analysis section (data/options/trade_idea.json).

Built only from the ICE settlement archive (BMR-Com/softs--options- data/csv/<SYM>_MASTER.csv, read through
models/softs_options.py) and the desk's own files (data/overview/overview.json, data/vol/vol.json). For each market:
- option months that can be traded in the builder (15+ days to expiry; cotton: old-crop Mar/May/Jul only, no October,
  no serials), each with its strike chain (settlement premium and implied vol per call/put) and its own history of
  ATM vol, 25-delta risk reversal and 10-delta wings, plus the highs and lows in the marketing year and calendar year;
- history pools by time to expiry (1m/2m/3m/6m/12m) and delta (10/25/50/75/90 call-delta) so the page can rank any
  leg's implied vol, and the 25-delta risk reversal and 10-delta wings, against comparable options;
- latest futures prices and the desk view (fair value and range where the desk has one, technical key levels).
Options with fewer than 15 days to expiry are left out of every implied-vol reading and history pool.
"""
import json, math, re, sys
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from softs_options import prep, lab, MIN_IV_DTE, NAMES, UNIT, MULT  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
OUT = D / "options" / "trade_idea.json"
DP = {"CT": 2, "SB": 2, "KC": 2, "CC": 0}
MY_START = {"CT": 8, "SB": 10, "KC": 10, "CC": 10}          # marketing year starts (month)
MY_NAME = {"CT": "Aug–Jul", "SB": "Oct–Sep", "KC": "Oct–Sep", "CC": "Oct–Sep"}
TENORS = [("1m", 15, 45), ("2m", 46, 75), ("3m", 76, 120), ("6m", 121, 240), ("12m", 241, 420)]
DELTAS = [10, 25, 50, 75, 90]   # call-delta: 90 = deep in the money call / 10-delta put
CT_OLD = {"MAR", "MAY", "JUL", "DEC"}
NORM = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))


def tenor(dte):
    for k, a, b in TENORS:
        if a <= dte <= b:
            return k
    return None


def call_delta(F, K, iv, T):
    s = iv / 100 * math.sqrt(max(T, 1 / 365))
    return NORM((math.log(F / K) + s * s / 2) / s)


def smile_points(g):
    """out-of-the-money smile (puts below the futures, calls above) as (call-delta, strike, iv)"""
    F, T = float(g.F.iloc[0]), float(g["T"].iloc[0])
    s = pd.concat([g[(g.cp == "P") & (g.strike < F)], g[(g.cp == "C") & (g.strike >= F)]])
    s = s[(s.iv > 1) & (s.iv < 300)].sort_values("strike")
    pts = [(call_delta(F, k, v, T), float(k), float(v)) for k, v in zip(s.strike, s.iv)]
    return F, [p for p in pts if 0.02 < p[0] < 0.98]


def readings(g):
    """ATM vol and vols at 10/25/75/90 call-delta for one option month on one day (None outside the listed range)"""
    F, pts = smile_points(g)
    if len(pts) < 3:
        return None
    ks, vs = [p[1] for p in pts], [p[2] for p in pts]
    if not (ks[0] <= F <= ks[-1]):
        return None
    out = {50: float(np.interp(F, ks, vs))}
    dl = [p[0] for p in pts][::-1]           # call-delta rises as strike falls; reverse so it increases
    vv = vs[::-1]
    for t in (10, 25, 75, 90):
        x = t / 100
        out[t] = float(np.interp(x, dl, vv)) if dl[0] <= x <= dl[-1] else None
    return out


def r(v, n=2):
    return None if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else round(float(v), n)


def peaks(series, key, start):
    pts = [(d, x[key]) for d, x in series if x.get(key) is not None and d >= start]
    if not pts:
        return None
    hi, lo = max(pts, key=lambda p: p[1]), min(pts, key=lambda p: p[1])
    return {"hi": r(hi[1]), "hi_date": hi[0], "lo": r(lo[1]), "lo_date": lo[0], "n": len(pts), "from": pts[0][0]}


def desk_view(sym, ov, fut):
    m = next((x for x in ov.get("markets", []) if x.get("sym") == sym), None)
    if not m:
        return None
    lv = m.get("levels") or {}
    out = {"view": m.get("view"), "levels": {"support": lv.get("support") or [], "resistance": lv.get("resistance") or [],
                                             "lo52": lv.get("lo52"), "hi52": lv.get("hi52")},
           "price": (m.get("price") or {}).get("last"), "price_contract": (m.get("price") or {}).get("contract"), "notes_date": m.get("notes_date")}
    f = m.get("fair")
    if f and f.get("value"):
        txt = f.get("text", "")
        rg = re.search(r"range\s*([\d.,]+)\s*[–-]\s*([\d.,]+)", txt)
        mo = re.search(r"fair\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", txt)
        out["fair"] = {"value": f["value"], "lo": float(rg.group(1).replace(",", "")) if rg else None,
                       "hi": float(rg.group(2).replace(",", "")) if rg else None, "month": mo.group(1) if mo else None, "text": txt}
    return out


def main():
    ov = json.loads((D / "overview/overview.json").read_text()) if (D / "overview/overview.json").exists() else {}
    vol = json.loads((D / "vol/vol.json").read_text()) if (D / "vol/vol.json").exists() else {}
    out = {"generated": date.today().isoformat(), "min_iv_dte": MIN_IV_DTE, "rate": vol.get("rate", 4.0),
           "tenors": [[k, a, b] for k, a, b in TENORS], "deltas": DELTAS, "markets": {},
           "note": "ICE settlement prices and implied vols (BMR-Com/softs--options- archive). Options under "
                   f"{MIN_IV_DTE} days to expiry are left out of every implied-vol reading and history."}
    for sym, name in NAMES.items():
        try:
            d, _ = prep(sym)
        except Exception as e:
            print(sym, "no data:", e)
            continue
        d = d[d.iv.notna()]
        dates = sorted(d.date.unique())
        if not dates:
            continue
        last = dates[-1]
        # history: one reading per date and option month (15+ days)
        pool = {k: {str(x): [] for x in DELTAS} | {"rr25": [], "c10w": [], "p10w": [], "dates": set()} for k, _, _ in TENORS}
        series = {}   # contract -> [(date, readings)]
        for (dt, con), g in d[d.dte >= MIN_IV_DTE].groupby(["date", "contract"]):
            if g.oi.sum() < 50 and len(g) < 6:
                continue
            rd = readings(g)
            if not rd:
                continue
            dte = int(g.dte.iloc[0])
            tk = tenor(dte)
            ds = dt.date().isoformat()
            x = {"dte": dte, "F": r(float(g.F.iloc[0]), 4), "atm": r(rd[50]), "c25": r(rd[25]), "p25": r(rd[75]), "c10": r(rd[10]), "p10": r(rd[90]),
                 "rr25": r(rd[25] - rd[75]) if rd[25] is not None and rd[75] is not None else None,
                 "c10w": r(rd[10] - rd[50]) if rd[10] is not None else None, "p10w": r(rd[90] - rd[50]) if rd[90] is not None else None}
            series.setdefault(con, []).append((ds, x))
            if tk:
                P = pool[tk]
                P["dates"].add(ds)
                for t in DELTAS:
                    if rd[t] is not None:
                        P[str(t)].append(round(rd[t], 2))
                for k in ("rr25", "c10w", "p10w"):
                    if x[k] is not None:
                        P[k].append(x[k])
        pools = {}
        for k, P in pool.items():
            ds = sorted(P.pop("dates"))
            pools[k] = {kk: sorted(v) for kk, v in P.items()} | {"n_dates": len(ds), "from": ds[0] if ds else None, "to": ds[-1] if ds else None}
        # latest futures by contract label (desk price feed), falling back to the settlement futures
        fut = {}
        for c in (vol.get("markets", {}).get(sym, {}) or {}).get("contracts", []):
            fut[c["label"]] = {"last": c.get("last"), "date": c.get("date")}
        day = d[d.date == last]
        lt = pd.Timestamp(last)
        my0 = date(lt.year if lt.month >= MY_START[sym] else lt.year - 1, MY_START[sym], 1).isoformat()
        cy0 = date(lt.year, 1, 1).isoformat()
        months = []
        for con, g in sorted(day.groupby("contract"), key=lambda z: z[1].dte.iloc[0]):
            dte = int(g.dte.iloc[0])
            und = g.und.iloc[0]
            if dte < MIN_IV_DTE:
                continue
            if sym == "CT":
                # cotton: standard old-crop months only (Dec of the marketing year's start, then Mar/May/Jul) - no Oct, no serials
                yy = 2000 + int(con[3:])
                myy = int(my0[:4])
                old_crop = (con[:3] == "DEC" and yy == myy) or (con[:3] in ("MAR", "MAY", "JUL") and yy == myy + 1)
                if con[:3] != und[:3] or not old_crop:
                    continue
            F = float(g.F.iloc[0])
            ch = []
            for K, kk in g.groupby("strike"):
                if not (F * 0.45 < K < F * 1.9):
                    continue
                c, p = kk[kk.cp == "C"], kk[kk.cp == "P"]
                civ = float(c.iv.iloc[0]) if len(c) and 1 < c.iv.iloc[0] < 300 else None
                piv = float(p.iv.iloc[0]) if len(p) and 1 < p.iv.iloc[0] < 300 else None
                if civ is None and piv is None:
                    continue
                ch.append([float(K), r(c.settle.iloc[0], 4) if len(c) else None, r(civ), r(p.settle.iloc[0], 4) if len(p) else None, r(piv),
                           int(c.oi.iloc[0]) if len(c) else 0, int(p.oi.iloc[0]) if len(p) else 0])
            if len(ch) < 3:
                continue
            ser = series.get(con, [])
            ul = lab(und)
            pk = {}
            for key in ("atm", "rr25", "c10w", "p10w"):
                pk[key] = {"my": peaks(ser, key, my0), "cy": peaks(ser, key, cy0)}
            months.append({"code": con, "label": lab(con), "und": ul, "expiry": g.expiry.iloc[0], "dte": dte, "F": F,
                           "fut": fut.get(ul), "chain": ch, "now": ser[-1][1] if ser and ser[-1][0] == last.date().isoformat() else None,
                           "series": [[ds, x["dte"], x["F"], x["atm"], x["rr25"], x["c10w"], x["p10w"]] for ds, x in ser],
                           "peaks": pk})
        if not months:
            continue
        out["markets"][sym] = {"name": name, "unit": UNIT[sym], "mult": MULT[sym], "dp": DP[sym], "asof": last.date().isoformat(),
                               "hist_from": dates[0].date().isoformat(), "hist_sessions": len(dates), "my_start": my0, "my_name": MY_NAME[sym], "cy_start": cy0,
                               "months": months, "pools": pools, "futures": fut, "desk": desk_view(sym, ov, fut)}
        print(sym, last.date(), "months", [m["label"] for m in months], "| sessions", len(dates),
              "| pool n", {k: len(v["50"]) for k, v in pools.items()})
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print("wrote", OUT, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
