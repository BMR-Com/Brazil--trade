"""Daily weather in seven Xinjiang cotton districts, April to November, 2011 on (NASA POWER, free, no key).
Writes data/china/xj_weather.csv. History is read once; later runs only refresh the current season."""
import time
from datetime import date, timedelta
from pathlib import Path
import pandas as pd, requests

OUT = Path(__file__).resolve().parent.parent / "data/china/xj_weather.csv"
P = {"Aksu": (41.0, 80.6), "Kashgar": (38.9, 77.8), "Korla": (41.4, 85.6), "Shihezi": (44.5, 85.8), "Kuitun": (44.6, 84.6), "Changji": (44.3, 86.8), "Bole": (44.7, 82.4)}
V = {"T2M_MAX": "tmax", "T2M_MIN": "tmin", "PRECTOTCORR": "rain", "WS10M_MAX": "wind"}
old = pd.read_csv(OUT) if OUT.exists() else pd.DataFrame(); t = date.today(); new = []
for n, (la, lo) in P.items():
    y0 = t.year if len(old) and (old.p == n).sum() > 3000 else 2011
    if t < date(t.year, 4, 5) and y0 == t.year: continue
    for k in range(4):
        try:
            r = requests.get("https://power.larc.nasa.gov/api/temporal/daily/point", params={"parameters": ",".join(V), "community": "AG", "latitude": la, "longitude": lo, "start": f"{y0}0401",
                             "end": (t - timedelta(days=5)).strftime("%Y%m%d"), "format": "JSON"}, timeout=180)
            r.raise_for_status(); j = r.json()["properties"]["parameter"]; break
        except Exception as e: print(n, "retry", str(e)[:120]); time.sleep(15); j = None
    if not j: continue
    x = pd.DataFrame({s: pd.Series(j[v]) for v, s in V.items()}); x = x[(x > -900).all(axis=1)]; x.insert(0, "p", n); x.insert(0, "d", [f"{i[:4]}-{i[4:6]}-{i[6:]}" for i in x.index])
    x = x[x.d.str[5:7].astype(int).between(4, 11)]; new.append(x); print(n, len(x))
if new:
    a = pd.concat([old] + new).drop_duplicates(["d", "p"], keep="last").sort_values(["d", "p"])
    if len(a) >= len(old): a.round(1).to_csv(OUT, index=False); print("rows", len(a))
