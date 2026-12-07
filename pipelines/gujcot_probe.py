"""One-off probe: save raw HTML of GUJCOT statistics pages (robots.txt checked) for parser development."""
import re, sys, time, json, urllib.robotparser
from pathlib import Path
import requests
UA = {"User-Agent": "Mozilla/5.0 (compatible; BMR-Com research desk; github.com/BMR-Com)"}
OUT = Path("probe_out"); OUT.mkdir(exist_ok=True)
B = "https://www.gujcot.com"
pages = ["/statistics/balance-sheet", "/reports/crop-estimate", "/statistics/cci-procurement", "/statistics/msp-kapas", "/statistics/cotton-import",
         "/statistics/cotton-export", "/statistics/yarn-export", "/statistics/yarn-import", "/reports/monthly-rate", "/reports/monthly-pressing", "/reports/annual",
         "/desk/spot-rates", "/reports/weekly", "/reports/press-releases", "/news/publications", "/reports/trade-condition"]
r = requests.get(B + "/robots.txt", headers=UA, timeout=30); (OUT / "robots.txt").write_text(r.text)
rp = urllib.robotparser.RobotFileParser(); rp.parse(r.text.splitlines())
seen, log = set(), []
def get(u):
    if u in seen or len(seen) > 120: return None
    seen.add(u)
    if not rp.can_fetch(UA["User-Agent"], u): log.append([u, "robots-disallow"]); return None
    try: x = requests.get(u, headers=UA, timeout=40)
    except Exception as e: log.append([u, repr(e)]); return None
    log.append([u, x.status_code, len(x.text)])
    fn = re.sub(r"[^A-Za-z0-9]+", "_", u.replace(B, ""))[:150] + ".html"
    (OUT / fn).write_text(x.text); time.sleep(1.5); return x.text
for p in pages:
    h = get(B + p)
    if not h: continue
    # follow selector links on the same page (season/unit/variety/query params)
    for href in sorted(set(re.findall(r'href="([^"]+)"', h))):
        if href.startswith("/"): href = B + href
        if href.startswith(B + p) and href != B + p and "?" in href:
            if sum(1 for s in seen if s.startswith(B + p)) < 6: get(href)
    for s in sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', h)))[:5]:
        if s.startswith("/"): get(B + s)
(OUT / "log.json").write_text(json.dumps(log, indent=1))
print(json.dumps(log[:80]))
