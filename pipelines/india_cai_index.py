"""CAI India Cotton Index (Cotton Association of India), watched for and stored once published.

CAI announced the index in December 2026: one daily price for Indian cotton on its ICS-105 Fine grade (29 mm, about USDA
Middling), covering growths that make up about 86% of the Indian crop, in Rs/candy with its day-on-day change and in US
cents/lb. It is due about 5 pm IST Monday-Saturday (not 2nd/4th Saturdays or CAI holidays), after the RBI FX reference rate,
in the CAI rate sheet, on caionline.in and in the weekly publication.

The exact format was not public at launch, so this script looks for the words "India Cotton Index" on the CAI home page,
the latest daily spot-rate PDF and the spot-rate JSON, and reads the first rupee and cents figures after them.
Writes data/india/cai_index.csv (date, rs_candy, chg_rs, clb, source) and data/india/raw/cai_index_status.json.
"""
import csv, json, re, subprocess, sys, tempfile
from datetime import date, datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "india" / "cai_index.csv"
ST = ROOT / "data" / "india" / "raw" / "cai_index_status.json"
HOME = "https://www.caionline.in/"
SPOT = "https://www.caionline.in/details/cai/spot-rates/by/date"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
     "Referer": "https://www.caionline.in/details/cai/spot-rates"}
NUM = r"([0-9]{2},?[0-9]{3}(?:\.[0-9]+)?)"


def parse(text):
    """First rupee level (5-6 digits), optional signed change and cents/lb figure after 'India Cotton Index'."""
    i = text.lower().find("india cotton index")
    if i < 0:
        return None
    t = re.sub(r"\s+", " ", text[i:i + 600])
    m = re.search(NUM, t)
    if not m:
        return None
    rs = float(m.group(1).replace(",", ""))
    if not 20000 <= rs <= 200000:
        return None
    rest = t[m.end():]
    ch = re.search(r"([+\-−]\s?[0-9]{1,4})(?![0-9.,])", rest[:80])
    c = re.search(r"([0-9]{2,3}\.[0-9]{1,2})\s*(?:us\s?c|usc|us ?cents|cents|¢)", rest[:200], re.I)
    return {"rs_candy": rs, "chg_rs": float(ch.group(1).replace("−", "-").replace(" ", "")) if ch else None,
            "clb": float(c.group(1)) if c else None}


def pdf_text(url):
    r = requests.get(url, headers=H, timeout=60)
    r.raise_for_status()
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(r.content); f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, timeout=60).stdout


def main():
    found, notes, today = None, [], date.today()
    try:
        home = requests.get(HOME, headers=H, timeout=60).text
        h = parse(re.sub(r"<[^>]+>", " ", home))
        found = {**h, "source": "home page"} if h else None
        pdfs = sorted(set(re.findall(r"https?://[^\"'\s]+Spot_Rates\.pdf", home)))
        idx_pdfs = sorted(set(re.findall(r"https?://[^\"'\s]+(?:India_Cotton_Index|Cotton_Index)[^\"'\s]*\.pdf", home, re.I)))
        for u in idx_pdfs + pdfs[-2:]:
            if found:
                break
            try:
                p = parse(pdf_text(u))
                if p:
                    found = {**p, "source": u}
            except Exception as e:
                notes.append(f"pdf {u[-60:]}: {str(e)[:80]}")
    except Exception as e:
        notes.append(f"home: {str(e)[:120]}")
    if not found:
        try:
            j = requests.post(SPOT, data={"date": today.strftime("%d-%m-%Y")}, headers={**H, "X-Requested-With": "XMLHttpRequest"}, timeout=40).json()
            s = json.dumps(j, ensure_ascii=False)
            if "index" in s.lower():
                p = parse(s.replace('"', " "))
                if p:
                    found = {**p, "source": "spot-rate JSON"}
                else:
                    notes.append("spot JSON mentions 'index' but no level was read: " + s[s.lower().find("index") - 80:][:200])
        except Exception as e:
            notes.append(f"spot json: {str(e)[:120]}")
    rows = []
    if OUT.exists():
        with OUT.open() as f:
            rows = list(csv.DictReader(f))
    if found:
        d = today.isoformat()
        rows = [r for r in rows if r["date"] != d] + [{"date": d, "rs_candy": found["rs_candy"], "chg_rs": found["chg_rs"] if found["chg_rs"] is not None else "",
                                                       "clb": found["clb"] if found["clb"] is not None else "", "source": found["source"]}]
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("w", newline="") as f:
            w = csv.DictWriter(f, ["date", "rs_candy", "chg_rs", "clb", "source"]); w.writeheader(); w.writerows(sorted(rows, key=lambda r: r["date"]))
    ST.parent.mkdir(parents=True, exist_ok=True)
    ST.write_text(json.dumps({"checked": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "found": found, "rows": len(rows), "notes": notes}, indent=1))
    print(json.dumps({"found": found, "rows": len(rows), "notes": notes}))


if __name__ == "__main__":
    main()
