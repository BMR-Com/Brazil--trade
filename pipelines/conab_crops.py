"""Conab surveys for Brazil's cane (area, cane, sugar content, sugar, ethanol) and cotton lint, every survey kept.

- Open-data files (all surveys since 2017/18): LevantamentoCana.txt, LevantamentoGraos.txt.
- Cane: the open file can lag the release by days, so the newest survey's own table (xlsx) is read from Conab's page.
Writes data/brazil/conab_crops.json. Conab's sites drop connections at times, so every request retries, and a failed
source leaves the stored surveys as they were.
"""
import io, json, re, sys, time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
import urllib3

urllib3.disable_warnings()
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "brazil" / "conab_crops.json"
OPEN = "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/"
CANE = "https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/safra-de-cana-de-acucar"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
NNE = {"AC", "AM", "AP", "PA", "RO", "RR", "TO", "AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"}
FIRST_KEPT = "2022/23"


def get(u):
    for i in range(6):
        try:
            r = requests.get(u, headers=H, timeout=90, verify=False)
            if r.status_code == 200:
                return r
            print("HTTP", r.status_code, u[-80:])
        except Exception as e:
            print("retry", i + 1, str(e)[-70:])
        time.sleep(15)
    raise RuntimeError("no answer: " + u)


def frame(raw):
    d = pd.read_csv(io.StringIO(raw.decode("latin-1")), sep=";", on_bad_lines="skip", dtype=str)
    d.columns = [c.strip() for c in d.columns]
    d = d.apply(lambda s: s.str.strip())
    for c in [c for c in d.columns if c.startswith(("area", "prod")) and c != "produto"]:
        d[c] = pd.to_numeric(d[c].str.replace(",", "."), errors="coerce").fillna(0)
    d["n"] = pd.to_numeric(d.id_levantamento, errors="coerce").astype(int)
    return d[d.ano_agricola >= FIRST_KEPT]


def row(area, cane, atr, sugar, eth):
    return {"area_kha": round(area, 1), "cane_kt": round(cane, 1), "atr": round(atr, 1), "sugar_kt": round(sugar, 1), "cane_ethanol_ml": round(eth, 0)}


def cane_open(J):
    d = frame(get(OPEN + "LevantamentoCana.txt").content)
    for (s, n), g in d.groupby(["ano_agricola", "n"]):
        k = f"{s}-{n}"
        if J["cane"].get(k, {}).get("from") == "table":
            continue
        out = {"season": s, "survey": int(n), "from": "open"}
        for name, q in (("brazil", g), ("cs", g[~g.uf.isin(NNE)])):
            c = q.producao_mil_t.sum()
            out[name] = row(q.area_plantada_mil_ha.sum(), c, (q.produtcao_atr_kg_t * q.producao_mil_t).sum() / c if c else 0, q.producao_acucar_mil_t.sum(), q.producao_etanol_total_mil_l.sum() / 1000)
        J["cane"][k] = {**J["cane"].get(k, {}), **out}


def cane_table(J):
    links = re.findall(r'href="([^"]+)"[^>]*>\s*(\d)º Levantamento - Safra (\d{4}/\d{2})', get(CANE).text)
    u, n, s = links[0]
    k = f"{s}-{n}"
    if J["cane"].get(k, {}).get("from") == "table":
        return print("cane: newest survey", k, "already read")
    page = u if u.startswith("http") else "https://www.gov.br" + u
    html = get(page).text
    x = next(a for a in re.findall(r'href="([^"]+\.xlsx?)"', html))
    x = x if x.startswith("http") else "https://www.gov.br" + x
    J["cane"][k] = {"season": s, "survey": int(n), "from": "table", "url": page, "released": released(html) or date.today().isoformat(), **parse_table(get(x).content)}


def released(html):
    m = re.search(r"[Pp]ublicado em\D{0,80}(\d{2})/(\d{2})/(\d{4})", html)
    return f"{m[3]}-{m[2]}-{m[1]}" if m else None


def parse_table(raw):
    b = pd.read_excel(io.BytesIO(raw), sheet_name=None, header=None)
    sh = lambda *w: next(d for n, d in b.items() if all(t in n.lower() for t in w))
    P, A, S, E = sh("área", "produtividade"), sh("atr"), sh("açúcar"), next(d for n, d in b.items() if n.strip().lower() == "produção de etanol")
    at = lambda d, lab: d[d[0].astype(str).str.strip().str.upper() == lab].iloc[0]
    out = {}
    for name, lab in (("brazil", "BRASIL"), ("cs", "CENTRO-SUL")):
        p, a, q, e = at(P, lab), at(A, lab), at(S, lab), at(E, lab)
        out[name] = row(p[2], p[8], a[2], q[3], e[3] / 1000)
        out[name]["last_season"] = row(p[1], p[7], a[1], q[1], e[1] / 1000)
    assert 400e3 < out["brazil"]["cane_kt"] < 900e3 and 25e3 < out["brazil"]["sugar_kt"] < 60e3, "table layout changed"
    return out


def cotton(J):
    d = frame(get(OPEN + "LevantamentoGraos.txt").content)
    d = d[d["produto"] == "ALGODAO EM PLUMA"]
    for (s, n), g in d.groupby(["ano_agricola", "n"]):
        k = f"{s}-{n}"
        J["cotton"][k] = {"season": s, "survey": int(n), "area_kha": round(g.area_plantada_mil_ha.sum(), 1), "lint_kt": round(g.producao_mil_t.sum(), 1),
                          "mt_kt": round(g[g.uf == "MT"].producao_mil_t.sum(), 1), "ba_kt": round(g[g.uf == "BA"].producao_mil_t.sum(), 1),
                          "seen": J["cotton"].get(k, {}).get("seen", date.today().isoformat())}


def main():
    J = json.loads(OUT.read_text()) if OUT.exists() else {"cane": {}, "cotton": {}}
    bad = 0
    for f in (cane_open, cane_table, cotton):
        try:
            f(J)
        except Exception as e:
            bad += 1; print(f"::warning::conab {f.__name__}: {str(e)[:160]}")
    key = lambda k: (k.split("-")[0], int(k.split("-")[1]))
    for c in ("cane", "cotton"):
        J[c] = dict(sorted(J[c].items(), key=lambda kv: key(kv[0])))
    J["checked"] = date.today().isoformat()
    OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text(json.dumps(J, ensure_ascii=False, indent=0))
    for c in ("cane", "cotton"):
        if J[c]: print(c, "latest", list(J[c])[-1], list(J[c].values())[-1])
    return 1 if bad == 3 else 0


if __name__ == "__main__":
    sys.exit(main())
