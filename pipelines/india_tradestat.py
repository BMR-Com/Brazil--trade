"""India customs trade by country (Ministry of Commerce TradeStat, MEIDB): raw cotton HS 520100, monthly.
Imports and exports, quantity (tonnes) and US$ million, by partner country, each month since 2018.
Writes data/india/tradestat.csv  month, flow, country, qty_t, usd_m   (new months only; last 3 months refreshed)."""
import csv, html, io, os, re, sys, time
from datetime import date
from pathlib import Path
import requests

F = Path(__file__).resolve().parent.parent / "data" / "india" / "tradestat.csv"
BASE = "https://tradestat.commerce.gov.in/meidb/"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
HS = os.getenv("TS_HS", "520100")
FLOWS = {"import": ("commodity_wise_all_countries_import", "cwacim"), "export": ("commodity_wise_all_countries_export", "cwacex")}
MAXM = int(os.getenv("TS_MAX", "40"))


def num(x):
    x = re.sub(r"[^\d.\-]", "", x or "")
    try:
        return float(x)
    except ValueError:
        return None


def query(s, flow, y, m, val):
    page, p = FLOWS[flow]
    r = s.get(BASE + page, timeout=60); tok = re.search(r'name="_token" value="([^"]+)"', r.text).group(1)
    data = {"_token": tok, f"{p}HSCODE": HS, f"{p}Month": str(m), f"{p}Year": str(y), f"{p}ReportVal": str(val), f"{p}ReportYear": "2"}
    r = s.post(BASE + page, data=data, headers={"Referer": BASE + page}, timeout=90)
    tabs = re.findall(r"<table.*?</table>", r.text, re.S)
    if not tabs:
        return None, r.text[:300]
    t = max(tabs, key=len)
    head = [re.sub(r"<[^>]+>|\s+", " ", h).strip() for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)]
    rows = [[re.sub(r"<[^>]+>|&nbsp;|\s+", " ", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)] for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)]
    return head, [x for x in rows if x]


def month_col(head, y, m):
    """Column holding the selected month's value (header like 'Sep-2026' / 'September 2026')."""
    mon = date(y, m, 1).strftime("%b").lower()
    for i, h in enumerate(head):
        hl = h.lower()
        if mon in hl and str(y) in hl and "%" not in hl and "share" not in hl:
            return i
    return None


def main():
    old = {}
    if F.exists():
        for r in csv.DictReader(F.open()):
            old[(r["month"], r["flow"], r["country"])] = r
    have = {k[0] for k in old}
    s = requests.Session(); s.headers.update(H)
    today = date.today(); months = []
    y, m = 2018, 1
    while date(y, m, 1) < date(today.year, today.month, 1):
        months.append((y, m)); y, m = (y + (m == 12), m % 12 + 1)
    recent = {f"{a}-{b:02d}" for a, b in months[-3:]}
    todo = [(a, b) for a, b in months if (f"{a}-{b:02d}" not in have or f"{a}-{b:02d}" in recent)][::-1]
    # each query also returns the same month a year earlier: skip months whose next-year query will fill them
    qs = set(); sel = []
    for a, b in todo:
        if (a + 1, b) in qs:
            continue
        sel.append((a, b)); qs.add((a, b))
    todo = sel[:MAXM]
    debug = os.getenv("TS_DEBUG")
    for y, m in todo:
        key = f"{y}-{m:02d}"
        for flow in FLOWS:
            got, prev = {}, {}
            for val, name in ((2, "qty_t"), (1, "usd_m")):
                try:
                    head, rows = query(s, flow, y, m, val)
                except Exception as e:
                    print(key, flow, name, repr(e)[:100]); continue
                if head is None:
                    print(key, flow, name, "no table", rows[:120]); continue
                if debug:
                    print(key, flow, name, head[:12], rows[:3]); 
                ci = month_col(head, y, m)
                pi = month_col(head, y - 1, m)
                cc = next((i for i, h in enumerate(head) if "country" in h.lower()), 1)
                if ci is None:
                    print(key, flow, name, "month column not found", head[:10]); continue
                scale = 1e-3 if name == "qty_t" else 1.0   # TradeStat quantity is kg
                for r in rows:
                    if len(r) <= max(ci, cc):
                        continue
                    c = html.unescape(r[cc]).strip().upper()
                    if not c or c.startswith("TOTAL"):
                        continue
                    v = num(r[ci]); pv = num(r[pi]) if pi is not None else None
                    got.setdefault(c, {})[name] = None if v is None else round(v * scale, 3)
                    prev.setdefault(c, {})[name] = None if pv is None else round(pv * scale, 3)
                time.sleep(1.0)
            pkey = f"{y - 1}-{m:02d}"
            for k_, g_ in ((key, got), (pkey, prev)):
                if g_ and sum((v.get("qty_t") or 0) for v in g_.values()) > 0:   # all zeros = month not released yet
                    for c, v in g_.items():
                        if v.get("qty_t"):
                            old[(k_, flow, c)] = {"month": k_, "flow": flow, "country": c, "qty_t": v.get("qty_t"), "usd_m": v.get("usd_m")}
        print(key, "done")
    buf = io.StringIO(); w = csv.DictWriter(buf, ["month", "flow", "country", "qty_t", "usd_m"]); w.writeheader()
    for k in sorted(old):
        w.writerow(old[k])
    F.write_text(buf.getvalue())
    ms = sorted({k[0] for k in old}); print(f"tradestat: {len(old)} rows, {len(ms)} months, latest {ms[-1] if ms else None}")


if __name__ == "__main__":
    main()
