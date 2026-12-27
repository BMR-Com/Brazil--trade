"""Zhengzhou cotton (CF), every listed contract, daily settlement and volume, from TradingView -> data/china/cf_contracts.csv
Expired contracts are kept and not fetched again. A bar for a session still forming (dated after the Beijing trade date) is dropped.
"""
import sys, time
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from china_prices import zce_date  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "china" / "cf_contracts.csv"
M = dict(zip("FHKNUX", (1, 3, 5, 7, 9, 11)))


def main():
    from tvDatafeed import TvDatafeed, Interval
    tv = TvDatafeed(); bj = pd.Timestamp.now("UTC").tz_localize(None) + pd.Timedelta(hours=8); last = (bj if bj.hour >= 16 else bj - pd.Timedelta(days=1)).normalize()
    have = pd.read_csv(OUT) if OUT.exists() else pd.DataFrame(columns=["contract", "date", "close", "volume"]); n = have.groupby("contract").size().to_dict(); F = [have]; miss = []
    for y in range(2011, bj.year + 2):
        for m, k in M.items():
            c = f"CF{m}{y}"; d0 = pd.Timestamp(y, k, 1)
            if (y == 2011 and k < 7) or (c in n and d0 < bj - pd.Timedelta(days=45)) or d0 > bj + pd.Timedelta(days=370): continue
            d = None
            for i in range(3):
                try:
                    d = tv.get_hist(symbol=c, exchange="ZCE", interval=Interval.in_daily, n_bars=40 if n.get(c, 0) > 60 else 600)
                    if d is not None and len(d): break
                except Exception as e: print(c, "err", str(e)[:80])
                time.sleep(1.5 + 2 * i)
            if d is None or not len(d): miss.append(c); continue
            x = pd.DataFrame({"contract": c, "date": zce_date(d.index), "close": d.close.values, "volume": d.volume.values}); x = x[x.date <= last]; x["date"] = x.date.dt.strftime("%Y-%m-%d"); F.append(x); time.sleep(.5)
    a = pd.concat(F).drop_duplicates(["contract", "date"], keep="last").sort_values(["contract", "date"]); a.to_csv(OUT, index=False)
    print("CF", a.contract.nunique(), "contracts", len(a), "rows", a.date.min(), "to", a.date.max(), "| no data:", len(miss))
    p = OUT.parent / "usdcny.csv"; old = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["date", "close"])      # long history for the import margin
    d = tv.get_hist(symbol="USDCNY", exchange="FX_IDC", interval=Interval.in_daily, n_bars=40 if len(old) > 3500 else 5000)
    if d is not None and len(d): x = pd.DataFrame({"date": pd.DatetimeIndex(d.index).strftime("%Y-%m-%d"), "close": d.close.values}); pd.concat([old, x]).drop_duplicates("date", keep="last").sort_values("date").to_csv(p, index=False)
    return a.date.max() < (last - pd.Timedelta(days=12)).strftime("%Y-%m-%d")


if __name__ == "__main__": sys.exit(main())
