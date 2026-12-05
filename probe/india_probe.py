import re, json, requests, time
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36", "X-Requested-With": "XMLHttpRequest"}
out = {}
s = requests.Session(); s.headers.update(H)
def get(u, **k):
    try:
        r = s.get(u, timeout=40, **k); return r.status_code, r.text
    except Exception as e:
        return None, repr(e)
c, home = get("https://www.caionline.in/")
out["home_status"] = c
links = sorted(set(re.findall(r'href="(https?://www\.caionline\.in/[^"#]+)"', home or "")))
out["links"] = links
out["arrival_links"] = [l for l in links if re.search(r'arriv|daily|market|news|trade|report', l, re.I)]
js = sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', home or "")))
out["js"] = js
eps = set()
for l in out["arrival_links"][:40]:
    c2, t = get(l); time.sleep(0.5)
    out.setdefault("pages", {})[l] = {"status": c2, "len": len(t or ""), "arriv_snips": re.findall(r'.{0,120}[Aa]rriv.{0,160}', t or "")[:6]}
    eps |= set(re.findall(r'''(?:url|action|href)\s*[:=]\s*["']([^"']*(?:arriv|daily)[^"']*)["']''', t or "", re.I))
for j in js:
    u = j if j.startswith("http") else "https://www.caionline.in/" + j.lstrip("/")
    c3, t = get(u)
    eps |= set(re.findall(r'''["']([^"'\s]*(?:arriv|daily-?arr)[^"'\s]*)["']''', t or "", re.I))
out["endpoint_candidates"] = sorted(eps)
# trade season ids
for sid in (37, 38, 39):
    try:
        r = s.post("https://www.caionline.in/raw/cotton/import/data", files={"season": (None, str(sid)), "unit": (None, "0"), "variety": (None, "5201")}, headers={"Referer": "https://www.caionline.in/raw/cotton/import"}, timeout=60)
        j = r.json(); months = sorted({f"{x['year_name']}-{int(x['month_id']):02d}" for lst in (j.get('data') or {}).values() for x in lst})
        out[f"trade_season_{sid}"] = {"n": len(months), "last": months[-6:], "keys": list(j.keys())[:10]}
    except Exception as e:
        out[f"trade_season_{sid}"] = repr(e)[:200]
# data.gov.in catalogue search for arrivals datasets
KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
for q in ("arrival", "cotton arrival", "kapas"):
    try:
        r = requests.get("https://api.data.gov.in/lists", params={"format": "json", "api-key": KEY, "filters[title]": q, "limit": 20}, timeout=60)
        out[f"dgi_{q}"] = [(x.get("index_name"), x.get("title")) for x in (r.json().get("records") or [])][:20]
    except Exception as e:
        out[f"dgi_{q}"] = repr(e)[:200]
for rid in ("9ef84268-d588-465a-a308-a864a43d0070", "35985678-0d79-46b4-9ed6-6f13308a1d24"):
    try:
        r = requests.get(f"https://api.data.gov.in/resource/{rid}", params={"format": "json", "api-key": KEY, "filters[commodity]": "Cotton", "limit": 3}, timeout=60)
        j = r.json(); out[f"res_{rid}"] = {"fields": [f.get("id") for f in j.get("field", [])], "sample": (j.get("records") or [])[:2], "total": j.get("total")}
    except Exception as e:
        out[f"res_{rid}"] = repr(e)[:200]
c, t = get("https://agmarknet.gov.in/"); out["agmarknet"] = c
c, t = get("https://cotcorp.org.in/"); out["cotcorp"] = c; out["cotcorp_arriv"] = re.findall(r'.{0,100}[Aa]rriv.{0,140}', t or "")[:8]
json.dump(out, open("probe/india_probe_out.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k not in ("links", "pages")}, indent=1)[:6000])
