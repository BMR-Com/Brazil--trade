"""Monthly ICE coffee/cocoa files from ICE's public documents, dropped into inbox/ for pipelines/ice_inbox.py to sort.

  Coffee "C" certified stock aging   https://www.ice.com/publicdocs/futures_us_reports/coffee/coffee_aging_YYYYMMDD.xls
                                     (last business day of the month; a few days back tried for holidays)
  Coffee grading summary analysis    https://www.ice.com/publicdocs/futures_us_reports/coffee/Coffee_Grading_Analysis_<Month>_<YYYY>.pdf
A month already stored (data/ice_raw/latest/index.json report_date) is skipped, so running this daily costs a few requests.
Added 5 Dec 2026: these files used to arrive only by manual upload.
"""
import json, sys
from datetime import date, timedelta
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
INBOX = ROOT / "inbox"
IDX = ROOT / "data" / "ice_raw" / "latest" / "index.json"
B = "https://www.ice.com/publicdocs/futures_us_reports/coffee/"
H = {"User-Agent": "Mozilla/5.0 (BMR-Com research)"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def month_end(y, m):
    return (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))


def get(url):
    try:
        r = requests.get(url, headers=H, timeout=60)
        if r.status_code == 200 and len(r.content) > 1000:
            return r.content
    except Exception as e:
        print("  error", url, e)
    return None


def main():
    idx = json.loads(IDX.read_text()) if IDX.exists() else {}
    have_aging = (idx.get("kc_aging") or {}).get("report_date", "")[:7]
    have_grad = (idx.get("kc_grading") or {}).get("report_date", "")[:7]
    INBOX.mkdir(exist_ok=True)
    t = date.today()
    got = 0
    for k in (2, 1):                                        # the two most recent completed months, oldest first
        y, m = (t.year, t.month - k) if t.month > k else (t.year - 1, t.month - k + 12)
        ym = f"{y}-{m:02d}"
        if ym > have_aging:
            d = month_end(y, m)
            for back in range(0, 7):
                dd = d - timedelta(days=back)
                if dd.weekday() >= 5:
                    continue
                name = f"coffee_aging_{dd:%Y%m%d}.xls"
                c = get(B + name)
                if c:
                    (INBOX / name).write_bytes(c); print("aging", name); got += 1
                    break
            else:
                print("aging for", ym, "not published yet")
        if ym > have_grad:
            name = f"Coffee_Grading_Analysis_{MONTHS[m - 1]}_{y}.pdf"
            c = get(B + name)
            if c:
                (INBOX / name).write_bytes(c); print("grading", name); got += 1
            else:
                print("grading for", ym, "not published yet")
    print("files dropped:", got)


if __name__ == "__main__":
    sys.exit(main())
