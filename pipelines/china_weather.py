"""Daily weather in seven Xinjiang cotton districts, April to November, 2011 on (Open-Meteo archive, free, no key).
Writes data/china/xj_weather.csv. History is read once; later runs only add the current season."""
import io, sys, time
from datetime import date, timedelta
from pathlib import Path
import pandas as pd, requests

OUT = Path(__file__).resolve().parent.parent / "data/china/xj_weather.csv"
P = {"Aksu": (41.0, 80.6), "Kashgar": (38.9, 77.8), "Korla": (41.4, 85.6), "Shihezi": (44.5, 85.8), "Kuitun": (44.6, 84.6), "Changji": (44.3, 86.8), "Bole": (44.7, 82.4)}
V = {"temperature_2m_max": "tmax", "temperature_2m_min": "tmin", "precipitation_sum": "rain", "wind_gusts_10m_max": "gust"}
old = pd.read_csv(OUT) if OUT.exists() else pd.DataFrame(); y1 = date.today().year; new = []
for y in range(2011, y1 + 1):
    if len(old) and y < y1 and (old.d.str[:4] == str(y)).sum() > 1500: continue
    end = min(date(y, 11, 30), date.today() - timedelta(days=6))
    if end < date(y, 4, 2): continue
    for k in range(6):
        try:
            r = requests.get("https://archive-api.open-meteo.com/v1/archive", params={"latitude": ",".join(str(v[0]) for v in P.values()), "longitude": ",".join(str(v[1]) for v in P.values()),
                             "start_date": f"{y}-04-01", "end_date": end.isoformat(), "daily": ",".join(V), "timezone": "Asia/Shanghai"}, timeout=90)
            r.raise_for_status(); J = r.json(); break
        except Exception as e: print(y, "retry", e); time.sleep(20 * (k + 1)); J = None
    if not J: continue
    for n, j in zip(P, J): new.append(pd.DataFrame({"d": j["daily"]["time"], "p": n, **{s: j["daily"][v] for v, s in V.items()}}))
    print(y, len(new)); time.sleep(3)
if new:
    n = pd.concat(new).dropna(subset=["tmax"]); a = pd.concat([old, n]).drop_duplicates(["d", "p"], keep="last").sort_values(["d", "p"])
    if len(a) >= len(old): a.round(1).to_csv(OUT, index=False); print("rows", len(a))
