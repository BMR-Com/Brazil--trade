"""History of USDA AMS daily spot cotton quotations by market, for the seasons before the MARS feed (report 3804 starts
Dec 2024; pipelines/cotton_diffs.py keeps it current). Two free public archives:
  esmis : ESMIS (esmis.nal.usda.gov) "Daily Spot Quotations Excerpts" MP_CN001.TXT, Nov 2018 - Jul 2025, daily base
          prices 41-4-34 and 31-3-35 by market plus ICE settlements of the same day.
  cmr   : AMS historical Weekly Cotton Market Review PDFs (apps.ams.usda.gov, MY 2008/09 onward), daily base prices by
          market for each day of the week plus ICE settlements.
Raw text is saved under data/cotton/spot_hist_raw/<source>/ (one file per report) and `parse` merges it into
data/cotton/spot_basis.csv (same columns as the MARS rows). Basis for these rows is computed as base price minus the
settlement of the futures month AMS quotes against (the month switches about two weeks before the delivery month, as in
the MARS rows); which rows are computed is recorded in data/cotton/spot_basis_sources.csv.
Usage: python pipelines/cotton_spot_hist.py esmis [first_page last_page] | cmr [first_my last_my] | parse
"""
import io, re, sys, time
from datetime import date, datetime, timedelta
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "cotton" / "spot_hist_raw"
H = {"User-Agent": "Mozilla/5.0 (research data collection; contact via GitHub)"}
ESMIS = "https://esmis.nal.usda.gov"
MON = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
KEEP_MONTHS = {7, 8, 9, 10, 11, 12, 1, 2}


def get(url, tries=3, timeout=(20, 120)):
    for i in range(tries):
        try:
            r = requests.get(url, headers=H, timeout=timeout)
            if r.status_code == 404:
                return None
            if r.status_code == 200:
                return r
            print("http", r.status_code, url, flush=True)
        except Exception as e:
            print("err", url, repr(e)[:120], flush=True)
        time.sleep(5 * (i + 1))
    return None


def esmis(p0=0, p1=200):
    out = RAW / "mpcn001"; out.mkdir(parents=True, exist_ok=True)
    have = {p.stem for p in out.glob("*.txt")}
    for pg in range(p0, p1 + 1):
        r = get(f"{ESMIS}/publication/daily-spot-quotations-excerpts?page={pg}")
        if r is None:
            print("page fail", pg, flush=True); continue
        h = r.text
        links = re.findall(r'href="([^"]*release-files/[^"]+MP_CN001\.TXT)"', h, re.I)
        if pg == p0:
            (RAW / "esmis_page_sample.html").write_text(h[:60000])
        if not links:
            print("no links on page", pg, flush=True)
            if pg > p0 + 2:
                break
            continue
        # release view links carry the date: /publication/daily-spot-quotations-excerpts/YYYY-MM-DD
        dates = re.findall(r"daily-spot-quotations-excerpts/(\d{4}-\d{2}-\d{2})", h)
        print("page", pg, len(links), "links", dates[:1], dates[-1:], flush=True)
        for i, link in enumerate(dict.fromkeys(links)):
            d = dates[i] if len(dates) == len(set(links)) else None
            if d and (d in have or int(d[5:7]) not in KEEP_MONTHS):
                continue
            rr = get(link if link.startswith("http") else ESMIS + link)
            if rr is None:
                continue
            t = rr.content.decode("latin-1")
            m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", t[:400])
            if not m:
                continue
            dd = date(int(m.group(3)), int(m.group(1)), int(m.group(2))).isoformat()
            if dd.replace("-", "") and int(dd[5:7]) in KEEP_MONTHS:
                (out / f"{dd}.txt").write_text(t); have.add(dd)
            time.sleep(0.7)
        time.sleep(1)


CMR = "https://apps.ams.usda.gov/Cotton/Historical%20Weekly%20Reports/MY%20{y}-{y1}/mp_cn812%20Weekly%20Cot%20Mkt%20Rev/"


def cmr(y0=2008, y1=2020):
    import pdfplumber
    out = RAW / "cmr"; out.mkdir(parents=True, exist_ok=True)
    have = {p.stem for p in out.glob("*.txt")}
    for y in range(y0, y1 + 1):
        base = CMR.format(y=y, y1=y + 1)
        names = []
        r = get(base, tries=1)
        if r is not None:
            names = sorted(set(re.findall(r'href="[^"]*?/?(CN\d{8}\w*?\.pdf)"', r.text, re.I)))
        print("MY", y, "listing", len(names), flush=True)
        cands = []
        if names:
            for n in names:
                d = datetime.strptime(n[2:10], "%Y%m%d").date()
                if d.month in KEEP_MONTHS:
                    cands.append((d, [n]))
        else:
            d = date(y, 8, 1)
            while d.weekday() != 4:
                d += timedelta(days=1)
            while d <= date(y + 1, 2, 10):
                cands.append((d, [f"CN{x:%Y%m%d}{v}.pdf" for x in (d, d - timedelta(days=1)) for v in ("WCMR", "WWCMR", "WWWCMR")]))
                d += timedelta(days=7)
        for d, opts in cands:
            if d.isoformat() in have or (d - timedelta(days=1)).isoformat() in have:
                continue
            for n in opts:
                rr = get(base + n, tries=2)
                time.sleep(0.5)
                if rr is None or rr.content[:4] != b"%PDF":
                    continue
                try:
                    pdf = pdfplumber.open(io.BytesIO(rr.content))
                    t = "\n=====PAGE=====\n".join((p.extract_text() or "") for p in pdf.pages[:3])
                    (out / f"{n[2:6]}-{n[6:8]}-{n[8:10]}.txt").write_text(f"SOURCE {base + n}\n" + t); print("cmr", n, flush=True)
                except Exception as e:
                    print("pdf fail", n, repr(e)[:80], flush=True)
                break


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "esmis":
        esmis(*(int(x) for x in a[1:3]))
    elif a and a[0] == "cmr":
        cmr(*(int(x) for x in a[1:3]))
    elif a and a[0] == "parse":
        from cotton_spot_hist_parse import main as pm
        pm()
