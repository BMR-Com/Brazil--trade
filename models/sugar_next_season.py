"""2027/28 sugar: the three crops that move the balance, and India's imports by calendar year (Sugar > World balance, India).

India: the desk's planting-and-water scenarios (india_next_crop). Brazil Centre-South and Thailand: middle of published
forecasts in data/sugar/manual/next_season.csv, with the desk's own check (published cane x last season's sugar per tonne).
"""
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
r1 = lambda v, n=1: None if v is None else round(float(v), n)


def calendar_2027(im, nx):
    """India imports January-December 2027, lakh t. im: india_imports output; nx: india_next_crop output."""
    if not im or not nx: return None
    B = pd.read_csv(ROOT / "data/sugar/manual/india_balance_inputs.csv").set_index("item")
    landed = (float(B.loc["imports_arrived", "mid"]) + float(B.loc["trq_used", "mid"])) / 2      # by 31 December 2026
    P, pipe, cap = im["parts"], im["implied"]["pipe"], im["implied"]["cap"]
    q1, q2 = max(0.0, P["by_march"] - landed), P["apr_jul"]
    need = next(r["need"] for r in nx["balance"]["rows"] if r["case"] == "Central")
    late = min(5 * pipe, need * 5 / 12)                                                       # August-December
    rows = [{"case": "Desk mid crop, no extension", "kt": max(0.0, im["likely_mid_crop"] - landed)},
            {"case": "Rules as they stand (duty-free entry ends 31 July)", "kt": q1 + q2},
            {"case": "Duty-free entry extended past July", "kt": q1 + q2 + late, "central": True},
            {"case": "As much as India can land", "kt": cap - landed + 5 * pipe}]
    return {"landed_2026": r1(landed), "jan_mar": r1(q1), "apr_jul": r1(q2), "aug_dec": r1(late), "need_2728": r1(need), "pipe": pipe,
            "rows": [dict(r, kt=r1(r["kt"])) for r in rows], "central": r1(q1 + q2 + late), "no_ext": r1(q1 + q2), "asof": im["as_of"]}


def build(world):
    F = pd.read_csv(ROOT / "data/sugar/manual/next_season.csv"); N = (world.get("india") or {}).get("next_crop"); R = world.get("range") or {}
    now = {"BR": R.get("cases", {}).get("base", {}).get("season_sugar_mt"), "TH": 10.6, "IN": N["base_2627"] / 10 if N else None}
    s = lambda c: F[(F.origin == c) & F.sugar_mt.notna()].sugar_mt
    kgt = None
    try:
        b = json.loads((ROOT / "data/sugar/cane_model/brazil_forecast.json").read_text())["current_season"]["last_year_final"]; kgt = 1000 * b["sugar_mt"] / b["cane_mt"]
    except Exception: pass
    cane = F[(F.origin == "BR") & F.cane_mt.notna()].cane_mt
    rows = []
    if N: rows.append({"name": "India", "now": r1(now["IN"]), "next": r1(N["central"] / 10), "low": r1(N["worst"] / 10), "high": r1(N["best"] / 10), "basis": "Desk: cane planted so far, reservoir water, 2027 monsoon cases"})
    rows.append({"name": "Brazil Centre-South", "now": r1(now["BR"]), "next": r1(s("BR").median()), "low": r1(s("BR").min()), "high": r1(cane.max() * kgt / 1000) if kgt else r1(s("BR").max()),
                 "basis": f"Middle of published forecasts; high end is {cane.max():.0f} mt of cane at last season's {kgt:.0f} kg of sugar a tonne" if kgt else "Middle of published forecasts"})
    rows.append({"name": "Thailand", "now": now["TH"], "next": r1((s("TH").min() + s("TH").max()) / 2), "low": r1(s("TH").min()), "high": r1(s("TH").max()), "basis": "Middle of published forecasts; the 2027 rains are still to come"})
    for r in rows: r["chg"] = r1(r["next"] - r["now"]) if r["now"] is not None else None
    return {"season": "2027/28", "rows": rows, "net": r1(sum(r["chg"] for r in rows if r["chg"] is not None)), "published": json.loads(F.to_json(orient="records")),
            "variables": ["India cane planting by type, ratoons, reservoir storage and June–September rain", "Published Centre-South and Thai forecasts", "Centre-South sugar per tonne of cane last season", "India import pace, port capacity and policy dates"]}
