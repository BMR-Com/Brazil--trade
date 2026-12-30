"""India cotton season-to-date arrivals, all-India, from public trade reports (CAI stopped its arrivals table in October 2025).

Reads CAI's daily news sentences already stored by india_cai_news.py and the public WordPress search of trade news sites
(robots.txt checked first). Keeps numbers, date, source name and URL only, in data/india/arrivals_news.csv.
A figure is taken only when one sentence gives all-India arrivals in lakh bales with an as-of date in the current season.
"""
import csv, html, json, re, sys, time, urllib.robotparser
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import requests

D = Path(__file__).resolve().parent.parent / "data" / "india"
OUT, STATUS, CAI = D / "arrivals_news.csv", D / "arrivals_news_status.json", D / "raw" / "cai_news.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; BMR-Com research desk; github.com/BMR-Com)"}
FIELDS = ["season", "date", "lakh", "ly_lakh", "weekly_lakh", "daily_lo", "daily_hi", "source", "url", "found"]
SITES = ["technicaltextiles.in", "www.textilesresources.com", "textilevaluechain.in"]
MON = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}
MR = "(" + "|".join(MON) + ")"
N = r"(?<![\d.,])(\d{1,3}(?:\.\d{1,2})?)"
LB = N + r"\s*lakh\)?\s*(?:cotton\s+)?bales"


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)</(p|li|h\d|tr|div)>", ". ", s or "")))).strip()


def season_of(d):
    y = d.year if d.month >= 10 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"


def day(t, ref):
    m = re.search(r"(?:until|till|by|as of|as on|up ?to|through)\s+(?:" + MR + r"\s+(\d{1,2})|(\d{1,2})(?:st|nd|rd|th)?\s+" + MR + r")", t, re.I)
    if not m:
        return None
    mo, dd = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
    mo = MON[mo.lower()]
    try:
        d = date(ref.year if mo <= ref.month else ref.year - 1, mo, int(dd))
    except ValueError:
        return None
    return d if 0 <= (ref - d).days <= 45 else None


def parse(text, ref):
    """One row (or None) from a report published on ref."""
    row = None
    for s in re.split(r"(?<=[a-z)%\d][.!?])\s+(?=[A-Z])", text):
        if not re.search(r"arriv", s, re.I) or re.search(r"pakistan|pcga|punjab|sindh", s, re.I):
            continue
        d, v = day(s, ref), re.findall(LB, s, re.I)
        if row is None and d and v and re.search(r"cumulative|across the country|all.india|total arrivals|season so far|nationwide", s, re.I):
            row = {"season": season_of(d), "date": str(d), "lakh": float(v[0])}
            if len(v) > 1 and re.search(r"last year|year ago|year.earlier|previous season|last season", s, re.I):
                row["ly_lakh"] = float(v[1])
    if row:
        m = re.search(r"weekly arrivals[^.]{0,60}?" + LB, text, re.I)
        if m:
            row["weekly_lakh"] = float(m.group(1))
        m = re.search(r"daily arrivals[^.]{0,60}?" + N + r"\s*(?:[-–—]|to)\s*(\d(?:\.\d{1,2})?)\s*lakh\s*bales", text, re.I)
        if m:
            row["daily_lo"], row["daily_hi"] = float(m.group(1)), float(m.group(2))
    return row


def fits(row, have):
    """Season-to-date can only rise, by no more than 3 lakh bales a day, and stays under 400."""
    d, v = date.fromisoformat(row["date"]), row["lakh"]
    if not 1 <= v <= 400:
        return False
    for h in have:
        if h["season"] != row["season"] or not h["lakh"]:
            continue
        hd, hv = date.fromisoformat(h["date"]), float(h["lakh"])
        gap = (d - hd).days
        if (gap >= 0 and not hv <= v <= hv + 3 * max(gap, 1)) or (gap < 0 and not v <= hv <= v + 3 * -gap):
            return False
    return True


def main():
    have = list(csv.DictReader(OUT.open())) if OUT.exists() else []
    keys, today, log, found = {(r["season"], r["date"]) for r in have}, date.today(), {}, []
    if CAI.exists():
        J = json.loads(CAI.read_text())
        for k in sorted((k for k in J if J[k].get("arrivals")), key=int)[-40:]:
            # the stored page date is the site's own banner date, so the as-of date in the sentence is read against today
            r = parse(" ".join(x if x.endswith(".") else x + "." for x in J[k]["arrivals"]), today)
            if r:
                found.append({**r, "source": "CAI daily news", "url": f"https://www.caionline.in/news/{k}"})
    since = (today - timedelta(days=30)).isoformat() + "T00:00:00"
    for site in SITES:
        api = f"https://{site}/wp-json/wp/v2/posts"
        try:
            rp = urllib.robotparser.RobotFileParser()
            rb = requests.get(f"https://{site}/robots.txt", headers=UA, timeout=25)
            rp.parse(rb.text.splitlines() if rb.status_code == 200 else [])
            if not rp.can_fetch(UA["User-Agent"], api):
                log[site] = "robots.txt disallows"; continue
            r = requests.get(api, params={"search": "cotton arrivals", "after": since, "per_page": 20, "_fields": "date,link,content"}, headers=UA, timeout=40)
            log[site] = r.status_code
            for p in (r.json() if r.status_code == 200 else []):
                x = parse(clean(p["content"]["rendered"]), date.fromisoformat(p["date"][:10]))
                if x:
                    found.append({**x, "source": "trade estimate via " + site.replace("www.", ""), "url": p["link"]})
        except Exception as e:
            log[site] = type(e).__name__
        time.sleep(1)
    new = 0
    for x in sorted(found, key=lambda r: r["date"]):
        if (x["season"], x["date"]) in keys or not fits(x, have):
            continue
        have.append({f: x.get(f, "") for f in FIELDS} | {"found": str(today)}); keys.add((x["season"], x["date"])); new += 1
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(sorted(have, key=lambda r: r["date"]))
    STATUS.write_text(json.dumps({"run": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "sites": log, "read": len(found), "added": new,
                                  "latest": max((r["date"] for r in have), default=None)}, indent=1))
    print(STATUS.read_text())


if __name__ == "__main__":
    sys.exit(main())
