"""Ivory Coast cocoa port arrivals from news headlines -> data/cocoa/model/arrivals.csv (runs in GitHub Actions, no keys).

Google News RSS titles only. Two headline forms are read: a cumulative figure ("... arrivals seen at 838,000 T by Dec. 4")
and a change on last season ("Ivory Coast 2025/26 cocoa arrivals down 4.4% as of February 15"), turned into tonnes with last
season's figure for the same date. A reading is kept only if it is newer, higher than the last one and gains at most 130 kt a week.
"""
import csv, re, sys
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET
import pandas as pd, requests

F = Path(__file__).resolve().parent.parent / "data/cocoa/model/arrivals.csv"
M = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
DT = r"(?:by|as of|to|through|until)\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})"


def day(d): return (d - date(d.year if d.month >= 10 else d.year - 1, 10, 1)).days
def season(d): return d.year + 1 if d.month >= 10 else d.year


def parse(t, today, A):
    s = t.lower().replace(",", "")
    if "arrivals" not in s or "cocoa" not in s or not re.search(r"ivor", s): return None
    m = re.search(DT, s)
    if not m: return None
    mo, dd = M[m[1]], int(m[2]); y = today.year if (mo, dd) <= (today.month, today.day) else today.year - 1
    try: d = date(y, mo, dd)
    except ValueError: return None
    if (today - d).days > 40: return None
    q = re.search(r"([\d.]+)\s*(million|mln|mn|m)\b", s); k = re.search(r"\b(\d{5,7})\s*(?:t|tons|tonnes|mt|metric)\b", s)
    if q: return d, float(q[1]) * 1000
    if k: return d, float(k[1]) / 1000
    p = re.search(r"(down|fall|falls|fell|up|rise|rises|rose)\s+(?:by\s+)?([\d.]+)\s*(?:%|pct|percent)", s)
    if p:
        g = A[A.season_end == season(d) - 1].copy(); g["d"] = [day(x.date()) for x in g.date]; g = g.sort_values("d"); n = day(d)
        lo, hi = g[g.d <= n], g[g.d >= n]
        if lo.empty or hi.empty or hi.d.iloc[0] - lo.d.iloc[-1] > 21: return None
        a, b = lo.iloc[-1], hi.iloc[0]; v = a.cum_kt if a.d == b.d else a.cum_kt + (b.cum_kt - a.cum_kt) * (n - a.d) / (b.d - a.d)
        return d, v * (1 + (1 if p[1] in ("up", "rise", "rises", "rose") else -1) * float(p[2]) / 100)
    return None


def main():
    A = pd.read_csv(F, parse_dates=["date"]); today = datetime.now(timezone.utc).date(); got = {}
    for q in ('"Ivory Coast" cocoa arrivals', 'Ivorian cocoa port arrivals tonnes'):
        r = requests.get(f"https://news.google.com/rss/search?q={quote(q + ' when:30d')}&hl=en-US&gl=US&ceid=US:en", timeout=60, headers={"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"})
        if not r.ok: print("rss", r.status_code); continue
        for it in ET.fromstring(r.content).iter("item"):
            t = it.findtext("title") or ""; x = parse(t, today, A)
            if x: got.setdefault(x[0], []).append(x[1]); print(x[0], round(x[1], 1), "|", t[:110])
    n = 0
    for d in sorted(got):
        v = sorted(got[d])[len(got[d]) // 2]; g = A[A.season_end == season(d)]
        if len(g):
            z = g.sort_values("date").iloc[-1]; gap = (d - z.date.date()).days
            if gap <= 0 or v <= z.cum_kt or v - z.cum_kt > 130 * max(1, gap / 7): continue
        elif day(d) > 40: continue
        A.loc[len(A)] = [season(d), pd.Timestamp(d), round(v, 1), "Headline (port arrivals)"]; n += 1
    if n:
        A = A.sort_values(["season_end", "date"]); A["date"] = A.date.dt.strftime("%Y-%m-%d"); A.to_csv(F, index=False)
    print("added", n)


if __name__ == "__main__":
    if "--test" in sys.argv:
        A = pd.read_csv(F, parse_dates=["date"]); T = date(2026, 12, 22)
        for t in ("Ivory Coast 2026/27 cocoa arrivals down 38% as of December 20", "Ivory Coast 2026/27 cocoa arrivals seen at 600,000 T by Dec. 20 -exporters", "Ivory Coast cocoa arrivals at 1.054 million tons by Dec. 14", "Cocoa jumps as Ivory Coast shipments fall 21%"): print(parse(t, T, A), t)
    else: main()
