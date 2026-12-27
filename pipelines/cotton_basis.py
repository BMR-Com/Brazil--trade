"""Cotton basis by origin from public pages (runs in the china job).
  usda  USDA ERS, Cotton and Wool Outlook tables, table 5: US cotton delivered Far East, monthly average  -> data/cotton/basis/usda_fe.csv
  port  Chinese port trade reports (m.sinotex.cn, "进口棉" articles, about weekly): dealers' offers over ICE -> data/cotton/basis/china_port.csv
Only the quoted figures are kept, not the articles. Stored rows are never dropped: a failed download adds nothing.
"""
import csv, io, re, sys, time
from datetime import date
from pathlib import Path
from urllib.parse import quote, urljoin
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cotton" / "basis"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (compatible; BMR-Com research; github.com/BMR-Com)"
PF = ["date", "origin", "crop", "grade", "where", "lo", "hi", "contract", "url"]
UF = ["month", "a_index", "memphis_eastern", "memphis_orleans_texas", "published"]
ORIGIN = {"巴西": "Brazil", "澳大利亚": "Australia", "澳": "Australia", "美": "US", "西非": "West Africa", "非洲": "West Africa", "印度": "India", "土耳其": "Turkey", "哈萨克斯坦": "Kazakhstan", "阿根廷": "Argentina", "墨西哥": "Mexico", "希腊": "Greece"}
MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def get(u):
    for i in range(3):
        try:
            r = S.get(u, timeout=60)
            if r.status_code == 200:
                return r
        except Exception as e:
            print("retry", u, repr(e)[:80])
        time.sleep(4 * (i + 1))
    return None


def load(f, key):
    return {tuple(r[k] for k in key): r for r in csv.DictReader(io.StringIO(f.read_text()))} if f.exists() else {}


def save(f, rows, fields):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(f, "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=fields, lineterminator="\n"); w.writeheader(); w.writerows(rows)


# ---------------------------------------------------------------- Chinese port reports
SPEC = re.compile(r"(?:(GM|SLM|LM|SM|M)\s*(1-\d+/\d+)|(\d1-\d)(?:/\d1-\d)?[-\s]*(3\d)(?!\d))")
VAL = r"(\d+(?:\.\d+)?)(?:-(\d+(?:\.\d+)?))?美分/磅"
CON = re.compile(r"(?:ICE|CT)[^0-9，。；)]{0,8}(2\d(?:03|05|07|10|12))")


def staple(g):
    m = re.search(r"1-(\d+)/(\d+)", g)
    return 1 + int(m[1]) / int(m[2]) if m else 0


def parse(text):
    """[(origin, crop, grade, where, lo, hi, contract)] from one article."""
    text = text.replace("（", "(").replace("）", ")").replace("；", "。")
    cons, out = CON.findall(text), []
    for s in text.split("。"):
        s = re.sub(r"\((?:对应的)?(基差[^()]*)\)", r"，\1，", s)          # a basis given in brackets counts; other brackets are only specs
        c = CON.findall(s) or cons
        s = re.sub(r"\([^()]*\)", "", s)
        start = 0
        for m in re.finditer(r"基差([^0-9，]{0,12})(" + VAL + r"(?:、" + VAL + r")*)", s):
            gap, pre = m[1], s[start:m.start()]
            vals = [(float(a), float(b or a)) for a, b in re.findall(VAL, m[2])]
            specs = [(x.start() + start, f"{x[1]} {x[2]}" if x[1] else f"{x[3]}-{x[4]}") for x in SPEC.finditer(pre)]
            bad = re.search(r"回调|[上下]调(?!至)|高于|低于|超", gap) or re.search(r"低于|高于", pre[specs[-1][0] - start if specs else 0:]) or max(v[1] for v in vals) > 25
            if specs and not bad and len(vals) in (1, len(specs)):
                rows = []
                for (pos, g), v in zip(specs, vals if len(vals) > 1 else vals * len(specs)):
                    b = s[:pos]
                    o = [x for x in re.finditer(r"(巴西|澳大利亚|澳|美|西非|非洲|印度|土耳其|哈萨克斯坦|阿根廷|墨西哥|希腊)(?:新)?棉", b)]
                    y = [x for x in re.finditer(r"(20\d\d/\d\d)年度", b)]
                    w = [x[0] for x in re.finditer(r"保税|现货|船期|船货", b)]
                    if o:
                        rows.append([ORIGIN[o[-1][1]], y[-1][1] if y and (len(o) < 2 or y[-1].start() > o[-2].start()) else "", g, "shipment" if w and w[-1].startswith("船") else "port", *v, c[-1] if c else ""])
                for i, a in enumerate(rows):                              # figures listed in the wrong order: longer staple is never cheaper
                    for b in rows[i + 1:]:
                        if a[:2] == b[:2] and a[3] == b[3] and a[2].split()[0] == b[2].split()[0] and (staple(a[2]) - staple(b[2])) * (a[5] - b[5]) < 0:
                            a[4:6], b[4:6] = b[4:6], a[4:6]
                out += rows
            start = m.end()
    seen, res = set(), []
    for r in out:
        if tuple(r[:4]) not in seen:
            seen.add(tuple(r[:4])); res.append(r)
    return res


def port(pages=1):
    f = OUT / "china_port.csv"; have = load(f, ("date", "origin", "crop", "grade", "where")); known = {r["url"] for r in have.values()}; arts = {}
    for p in range(1, pages + 1):
        r = get(f"https://m.sinotex.cn/news/?page={p}&keyword={quote('进口棉：')}")
        if r is None:
            print("::warning::port report list not reached"); break
        r.encoding = r.apparent_encoding if "charset" not in r.headers.get("content-type", "") else r.encoding
        for h, t in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r.text, re.S):
            if re.sub("<.*?>|\\s", "", t).startswith("进口棉："):
                arts.setdefault(urljoin(r.url, h))
        time.sleep(1)
    n = 0
    for u in [u for u in arts if u not in known][:200]:
        r = get(u)
        if r is None:
            continue
        r.encoding = r.apparent_encoding if "charset" not in r.headers.get("content-type", "") else r.encoding
        x = re.sub(r"\s+", " ", re.sub("<.*?>", " ", re.sub(r"<!--.*?-->|<(script|style).*?</\1>", "", r.text, flags=re.S)))
        d = re.search(r"(20\d\d)/(\d+)/(\d+) \d+:", x)
        if not d:
            continue
        day = f"{d[1]}-{int(d[2]):02d}-{int(d[3]):02d}"
        body = x[d.end():]
        for o, y, g, w, lo, hi, c in parse(body):
            have[(day, o, y, g, w)] = dict(zip(PF, [day, o, y, g, w, lo, hi, c, u])); n += 1
        time.sleep(.7)
    save(f, sorted(have.values(), key=lambda r: (r["date"], r["origin"], r["crop"], r["grade"], r["where"])), PF)
    print(f"port reports: {len(arts)} listed, {n} new quotes, {len(have)} on file")


