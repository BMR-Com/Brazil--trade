"""probe"""
import requests, re, urllib3
urllib3.disable_warnings()
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u): return requests.get(u, headers=H, timeout=120, verify=False)
B = "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/"
for f in ("LevantamentoCana.txt", "SerieHistoricaCana.txt", "LevantamentoGraos.txt"):
    r = get(B + f); t = r.content.decode("latin-1").splitlines(); print("##", f, r.status_code, len(t), r.headers.get("last-modified")); print("\n".join(t[:3] + t[-4:]))
    if "Graos" in f: print("\n".join([x for x in t if "ALGOD" in x.upper()][-6:]))
G = "https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/safra-de-cana-de-acucar"
r = get(G); print(r.status_code); L = re.findall(r'href="([^"]+)"[^>]*>\s*([^<]*)', r.text); L = [x for x in L if "levantamento" in (x[0] + x[1]).lower()]; print("\n".join(map(str, L[:12])))
for u, _ in L[:3]:
    q = get(u if u.startswith("http") else "https://www.gov.br" + u); print("->", u, q.status_code); print("\n".join(sorted({x for x in re.findall(r'href="([^"]+)"', q.text) if re.search(r"\.(xlsx?|pdf)|levantamento", x)})[:25]))
