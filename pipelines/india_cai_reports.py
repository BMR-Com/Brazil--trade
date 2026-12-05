"""CAI monthly crop-committee reports (PDF): end-of-month season-to-date arrivals and the supply line that carries them.
Lists PDFs from caionline.in/reports/cai/monthly (and the file names stored in raw/cai_monthly.json), downloads new ones,
extracts text (pdftotext) and writes data/india/raw/cai_report_arrivals.json {file: {posted, sentences, arrivals_lakh, upto}}."""
import json, re, subprocess, tempfile, time
from pathlib import Path
import requests

RAW = Path(__file__).resolve().parent.parent / "data" / "india" / "raw"
F = RAW / "cai_report_arrivals.json"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
BASES = ["https://www.caionline.in/uploads/publications/doc/", "https://www.caionline.in/uploads/cards/doc/", "https://www.caionline.in/uploads/cai_monthly/", "https://www.caionline.in/uploads/reports/",
         "https://www.caionline.in/uploads/monthly/", "https://www.caionline.in/uploads/"]


def links():
    out = set()
    for u in ("https://www.caionline.in/reports/cai/monthly",):
        try:
            t = requests.get(u, headers=H, timeout=60).text
            out |= set(re.findall(r'(https?://www\.caionline\.in/[^"\']+\.pdf)', t, re.I))
            out |= {"https://www.caionline.in/" + x.lstrip("/") for x in re.findall(r'["\'](/?uploads/[^"\']+\.pdf)', t, re.I)}
        except Exception as e:
            print("list", repr(e)[:80])
    return out


def parse(txt):
    t = re.sub(r"\s+", " ", txt)
    sents = [s.strip() for s in re.split(r"(?<=\.)\s+(?=[A-Z])", t) if re.search(r"arriv|supply till|pressing|As on", s, re.I)][:14]
    arr, upto = None, None
    for s in sents:
        if not re.search(r"supply till|arrivals? of", s, re.I):
            continue
        m = re.search(r"(?:arrivals?|pressing) of ([\d.,]+)\s*lakh", s, re.I)
        if m:
            try:
                arr = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            u = re.search(r"(?:till|upto|up to|by) (?:the )?(?:end of )?([A-Z][a-z]+,? ?\d{4}|\d{1,2}(?:st|nd|rd|th)? [A-Z][a-z]+,? ?\d{4})", s)
            upto = u.group(1) if u else None
            break
    return sents, arr, upto


def main():
    d = json.loads(F.read_text()) if F.exists() else {}
    cm = json.loads((RAW / "cai_monthly.json").read_text()) if (RAW / "cai_monthly.json").exists() else {}
    files = {v["file"]: v.get("posted") for v in cm.values() if v.get("file")}
    for u in links():
        files.setdefault(u.rsplit("/", 1)[1], None)
    files.setdefault("CAI_FIRST_ESTIMATE_REPORT_2026-2027.pdf", "2026-11-14")
    urls = links()
    byname = {u.rsplit("/", 1)[1]: u for u in urls}
    print("listed pdfs", len(urls), "known files", len(files))
    for name, posted in sorted(files.items(), key=lambda x: x[1] or ""):
        if name in d and d[name].get("text"):
            continue
        from urllib.parse import quote
        cands = ([byname[name]] if name in byname else []) + [b + quote(name) for b in BASES]
        got, codes = None, []
        for u in cands:
            for attempt in range(3):
                try:
                    r = requests.get(u, headers=H, timeout=90)
                    codes.append(r.status_code)
                    if r.status_code == 200 and r.content[:4] == b"%PDF":
                        got = (u, r.content)
                    break
                except Exception as e:
                    codes.append(type(e).__name__); time.sleep(3)
            if got:
                break
            time.sleep(0.5)
        if not got:
            d[name] = {"posted": posted, "error": f"not found {codes[:6]}"}; print(name, codes[:6]); continue
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tf:
            tf.write(got[1]); tf.flush()
            txt = subprocess.run(["pdftotext", "-layout", tf.name, "-"], capture_output=True, text=True).stdout
        sents, arr, upto = parse(txt)
        d[name] = {"posted": posted, "url": got[0], "sentences": sents, "arrivals_lakh": arr, "upto": upto, "text": re.sub(r"\s+", " ", txt)[:12000]}
        time.sleep(0.5)
    F.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    ok = [k for k, v in d.items() if v.get("arrivals_lakh") is not None]
    print(f"cai reports: {len(d)} files, {len(ok)} with arrivals; missing {sum(1 for v in d.values() if v.get('error'))}")


if __name__ == "__main__":
    main()
