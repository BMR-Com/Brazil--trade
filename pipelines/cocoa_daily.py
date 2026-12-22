"""Daily rain for the cocoa belts of Ghana and Ivory Coast, for downpour measures (runs on GitHub runners).

- TAMSAT v3.1 daily rainfall (University of Reading, CC BY 4.0), averaged to 1-degree cells -> data/cocoa/model/tamsat_daily.csv.gz
- CHIRPS daily, 0.5-degree boxes at the desk's cocoa points (ClimateSERV) -> data/cocoa/model/chirps_daily.csv.gz
Only new days are fetched after the first run. TAMSAT days that are not published yet are skipped and picked up next time.
"""
import io, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
import numpy as np, pandas as pd, requests
import cane_model_data as C
from cocoa_wx import POINTS

OUT = os.path.join(C.ROOT, "data", "cocoa", "model")
BOX = {"GH": (5, 7, -4, 0), "CI": (5, 8, -8, -3)}
MONTHS = (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2)
BASE = ["https://gws-access.jasmin.ac.uk/public/tamsat/rfe/data/v3.1/daily/{y}/{m:02d}/rfe{y}_{m:02d}_{d:02d}.v3.1.nc"]
S = requests.Session(); S.headers["User-Agent"] = "BMR-Com research data client"


def one(d):
    from netCDF4 import Dataset
    for u in BASE:
        for k in range(3):
            try:
                r = S.get(u.format(y=d.year, m=d.month, d=d.day), timeout=60)
                if r.status_code == 404: return None
                r.raise_for_status()
                ds = Dataset("x", memory=r.content); la, lo = ds["lat"][:], ds["lon"][:]; v = ds["rfe"]; rows = []
                for cc, (a0, a1, o0, o1) in BOX.items():
                    i = np.where((la >= a0) & (la <= a1))[0]; j = np.where((lo >= o0) & (lo <= o1))[0]
                    x = np.ma.filled(v[0, i.min():i.max() + 1, j.min():j.max() + 1].astype(float), np.nan); x[x < 0] = np.nan
                    for a in range(a0, a1):
                        for o in range(o0, o1):
                            c = x[np.ix_((la[i] >= a) & (la[i] < a + 1), (lo[j] >= o) & (lo[j] < o + 1))]
                            if np.isfinite(c).mean() > .3: rows.append((str(d), cc, f"{a}_{o}", round(float(np.nanmean(c)), 2)))
                return rows
            except Exception as e:
                err = repr(e)[:120]; time.sleep(3 * (k + 1))
    return err


def tamsat(y0):
    fn = os.path.join(OUT, "tamsat_daily.csv.gz"); old = pd.read_csv(fn) if os.path.exists(fn) else None
    have = set(old.day) if old is not None else set(); end = date.today() - timedelta(days=5); d = date(y0, 1, 1); todo = []
    while d <= end:
        if str(d) not in have and (old is None or d.year >= y0): todo.append(d)
        d += timedelta(days=1)
    C.log("tamsat to fetch", len(todo)); t0 = time.time(); rows = []; bad = {}
    for k in range(0, len(todo), 200):
        if time.time() - t0 > 4200: C.log("time limit; rest next run"); break
        with ProcessPoolExecutor(8) as ex: res = list(ex.map(one, todo[k:k + 200], chunksize=5))
        for d, r in zip(todo[k:k + 200], res):
            if isinstance(r, list): rows += r
            else: bad[str(d)] = r
        if k == 0 and not rows: C.log("tamsat failed", list(bad.items())[:3]); return False
        if k % 1000 == 0: C.log("tamsat", todo[k], len(rows), "missing", len(bad), round(time.time() - t0))
    N = pd.DataFrame(rows, columns=["day", "cc", "cell", "mm"]); N = N if old is None else pd.concat([old, N])
    N.sort_values(["day", "cc", "cell"]).to_csv(fn, index=False); C.log("tamsat saved", N.day.nunique(), "days; missing", len(bad)); return True


def chirps():
    fn = os.path.join(OUT, "chirps_daily.csv.gz"); old = pd.read_csv(fn) if os.path.exists(fn) else None
    api = "https://climateserv.servirglobal.net/api/"; end = date.today() - timedelta(days=3); jobs = []
    spans = [(date(1981, 1, 1), date(2000, 12, 31)), (date(2001, 1, 1), date(2020, 12, 31)), (date(2021, 1, 1), end)] if old is None else [(date(end.year - 1, 1, 1), end)]
    for pid, (cc, lab, lat, lon, w) in POINTS.items():
        if cc not in ("CI", "GH"): continue
        ring = [[lon - .25, lat - .25], [lon + .25, lat - .25], [lon + .25, lat + .25], [lon - .25, lat + .25], [lon - .25, lat - .25]]
        geo = json.dumps({"type": "Polygon", "coordinates": [ring]}, separators=(",", ":"))
        for a, b in spans:
            r = C.get(api + "submitDataRequest/", tries=3, timeout=60, params={"datatype": 0, "begintime": a.strftime("%m/%d/%Y"), "endtime": b.strftime("%m/%d/%Y"), "intervaltype": 0, "operationtype": 5, "dateType_Category": "default", "isZip_CurrentDataType": "false", "geometry": geo})
            try: jobs.append((pid, a, r.json()[0]))
            except Exception: C.log("submit fail", pid, a)
            time.sleep(2)
    rows, t0, pend = [], time.time(), list(jobs)
    while pend and time.time() - t0 < 1500:
        time.sleep(15)
        for j in list(pend):
            try: p = float(C.get(api + "getDataRequestProgress/", tries=2, timeout=60, params={"id": j[2]}).json()[0])
            except Exception: p = 0
            if p < 0: pend.remove(j)
            if p < 100: continue
            pend.remove(j)
            try: dd = C.get(api + "getDataFromRequest/", tries=3, timeout=120, params={"id": j[2]}).json()["data"]
            except Exception: C.log("data fail", j[:2]); continue
            for it in dd:
                v = list(it["value"].values())[0]
                if v is not None and v >= 0: rows.append((str((pd.Timestamp(int(float(it["epochTime"])), unit="s") + pd.Timedelta(hours=12)).date()), j[0], round(float(v), 1)))
    N = pd.DataFrame(rows, columns=["day", "point", "mm"])
    if old is not None: N = pd.concat([old, N]).drop_duplicates(["day", "point"], keep="last")
    if len(N): N.sort_values(["day", "point"]).to_csv(fn, index=False)
    C.log("chirps daily", len(N), "pending", len(pend)); return bool(len(N))


if __name__ == "__main__":
    ok = False
    for f in (chirps, lambda: tamsat(int(os.environ.get("Y0", 1999)))):
        try: ok |= bool(f())
        except Exception as e: C.log("failed", repr(e))
    sys.exit(0 if ok else 1)