# ---------------------------------------------------------------- USDA
def usda(old_editions=0):
    import openpyxl
    f = OUT / "usda_fe.csv"; have = load(f, ("month",)); page = get("https://www.ers.usda.gov/publications/116025")
    if page is None:
        print("::warning::USDA page not reached"); return
    rel = list(dict.fromkeys(re.findall(r'href="(/publications/\d+)"[^>]*>\s*Cotton and Wool Outlook: ', page.text)))[:1 + old_editions]
    for u in rel[::-1]:
        q = get(urljoin(page.url, u)); m = q and re.search(r'href="([^"]*tables[^"]*\.xlsx[^"]*)"', q.text); z = m and get(urljoin(q.url, m[1]))
        if not z:
            print("no table on", u); continue
        ws = openpyxl.load_workbook(io.BytesIO(z.content), data_only=True)["CottonTable5"]; rows = [list(r) for r in ws.iter_rows(values_only=True)]
        i = next(k for k, r in enumerate(rows) if str(r[0]).strip() == "Item"); g = lambda n: next(r for r in rows if str(r[0]).strip().startswith(n))
        num = lambda v: v if isinstance(v, (int, float)) else ""
        for c in range(1, 5):
            mon = MON.get(str(rows[i - 1][c])[:3])
            if mon and rows[i][c]:
                k = f"{int(rows[i][c])}-{mon:02d}"
                have[(k,)] = dict(zip(UF, [k, num(g("A Index")[c]), num(g("Memphis/Eastern")[c]), num(g("Memphis/Orleans")[c]), next((str(r[0]).split(":")[1].strip(" .") for r in rows if str(r[0]).startswith("Last update")), "")]))
    save(f, [have[k] for k in sorted(have)], UF); print("USDA:", len(have), "months, latest", max(have)[0])


if __name__ == "__main__":
    full = "all" in sys.argv
    for step, n in ((port, 5 if full or not (OUT / "china_port.csv").exists() else 1), (usda, 12 if full else 0)):
        try:
            step(n)
        except Exception as e:
            print(f"::warning::{step.__name__} failed: {e!r}"[:300])
