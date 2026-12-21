"""India 2027/28 sugar crop scenarios from the 2026 drought, and what they mean for imports.

The 2027/28 crop (harvested Oct 2027 - Apr 2028) is mostly cane that is already in the ground or must be planted
by March 2027. In the drought belt (Maharashtra + Karnataka) the area that can be harvested is built from four parts
of this season's harvested area: ratoon kept, adsali (planted Jul-Aug 2026), pre-seasonal (Oct-Dec 2026) and suru
(Jan-Mar 2027). The first three are largely known now; suru depends on reservoir water. The 2027 monsoon then sets
cane yield and recovery. Other states move with the 2027 monsoon only.

Inputs: data/sugar/manual/india_next_crop_inputs.csv, india_drought_analogs.csv, CHIRPS Jun-Sep rain
(data/sugar/cane_model/chirps.csv), the annual model call (data/sugar/cane_model/annual_forecast.json).
Output: world.json['india']['next_crop'].
"""
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MAN = ROOT / "data" / "sugar" / "manual"
POINTS = {"in_mh_w": "Western Maharashtra", "in_mh_m": "Marathwada / central Maharashtra", "in_ka_n": "North Karnataka",
          "in_gj": "Gujarat", "in_up_w": "Western UP", "in_up_c": "Central UP", "in_tn": "Tamil Nadu"}


def rd(v, n=1):
    return None if v is None else round(float(v), n)


def rain():
    p = ROOT / "data/sugar/cane_model/chirps.csv"
    if not p.exists():
        return None
    c = pd.read_csv(p)
    c["y"], c["m"] = c.month.str[:4].astype(int), c.month.str[5:].astype(int)
    out = []
    for k, name in POINTS.items():
        s = c[(c.point == k) & c.m.between(6, 9)].groupby("y").rain_mm.sum()
        if 2026 not in s.index:
            continue
        n = s.loc[1991:2020].mean()
        out.append({"point": k, "region": name, "pct_2026": rd(100 * (s[2026] / n - 1), 0), "pct_2015": rd(100 * (s[2015] / n - 1), 0),
                    "pct_2018": rd(100 * (s[2018] / n - 1), 0), "pct_2025": rd(100 * (s[2025] / n - 1), 0)})
    return {"rows": out, "source": "CHIRPS (station-blended satellite rain), June-September total against 1991-2020", "through": c.month.max()}


