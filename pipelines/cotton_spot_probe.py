"""Temporary probe: what history exists for AMS daily spot cotton quotations (MARS 3804, file repository)."""
import io, json, os, re, sys, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cotton" / "tmp_spot_probe"
OUT.mkdir(parents=True, exist_ok=True)
KEY = (os.getenv("AMS_API_KEY") or "").strip()
H = {"User-Agent": "Mozilla/5.0 (research)"}
LOG = OUT / "probe.jsonl"


def note(k, v):
    with open(LOG, "a") as f:
        f.write(json.dumps({"k": k, "v": v}, default=str)[:20000] + "\n")
    print(k, str(v)[:400], flush=True)


what = sys.argv[1]
if what == "mars2":
    for u, q in [("reports/3804", None), ("reports/3024", None), ("reports/3804", "report_begin_date=10/02/2023:10/03/2023"), ("reports/3024", "report_begin_date=10/01/2022:10/14/2022"), ("reports/3024", "report_begin_date=10/01/2016:10/14/2016")]:
        try:
            r = requests.get("https://marsapi.ams.usda.gov/services/v1.2/" + u, params=({"q": q, "allSections": "true"} if q else {"allSections": "true"}), auth=(KEY, ""), timeout=(20, 200))
            j = r.json()
            if isinstance(j, list):
                v = [{"section": s.get("reportSection"), "n": len(s.get("results", [])), "sample": s.get("results", [])[:2]} for s in j]
            else:
                v = {"keys": list(j)[:10], "n": len(j.get("results", [])), "sample": j.get("results", [])[:3]}
            note(f"{u}|{q}", v)
        except Exception as e:
            note(f"{u}|{q}", repr(e)[:200])
    try:
        r = requests.get("https://marsapi.ams.usda.gov/services/v1.2/reports", auth=(KEY, ""), timeout=(20, 280))
        note("list", [x for x in r.json() if "otton" in json.dumps(x)])
    except Exception as e:
        note("list", repr(e)[:200])
if what == "mars":
    for a, b in [("10/01/2020", "10/05/2020"), ("08/03/2020", "08/07/2020"), ("10/01/2019", "10/05/2019"), ("10/03/2016", "10/05/2016"), ("10/03/2011", "10/05/2011"), ("10/02/2023", "10/04/2023")]:
        try:
            r = requests.get("https://marsapi.ams.usda.gov/services/v1.2/reports/3804/Basis and Bales", params={"q": f"report_begin_date={a}:{b}"}, auth=(KEY, ""), timeout=(20, 120))
            j = r.json(); res = j.get("results", j) if isinstance(j, dict) else j
            note(f"mars3804|{a}", {"status": r.status_code, "n": len(res) if isinstance(res, list) else None, "sample": res[:2] if isinstance(res, list) else str(j)[:300]})
        except Exception as e:
            note(f"mars3804|{a}", repr(e)[:200])
if what == "repo":
    slug = sys.argv[2]
    pages = {}
    for pg in [int(x) for x in sys.argv[3].split(",")]:
        t0 = time.time()
        try:
            h = requests.get(f"https://mymarketnews.ams.usda.gov/filerepo/reports?field_slug_id_value={slug}&page={pg}", headers=H, timeout=(20, 300)).text
            links = re.findall(r'href="([^"]+\.(?:pdf|txt))"', h)
            note(f"repo{slug}|p{pg}", {"secs": round(time.time() - t0), "n": len(links), "first": links[:2], "last": links[-2:]})
            if pg == 0:
                (OUT / f"page_{slug}.html").write_text(h[:150000])
            if not links:
                break
            pages[pg] = links
        except Exception as e:
            note(f"repo{slug}|p{pg}", repr(e)[:150])
    import pdfplumber
    for pg in list(pages)[-3:]:
        link = pages[pg][-1]
        try:
            raw = requests.get("https://mymarketnews.ams.usda.gov/" + link.lstrip("/"), headers=H, timeout=(20, 90)).content
            name = re.sub(r"[^\w.-]", "_", link)[-70:]
            if raw[:4] == b"%PDF":
                pdf = pdfplumber.open(io.BytesIO(raw))
                t = "\n=====PAGE=====\n".join((p.extract_text() or "") for p in pdf.pages[:3])
            else:
                t = raw.decode("latin-1")
            (OUT / f"sample_{slug}_p{pg}_{name}.txt").write_text(t[:30000]); note("sample", name)
        except Exception as e:
            note("sample_err", f"{link} {e!r}"[:200])
