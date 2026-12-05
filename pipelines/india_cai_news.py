"""CAI daily news (caionline.in/news/<id>): keeps each item's date, title and every sentence that mentions arrivals,
so the model can read daily and season-to-date arrivals for seasons where CAI's arrivals table is empty.
Writes data/india/raw/cai_news.json {id: {date, title, arrivals: [sentences]}}. New ids only; backfills NEWS_MAX per run."""
import json, os, re, time
from pathlib import Path
import requests

F = Path(__file__).resolve().parent.parent / "data" / "india" / "raw" / "cai_news.json"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
MAX = int(os.getenv("NEWS_MAX", "300")); FLOOR = int(os.getenv("NEWS_FLOOR", "1")); SECS = int(os.getenv("NEWS_SECS", "1200"))


def text(html):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S)
    t = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;", " ", t); t = re.sub(r"&amp;", "&", t)
    return re.sub(r"[ \t\r]+", " ", t)


def item(i):
    r = requests.get(f"https://www.caionline.in/news/{i}", headers=H, timeout=40)
    if r.status_code != 200:
        return None
    t = text(r.text)
    m = re.search(r"(\d{1,2}(?:st|nd|rd|th)?\s+[A-Z][a-z]{2,8},?\s+\d{4}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}|[A-Z][a-z]{2,8}\s+\d{1,2},\s+\d{4})", t)
    title = (re.search(r"<title>(.*?)</title>", r.text, re.S) or [None, ""])[1].strip()
    h = re.findall(r"<h[1-4][^>]*>(.*?)</h[1-4]>", r.text, re.S)
    body = t[t.find(h[-1]) if h and h[-1] in t else 0:]
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", t) if re.search(r"arriv", s, re.I) and re.search(r"\d", s) and len(s) < 600]
    sents = [s for s in sents if not re.search(r"Daily Arrivals|Monthly Arrival", s)]
    return {"date": m.group(1) if m else None, "title": re.sub(r"\s+", " ", title)[:200], "head": [re.sub(r"<[^>]+>|\s+", " ", x).strip()[:200] for x in h[:4]], "arrivals": sents[:12]}


def main():
    d = json.loads(F.read_text()) if F.exists() else {}
    r = requests.get("https://www.caionline.in/news/more", headers=H, timeout=40)
    ids = [int(x) for x in re.findall(r"caionline\.in/news/(\d+)", r.text)]
    top = max(ids + [int(k) for k in d] + [0])
    t0 = time.time(); n = 0
    todo = [i for i in range(top, FLOOR - 1, -1) if str(i) not in d or i > top - 5]
    for i in todo[:MAX]:
        if time.time() - t0 > SECS:
            break
        try:
            it = item(i)
        except Exception as e:
            print(i, repr(e)[:80]); time.sleep(2); continue
        d[str(i)] = it or {"missing": True}
        n += 1; time.sleep(0.4)
    F.parent.mkdir(parents=True, exist_ok=True)
    F.write_text(json.dumps(d, indent=0, ensure_ascii=False))
    got = [k for k, v in d.items() if v.get("arrivals")]
    print(f"cai news: top id {top}, {n} fetched, {len(d)} stored, {len(got)} with arrivals, lowest {min(map(int, d)) if d else None}")


if __name__ == "__main__":
    main()
