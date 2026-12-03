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
    for p in out.glob("*.txt"):   # first pass kept only pages 1-3, which lack the quotation tables
        if "=====SPOT=====" not in p.read_text():
            p.unlink()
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
                rr = get(base + n, tries=3)
                time.sleep(0.5)
                if rr is None or rr.content[:4] != b"%PDF":
                    continue
                try:
                    pdf = pdfplumber.open(io.BytesIO(rr.content))
                    keep = [(i, p.extract_text() or "") for i, p in enumerate(pdf.pages)]
                    keep = [x for i, x in keep if re.search(r"41-4|Leaf 4|leaf 4|Settlement|SETTLEMENT|Spot Quotations", x)]
                    t = "=====SPOT=====\n" + "\n=====PAGE=====\n".join(keep)
                    (out / f"{n[2:6]}-{n[6:8]}-{n[8:10]}.txt").write_text(f"SOURCE {base + n}\n" + t); print("cmr", n, flush=True)
                except Exception as e:
                    print("pdf fail", n, repr(e)[:80], flush=True)
                break


ACPS = "https://apps.ams.usda.gov/Cotton/AnnualCNMarketNewsReports/CottonPriceStatistics/ACPS-{y}-{y1}.pdf"


def acps(y0=2008, y1=2019):
    """Annual Cotton Price Statistics: daily 7-market average base price (Table 3) and monthly averages by market."""
    import pdfplumber
    out = RAW / "acps"; out.mkdir(parents=True, exist_ok=True)
    for y in range(y0, y1 + 1):
        r = get(ACPS.format(y=y, y1=y + 1))
        if r is None or r.content[:4] != b"%PDF":
            print("acps missing", y, flush=True); continue
        pdf = pdfplumber.open(io.BytesIO(r.content))
        t = "\n=====PAGE=====\n".join((p.extract_text() or "") for p in pdf.pages[:12])
        (out / f"{y}.txt").write_text(t); print("acps", y, flush=True)
        time.sleep(1)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "esmis":
        esmis(*(int(x) for x in a[1:3]))
    elif a and a[0] == "cmr":
        cmr(*(int(x) for x in a[1:3]))
    elif a and a[0] == "acps":
        acps(*(int(x) for x in a[1:3]))
    elif a and a[0] == "parse":
        parse_main()


# ---------------------------------------------------------------- parse
import pandas as pd

BASIS = ROOT / "data" / "cotton" / "spot_basis.csv"
SOURCES = ROOT / "data" / "cotton" / "spot_basis_sources.csv"
MKT = {"SOUTHEAST": "Southeast", "NORTH DELTA": "North Delta", "SOUTH DELTA": "South Delta", "EAST TX-SOUTH TX": "East Texas - South Texas",
       "EAST TX-OK": "East Texas - South Texas", "EAST TEXAS-OKLA": "East Texas - South Texas", "WEST TX-KS-OK": "West Texas - Kansas - Oklahoma",
       "WEST TEXAS": "West Texas - Kansas - Oklahoma", "DESERT SW": "Desert Southwest", "SJ VALLEY": "San Joaquin Valley",
       "SAN JOAQUIN VALLEY": "San Joaquin Valley", "AVERAGE": "US Average", "7-MARKET AVG.": "US Average", "7-MARKET AVG": "US Average"}
MCODE = {"Mar": 3, "May": 5, "Jul": 7, "Oct": 10, "Dec": 12}


def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    j, k = c // 4, c % 4
    m = (a + 11 * h) // 319
    r = (2 * e + 2 * j - k - h + m + 32) % 7
    n = (h - m + r + 90) // 25
    return date(y, n, (h - m + r + n + 19) % 32)


def _nth(y, m, wd, n):
    d = date(y, m, 1)
    while d.weekday() != wd:
        d += timedelta(days=1)
    return d + timedelta(days=7 * (n - 1))


def _holidays(y):
    h = {_easter(y) - timedelta(days=2), _nth(y, 2, 0, 3), _nth(y, 9, 0, 1), _nth(y, 11, 3, 4), date(y, 7, 4), date(y, 1, 1), date(y, 12, 25)}
    mem = date(y, 5, 31)
    while mem.weekday() != 0:
        mem -= timedelta(days=1)
    h.add(mem)
    if y >= 2022:
        h.add(date(y, 6, 19))
    return h


def _bd(d):
    return d.weekday() < 5 and d not in _holidays(d.year)


