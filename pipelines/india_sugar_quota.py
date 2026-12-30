"""India domestic sugar sale-quota collector (ChiniMandi public news).

Searches ChiniMandi's public WordPress API for sugar-quota reports, reads the headline figure ("XX LMT sugar quota
for <Month> <Year>", fortnight releases) and, from the "state-wise monthly sugar quota" posts, the state split.
Stores only numbers, dates and the source URL in data/sugar/india_quota_auto.csv (no article text). Every URL is
checked against robots.txt first. Writes data/sugar/india_quota_status.json. Manual rows in
data/sugar/manual/india_quota_history.csv take precedence in the model.
"""
import csv, html, json, re, sys, time
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/sugar/india_quota_auto.csv"
STATUS = ROOT / "data/sugar/india_quota_status.json"
API = "https://www.chinimandi.com/wp-json/wp/v2/posts"
UA = {"User-Agent": "Mozilla/5.0 (compatible; BMR-Com research desk; github.com/BMR-Com)"}
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}
FIELDS = ["month", "quota_lmt", "first_half", "second_half", "extra", "announced", "mh", "up", "ka", "gj", "tn", "other", "source", "url", "note"]
STATE_KEYS = {"maharashtra": "mh", "uttar pradesh": "up", "karnataka": "ka", "gujarat": "gj", "tamil nadu": "tn", "tamilnadu": "tn"}
NUM = r"(\d+(?:\.\d+)?)"


def robots():
    try:
        rp = urllib.robotparser.RobotFileParser()
        r = requests.get("https://www.chinimandi.com/robots.txt", headers=UA, timeout=30)
        rp.parse(r.text.splitlines())
        return rp
    except Exception:
        return None


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def month_of(text):
    m = re.search(r"(january|february|march|april|may|june|july|august|september|october|november|december)[\s,]+(20\d\d)", text, re.I)
    return f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}" if m else None


def parse(post):
    """Return a partial row dict or None."""
    title = clean(post["title"]["rendered"])
    tl = title.lower()
    if "quota" not in tl or "sugar" not in tl or any(w in tl for w in ("export", "import", "ethanol", "trq")):
        return None
    ex = re.search(r"additional\s+" + NUM + r"\s*(?:lmt|lakh)", tl)      # "Centre allots additional 1 LMT December sugar quota ..."
    if ex:
        nm = re.search("|".join(MONTHS), tl)
        y, mo = int(post["date"][:4]), int(post["date"][5:7])
        k = MONTHS[nm.group(0)] if nm else mo
        return {"month": f"{y + (k < mo - 6)}-{k:02d}", "extra": ex.group(1), "announced": post["date"][:10], "source": "ChiniMandi", "url": post["link"]}
    mon = month_of(title)
    if not mon:
        return None
    row = {"month": mon, "announced": post["date"][:10], "source": "ChiniMandi", "url": post["link"]}
    uy = re.findall(r"(20\d\d)", post["link"])
    if uy and mon[:4] not in uy:
        return None
    q = re.search(NUM + r"\s*(?:lmt|lakh (?:metric )?tonnes?|lakh mt|lakh tons?)", tl)
    fort = re.search(r"(first|second|1st|2nd)\s+(?:half|fortnight|tranche)", tl)
    body = clean(post.get("content", {}).get("rendered", ""))
    if fort and q:
        row["first_half" if fort.group(1) in ("first", "1st") else "second_half"] = q.group(1)
    elif q:
        row["quota_lmt"] = q.group(1)
    # state-wise tables / sentences: "Maharashtra ... 8.66 LMT" or tonnes figures
    if "state" in tl and "fortnight" not in tl:      # half-month tables are not comparable with monthly ones
        for name, key in STATE_KEYS.items():
            m = re.search(name + r"[^0-9]{0,40}?(\d[\d,]*(?:\.\d+)?)", body, re.I)      # Indian commas: 8,66,368 tonnes
            if m:
                v = float(m.group(1).replace(",", ""))
                if 20 < v <= 1000:      # neither lakh tonnes nor tonnes: a mill count or a date
                    continue
                if v > 1000:  # tonnes
                    v = v / 1e5
                if key in ("mh", "up", "ka") and v < .5:
                    continue      # misread
                row[key] = f"{v:.2f}"
        row.pop("quota_lmt", None)   # state tables: headline total comes from the main report, not the table
        name = next(k for k, i in MONTHS.items() if i == int(mon[5:]))
        t = re.search(NUM + r"\s*(?:lakh metric tonnes?(?: \(lmt\))?|lmt)\s+(?:monthly |domestic )*sugar quota for " + name + " " + mon[:4], body, re.I)
        if t and not fort:
            row["quota_lmt"] = t.group(1)
    if not any(k in row for k in ("quota_lmt", "first_half", "second_half", "mh")):
        return None
    return row


def main(pages=3):
    rp = robots()
    if rp is not None and not rp.can_fetch(UA["User-Agent"], API):
        STATUS.write_text(json.dumps({"run": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "error": "robots.txt disallows the API"}, indent=1))
        return 0
    old = {}
    if OUT.exists():
        for r in csv.DictReader(OUT.open()):
            old[r["month"]] = r
    first_run = not old
    found, http = [], {}
    for term in ("sugar quota", "monthly sugar quota", "fortnight sugar quota"):
        for page in range(1, (12 if first_run else pages) + 1):
            try:
                r = requests.get(API, params={"search": term, "per_page": 50, "page": page, "_fields": "date,link,title,content"}, headers=UA, timeout=40)
            except Exception as e:
                http["err"] = http.get("err", 0) + 1
                break
            http[str(r.status_code)] = http.get(str(r.status_code), 0) + 1
            if r.status_code != 200:
                break
            posts = r.json()
            if not posts:
                break
            for p in posts:
                x = parse(p)
                if x:
                    found.append(x)
            time.sleep(1.5)
    # merge: per month combine pieces; fortnights sum into the month when no monthly figure
    merged = {k: dict(v) for k, v in old.items()}
    for x in sorted(found, key=lambda r: r["announced"]):
        m = merged.setdefault(x["month"], {f: "" for f in FIELDS} | {"month": x["month"]})
        for k, v in x.items():
            if k in ("first_half", "second_half", *STATE_KEYS.values()) or not m.get(k):
                m[k] = v
        if not m.get("announced") or x["announced"] < m["announced"]:
            m["announced"] = x["announced"]
    for m in merged.values():
        if m.get("first_half") and m.get("second_half") and not m.get("quota_lmt"):
            m["quota_lmt"] = f"{float(m['first_half']) + float(m['second_half']):.2f}"
            m["note"] = "Fortnightly releases summed"
    rows = [merged[k] for k in sorted(merged)]
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    STATUS.write_text(json.dumps({"run": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "http": http, "posts_matched": len(found),
                                  "months": len(rows), "latest": rows[-1]["month"] if rows else None, "robots_txt": "read" if rp else "not read"}, indent=1))
    print(json.dumps({"matched": len(found), "months": len(rows), "http": http}))
    return 1 if http and all(k not in ("200",) for k in http) else 0


if __name__ == "__main__":
    sys.exit(main())
