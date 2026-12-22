"""Inputs for the cocoa production model (models/cocoa_model.py), fetched on GitHub runners.

- NASA POWER daily weather 1981->present for the main cocoa growing areas -> data/cocoa/model/wx/<id>.csv.gz
- CHIRPS (station-blended satellite rain) monthly totals for the same areas, 1981->present -> data/cocoa/model/chirps.csv
- NOAA PREC/L gauge rain per country box, 1948->present -> data/cocoa/model/precl.csv
Reuses the fetchers of pipelines/cane_model_data.py. Re-runs only fetch what is new (weather: last 120 days refreshed).
"""
import argparse, os, sys
import numpy as np, pandas as pd, requests
import cane_model_data as C

ROOT = C.ROOT
OUT = os.path.join(ROOT, "data", "cocoa", "model")
# id: (country, area, lat, lon, weight within country)
POINTS = {
    "ci_sou": ("CI", "Soubré / Nawa", 5.8, -6.6, 0.25), "ci_dal": ("CI", "Daloa / Haut-Sassandra", 6.9, -6.4, 0.18),
    "ci_gag": ("CI", "Gagnoa / Divo", 6.0, -5.7, 0.17), "ci_man": ("CI", "Man / Duékoué", 7.0, -7.4, 0.18),
    "ci_spe": ("CI", "San-Pédro", 5.0, -6.7, 0.12), "ci_abe": ("CI", "Abengourou / Agboville", 6.4, -3.7, 0.10),
    "gh_wn": ("GH", "Western North (Sefwi)", 6.2, -2.6, 0.35), "gh_as": ("GH", "Ashanti", 6.5, -1.7, 0.22),
    "gh_ah": ("GH", "Ahafo / Bono", 7.0, -2.5, 0.18), "gh_ea": ("GH", "Eastern / Central", 6.0, -0.9, 0.25),
    "ng_on": ("NG", "Ondo / Osun", 7.1, 4.9, 0.7), "ng_cr": ("NG", "Cross River", 6.0, 8.6, 0.3),
    "cm_sw": ("CM", "South-West (Kumba)", 4.7, 9.4, 0.5), "cm_ce": ("CM", "Centre (Yaoundé)", 4.0, 11.5, 0.5),
    "ec_lr": ("EC", "Los Ríos (Quevedo)", -1.1, -79.5, 0.6), "ec_gu": ("EC", "Guayas", -2.2, -79.6, 0.4),
}
BOXES = {"CI": (5, 8, -8, -3), "GH": (5, 8, -3, 0), "NG": (5, 8, 3, 9), "CM": (3, 6, 9, 13), "EC": (-3, 1, -80, -78)}


def precl():
    fn = os.path.join(OUT, "precl.csv")
    r = requests.get("https://downloads.psl.noaa.gov/Datasets/precl/1.0deg/precip.mon.mean.1x1.nc",
                     headers={"User-Agent": "Mozilla/5.0 (research data client)"}, timeout=600)
    r.raise_for_status()
    open("/tmp/precl.nc", "wb").write(r.content)
    from netCDF4 import Dataset, num2date
    ds = Dataset("/tmp/precl.nc"); lat = ds["lat"][:]; lon = ds["lon"][:]; t = ds["time"]
    dates = num2date(t[:], t.units, only_use_cftime_datetimes=False)
    rows = []
    for cc, (a0, a1, o0, o1) in BOXES.items():
        li = np.where((lat >= a0) & (lat <= a1))[0]
        lj = np.where(((lon - o0) % 360) <= (o1 - o0))[0]
        x = np.ma.filled(ds["precip"][:, li, :][:, :, lj].astype(float), np.nan)
        w = np.cos(np.deg2rad(lat[li]))[None, :, None] * np.ones_like(x); w[np.isnan(x)] = 0
        v = np.nansum(np.nan_to_num(x) * w, axis=(1, 2)) / np.maximum(w.sum(axis=(1, 2)), 1e-9)
        rows += [(cc, d.year, d.month, round(float(k) * pd.Period(f"{d.year}-{d.month}").days_in_month, 1)) for d, k in zip(dates, v)]
    pd.DataFrame(rows, columns=["cc", "year", "month", "rain_mm"]).to_csv(fn, index=False)
    C.log("precl", len(rows)); return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--only", default="wx,chirps,precl"); a = ap.parse_args()
    C.POINTS, C.OUT, C.WX = POINTS, OUT, os.path.join(OUT, "wx")
    os.makedirs(C.WX, exist_ok=True); ok = True
    for k, f in (("wx", lambda: C.weather() > 0), ("chirps", lambda: C.chirps_hist(("CI", "GH", "NG", "CM", "EC"))), ("precl", precl)):
        if k in a.only.split(","):
            try: ok &= bool(f())
            except Exception as e: C.log(k, "failed", e); ok = False
    sys.exit(0 if ok else 1)
