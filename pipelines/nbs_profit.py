"""Textile and apparel profits from China's National Bureau of Statistics: the monthly industrial-profits release on stats.gov.cn
(about the 27th). Walks the public list of releases, reads any month not stored yet and adds it to data/china/textile.json."""
import json, re, sys, time
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

P = Path(__file__).resolve().parent.parent / "data/china/textile.json"; T = json.loads(P.read_text()); B = "https://www.stats.gov.cn/sj/zxfb/"
H = {"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"}; pages = int(sys.argv[1]) if len(sys.argv) > 1 else 2; new = 0
def get(u):
    r = requests.get(u, headers=H, timeout=40); r.raise_for_status(); r.encoding = "utf-8"; return BeautifulSoup(r.text, "html.parser")
seen = set()
for i in range(pages):
    try: S = get(B + ("" if i == 0 else f"index_{i}.html"))
    except Exception as e: print("list", i, str(e)[:100]); break
    for a in S.find_all("a", href=True):
        t = a.get("title") or a.get_text(strip=True); m = re.search(r"(20\d\d)年(?:1[—\-–至](\d{1,2})月份?)?全国规模以上工业企业(?:实现)?利润", t)
        if not m or (k := f"{m[1]}-{int(m[2] or 12):02d}") in T["profits"] or k in seen: continue
        seen.add(k); time.sleep(1); out = {}
        for tr in get(urljoin(B, a["href"])).find_all("tr"):
            c = [re.sub(r"\s+", "", x.get_text()) for x in tr.find_all("td")]
            if c and c[0] in ("纺织业", "纺织服装、服饰业") and len(c) >= 7 and c[0] not in out:
                try: out[c[0]] = [float(c[5]), float(c[6])]
                except ValueError: pass
        if len(out) == 2: T["profits"][k] = out["纺织业"] + out["纺织服装、服饰业"]; new += 1; print(k, T["profits"][k])
        else: print(k, "table not read", out)
    time.sleep(.6)
if new: T["profits"] = dict(sorted(T["profits"].items())); P.write_text(json.dumps(T, ensure_ascii=False, indent=1))
print("new months", new)