def _back(d, n):
    while n:
        d -= timedelta(days=1)
        if _bd(d):
            n -= 1
    return d


def fnd(y, m):
    """ICE cotton first notice day: five business days before the first business day of the delivery month."""
    d = date(y, m, 1)
    while not _bd(d):
        d += timedelta(days=1)
    return _back(d, 5)


def ams_month(d):
    """Futures month AMS quotes basis against: the nearby until five business days before its first notice day; this
    reproduces every switch date in the MARS rows Dec 2024 - Dec 2026."""
    for y in (d.year, d.year + 1):
        for m in (3, 5, 7, 10, 12):
            if d < _back(fnd(y, m), 5):
                return y, m


def lab(y, m):
    return f"{['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][m-1]}-{y % 100:02d}"


def parse_mpcn001(t):
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", t[:400])
    if not m:
        return None, [], {}
    d = date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    head = t.split("COTTON QUOTATIONS")[0]
    g36 = bool(re.search(r"31-3/36", head))
    fut, rows = {}, []
    for line in head.splitlines():
        fm = re.search(r"\b([A-Z][a-z]{2})-(\d{2})\s+(\d+\.\d+)\s*$", line)
        if fm and fm.group(1) in MCODE:
            fut[(2000 + int(fm.group(2)), MCODE[fm.group(1)])] = float(fm.group(3))
            line = line[:fm.start()]
        mm = re.match(r"\s*([A-Z][A-Z .\-]+?)\s{2,}(\d+\.\d+)\s+(\d+\.\d+)\s+([\d,]+)\s*$", line)
        if mm and mm.group(1).strip() in MKT:
            rows.append({"market": MKT[mm.group(1).strip()], "p41": float(mm.group(2)), "p31": float(mm.group(3)), "bales": int(mm.group(4).replace(",", ""))})
    return d, rows, {"fut": fut, "g36": g36}


def parse_cmr(t):
    """Weekly Cotton Market Review: daily 41-4-34 (and 31-3-3x) prices by market and the ICE settlements table."""
    src = t.splitlines()[0].replace("SOURCE ", "")
    fn = re.search(r"CN(\d{4})(\d{2})(\d{2})", src)
    rep = date(int(fn.group(1)), int(fn.group(2)), int(fn.group(3)))
    out = []
    return rep, out


def build_rows():
    rows, src = [], []
    for p in sorted((RAW / "mpcn001").glob("*.txt")):
        d, rr, x = parse_mpcn001(p.read_text())
        if not d or not rr:
            print("skip", p.name); continue
        fut = x["fut"]; y, m = ams_month(d)
        f = fut.get((y, m))
        for r in rr:
            rows.append({"date": d.isoformat(), "market": r["market"], "basis_month": lab(y, m),
                         "basis_41_4_34": round((r["p41"] - f) * 100) if f else None, "base_41_4_34": r["p41"],
                         "basis_31_3_36": (round((r["p31"] - f) * 100) if f else None) if x["g36"] else None,
                         "base_31_3_36": r["p31"] if x["g36"] else None, "bales": r["bales"]})
        src.append({"date": d.isoformat(), "source": "ESMIS MP_CN001 (Daily Spot Quotations Excerpts)", "basis": "computed: base price minus same-day settlement of basis_month in the report",
                    "grade_31": "31-3-36" if x["g36"] else "31-3-35 (not stored)"})
    for p in sorted((RAW / "cmr").glob("*.txt")):
        rep, rr = parse_cmr(p.read_text())
        rows += rr
    return pd.DataFrame(rows), pd.DataFrame(src)


def parse_main():
    new, src = build_rows()
    old = pd.read_csv(BASIS, dtype=str)
    mars_dates = set(old.date)
    new = new[~new.date.isin(mars_dates)].astype(object).where(new.notna(), None)
    allr = pd.concat([old, new.astype(str).replace({"None": "", "nan": ""})]).drop_duplicates(["date", "market"], keep="first").sort_values(["date", "market"])
    allr.to_csv(BASIS, index=False)
    s = src[~src.date.isin(mars_dates)]
    s = pd.concat([s, pd.DataFrame([{"date": d, "source": "USDA AMS MARS report 3804 (Basis and Bales)", "basis": "as published", "grade_31": "31-3-36"} for d in sorted(mars_dates)])])
    s.sort_values("date").to_csv(SOURCES, index=False)
    print("spot_basis rows", len(allr), "added", len(new))
