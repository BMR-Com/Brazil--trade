"""One-off/occasional: long production history for Brazil coffee.
- USDA PSD coffee (all countries, arabica/robusta split) -> data/coffee/hist/psd_coffee.csv
- Conab historical series page links (café) -> data/coffee/hist/conab_series/ (whatever xls/xlsx/ods files the page lists)
"""
import io, re, sys, zipfile, pathlib, requests, urllib3
urllib3.disable_warnings()
OUT = pathlib.Path("data/coffee/hist"); OUT.mkdir(parents=True, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (BMR-Com research)"}
ok = True
try:
    r = requests.get("https://apps.fas.usda.gov/psdonline/downloads/psd_coffee_csv.zip", headers=H, timeout=120)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
    (OUT / "psd_coffee.csv").write_bytes(z.read(name)); print("psd ok", name)
except Exception as e:
    ok = False; print("psd failed", e)
pages = ["https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/series-historicas",
         "https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/series-historicas/cafe",
         "https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/safra-de-cafe"]
seen = set(); d = OUT / "conab_series"; d.mkdir(exist_ok=True)
for p in pages:
    try:
        html = requests.get(p, headers=H, timeout=60, verify=False).text
    except Exception as e:
        print("conab page failed", p, e); continue
    links = set(re.findall(r'href="([^"]+)"', html))
    for l in links:
        if not l.startswith("http"): l = "https://www.gov.br" + l
        if l.endswith("/view"): l = l[:-5]
        if "facebook" in l or "/reg/" in l: continue
        low = l.lower()
        if ("caf" in low and ("serie" in low or "hist" in low)) or (low.endswith((".xls", ".xlsx", ".ods")) and "caf" in low and "hist" in low):
            print("link", l)
            if low.endswith((".xls", ".xlsx", ".ods")) and l not in seen:
                seen.add(l)
                try:
                    b = requests.get(l, headers=H, timeout=120, verify=False).content
                    (d / l.split("/")[-1]).write_bytes(b); print("saved", l)
                except Exception as e:
                    print("dl failed", l, e)
            elif "series-historicas" in low and l not in pages and len(pages) < 8:
                pages.append(l)
sys.exit(0 if ok else 1)
