import requests, io, urllib3, pandas as pd
urllib3.disable_warnings()
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u): return requests.get(u, headers=H, timeout=120, verify=False)
G = "https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/safra-de-cana-de-acucar/arquivos-boletins/3o-levantamento-safra-2026-27/site_previsao_de_safra-cana-de-acucar-dez-2026.xlsx"
b = pd.read_excel(io.BytesIO(get(G).content), sheet_name=None, header=None)
for n, d in b.items():
    print("@@", n, d.shape)
    for i, r in d.iterrows():
        l = str(r[0]).strip()
        if i < 9 or l.upper() in ("SP", "NORTE", "NORDESTE", "CENTRO-OESTE", "SUDESTE", "SUL", "BRASIL", "CENTRO-SUL", "NORTE/NORDESTE"): print(i, [x if isinstance(x, str) else (None if x != x else round(float(x), 1)) for x in r.tolist()] if all(isinstance(x, (int, float, str)) for x in r) else r.tolist())
t = get("https://portaldeinformacoes.conab.gov.br/downloads/arquivos/LevantamentoGraos.txt").content.decode("latin-1").splitlines()
print("\n".join([x for x in t if "ALGOD" in x.upper() and "MT;" in x and x.startswith("2026")]))
