"""Cotton Association of India arrivals (caionline.in): daily and monthly, state-wise, 170-kg bales.
Daily  -> data/india/arrivals_daily.csv   date, state, daily_bales, cum_bales, cum_adj_bales
Monthly-> data/india/arrivals_monthly.csv month, state, month_bales, cum_bales, cum_adj_bales
Cumulative = CAI's season-to-date arrivals; *_adj adds CAI's monthly adjustment (the figure the site shows as cumulative).
New dates only; history backfills a few hundred dates per run (ARR_MAX). Runs in GitHub Actions (site not reachable everywhere).
"""
import csv, io, json, os, sys, time
from datetime import date, timedelta
from pathlib import Path
import requests

D = Path(__file__).resolve().parent.parent / "data" / "india"
B = "https://www.caionline.in/details/cai/"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
     "X-Requested-With": "XMLHttpRequest"}
START = date.fromisoformat(os.getenv("ARR_START", "2016-10-01"))
MAX = int(os.getenv("ARR_MAX", "400")); SECS = int(os.getenv("ARR_SECS", "1500"))
TODAY = date.today()


def num(v):
    try:
        return round(float(v), 1)
    except (TypeError, ValueError):
        return None


def fetch(kind, d):
    r = requests.post(B + f"{kind}/by/date", data={"date": d.strftime("%d-%m-%Y")},
                      headers={**H, "Referer": B + kind}, timeout=45)
    r.raise_for_status()
    j = r.json()
    if not j.get("master"):
        return []
    L, C = j.get("list") or [], j.get("cummulative") or []
    A = j.get("monthly_adjustment") if kind == "daily-arrivals" else j.get("total_adjustment")
    A = A or []
    rows = []
    for i, x in enumerate(L):
        st = (x.get("state_name") or x.get("state") or x.get("name") or "").strip()
        c = num((C[i] if i < len(C) else {}).get("bales_arrived"))
        a = num((A[i] if i < len(A) else {}).get("bales_arrived")) or 0.0
        rows.append([st, num(x.get("bales_arrived")), c, None if c is None else round(c + a, 1)])
    return rows


def load(f):
    if not f.exists():
        return {}
    with f.open() as fh:
        rd = csv.reader(fh); next(rd, None)
        return {(r[0], r[1]): r for r in rd}


def save(f, cols, keep, old_n):
    if len(keep) < old_n:
        sys.exit("refusing to shrink " + f.name)
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(cols)
    for k in sorted(keep):
        w.writerow(keep[k])
    tmp = f.with_suffix(".tmp"); tmp.write_text(buf.getvalue()); tmp.replace(f)


def main():
    D.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    # monthly: every month since START (latest two always refreshed)
    fm = D / "arrivals_monthly.csv"; M = load(fm); n0 = len(M)
    have = {k[0] for k in M}
    months = []
    m = date(START.year, START.month, 1)
    while m <= TODAY:
        months.append(m); m = date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    for m in months:
        key = m.strftime("%Y-%m")
        if key in have and m < date(TODAY.year, TODAY.month, 1) - timedelta(days=40):
            continue
        try:
            for st, mb, cb, ca in fetch("monthly-arrivals", m):
                M[(key, st)] = [key, st, mb, cb, ca]
        except Exception as e:
            print("monthly", key, repr(e)[:100])
        time.sleep(0.4)
    save(fm, ["month", "state", "month_bales", "cum_bales", "cum_adj_bales"], M, n0)
    # daily: newest first (last 10 days always refreshed), then backfill
    fd = D / "arrivals_daily.csv"; Dd = load(fd); n1 = len(Dd)
    done = {k[0] for k in Dd}
    tried = D / "raw" / "arrivals_empty_dates.json"
    empty = set(json.loads(tried.read_text())) if tried.exists() else set()
    days = [TODAY - timedelta(days=i) for i in range((TODAY - START).days + 1)]
    todo = [d for d in days if (d > TODAY - timedelta(days=10)) or (d.isoformat() not in done and d.isoformat() not in empty)]
    n = 0
    for d in todo[:MAX]:
        if time.time() - t0 > SECS:
            break
        try:
            rows = fetch("daily-arrivals", d)
        except Exception as e:
            print("daily", d, repr(e)[:100]); time.sleep(2); continue
        if rows:
            for st, db, cb, ca in rows:
                Dd[(d.isoformat(), st)] = [d.isoformat(), st, db, cb, ca]
            n += 1
        elif d <= TODAY - timedelta(days=10):
            empty.add(d.isoformat())
        time.sleep(0.35)
    save(fd, ["date", "state", "daily_bales", "cum_bales", "cum_adj_bales"], Dd, n1)
    tried.parent.mkdir(exist_ok=True); tried.write_text(json.dumps(sorted(empty)))
    dates = sorted({k[0] for k in Dd})
    print(f"arrivals: monthly {len({k[0] for k in M})} months; daily {len(dates)} dates ({n} new), latest {dates[-1] if dates else None}, {len(todo) - MAX if len(todo) > MAX else 0} left")


if __name__ == "__main__":
    main()
