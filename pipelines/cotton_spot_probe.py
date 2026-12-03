"""Temporary probe: what history exists for AMS daily spot cotton quotations (MARS 3804, file repository)."""
import io, json, os, re, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cotton" / "tmp_spot_probe"
OUT.mkdir(parents=True, exist_ok=True)
KEY = (os.getenv("AMS_API_KEY") or "").strip()
H = {"User-Agent": "Mozilla/5.0 (research)"}
log = {}
try:
    r = requests.get("https://marsapi.ams.usda.gov/services/v1.2/reports", auth=(KEY, ""), timeout=120)
    j = r.json()
    log["cotton_reports"] = [x for x in j if "otton" in json.dumps(x)][:60]
except Exception as e:
    log["list_err"] = repr(e)
for s in ["Basis and Bales", ""]:
    for a, b in [("08/01/2010", "08/10/2010"), ("08/01/2015", "08/10/2015"), ("08/01/2019", "08/10/2019"), ("08/01/2020", "08/10/2020"), ("10/01/2020", "10/05/2020"), ("10/01/2022", "10/05/2022")]:
        try:
            r = requests.get("https://marsapi.ams.usda.gov/services/v1.2/reports/3804" + (f"/{s}" if s else ""), params={"q": f"report_begin_date={a}:{b}"}, auth=(KEY, ""), timeout=200)
            j = r.json(); res = j.get("results", j) if isinstance(j, dict) else j
            log[f"3804|{s}|{a}"] = {"n": len(res) if isinstance(res, list) else None, "sample": res[:3] if isinstance(res, list) else str(j)[:500]}
        except Exception as e:
            log[f"3804|{s}|{a}"] = repr(e)[:200]
        time.sleep(1)
for slug in (3804, 3024):
    pages = {}
    for pg in (0, 1, 5, 10, 20, 40, 60, 80, 120):
        try:
            h = requests.get(f"https://mymarketnews.ams.usda.gov/filerepo/reports?field_slug_id_value={slug}&page={pg}", headers=H, timeout=(30, 200)).text
            links = re.findall(r'href="([^"]+\.(?:pdf|txt))"', h)
            pages[pg] = links[:2] + links[-2:]
            if pg == 0:
                (OUT / f"page_{slug}.html").write_text(h[:200000])
            if not links:
                break
        except Exception as e:
            pages[pg] = repr(e)[:100]
        time.sleep(2)
    log[f"filerepo_{slug}"] = pages
(OUT / "probe.json").write_text(json.dumps(log, indent=1, default=str))
# sample PDFs text
import pdfplumber
for slug, pgs in ((3804, log.get("filerepo_3804", {})), (3024, log.get("filerepo_3024", {}))):
    got = 0
    for pg, links in list(pgs.items())[::-1]:
        if not isinstance(links, list) or not links or got >= 3:
            continue
        for link in links[:1]:
            try:
                raw = requests.get("https://mymarketnews.ams.usda.gov/" + link.lstrip("/"), headers=H, timeout=(30, 180)).content
                name = re.sub(r"[^\w.-]", "_", link)[-80:]
                if link.endswith(".pdf"):
                    pdf = pdfplumber.open(io.BytesIO(raw))
                    t = "\n\n=====PAGE=====\n".join((p.extract_text() or "") for p in pdf.pages[:3])
                else:
                    t = raw.decode("latin-1")
                (OUT / f"sample_{slug}_{pg}_{name}.txt").write_text(t[:30000]); got += 1
            except Exception as e:
                print("sample err", link, e)
            time.sleep(2)
print(json.dumps(log, default=str)[:3000])
