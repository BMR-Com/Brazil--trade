"""London softs (ICE Futures Europe): robusta coffee (RC), cocoa (C) and white sugar (W).

Writes data/london/
  contracts_<RC|C|W>.csv   contract, date, close, volume (TradingView; expired contracts are kept, not fetched again)
  ohlc.csv                 front-month daily bars for the three and GBPUSD
  cot.csv                  ICE Europe commitments of traders, futures and options, weekly (ice.com public files, 2011 on)
  certs.csv                London stocks named in daily market reports: robusta lots, cocoa tonnes with a valid grading
Feeds models/london.py. Run: python pipelines/london.py [prices] [cot] [certs]
"""
import html, io, re, sys, time
from datetime import date
from pathlib import Path
import pandas as pd, requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tvdates import trade_dates  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "london"
H = {"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"}
CODES = "FGHJKMNQUVXZ"
SPEC = {"RC": "FHKNUX", "C": "HKNUZ", "W": "HKQVZ"}
UK_OFF = {"12-25", "12-26", "01-01"}


def clean(d, sym=None):
    """drop bars dated in the future or on a day London is shut (the feed sometimes stamps the next session early)"""
    x = pd.DataFrame({"date": trade_dates(d.index), "open": d.open.values, "high": d.high.values, "low": d.low.values, "close": d.close.round(4).values, "volume": d.volume.values})
    x = x[(x.date <= pd.Timestamp(date.today())) & (x.date.dt.dayofweek < 5)]; x["date"] = x.date.dt.strftime("%Y-%m-%d")
    return x if sym == "GBPUSD" else x[~x.date.str[5:].isin(UK_OFF)]


def prices():
    from tvDatafeed import TvDatafeed, Interval
    tv = TvDatafeed(); t = pd.Timestamp.now()
    def hist(s, ex, n):
        for k in range(3):
            try:
                d = tv.get_hist(symbol=s, exchange=ex, interval=Interval.in_daily, n_bars=n)
                if d is not None and len(d): return d
            except Exception as e: print(s, "err", str(e)[:80])
            time.sleep(2 + 3 * k)
        return None
    p = OUT / "ohlc.csv"; old = pd.read_csv(p) if p.exists() else pd.DataFrame(); F = [old]; miss = []
    for s, ex in (("RC1!", "ICEEUR"), ("C1!", "ICEEUR"), ("W1!", "ICEEUR"), ("GBPUSD", "FX_IDC")):
        k = s.replace("1!", ""); d = hist(s, ex, 60 if len(old) and (old.symbol == k).sum() > 3000 else 5000)
        if d is None: miss.append(s); continue
        x = clean(d, k); x.insert(0, "symbol", k); F.append(x)
    pd.concat(F).drop_duplicates(["symbol", "date"], keep="last").sort_values(["symbol", "date"]).to_csv(p, index=False)
    for s, months in SPEC.items():
        p = OUT / f"contracts_{s}.csv"; have = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["contract", "date", "close", "volume"]); n = have.groupby("contract").size().to_dict(); F = [have]
        for y in range(2008, t.year + 3):
            for m in months:
                c = f"{s}{m}{y}"; d0 = pd.Timestamp(y, CODES.index(m) + 1, 1)
                if (c in n and d0 < t - pd.Timedelta(days=45)) or d0 > t + pd.Timedelta(days=700): continue
                d = hist(c, "ICEEUR", 40 if n.get(c, 0) > 60 else 800); time.sleep(.6)
                if d is None: continue
                x = clean(d); x.insert(0, "contract", c); F.append(x[["contract", "date", "close", "volume"]])
        a = pd.concat(F).drop_duplicates(["contract", "date"], keep="last").sort_values(["contract", "date"]); a.to_csv(p, index=False); print(s, a.contract.nunique(), "contracts", len(a), "to", a.date.max())
        if a.date.max() < (t - pd.Timedelta(days=6)).strftime("%Y-%m-%d"): miss.append(s)
    return miss


