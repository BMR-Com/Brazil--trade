"""GUJCOT Trade Association (gujcot.com) public Indian cotton statistics -> data/india/gujcot/*.csv

Pages (server-rendered; robots.txt allows general clients, every URL is checked):
  /statistics/balance-sheet      COCPC/CAB India balance sheet, every season since 1991-92 and every report date
  /reports/crop-estimate         COCPC state-wise area, production (pressed + loose), yield, by report date
  /statistics/msp-kapas          kapas MSP by staple class and variety, 2008-09 onward
  /statistics/cci-procurement    CCI procurement by state, 1990-91 onward
  /statistics/cotton-import|export  monthly raw cotton trade (HS 5201 raw, 5202 waste, 5203 carded), bales of 170 kg
  /statistics/yarn-import|export monthly cotton yarn trade (HS 5205), tonnes
  /reports/monthly-pressing      Gujarat pressing by region (Shankar-6, V-797), monthly since 2016
  /reports/monthly-rate          monthly PDFs: daily Gujarat spot (Shankar-6, V-797), MCX spot, USD/INR
  /desk/spot-rates               today's spot sheet
Only numbers, dates and source URLs are stored (no report text; third-party index values such as Cotlook are not kept).
First run backfills everything (time budget); later runs refresh the current season, the latest months and new PDFs.
Writes data/india/gujcot/status.json.
"""
import csv, html, io, json, os, re, subprocess, sys, tempfile, time, urllib.robotparser
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/india/gujcot"
OUT.mkdir(parents=True, exist_ok=True)
B = "https://www.gujcot.com"
UA = {"User-Agent": "Mozilla/5.0 (compatible; BMR-Com research desk; github.com/BMR-Com)"}
BUDGET = float(os.environ.get("GUJCOT_BUDGET_SECS", "2400"))
T0 = time.time()
STAT = {"run": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "http": {}, "sections": {}, "robots_disallowed": 0}
S = requests.Session(); S.headers.update(UA)
RP = urllib.robotparser.RobotFileParser()
try:
    RP.parse(S.get(B + "/robots.txt", timeout=30).text.splitlines())
except Exception:
    RP = None


def left():
    return BUDGET - (time.time() - T0)


def get(path, params=None, binary=False):
    url = path if path.startswith("http") else B + path
    full = requests.Request("GET", url, params=params).prepare().url
    if RP is not None and not RP.can_fetch(UA["User-Agent"], full):
        STAT["robots_disallowed"] += 1
        return None
    for k in range(3):
        try:
            r = S.get(full, timeout=60)
            STAT["http"][str(r.status_code)] = STAT["http"].get(str(r.status_code), 0) + 1
            time.sleep(1.2)
            if r.status_code == 200:
                return r.content if binary else r.text
            if r.status_code in (404, 410):
                return None
        except Exception:
            STAT["http"]["err"] = STAT["http"].get("err", 0) + 1
        time.sleep(5 * (k + 1))
    return None


