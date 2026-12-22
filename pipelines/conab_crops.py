import requests, time, urllib3, pathlib
urllib3.disable_warnings()
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u):
    for i in range(6):
        try: return requests.get(u, headers=H, timeout=60, verify=False)
        except Exception as e: print("retry", i, str(e)[-60:]); time.sleep(15)
B = "https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/safra-de-cana-de-acucar/arquivos-boletins/"
p = pathlib.Path("probe_out"); p.mkdir(exist_ok=True)
for n, m in ((3, "dez"), (2, "ago")): (p / f"{n}.xlsx").write_bytes(get(f"{B}{n}o-levantamento-safra-2026-27/site_previsao_de_safra-cana-de-acucar-{m}-2026.xlsx").content)
t = get("https://portaldeinformacoes.conab.gov.br/downloads/arquivos/LevantamentoGraos.txt").content.decode("latin-1").splitlines()
(p / "cot.txt").write_text("\n".join(t[:1] + [x for x in t if "ALGOD" in x.upper()]))
(p / "cane.txt").write_bytes(get("https://portaldeinformacoes.conab.gov.br/downloads/arquivos/LevantamentoCana.txt").content)