def build(balance_inputs=None):
    X = pd.read_csv(MAN / "india_next_crop_inputs.csv").set_index("item")
    g = lambda k, c="mid": float(X.loc[k, c])
    sw = g("base_mh") + g("base_ka")
    rest = g("base_up") + g("base_gj") + g("base_tn") + g("base_other")
    base = sw + rest
    sh = {k: g("share_" + k) for k in ("ratoon", "adsali", "preseasonal", "suru")}

    def area(case):
        return (sh["ratoon"] * g("ratoon_kept", case) + sh["adsali"] * g("adsali_planted", case)
                + sh["preseasonal"] * g("preseasonal_planted", case) + sh["suru"] * g("suru_planted", case))

    A = {c: area(c) for c in ("low", "mid", "high")}
    lab_a = {"low": "Little suru, weak ratoons", "mid": "Central", "high": "Good suru and ratoons"}
    lab_m = {"low": "Poor 2027 monsoon", "mid": "Normal 2027 monsoon", "high": "Best 2027 monsoon"}
    grid = []
    for a in ("low", "mid", "high"):
        row = {"area_case": lab_a[a], "area_index": rd(A[a], 3), "cells": []}
        for m in ("low", "mid", "high"):
            s = sw * A[a] * g("yield_sw", m)
            r = rest * g("yield_rest", m)
            row["cells"].append({"monsoon": lab_m[m], "sw": rd(s), "rest": rd(r), "total": rd(s + r), "vs_2627_pct": rd(100 * ((s + r) / base - 1), 0)})
        grid.append(row)
    cen = grid[1]["cells"][1]["total"]
    best = grid[2]["cells"][2]["total"]
    worst = grid[0]["cells"][0]["total"]
    # locked: adsali and pre-seasonal cane that was not planted cannot be replaced for 2027/28
    locked_area = sh["adsali"] * (1 - g("adsali_planted", "high")) + sh["preseasonal"] * (1 - g("preseasonal_planted", "high"))
    locked = sw * locked_area * g("yield_sw", "mid")
    # 2027/28 balance: opening from 2026/27 cases, then the import need by next-crop case
    rows = []
    op_cases = []
    op0 = 36.0
    for pc, ic in (("low", "low"), ("mid", "mid"), ("high", "high")):
        op_cases.append(op0 + g("production_2627", pc) + g("imports_2627", ic) - 278.0)
    op = {"low": op_cases[0], "mid": op_cases[1], "high": op_cases[2]}
    C, nm = g("consumption_2728"), g("closing_norm_2728")
    for name, P in (("Worst (little suru, poor monsoon)", worst), ("Poor monsoon, central planting", grid[1]["cells"][0]["total"]),
                    ("Central", cen), ("Best monsoon, central planting", grid[1]["cells"][2]["total"]), ("Maximum (good suru, best monsoon)", best)):
        rows.append({"case": name, "production": P, "need": rd(C + C * nm / 12 - op["mid"] - P),
                     "need_range": [rd(C + C * nm / 12 - op["high"] - P), rd(C + C * nm / 12 - op["low"] - P)]})
    an = pd.read_csv(MAN / "india_drought_analogs.csv")
    analogs = [{"drought": int(r.drought_monsoon), "season": r.season_after, "mh_pct": rd(100 * (r.mh_after / r.mh_before - 1), 0),
                "ka_pct": rd(100 * (r.ka_after / r.ka_before - 1), 0), "in_pct": rd(100 * (r.in_after / r.in_before - 1), 0),
                "next_monsoon": r.next_monsoon, "note": r.note, "source": r.source} for r in an.itertuples()]
    am = None
    p = ROOT / "data/sugar/cane_model/annual_forecast.json"
    if p.exists():
        a = json.load(open(p))["countries"]["IN"].get("2027/28")
        if a:
            am = {"pct": a["pct_change"], "basis": a["cane_area_basis"]}
    sw_c = grid[1]["cells"][1]["sw"]
    return {
        "base_2627": rd(base), "base_sw": rd(sw), "base_rest": rd(rest),
        "central": cen, "best": best, "worst": worst, "locked": rd(locked), "locked_area_pct": rd(100 * locked_area, 0),
        "sw_central": sw_c, "sw_central_pct": rd(100 * (sw_c / sw - 1), 0),
        "normal_year": 312.1, "normal_year_note": "2025/26 gross (279.7 net + 32.4 to ethanol), area 57.4 lakh ha",
        "area": {k: rd(v, 3) for k, v in A.items()}, "shares": sh,
        "planting": {k: {c: g(k, c) for c in ("low", "mid", "high")} for k in ("ratoon_kept", "adsali_planted", "preseasonal_planted", "suru_planted")},
        "yield": {k: {c: g(k, c) for c in ("low", "mid", "high")} for k in ("yield_sw", "yield_rest")},
        "grid": grid, "rain": rain(), "analogs": analogs, "annual_model": am,
        "balance": {"opening": {k: rd(v) for k, v in op.items()}, "consumption": C, "norm_months": nm, "rows": rows,
                    "imports_2627": {c: g("imports_2627", c) for c in ("low", "mid", "high")}},
        "reservoir": {"marathwada_pct": 44.1, "marathwada_last_year": 97, "jayakwadi_pct": 57, "jayakwadi_last_year": 98, "date": "2026-12-11",
                      "url": X.loc["suru_planted", "url"]},
        "nfcsf": {"text": "NFCSF (16 Dec): about 30% of the targeted cane area in Maharashtra, Karnataka and Gujarat planted; 2027/28 output may not exceed 20 Mt without corrective steps; a clearer read by end-January.",
                  "url": X.loc["preseasonal_planted", "url"]},
        "next_checks": ["Suru planting and canal releases (January-March)", "NFCSF / state cane-area survey (end-January, February)",
                        "IMD first long-range monsoon forecast (mid-April)", "ISMA satellite cane-area estimate (July)", "Monsoon onset and June-September rain"],
        "variables": ["ISMA 2026/27 state estimates", "cane planting progress by type (adsali, pre-seasonal, suru) and ratoon", "reservoir storage",
                      "CHIRPS June-September rain", "2027 monsoon case", "drought analog seasons 2016/17 and 2019/20", "2026/27 production and imports", "consumption and stock norm"],
    }


if __name__ == "__main__":
    print(json.dumps(build(), indent=1, default=str))
