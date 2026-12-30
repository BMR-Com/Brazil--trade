"""India domestic sugar sale (release) quota tracker.

Inputs
  data/sugar/manual/india_quota_history.csv  months entered by hand from the published DFPD orders (as reported)
  data/sugar/india_quota_auto.csv           months picked up by pipelines/india_sugar_quota.py (ChiniMandi reports)
  data/sugar/india_prices.csv               daily ex-mill quotes (ChiniMandi), Maharashtra S/30 and UP M/30
  data/sugar/manual/india_stock_history.csv season consumption (ISMA/government)
Output: a dict for data/sugar/world.json -> india.quota (rendered on the India detail tab).
Auto rows win over manual rows for the same month only when the manual row is blank.
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MAN = ROOT / "data/sugar/manual/india_quota_history.csv"
AUTO = ROOT / "data/sugar/india_quota_auto.csv"
PRICES = ROOT / "data/sugar/india_prices.csv"
STOCK = ROOT / "data/sugar/manual/india_stock_history.csv"
STATES = ["mh", "up", "ka", "gj", "tn", "other"]


def rd(x, n=1):
    try:
        return None if x is None or x != x else round(float(x), n)
    except Exception:
        return None


def season_of(m):
    y, mo = int(m[:4]), int(m[5:7])
    return f"{y}/{str(y + 1)[2:]}" if mo >= 10 else f"{y - 1}/{str(y)[2:]}"


def load():
    frames = []
    for p, src in ((MAN, "manual"), (AUTO, "auto")):
        if p.exists():
            d = pd.read_csv(p, dtype=str).fillna("")
            if len(d):
                d["origin"] = src
                frames.append(d)
    if not frames:
        return pd.DataFrame()
    d = pd.concat(frames, ignore_index=True)
    d = d[d.month.str.match(r"^\d{4}-\d{2}$") & (d.quota_lmt != "")]
    d["prio"] = (d.origin == "manual").astype(int)
    d = d.sort_values(["month", "prio"]).groupby("month").tail(1).sort_values("month")
    return d


def consumption():
    if not STOCK.exists():
        return {}
    s = pd.read_csv(STOCK)
    return {r.season: float(r.consumption) for r in s.itertuples() if r.consumption == r.consumption}


def price_series():
    if not PRICES.exists():
        return None
    q = pd.read_csv(PRICES)
    q["mid"] = (q.lo + q.hi) / 2
    out = {}
    for k, (st, g) in {"mh": ("Maharashtra", "S/30"), "up": ("Uttar Pradesh", "M/30")}.items():
        s = q[(q.state == st) & (q.grade == g)].groupby("date").mid.mean()
        s.index = pd.to_datetime(s.index)
        out[k] = s.sort_index()
    return out


def build(cons_default=278.0):
    d = load()
    if d.empty:
        return None
    cons = consumption()
    P = price_series()
    rows = []
    by = {r.month: r for r in d.itertuples()}
    for r in d.itertuples():
        m = r.month
        q = float(r.quota_lmt)
        y0 = f"{int(m[:4]) - 1}{m[4:]}"
        prev = (pd.Period(m) - 1).strftime("%Y-%m")
        seas = season_of(m)
        c = cons.get(seas) or cons.get(season_of(y0)) or cons_default
        rec = {"month": m, "season": seas, "quota": rd(q, 2), "h1": rd(r.first_half, 2) if r.first_half else None, "h2": rd(r.second_half, 2) if r.second_half else None,
               "extra": rd(r.extra, 2) if r.extra else None, "announced": r.announced or None, "rule": r.note or None, "source": r.source, "url": r.url,
               "states": {s: rd(getattr(r, s), 2) for s in STATES if getattr(r, s, "")},
               "yoy": rd(q - float(by[y0].quota_lmt), 2) if y0 in by else None,
               "mom": rd(q - float(by[prev].quota_lmt), 2) if prev in by else None,
               "cons_month": rd(c / 12, 2), "vs_cons_pct": rd((q / (c / 12) - 1) * 100, 1)}
        # same calendar month, average of the previous three years
        past = [float(by[f"{int(m[:4]) - k}{m[4:]}"].quota_lmt) for k in (1, 2, 3) if f"{int(m[:4]) - k}{m[4:]}" in by]
        rec["avg3"] = rd(sum(past) / len(past), 2) if past else None
        # ex-mill reaction: month average vs previous month average; and from announcement to +10 trading days
        if P is not None and len(P["mh"]):
            s = P["mh"]
            cur = s[s.index.strftime("%Y-%m") == m]
            pre = s[s.index.strftime("%Y-%m") == prev]
            if len(cur) >= 5 and len(pre) >= 5:
                rec["mh_month_chg_pct"] = rd((cur.mean() / pre.mean() - 1) * 100, 2)
                rec["mh_avg"] = rd(cur.mean(), 0)
            if r.announced:
                a = pd.Timestamp(r.announced)
                before = s[:a - pd.Timedelta(days=1)]
                after = s[a:]
                if len(before) and len(after) >= 8:
                    rec["mh_ann_chg"] = rd(after.iloc[min(9, len(after) - 1)] - before.iloc[-1], 0)
        rows.append(rec)
    # seasonal grid: season x Oct..Sep
    order = ["10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09"]
    seasons = sorted({r["season"] for r in rows})
    grid = {s: [next((r["quota"] for r in rows if r["season"] == s and r["month"][5:] == mo), None) for mo in order] for s in seasons}
    totals = {s: rd(sum(v for v in grid[s] if v is not None), 1) for s in seasons if all(v is not None for v in grid[s])}
    # surprise vs price: quota minus same month last year, against MH month-average change
    pairs = [(r["yoy"], r["mh_month_chg_pct"]) for r in rows if r.get("yoy") is not None and r.get("mh_month_chg_pct") is not None]
    stats = None
    if len(pairs) >= 8:
        x = pd.Series([a for a, _ in pairs]); y = pd.Series([b for _, b in pairs])
        up = [b for a, b in pairs if a > 0.5]; dn = [b for a, b in pairs if a < -0.5]
        stats = {"n": len(pairs), "corr": rd(x.corr(y), 2), "bigger_n": len(up), "bigger_med": rd(pd.Series(up).median(), 2) if up else None,
                 "smaller_n": len(dn), "smaller_med": rd(pd.Series(dn).median(), 2) if dn else None}
    nxt = None      # a fortnight already released for a month whose total is not set yet
    if AUTO.exists():
        a = pd.read_csv(AUTO, dtype=str).fillna("")
        a = a[(a.quota_lmt == "") & (a.first_half != "") & (a.month > rows[-1]["month"])]
        if len(a):
            r = a.iloc[-1]; y0 = f"{int(r.month[:4]) - 1}{r.month[4:]}"
            nxt = {"month": r.month, "h1": rd(r.first_half, 2), "announced": r.announced, "source": r.source, "url": r.url,
                   "ly_month": rd(by[y0].quota_lmt, 2) if y0 in by else None}
    last = rows[-1]
    cur_s = last["season"]
    ms = [r["month"] for r in rows if r["season"] == cur_s]
    ly = {f"{int(m[:4]) - 1}{m[4:]}" for m in ms}
    lyq = [r["quota"] for r in rows if r["month"] in ly]
    std = {"season": cur_s, "months": len(ms), "now": rd(sum(r["quota"] for r in rows if r["season"] == cur_s), 1),
           "ly": rd(sum(lyq), 1) if len(lyq) == len(ms) else None}
    return {"rows": rows, "latest": last, "next": nxt, "grid": {"months": ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep"], "seasons": grid, "totals": totals},
            "price_stats": stats, "std": std, "first": rows[0]["month"], "n": len(rows),
            "collector": json.loads((ROOT / "data/sugar/india_quota_status.json").read_text()) if (ROOT / "data/sugar/india_quota_status.json").exists() else None}


if __name__ == "__main__":
    b = build()
    print(json.dumps({k: v for k, v in (b or {}).items() if k != "rows"}, indent=1)[:3000])
