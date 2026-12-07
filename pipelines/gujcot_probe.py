"""One-off probe 2: PDF layouts and older-season pages."""
import re, time, json, subprocess
from pathlib import Path
import requests
UA = {"User-Agent": "Mozilla/5.0 (compatible; BMR-Com research desk; github.com/BMR-Com)"}
OUT = Path("probe_out"); OUT.mkdir(exist_ok=True)
B = "https://www.gujcot.com"
def get(u, fn, binary=False):
    x = requests.get(u, headers=UA, timeout=60); time.sleep(1.5)
    (OUT / fn).write_bytes(x.content); return x
mr = requests.get(B + "/reports/monthly-rate", headers=UA, timeout=60).text
links = re.findall(r'href="(/storage/reports/monthly-rate/[^"]+\.pdf)"', mr)
for i, l in enumerate([links[0], links[len(links)//2], links[-1]]):
    get(B + l, f"mr{i}.pdf")
an = requests.get(B + "/reports/annual", headers=UA, timeout=60).text
al = re.findall(r'href="(/storage/reports/annual/[^"]+\.pdf)"', an)
get(B + al[0], "an0.pdf")
wk = requests.get(B + "/reports/weekly", headers=UA, timeout=60).text
wl = re.findall(r'href="(/storage/reports/weekly/[^"]+\.pdf)"', wk)
get(B + wl[0], "wk0.pdf")
for f in OUT.glob("*.pdf"):
    subprocess.run(["pdftotext", "-layout", str(f), str(f) + ".txt"])
get(B + "/statistics/balance-sheet?season_id=20", "bs20.html")
get(B + "/statistics/balance-sheet?season_id=5", "bs5.html")
get(B + "/reports/crop-estimate?season_id=20", "ce20.html")
get(B + "/desk/spot-rates?date=2018-01-05", "spot2018.html")
get(B + "/desk/spot-rates?date=2012-01-05", "spot2012.html")
get(B + "/reports/monthly-pressing?month=12&year=2016", "press2016.html")
print("ok")
