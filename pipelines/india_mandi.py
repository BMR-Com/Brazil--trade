"""Daily kapas (raw cotton) mandi prices for the main Indian cotton states -> data/india/mandi/kapas_daily.csv

Source: NaPanta's public market pages (agricultural market committee prices, the same AMC reports Agmarknet carries),
one page per state and date: /agri-commodity-prices/<state>/cotton/<DD-Mon-YYYY>. robots.txt is checked for every
URL; only numbers, names, dates and the source URL are stored. Each run takes the last few days for every state and
then walks back through history within a time budget (backfill from 1 Oct 2021), so the series fills in over a few runs.
Rows a page repeats from earlier days (its 'last updated' date differs from the page date) are stored under their own date.
Writes data/india/mandi/status.json.
"""
import csv, html, json, os, re, sys, time, urllib.robotparser
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/india/mandi"
OUT.mkdir(parents=True, exist_ok=True)
CSV = OUT / "kapas_daily.csv"
DONE = OUT / "pages_done.json"
B = "https://www.napanta.com"
UA = {"User-Agent": "Mozilla/5.0 (compatible; BMR-Com research desk; github.com/BMR-Com)"}
STATES = ["gujarat", "maharashtra", "telangana", "karnataka", "madhya-pradesh", "andhra-pradesh", "haryana", "punjab", "rajasthan", "tamil-nadu", "odisha"]
START = date(2021, 10, 1)
BUDGET = float(os.environ.get("MANDI_BUDGET_SECS", "900"))
F = ["date", "state", "district", "market", "variety", "kind", "min", "avg", "max", "url"]
T0 = time.time()
S = requests.Session(); S.headers.update(UA)
ST = {"run": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "http": {}, "pages": 0, "rows_new": 0}


def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def num(s):
    s = re.sub(r"[^\d.]", "", s or "")
    try:
        return float(s) if s else None
    except ValueError:
        return None


def kind(variety):
    v = variety.lower()
    if "ginned" in v and "unginned" not in v: return "lint"
    if "seed" in v: return "seed"
    return "kapas"


def parse(h, page_date, state, url):
    out = []
    for tb in re.findall(r"<table.*?</table>", h, re.S):
        head = [txt(c).lower() for c in re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S)]
        if not head or "market" not in " ".join(head): continue
        ix = {k: next((i for i, c in enumerate(head) if k in c), None) for k in ("district", "market", "variety", "max", "average", "min", "updated")}
        for tr in re.findall(r"<tr.*?</tr>", tb, re.S):
            c = [txt(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(c) < 6 or ix["market"] is None: continue
            g = lambda k: c[ix[k]] if ix[k] is not None and ix[k] < len(c) else ""
            d = page_date
            if g("updated"):
                try: d = datetime.strptime(g("updated"), "%d %b %Y").date()
                except ValueError: pass
            var = g("variety")
            out.append({"date": d.isoformat(), "state": state, "district": g("district"), "market": g("market"), "variety": var, "kind": kind(var),
                        "min": num(g("min")), "avg": num(g("average")), "max": num(g("max")), "url": url})
    return out


def main():
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.parse(S.get(B + "/robots.txt", timeout=30).text.splitlines())
    except Exception:
        rp = None
    rows = {}
    if CSV.exists():
        for r in csv.DictReader(CSV.open()):
            rows[(r["date"], r["state"], r["market"], r["variety"])] = r
    done = set(json.loads(DONE.read_text())) if DONE.exists() else set()
    today = date.today()
    recent = [today - timedelta(days=k) for k in range(0, 4)]
    back = []
    d = today - timedelta(days=4)
    while d >= START:
        back.append(d); d -= timedelta(days=1)
    todo = [(d, s) for d in recent for s in STATES] + [(d, s) for d in back for s in STATES if f"{s}|{d}" not in done]
    blocked = 0
    for d, s in todo:
        if time.time() - T0 > BUDGET: break
        if d.month in (6, 7, 8) and f"{s}|{d}" not in done and d not in recent:
            done.add(f"{s}|{d}"); continue          # off-season: very few kapas trades; skip to save requests
        url = f"{B}/agri-commodity-prices/{s}/cotton/{d.strftime('%d-%b-%Y')}"
        if rp is not None and not rp.can_fetch(UA["User-Agent"], url):
            blocked += 1; continue
        try:
            r = S.get(url, timeout=40)
        except Exception:
            ST["http"]["err"] = ST["http"].get("err", 0) + 1; time.sleep(5); continue
        ST["http"][str(r.status_code)] = ST["http"].get(str(r.status_code), 0) + 1
        ST["pages"] += 1
        time.sleep(1.0)
        if r.status_code != 200: continue
        for x in parse(r.text, d, s, url):
            k = (x["date"], x["state"], x["market"], x["variety"])
            if k not in rows:
                ST["rows_new"] += 1
            rows[k] = x
        if d not in recent:
            done.add(f"{s}|{d}")
    with CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=F, extrasaction="ignore"); w.writeheader()
        for k in sorted(rows): w.writerow(rows[k])
    DONE.write_text(json.dumps(sorted(done)))
    dates = sorted({k[0] for k in rows})
    ST.update({"robots_blocked": blocked, "rows": len(rows), "first": dates[0] if dates else None, "last": dates[-1] if dates else None,
               "backfill_left_pages": sum(1 for d, s in todo if d not in recent and f"{s}|{d}" not in done), "secs": round(time.time() - T0)})
    (OUT / "status.json").write_text(json.dumps(ST, indent=1))
    print(json.dumps(ST, indent=1))
    return 1 if ST["pages"] and "200" not in ST["http"] else 0


if __name__ == "__main__":
    sys.exit(main())
