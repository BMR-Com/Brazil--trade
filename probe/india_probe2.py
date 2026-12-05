import re, json, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
s = requests.Session(); s.headers.update(H)
out = {}
for name in ("daily-arrivals", "monthly-arrivals", "spot-rates"):
    r = s.get(f"https://www.caionline.in/details/cai/{name}", timeout=60)
    t = r.text
    open(f"probe/{name}.html", "w").write(t)
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", t, re.S)
    inline = [x for x in scripts if ("ajax" in x or "url" in x or "fetch" in x) and len(x) < 20000]
    forms = re.findall(r"<form.*?</form>", t, re.S)
    sel = re.findall(r"<select[^>]*name=\"([^\"]+)\"[^>]*>(.*?)</select>", t, re.S)
    out[name] = {"status": r.status_code, "inline": inline[:6], "forms": [f[:1500] for f in forms[:3]],
                 "selects": {n: re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', o)[:60] for n, o in sel},
                 "tables": [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", x))[:3000] for x in re.findall(r"<table.*?</table>", t, re.S)[:3]]}
json.dump(out, open("probe/india_probe2_out.json", "w"), indent=1)
print(json.dumps(out, indent=1)[:8000])
