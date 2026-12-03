"""History of USDA AMS daily spot cotton quotations by market, for the seasons before the MARS feed (report 3804 starts
Dec 2024; pipelines/cotton_diffs.py keeps it current). Two free public archives:
  esmis : ESMIS (esmis.nal.usda.gov) "Daily Spot Quotations Excerpts" MP_CN001.TXT, Nov 2018 - Jul 2025, daily base
          prices 41-4-34 and 31-3-35 by market plus ICE settlements of the same day.
  cmr   : AMS historical Weekly Cotton Market Review PDFs (apps.ams.usda.gov, MY 2008/09 - 2015/16; the archive stops
          there), daily base prices by market for each day of the week plus ICE settlements.
  acps  : Annual Cotton Price Statistics (monthly averages by market; raw text only, not merged).
Raw text is saved under data/cotton/spot_hist_raw/<source>/ (one file per report) and `parse` merges it into
data/cotton/spot_basis.csv (same columns as the MARS rows). Basis for these rows is computed as base price minus the
settlement of the futures month AMS quotes against (the month switches about two weeks before the delivery month, as in
the MARS rows; if no October contract was listed, December). These rows are listed in data/cotton/spot_basis_sources.csv;
dates not listed there are MARS rows with basis as published. Historical rows carry no 31-3-36 quote (the archives give
31-3-35) and the weekly-review rows carry no bales. MARS rows are never overwritten.
Gaps: 2016/17, 2017/18 and Aug-Oct 2018 (no public daily archive found); some weekly issues whose quotation table
did not extract (2008/09, Sep 2013, early Aug 2014, Jan-Feb 2016); Oct 1-16 2013 (government shutdown).
Usage: python pipelines/cotton_spot_hist.py esmis [first_page last_page] | cmr [first_my last_my] | acps [y0 y1] | parse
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


CMR_MKT = ["Southeast", "North Delta", "South Delta", "East Texas - South Texas", "West Texas - Kansas - Oklahoma", "Desert Southwest", "San Joaquin Valley", "US Average"]


def parse_cmr(t):
    """Weekly Cotton Market Review: daily base prices by market (tables headed 'Color 41, Leaf 4, Staple 34' and
    'Color 31, Leaf 3, Staple 3x') and the ICE settlement table. Returns report date, {(date, grade): [8 prices]},
    {date: {(year, month): settle}}."""
    src = t.splitlines()[0].replace("SOURCE ", "")
    fn = re.search(r"CN(\d{4})(\d{2})(\d{2})", src)
    rep = date(int(fn.group(1)), int(fn.group(2)), int(fn.group(3)))

    def day(mon, d):
        m = MON[mon]
        y = rep.year - 1 if m > rep.month + 1 else rep.year
        return date(y, m, int(d))
    spot, fut = {}, {}
    grade, mode, months = None, None, []
    for line in t.splitlines():
        g = re.search(r"Color (\d\d), Leaf (\d), Staple (\d\d)\s*$", line.strip())
        if g:
            grade, mode = "-".join(g.groups()), None
            continue
        if re.search(r"Futures Settlement|Settlement", line) and "Date" in line:
            mode = "fut"; continue
        if "Southeast" in line and "Delta" in line:
            mode = "spot"; continue
        ms = re.findall(r"\b([A-Z][a-z]{2})-(\d{2})\b", line)
        if mode == "fut" and len(ms) >= 4 and not re.match(r"\s*[A-Z][a-z]{2} \d", line):
            months = [(2000 + int(y), MCODE.get(m)) for m, y in ms]
            continue
        r = re.match(r"\s*([A-Z][a-z]{2})\.? (\d{1,2})\s+((?:-?\d+\.\d+\s*)+)$", line)
        if not r or r.group(1) not in MON:
            continue
        v = [float(x) for x in r.group(3).split()]
        dd = day(r.group(1), r.group(2))
        if mode == "spot" and len(v) == 8 and grade:
            spot[(dd, grade)] = v
        elif mode == "fut" and months and len(v) >= len(months):
            fut[dd] = {k: x for k, x in zip(months, v[:len(months)]) if k[1]}
    return rep, spot, fut


def build_rows():
    rows, src = [], []
    for p in sorted((RAW / "mpcn001").glob("*.txt")):
        d, rr, x = parse_mpcn001(p.read_text())
        if not d or not rr:
            print("skip", p.name); continue
        fut = x["fut"]; y, m = ams_month(d)
        f = fut.get((y, m))
        if f is None and m == 10:
            m = 12; f = fut.get((y, m))
        for r in rr:
            rows.append({"date": d.isoformat(), "market": r["market"], "basis_month": lab(y, m),
                         "basis_41_4_34": round((r["p41"] - f) * 100) if f else None, "base_41_4_34": r["p41"],
                         "basis_31_3_36": (round((r["p31"] - f) * 100) if f else None) if x["g36"] else None,
                         "base_31_3_36": r["p31"] if x["g36"] else None, "bales": r["bales"]})
        src.append({"date": d.isoformat(), "source": "ESMIS MP_CN001 (Daily Spot Quotations Excerpts)", "basis": "computed: base price minus same-day settlement of basis_month in the report",
                    "grade_31": "31-3-36" if x["g36"] else "31-3-35 (not stored)"})
    ice = pd.read_csv(ROOT / "data" / "cotton" / "ice_daily_contracts.csv", usecols=["date", "contract", "close"]).dropna()
    ice = {(d, int(c)): x for d, c, x in ice.itertuples(index=False)}
    seen = {r["date"] for r in rows}
    for p in sorted((RAW / "cmr").glob("*.txt")):
        rep, spot, fut = parse_cmr(p.read_text())
        for (d, grade), v in sorted(spot.items()):
            if grade != "41-4-34" or d.isoformat() in seen:
                continue
            y, m = ams_month(d)
            f = (fut.get(d) or {}).get((y, m)) or ice.get((d.isoformat(), y * 100 + m))
            if f is None and m == 10:   # no October contract listed that year: AMS quotes against December
                m = 12
                f = (fut.get(d) or {}).get((y, m)) or ice.get((d.isoformat(), y * 100 + m))
            for mk, px in zip(CMR_MKT, v):
                rows.append({"date": d.isoformat(), "market": mk, "basis_month": lab(y, m), "basis_41_4_34": round((px - f) * 100) if f else None,
                             "base_41_4_34": px, "basis_31_3_36": None, "base_31_3_36": None, "bales": None})
            seen.add(d.isoformat())
            src.append({"date": d.isoformat(), "source": f"AMS Weekly Cotton Market Review {rep.isoformat()} (apps.ams.usda.gov historical archive)",
                        "basis": "computed: base price minus same-day ICE settlement of basis_month", "grade_31": "not stored"})
    return pd.DataFrame(rows), pd.DataFrame(src)


def parse_main():
    new, src = build_rows()
    old = pd.read_csv(BASIS, dtype=str, keep_default_na=False)
    prev = set(pd.read_csv(SOURCES, dtype=str).date) if SOURCES.exists() else set()
    mars_dates = set(old.date) - prev
    new = new[~new.date.isin(mars_dates)].copy()

    def fmt(v, nd):
        if v is None or (isinstance(v, float) and v != v):
            return ""
        return str(int(round(v))) if nd == 0 else f"{float(v):g}"
    for c, nd in (("basis_41_4_34", 0), ("basis_31_3_36", 0), ("bales", 0), ("base_41_4_34", 2), ("base_31_3_36", 2)):
        new[c] = [fmt(v, nd) for v in new[c]]
    allr = pd.concat([old[old.date.isin(mars_dates)], new[old.columns]]).drop_duplicates(["date", "market"], keep="first").sort_values(["date", "market"])
    allr.to_csv(BASIS, index=False)
    # only the historical rows are listed; any date not in this file comes from MARS report 3804 (basis as published)
    src[~src.date.isin(mars_dates)].drop_duplicates("date").sort_values("date").to_csv(SOURCES, index=False)
    print("spot_basis rows", len(allr), "added", len(new))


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