def cot():
    p = OUT / "cot.csv"; old = pd.read_csv(p) if p.exists() else pd.DataFrame(); y = date.today().year; F = [old]; ok = False
    for q in (range(2011, y + 1) if not len(old) else ([y - 1, y] if date.today().month == 1 else [y])):
        r = requests.get(f"https://www.ice.com/publicdocs/futures/COTHist{q}.csv", headers=H, timeout=90)
        if not r.ok: print("cot", q, r.status_code); continue
        d = pd.read_csv(io.StringIO(r.content.decode("utf-8-sig", "ignore")), low_memory=False); d.columns = [re.sub("__", "_", c) for c in d.columns]
        nm = d["Market_and_Exchange_Names"].astype(str); d["sym"] = nm.map(lambda s: "RC" if "Robusta" in s else "C" if "Cocoa" in s else "W" if "White Sugar" in s else None)
        d = d[d.sym.notna() & nm.str.contains("Options")]
        if not len(d): continue
        x = pd.DataFrame({"sym": d.sym, "date": pd.to_datetime(d["As_of_Date_Form_MM/DD/YYYY"]).dt.strftime("%Y-%m-%d"), "oi": d.Open_Interest_All})
        for a, b in (("prod", "Prod_Merc"), ("swap", "Swap"), ("mm", "M_Money"), ("oth", "Other_Rept"), ("nr", "NonRept")):
            for l in ("Long", "Short"): x[f"{a}_{l[0].lower()}"] = d[f"{b}_Positions_{l}_All"]
        F.append(x); ok = True; print("cot", q, len(x), x.date.max())
    pd.concat(F).drop_duplicates(["sym", "date"], keep="last").sort_values(["sym", "date"]).to_csv(p, index=False)
    return [] if ok else ["cot"]


MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
num = lambda s: float(s.replace(",", ""))


def read(kind, txt, day):
    """(value, as-of date) of the London stock in one report"""
    if kind == "RC":
        for s in re.split(r"(?<=[.!?])\s+", txt):
            if re.search(r"robusta|london", s, re.I) and re.search(r"stock|inventor|certif", s, re.I):
                v = [num(x) for x in re.findall(r"\b(\d{1,2},?\d{3})\s+lots", s)]; v = [x for x in v if 1500 <= x <= 20000]
                if v and not re.search(r"\bfrom\b.*\bto\b", s): return v[0], s
                if v: m = re.search(r"\bto\s+(?:a[^.]*?of\s+)?(\d{1,2},?\d{3})\s+lots", s); return (num(m[1]) if m else v[-1]), s
        return None
    for s in re.split(r"(?<=[.!?])\s+", txt):
        if re.search(r"london|europe", s, re.I) and re.search(r"valid", s, re.I) and "onne" in s:
            m = re.search(r"\bto\s+([\d,]{6,7})\s+(?:metric\s+)?tonnes", s) or re.search(r"(?:at|stood at|totall?ed|were)\s+([\d,]{6,7})\s+(?:metric\s+)?tonnes", s)
            if m and 20000 <= num(m[1]) <= 400000: return num(m[1]), s
    return None


def certs():
    """London stock figures quoted in CocoaIntel's daily reports (robots.txt allows the pages); newest first, each page read once"""
    p = OUT / "certs.csv"; old = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["sym", "date", "value", "text", "url"]); seenf = OUT / "certs_read.txt"; seen = set(seenf.read_text().split()) if seenf.exists() else set()
    urls = re.findall(r"<loc>(https://www\.cocoaintel\.com/[^<]+-20\d\d/)</loc>", requests.get("https://www.cocoaintel.com/sitemap-posts.xml", headers=H, timeout=60).text)
    rss = requests.get("https://www.cocoaintel.com/rss/", headers=H, timeout=60).text; urls += re.findall(r"<link>(https://www\.cocoaintel\.com/[^<]{12,})</link>", rss)
    urls = [u for u in dict.fromkeys(urls) if u not in seen][:260]; new = []; print("pages to read", len(urls))
    for u in urls:
        r = requests.get(u, headers=H, timeout=60); time.sleep(1.5)
        if not r.ok: continue
        seen.add(u); pub = re.search(r'article:published_time" content="(\d{4}-\d\d-\d\d)', r.text); m = re.search(r"-(\d{1,2})-([a-z]+)-(20\d\d)/?$", u)
        day = f"{m[3]}-{MONTHS[m[2]]:02d}-{int(m[1]):02d}" if m and m[2] in MONTHS else (pub[1] if pub else None)
        if not day: continue
        t = re.search(r"<article.*?</article>", r.text, re.S); t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", " ", t[0] if t else r.text, flags=re.S))))
        for k in ("RC", "C"):
            v = read(k, t, day)
            if v: new.append({"sym": k, "date": day, "value": v[0], "text": v[1][:160], "url": u})
    a = pd.concat([old, pd.DataFrame(new)]) if new else old
    a.drop_duplicates(["sym", "date"], keep="last").sort_values(["sym", "date"]).to_csv(p, index=False); seenf.write_text("\n".join(sorted(seen))); print("certs", len(new), "new;", a.groupby("sym").size().to_dict())
    return []


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); bad = []
    for f in (prices, cot, certs):
        if len(sys.argv) > 1 and f.__name__ not in sys.argv[1:]: continue
        try: bad += f()
        except Exception as e: print(f.__name__, "failed", repr(e)[:300]); bad.append(f.__name__)
    if bad: print("::error::late or failed:", bad); sys.exit(1)