def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def num(s):
    s = (s or "").replace(",", "").replace("▲", "").replace("▼", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def options(h, name):
    m = re.search(r'<select name="%s"[^>]*>(.*?)</select>' % name, h, re.S)
    return [(v, txt(l)) for v, l in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>(.*?)</option>', m.group(1), re.S)] if m else []


def rows_of(h):
    out = []
    for tb in re.findall(r"<table.*?</table>", h, re.S):
        for tr in re.findall(r"<tr.*?</tr>", tb, re.S):
            out.append([txt(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)])
    return out


def load(name, key):
    p = OUT / name
    if not p.exists():
        return {}
    return {tuple(r[k] for k in key): r for r in csv.DictReader(p.open())}


def save(name, d, fields, key):
    rows = sorted(d.values(), key=lambda r: tuple(r[k] for k in key))
    with (OUT / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def season_list(path):
    h = get(path)
    return (options(h, "season_id") if h else []), h


# ---------------------------------------------------------------- balance sheet
def balance_sheet(full):
    F = ["season", "report_date", "item", "value", "unit", "remark", "url"]
    K = ["season", "report_date", "item"]
    d = load("balance_sheet.csv", K)
    seasons, _ = season_list("/statistics/balance-sheet")
    todo = seasons if full else seasons[:2]
    n = 0
    for sid, lab in todo:
        if left() < 60: break
        h = get("/statistics/balance-sheet", {"season_id": sid})
        if not h: continue
        dates = options(h, "report_date") or [("", "")]
        for rd, _ in dates:
            if (lab, rd) in {(k[0], k[1]) for k in d} and not full and rd != dates[0][0]:
                continue
            hh = h if rd == dates[0][0] else get("/statistics/balance-sheet", {"season_id": sid, "report_date": rd})
            if not hh: continue
            m = re.search(r"rows:\s*JSON\.parse\('(.*?)'\)", hh, re.S)
            if not m: continue
            js = json.loads(json.loads('"' + m.group(1).replace('"', '\\"') + '"'))
            rem = re.search(r"Remark\s*:-\s*%s(.*?)</" % re.escape(lab), hh, re.S)
            for r in js:
                if r.get("cur") is None: continue
                d[(lab, rd, r["label"])] = {"season": lab, "report_date": rd, "item": r["label"], "value": round(float(r["cur"]), 2), "unit": "lakh bales of 170 kg",
                                            "remark": txt(rem.group(1))[:160] if rem else "", "url": f"{B}/statistics/balance-sheet?season_id={sid}&report_date={rd}"}
                n += 1
    STAT["sections"]["balance_sheet"] = {"rows": save("balance_sheet.csv", d, F, K), "updated": n}


# ---------------------------------------------------------------- crop estimate (state-wise)
def crop_estimate(full):
    F = ["season", "report_date", "zone", "state", "area_lakh_ha", "pressed_lakh_bales", "loose_lakh_bales", "total_lakh_bales", "yield_kg_ha", "url"]
    K = ["season", "report_date", "state"]
    d = load("crop_estimate.csv", K)
    seasons, _ = season_list("/reports/crop-estimate")
    n = 0
    for sid, lab in (seasons if full else seasons[:2]):
        if left() < 60: break
        h = get("/reports/crop-estimate", {"season_id": sid})
        if not h: continue
        dates = options(h, "report_date") or [("", "")]
        for rd, _ in dates:
            hh = h if rd == dates[0][0] else get("/reports/crop-estimate", {"season_id": sid, "report_date": rd})
            if not hh: continue
            zone = ""
            for r in rows_of(hh):
                if len(r) == 1 and r[0]:
                    zone = r[0].title(); continue
                if len(r) == 6 and r[0] and num(r[1]) is not None:
                    st = r[0] if r[0] not in ("Total",) else f"{zone} total"
                    d[(lab, rd, st)] = {"season": lab, "report_date": rd, "zone": zone, "state": st, "area_lakh_ha": num(r[1]), "pressed_lakh_bales": num(r[2]),
                                        "loose_lakh_bales": num(r[3]), "total_lakh_bales": num(r[4]), "yield_kg_ha": num(r[5]), "url": f"{B}/reports/crop-estimate?season_id={sid}&report_date={rd}"}
                    n += 1
    STAT["sections"]["crop_estimate"] = {"rows": save("crop_estimate.csv", d, F, K), "updated": n}


# ---------------------------------------------------------------- MSP
def msp(full):
    F = ["season", "class", "staple_mm", "mic", "variety", "msp_rs_qtl", "url"]
    K = ["season", "variety", "staple_mm"]
    d = load("msp_kapas.csv", K)
    seasons, _ = season_list("/statistics/msp-kapas")
    n = 0
    for sid, lab in (seasons if full else seasons[:2]):
        if left() < 60: break
        h = get("/statistics/msp-kapas", {"season_id": sid})
        if not h: continue
        cls = ""
        for r in rows_of(h):
            if len(r) == 1 and r[0]:
                cls = r[0]; continue
            if len(r) >= 5 and re.match(r"^\d+$", r[0] or ""):
                d[(lab, r[-1], r[1])] = {"season": lab, "class": cls, "staple_mm": r[1], "mic": r[2], "variety": r[-1], "msp_rs_qtl": num(r[3]), "url": f"{B}/statistics/msp-kapas?season_id={sid}"}
                n += 1
    STAT["sections"]["msp_kapas"] = {"rows": save("msp_kapas.csv", d, F, K), "updated": n}


# ---------------------------------------------------------------- CCI procurement
def cci(full):
    F = ["season", "state", "bales", "url"]
    K = ["season", "state"]
    d = load("cci_procurement.csv", K)
    seasons, _ = season_list("/statistics/cci-procurement")
    ids = seasons if full else seasons[:1]
    n = 0
    for i, (sid, lab) in enumerate(ids):
        if left() < 60: break
        if full and i % 3: continue          # each page shows four seasons
        h = get("/statistics/cci-procurement", {"season_id": sid})
        if not h: continue
        R = rows_of(h)
        if not R: continue
        head = R[0][1:]
        for r in R[1:]:
            for s, v in zip(head, r[1:]):
                if re.match(r"\d{4}-\d{4}", s) and num(v) is not None:
                    d[(s, r[0])] = {"season": s, "state": r[0], "bales": num(v), "url": f"{B}/statistics/cci-procurement?season_id={sid}"}
                    n += 1
    STAT["sections"]["cci_procurement"] = {"rows": save("cci_procurement.csv", d, F, K), "updated": n}


# ---------------------------------------------------------------- trade (cotton and yarn)
MON = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep"]


def trade(full):
    F = ["flow", "product", "hs", "season", "month", "value", "unit", "url"]
    K = ["flow", "hs", "season", "month"]
    d = load("trade_monthly.csv", K)
    jobs = [(f, "raw cotton", hs, "170kg", "bales of 170 kg") for f in ("import", "export") for hs in ("5201", "5202", "5203")] + \
           [(f, "cotton yarn", "5205", None, "tonnes") for f in ("import", "export")]
    n = 0
    for flow, prod, hs, unit, uname in jobs:
        path = f"/statistics/{'cotton' if prod == 'raw cotton' else 'yarn'}-{flow}"
        base = {"variety": hs}
        if unit: base["unit"] = unit
        h = get(path, base)
        if not h: continue
        sids = options(h, "season_id")
        pages = [h] + ([get(path, {**base, "season_id": s}) for j, (s, _) in enumerate(sids) if j and j % 7 == 0 and left() > 60] if full else [])
        for hh in pages:
            if not hh: continue
            R = rows_of(hh)
            if not R: continue
            head = R[0][1:]
            for r in R[1:]:
                if r and r[0][:3] in MON:
                    for s, v in zip(head, r[1:]):
                        if re.match(r"\d{4}-\d{4}", s) and num(v) is not None:
                            d[(flow, hs, s, r[0][:3])] = {"flow": flow, "product": prod, "hs": hs, "season": s, "month": r[0][:3], "value": num(v), "unit": uname, "url": B + path + f"?variety={hs}"}
                            n += 1
    STAT["sections"]["trade_monthly"] = {"rows": save("trade_monthly.csv", d, F, K), "updated": n}


# ---------------------------------------------------------------- Gujarat monthly pressing
def pressing(full):
    F = ["month", "variety", "region", "cum_running_bales", "cum_bales_170kg", "month_running_bales", "month_bales_170kg", "url"]
    K = ["month", "variety", "region"]
    d = load("gujarat_pressing.csv", K)
    today = date.today()
    months = [(y, m) for y in range(2016, today.year + 1) for m in range(1, 13) if (y, m) <= (today.year, today.month)]
    done = {k[0] for k in d}
    if not full:
        months = months[-3:]
    n = 0
    for y, m in months:
        key = f"{y}-{m:02d}"
        if full and key in done and (y, m) < (today.year, today.month - 2): continue
        if left() < 60: break
        h = get("/reports/monthly-pressing", {"month": m, "year": y})
        if not h: continue
        var = ""
        got = False
        for r in rows_of(h):
            if len(r) == 1 and r[0] and not re.search(r"\d{4}", r[0]):
                var = r[0]; continue
            if len(r) == 6 and r[0] and num(r[2]) is not None:
                if r[0] in ("Total",) and var == "": continue
                region = "Total" if r[0] == "V-797" else r[0]
                v = "V-797" if r[0] == "V-797" else var
                d[(key, v, region)] = {"month": key, "variety": v, "region": region, "cum_running_bales": num(r[2]), "cum_bales_170kg": num(r[3]),
                                       "month_running_bales": num(r[4]), "month_bales_170kg": num(r[5]), "url": f"{B}/reports/monthly-pressing?month={m}&year={y}"}
                n += 1; got = True
                if r[0] == "V-797": var = "All varieties"
    STAT["sections"]["gujarat_pressing"] = {"rows": save("gujarat_pressing.csv", d, F, K), "updated": n}


# ---------------------------------------------------------------- spot rates (monthly PDFs + daily page)
DATE = re.compile(r"^\s*(\d{2})-(\d{2})-(\d{4})\s+(.*)$")


def parse_spot_pdf(text):
    """Daily table under 'Gujarat Spot Rate': assign numbers to columns by their position under the (multi-line) header."""
    out, cols = {}, None
    L = text.splitlines()
    for i, line in enumerate(L):
        if re.search(r"Cotlook|NCDEX|Futures|Indices|ICE", line):
            cols = None
            continue
        if re.match(r"^\s*Date\b", line) and re.search(r"V-797|29-3\.8|Shankar", line):
            cols = []
            block = L[max(0, i - 2):i + 3]
            for lab, key in (("29-3.8", "s6"), ("Shankar", "s6"), ("28.5-3.7", "s6_285"), ("V-797", "v797"), ("MCX", "mcx_spot"), ("USD", "usd_inr"), ("Exchange", "usd_inr")):
                for bl in block:
                    k = bl.find(lab)
                    if k >= 0 and key not in [c[1] for c in cols]:
                        cols.append((k + len(lab) / 2, key)); break
            cols.sort()
            continue
        m = DATE.match(line)
        if not (m and cols) or re.search(r"[A-Za-z]", m.group(4)):
            continue
        rec = {"date": f"{m.group(3)}-{m.group(2)}-{m.group(1)}"}
        nums = list(re.finditer(r"[\d,]+(?:\.\d+)?", line[m.start(4):]))
        keys = [c[1] for c in cols]
        if len(nums) == len(keys):
            for mm, key in zip(nums, keys):
                rec[key] = num(mm.group(0))
        else:
            for mm in nums:
                centre = m.start(4) + (mm.start() + mm.end()) / 2
                rec[min(cols, key=lambda c: abs(c[0] - centre))[1]] = num(mm.group(0))
        if rec.get("s6") and 15000 < rec["s6"] < 150000 and rec["date"] not in out:
            if rec.get("usd_inr") and not 40 < rec["usd_inr"] < 200: rec.pop("usd_inr")
            if rec.get("mcx_spot") and not 5000 < rec["mcx_spot"] < 80000: rec.pop("mcx_spot")
            out[rec["date"]] = rec
    return list(out.values())


def spot(full):
    F = ["date", "s6", "s6_285", "v797", "mcx_spot", "usd_inr", "source", "url"]
    K = ["date"]
    d = load("spot_daily.csv", K)
    seen = load("pdf_index.csv", ["url"])
    idx = dict(seen)
    n = 0
    for kind in ("monthly-rate", "weekly", "annual"):
        h = get(f"/reports/{kind}")
        if not h: continue
        pages = [h]
        for p in range(2, 40 if full else 2):
            if f"page={p}" not in h and kind != "weekly": break
            hp = get(f"/reports/{kind}", {"page": p})
            if not hp or f"/storage/reports/{kind}/" not in hp: break
            pages.append(hp)
        for hp in pages:
            for m in re.finditer(r'href="(/storage/reports/%s/[^"]+\.pdf)"' % kind, hp):
                lab = txt(hp[max(0, m.start() - 600):m.start()])
                title = re.findall(r"([A-Z][A-Za-z ]+(?:Report|Movement|Annual)[^|]{0,40}?(?:[A-Z][a-z]{2}-\d{4}|\d{4}))", lab)
                u = B + m.group(1)
                if u not in idx:
                    idx[u] = {"kind": kind, "title": (title[-1] if title else lab[-80:]).strip(), "url": u, "first_seen": str(date.today()), "parsed": ""}
    pdftotext = subprocess.run(["which", "pdftotext"], capture_output=True).returncode == 0
    if pdftotext:
        todo = [r for r in idx.values() if r["kind"] == "monthly-rate" and not r.get("parsed")]
        for r in todo:
            if left() < 90: break
            b = get(r["url"], binary=True)
            if not b: continue
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(b); f.flush()
                t = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
            got = parse_spot_pdf(t)
            for rec in got:
                d[(rec["date"],)] = {**{k: "" for k in F}, **rec, "source": "GUJCOT monthly rate report", "url": r["url"]}
            r["parsed"] = str(len(got))
            n += len(got)
    # today's sheet (and the last few days)
    for k in range(0, 6):
        dd = date.today() - timedelta(days=k)
        h = get("/desk/spot-rates", {"date": str(dd)})
        if not h: continue
        R = rows_of(h)
        dt = next((r[1] for r in R if r and r[0].startswith("Date")), None)
        if not dt: continue
        dt = datetime.strptime(dt, "%d-%m-%Y").date().isoformat()
        rec = {"date": dt, "source": "GUJCOT spot sheet", "url": f"{B}/desk/spot-rates?date={dt}"}
        for r in R:
            if r and r[0].startswith("Shankar"): rec["s6"] = num(r[4])
            elif r and r[0].startswith("V-797"): rec["v797"] = num(r[3])
            elif r and r[0].startswith("MCX"): rec["mcx_spot"] = num(r[1])
            elif r and r[0].startswith("USD"): rec["usd_inr"] = num(r[1])
        if rec.get("s6"):
            old = d.get((dt,), {})
            d[(dt,)] = {**{k: "" for k in F}, **old, **{k: v for k, v in rec.items() if v not in (None, "")}}
            n += 1
    STAT["sections"]["spot_daily"] = {"rows": save("spot_daily.csv", d, F, K), "updated": n, "pdftotext": pdftotext}
    STAT["sections"]["pdf_index"] = {"rows": save("pdf_index.csv", idx, ["kind", "title", "url", "first_seen", "parsed"], ["kind", "url"])}


def main():
    full = os.environ.get("GUJCOT_FULL") == "1" or not (OUT / "balance_sheet.csv").exists()
    STAT["mode"] = "full backfill" if full else "incremental"
    for fn in (balance_sheet, crop_estimate, msp, cci, trade, pressing, spot):
        if left() < 60:
            STAT["sections"].setdefault(fn.__name__, {"skipped": "time budget"}); continue
        try:
            fn(full)
        except Exception as e:
            STAT["sections"][fn.__name__] = {"error": repr(e)[:300]}
    STAT["secs"] = round(time.time() - T0)
    (OUT / "status.json").write_text(json.dumps(STAT, indent=1))
    print(json.dumps(STAT, indent=1))
    return 1 if STAT["http"] and "200" not in STAT["http"] else 0


if __name__ == "__main__":
    sys.exit(main())
