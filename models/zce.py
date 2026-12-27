"""Zhengzhou cotton against New York -> data/china/zce.json (China tab, cotton evidence).
Active Zhengzhou contract and second New York month, returns taken on the same contract each day.
Margin = Zhengzhou active, without 9 % VAT, in cents, less New York with the 1 % quota duty (no freight or port costs, so read its rank, not its level).
"""
import json
from pathlib import Path
import numpy as np, pandas as pd
D = Path(__file__).resolve().parent.parent / "data"; C = "FGHJKMNQUVXZ"
md = lambda c: pd.Timestamp(int(c[3:]), C.index(c[2]) + 1, 1)


def load(p, since, months):
    x = pd.read_csv(p, parse_dates=["date"]); x = x[(x.date >= since) & x.contract.str[2].isin(list(months))]; return tuple(x.pivot(index="date", columns="contract", values=k).sort_index() for k in ("close", "volume"))


def chain(P, pick):
    ret = {c: P[c].dropna().pct_change() for c in P}; o = {}
    for d in P.index:
        c = pick(d)
        if c and pd.notna(P.at[d, c]): o[d] = (ret[c].get(d, np.nan), P.at[d, c], c)
    return pd.DataFrame(o, index=["r", "px", "c"]).T.infer_objects()


def main():
    Z, V = load(D / "china/cf_contracts.csv", "2010-07-01", "FHKNUX"); N, _ = load(D / "contracts/CT.csv", "2010-01-01", "HKNZ"); v5 = V.rolling(5, min_periods=1).mean().shift(1)
    def active(d): q = v5.loc[d].dropna(); q = q[[c for c in q.index if md(c) > d + pd.Timedelta(days=10)]]; return q.idxmax() if len(q) and q.max() > 0 else None
    nc = sorted(N, key=md); span = {c: (N[c].first_valid_index(), N[c].last_valid_index()) for c in nc}
    def second(d): q = [c for c in nc if span[c][0] is not None and span[c][0] < d <= span[c][1]]; return q[1] if len(q) > 1 else None
    z, n = chain(Z, active), chain(N, second); U = z.index.union(n.index); up = lambda s: (1 + s.astype(float).fillna(0)).cumprod().reindex(U).ffill(); zi, ni = up(z.r), up(n.r)
    fx = pd.read_csv(D / "china/usdcny.csv", parse_dates=["date"]).set_index("date").close.reindex(U.union(pd.date_range("2010-01-01", U[-1]))).ffill().reindex(U)
    m = (z.px.astype(float).reindex(U).ffill() / 1.09 / fx / 22.046 - 1.01 * n.px.astype(float).reindex(U).ffill()).dropna(); rk = 100 * m.rolling(750, min_periods=400).rank(pct=True)
    lo, hi = m.rolling(750, min_periods=400).quantile(.25), m.rolling(750, min_periods=400).quantile(.75); g = 100 * (ni.pct_change(60) - zi.pct_change(60)); f = lambda x, k=1: None if x is None or not np.isfinite(x) else round(float(x), k)
    low = zi.rolling(60).min().shift(1); zz = zi.reindex(z.index); brk = zz < low.reindex(z.index); W = m.index[::5].union(m.index[-1:]); y0 = f"{U[-1].year}-01-01" if U[-1].month > 3 else str((U[-1] - pd.Timedelta(days=365)).date()); A = U[U >= y0]
    last = z.index[-1]; o = {"built": str(pd.Timestamp.now("UTC").date()), "z_date": str(last.date()), "n_date": str(n.index[-1].date()), "contract": z.c.iloc[-1], "z": f(z.px.iloc[-1], 0), "z_d": f(100 * z.r.iloc[-1]), "z_20": f(100 * (zz.iloc[-1] / zz.iloc[-21] - 1)), "z_60": f(100 * (zz.iloc[-1] / zz.iloc[-61] - 1)), "n_contract": n.c.iloc[-1], "n": f(n.px.iloc[-1], 2),
         "n_60": f(100 * (ni.iloc[-1] / ni.iloc[-61] - 1)), "margin": f(m.iloc[-1]), "margin_20": f(m.iloc[-21]), "rank": f(rk.iloc[-1], 0), "gap60": f(g.iloc[-1]), "gap_rank": f(100 * g.rolling(750, min_periods=400).rank(pct=True).iloc[-1], 0), "new_low": bool(brk.iloc[-1]), "low60": f(z.px.iloc[-1] * low.reindex(z.index).iloc[-1] / zz.iloc[-1], 0),
         "curve": [{"c": c, "px": f(Z[c].dropna().iloc[-1], 0), "w": f(Z[c].dropna().iloc[-1] - Z[c].dropna().iloc[-6], 0)} for c in sorted(Z, key=md) if Z[c].last_valid_index() >= last - pd.Timedelta(days=5) and len(Z[c].dropna()) > 6],
         "year": {"d": [str(d.date()) for d in A], "z": [f(100 * zi[d] / zi[A[0]]) for d in A], "n": [f(100 * ni[d] / ni[A[0]]) for d in A]}, "m": {"d": [str(d.date()) for d in W], "v": [f(m[d]) for d in W], "lo": [f(lo[d]) for d in W], "hi": [f(hi[d]) for d in W]}}
    end = (last + pd.offsets.MonthBegin(1) + pd.offsets.MonthEnd(1)).normalize()   # what the same delivery month did from this date to the end of next month in past years
    def after(P, c):
        r = []
        for k in range(1, last.year - 2009):
            s = P.get(f"{c[:3]}{int(c[3:]) - k}"); s = None if s is None else s.dropna(); q = [] if s is None else [s[:t - pd.DateOffset(years=k)].iloc[-1:] for t in (last, end)]
            if len(q) == 2 and all(len(x) and (t - pd.DateOffset(years=k) - x.index[0]).days < 12 for x, t in zip(q, (last, end))): r.append(100 * (q[1].iloc[0] / q[0].iloc[0] - 1))
        return [int(sum(x > 0 for x in r)), len(r), f(np.median(r)) if r else None]
    o["sea"] = {"to": f"{end:%B}", "z": after(Z, o["contract"]), "n": after(N, o["n_contract"])}
    (D / "china/zce.json").write_text(json.dumps(o, separators=(",", ":"))); print({k: v for k, v in o.items() if not isinstance(v, dict)})


if __name__ == "__main__": main()
