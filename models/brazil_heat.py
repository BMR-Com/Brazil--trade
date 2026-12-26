"""Brazil heat and dryness: what this season's hot, dry spells mean for coffee, sugar, cotton and cocoa (weather tabs, front page).

Inputs: weather/data (daily ERA5 since 1991 and the forecast), Conab coffee yields by region, FAOSTAT cane yields.
Output: data/weather/brazil_heat.json. Active December to February; outside that the last file stays and the pages hide it.
"""
import itertools, json, unicodedata
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd
import heat_core as C

ROOT = Path(__file__).resolve().parent.parent
nf = lambda s: unicodedata.normalize("NFC", s)
# region: (market, crop, [towns], rows of the Conab yield sheet)
R = {"Sul de Minas": ("KC", "arabica", ["VarginhaMG", "TrêsPontasMG", "MachadoMG", "GuaxupéMG"], "Sul e Centro"), "Cerrado Mineiro": ("KC", "arabica", ["PatrocínioMG", "AraguariMG", "CarmodoParanaíbaMG"], "Tri"),
     "Zona da Mata": ("KC", "arabica", ["ManhuaçuMG", "ViçosaMG"], "Zona"), "Alta Mogiana": ("KC", "arabica", ["FrancaSP"], "SP"),
     "Espírito Santo": ("KC", "conilon", ["LinharesES", "NovaVenéciaES"], "ES"), "Rondônia": ("KC", "conilon", ["CacoalRO"], "RO"),
     "São Paulo": ("SB", "cane", ["RibeirãoPretoSP", "PiracicabaSP"], None), "Triângulo Mineiro": ("SB", "cane", ["UberabaMG"], None), "Goiás": ("SB", "cane", ["RioVerdeGO"], None),
     "Mato Grosso do Sul and Paraná": ("SB", "cane", ["DouradosMS", "MaringáPR"], None),
     "Mato Grosso": ("CT", "cotton", ["SapezalMT", "SorrisoMT", "PrimaveradoLesteMT"], None), "Western Bahia": ("CT", "cotton", ["LuísEduardoMagalhãesBA"], None),
     "Southern Bahia": ("CC", "cocoa", ["IlhéusBA"], None), "Pará": ("CC", "cocoa", ["MedicilândiaPA"], None)}
CANE = {"RibeirãoPretoSP": .35, "PiracicabaSP": .2, "UberabaMG": .13, "RioVerdeGO": .13, "DouradosMS": .09, "MaringáPR": .1}
END = (3, 31)


def coffee_sheet(kind, sheet):
    d = pd.read_excel(ROOT / f"data/coffee/hist/conab_series/cafe{kind}seriehist.xls", sheet_name=sheet, header=None)
    h = d.index[d[0].astype(str).str.contains("UNIDADE")][0]; yr = [int(float(str(c).strip()[:4])) if str(c).strip()[:4].isdigit() else None for c in d.loc[h]]
    x = d.loc[h + 1:].set_index(0); x.columns = yr[1:]; x = x.loc[:, [c is not None for c in x.columns]].apply(pd.to_numeric, errors="coerce").replace(0, np.nan)
    x.index = x.index.astype(str).str.strip(); return x[~x.index.duplicated()]


def words(o, end):
    """The plain-language read, one line a market."""
    E, by = o["effect"], {}
    for r in o["areas"]: by.setdefault(r["crop"], []).append(r)
    day = lambda d: f"{int(d[8:10])} {C.MO[int(d[5:7]) - 1]}"; a, c, k = E["arabica"], E["conilon"], E["cane"]
    top = [r for r in o["areas"] if r["rank"] == 1]; o["title"] = "Brazil heat"
    o["lead"] = (f"From {day(o['from'])} to {day(o['to'])}, afternoons average {o['belts']['KC'][o['season']]:.0f}°C across the arabica belt against a usual {np.mean([v for q, v in o['belts']['KC'].items() if q < o['season']]):.0f}°C. "
                 f"{len(top)} of {len(o['areas'])} growing areas have their hottest spell for these dates since 1992. Days after {day(o['observed_to'])} are forecasts.")
    mid = -a["loss"]["mid"]; pc = lambda v: f"{abs(v):.0f}%"
    wt = by["cotton"][0]; ba = next((r for r in by["cotton"] if "Bahia" in r["area"]), None); ch = next((r for r in by.get("cocoa", []) if "Bahia" in r["area"]), None)
    V = [{"sym": "KC", "name": "Arabica", "grade": "real" if mid >= 8 else "watch" if mid >= 3 else "small", "num": f"−{mid:.0f}%" if mid > .5 else "none yet", "sub": "against a normal season",
          "t": f"Past crops lost yield when the rain stopped, not when it was only hot. Rain so far and in the forecast points to a loss of about {pc(mid)}. A dry finish to March would make it {pc(a['dry'])}; a wet one would erase it. The 2014 drought cost {pc(a['y2014'])}."},
         {"sym": "KC", "name": "Conilon (robusta)", "grade": "real" if c["chg"] <= -8 else "watch" if c["chg"] <= -3 else "small", "num": f"{'−' if c['chg'] < 0 else '+'}{pc(c['chg'])}", "sub": "Espírito Santo, on the year",
          "t": f"The crop most exposed. Northern and coastal Espírito Santo will have had {c['hotdry']} hot, dry days since 1 October, against a usual {c['hotdry_n']}. The two worst seasons on record had {' and '.join(f'{v} ({int(k) - 1}/{k[2:]})' for k, v in c['hotdry_top'].items())}. That points to about {abs(c['bags_m']):.1f} million bags off a {c['es_m']:.0f} million bag crop. Young trees coming into bearing would give a little of that back."},
         {"sym": "SB", "name": "Sugar cane", "grade": "watch" if k["loss"]["mid"] <= -2 else "small", "num": f"−{abs(k['loss']['mid']):.0f}%" if k["loss"]["mid"] <= -.5 else "none yet", "sub": "2027/28 cane yield",
          "t": f"Cane yields follow December to March rain and have shown no link to December heat. The south of the belt is wet, so the loss is {pc(k['loss']['mid'])} in the middle case and {pc(k['loss']['lo'])} if the rest of summer is dry."},
         {"sym": "CT", "name": "Cotton", "grade": "small", "num": "too early", "sub": "most is not planted yet",
          "t": f"Mato Grosso plants most of its cotton in January and February, after soybeans. Western Bahia plants now and has had {ba['sofar']} mm since 1 December against a usual {ba['sofar_n']}, which slows planting." if ba else ""}]
    if ch: V.append({"sym": "CC", "name": "Cocoa", "grade": "watch" if ch["sofar_rank"] <= 6 else "small", "num": "dry", "sub": "southern Bahia",
          "t": f"Southern Bahia has had {ch['sofar']} mm since 1 December against a usual {ch['sofar_n']}. Brazil grows about 300 thousand tonnes, one twentieth of the world's cocoa. Its crop fell 23% in 2016 after the last great drought, and a repeat would take out about 70 thousand tonnes."})
    o["verdicts"] = V
    o["limits"] = {"rows": E["limits"], "t": "Research puts permanent leaf damage at about 42°C, with stress building above 37°C; trees that have water keep working at 34°C. Yields fall well before that line. Espírito Santo lost much of its potential in 2023/24 without weeks at 40°C, because fruit in full sun scalds and small fruit drops when heat and dry soil come together.",
        "n": "Temperatures are averages for a grid square; thermometers on farms in full sun read 2 to 4°C higher, so 34°C here is about 36 to 38°C on the farm."}
    o["miss"] = f"These readings come from past crops, and none was tested by heat like this. Arabica readings have typically missed by {a['miss']:.0f} points and conilon readings by {c['miss']:.0f}. Bahia's cotton and cocoa and Rondônia's coffee have no reliable link to test."
    o["vars"] = "Daily rain and maximum temperature in each growing area since 1992, the 16-day forecast, Conab yields and FAO cane yields."


def main():
    today = date.today(); B = json.loads((ROOT / "weather/data/br_weather.json").read_text()); H, last = {}, []
    for r in B["regions"]:
        k = nf(r["town"].replace(" ", "")); fn = ROOT / f"weather/data/hist/{k}.csv"; d = (r.get("fc16") or {}).get("daily")
        if k in H or not fn.exists() or not d: continue
        x = pd.read_csv(fn, index_col=0, parse_dates=True)[["p", "tmax"]]; obs = x.dropna().index[-1]
        H[k] = x.combine_first(pd.DataFrame({"p": d["p"], "tmax": d["tmax"]}, index=pd.to_datetime(d["date"]))).dropna(); last.append((obs, H[k].index[-1]))
    obs, end = min(a for a, _ in last), min(b for _, b in last); y = C.season(end)
    if today.month not in (12, 1, 2): print("off season"); return
    s = obs - pd.Timedelta(days=2); A = []
    for a, (sym, crop, ts, _) in R.items():
        ts = [t for t in ts if t in H]
        if not ts: continue
        S = [C.spell(H[t], y, s, end) for t in ts]; m = lambda f: round(float(np.mean([q[f] for q in S])), 1); b = C.belt(H, {t: 1 for t in ts}, y, s, end)
        j = pd.Series({k: np.mean([C.win(H[t], k, (12, 1), (end.month, end.day)).p.sum() for t in ts]) for k in b})
        A.append({"sym": sym, "crop": crop, "area": a, "t": m("t"), "t_n": m("t_n"), "rank": 1 + sum(v > b[y] for k, v in b.items() if k < y), "n": len(b), "r": round(m("r")), "r_n": round(m("r_n")),
                  "sofar": round(j[y]), "sofar_n": round(j.drop(y).mean()), "sofar_rank": int((j.drop(y) < j[y]).sum() + 1)})
    # ---- arabica: change from two years earlier, against rain that soaks in from December to March, four regions together
    Ya, Yc, Pa, Pc = (coffee_sheet(k, sh) for k, sh in (("arabica", "Produtividade"), ("conilon", "Produtividade"), ("arabica", "Produção"), ("conilon", "Produção")))
    row = lambda x, k: x[x.index.str.startswith(k)].iloc[0].astype(float); ar = [k for k, v in R.items() if v[1] == "arabica"]; Z, rows = {}, []
    ly = max(c for c in Ya.columns if c < y)
    for a in ar:
        ts = R[a][2]; Z[a] = pd.Series({k: np.mean([C.soak(C.win(H[t], k, (12, 1), END), 40) for t in ts]) for k in range(1992, y)}); v = np.log(row(Ya, R[a][3]))
        rows += [(k, v[k] - v[k - 2], Z[a][k] - Z[a][k - 2]) for k in range(2010, y) if k in v and k - 2 in v]
    d = pd.DataFrame(rows, columns=["y", "dy", "x"]).dropna(); b = C.fit(d.x, d.dy); out = {}
    p = pd.concat([pd.Series(C.fit(d.x[d.y != k], d.dy[d.y != k])[0] + C.fit(d.x[d.y != k], d.dy[d.y != k])[1] * d.x[d.y == k]) for k in d.y.unique()]); miss = float(np.median(np.abs(100 * (p - d.dy))))
    prod = {a: float(row(Pa, R[a][3])[ly]) for a in ar}; E = {}; soak = {}
    for a in ar:
        J = [C.finish(H[t], y, end, END) for t in R[a][2]]; ks = list(J[0])
        for k in ks: v = np.mean([C.soak(j[k], 40) for j in J]); w = prod[a] / sum(prod.values()); E[k] = E.get(k, 0) + w * 100 * b[1] * (v - Z[a].mean()); soak[k] = soak.get(k, 0) + w * v
    t14 = sum(prod[a] / sum(prod.values()) * 100 * b[1] * (Z[a][2014] - Z[a].mean()) for a in ar)
    out["arabica"] = {"loss": C.q(E.values()), **C.terciles(E, soak), "y2014": round(t14, 1), "miss": round(miss, 1), "base_m": round(float(row(Pa, "BRASIL")[ly]) / 1000, 1), "year": ly}
    # ---- conilon, Espírito Santo: change on the year against October to now maximum temperatures
    # two versions that test about equally well, averaged: mean maximum, and days of 32 C or more with under 20 mm in ten days (reanalysis grid; stations read 2-4 C higher)
    ks = [k for k in R["Espírito Santo"][2] if k in H]; W = {q: [C.win(H[k], q, (10, 1), (end.month, end.day)) for k in ks] for q in range(2007, y + 1)}; m = lambda fn: pd.Series({q: np.mean([fn(x) for x in w]) for q, w in W.items()})
    tm = m(lambda x: x.tmax.mean()); hd = m(lambda x: ((x.tmax >= 32) & (x.p.rolling(10, min_periods=1).sum() < 20)).sum()); v = np.log(row(Yc, "ES")); i = [q for q in range(2009, y) if q in v]
    g, g2 = C.fit(tm.diff()[i], v.diff()[i]), C.fit(hd.diff()[i], v.diff()[i]); e = 100 * ((C.loo(tm.diff()[i], v.diff()[i]) + C.loo(hd.diff()[i], v.diff()[i])) / 2 - v.diff()[i].values); es = float(row(Pc, "ES")[ly]); r2 = 1 - np.sum((e / 100) ** 2) / np.sum((v.diff()[i] - v.diff()[i].mean()) ** 2)
    c1, c2 = 100 * (np.exp(g[0] + g[1] * (tm[y] - tm[y - 1])) - 1), 100 * (np.exp(g2[0] + g2[1] * (hd[y] - hd[y - 1])) - 1); c = (c1 + c2) / 2; print("conilon", round(c1, 1), round(c2, 1), "hot dry days", hd.round(0).to_dict())
    A_, F_ = coffee_sheet("conilon", "Área em produção"), coffee_sheet("conilon", "Área em formação")
    out["conilon"] = {"chg": round(float(c), 1), "hotdry": round(hd[y]), "hotdry_n": round(hd.drop(y).mean()), "hotdry_top": {str(q): round(h) for q, h in hd.drop(y).nlargest(2).items()}, "young_pct": round(100 * float(row(F_, "ES")[ly] / row(A_, "ES")[ly]), 0), "area_chg": round(100 * (float(row(A_, "ES")[ly] / row(A_, "ES")[ly - 1]) - 1), 1), "miss": round(float(np.median(np.abs(e))), 1), "t": round(tm[y], 1), "t_ly": round(tm[y - 1], 1), "t_n": round(tm.drop(y).mean(), 1),
        "per_deg": round(100 * (np.exp(g[1]) - 1), 1), "es_m": round(es / 1000, 1), "bags_m": round(es * c / 1e5, 1), "year": ly, "r2": round(float(r2), 2)}
    # ---- cane: Centre-South yield against December to March rain
    f = pd.read_csv(ROOT / "data/sugar/cane_model/faostat_cane.csv"); f = np.log(f[f.cc == "BR"].set_index("year").yield_t_ha); z = pd.Series({q: sum(w * C.soak(C.win(H[t], q, (12, 1), END), 40) for t, w in CANE.items()) for q in range(1992, y)})
    i = [q for q in range(1996, y) if q in f and q - 1 in f]; h = C.fit(z.diff()[i], f.diff()[i]); J = {t: C.finish(H[t], y, end, END) for t in CANE}; cz = {q: sum(w * C.soak(J[t][q], 40) for t, w in CANE.items()) for q in J["UberabaMG"]}
    out["cane"] = {"loss": C.q([100 * h[1] * (q - z.mean()) for q in cz.values()]), "corr": round(float(np.corrcoef(z.diff()[i], f.diff()[i])[0, 1]), 2)}
    kc = {"VarginhaMG": 13, "TrêsPontasMG": 13, "MachadoMG": 13, "GuaxupéMG": 13, "PatrocínioMG": 6, "AraguariMG": 6, "CarmodoParanaíbaMG": 6, "ManhuaçuMG": 9, "ViçosaMG": 9, "FrancaSP": 12}
    def run(x): return max((len(list(g_)) for k_, g_ in itertools.groupby(x) if k_), default=0)
    lim = []
    for a in ar + ["Espírito Santo", "Rondônia"]:
        L = [{q: C.win(H[t], q, (10, 1), (end.month, end.day)).tmax for q in range(1992, y + 1)} for t in R[a][2] if t in H]; f = lambda fn, q: float(np.mean([fn(l[q]) for l in L]))
        past = [f(lambda x: run(x >= 34), q) for q in range(1992, y)]
        lim.append({"area": a, "d34": round(f(lambda x: (x >= 34).sum(), y)), "d34_n": round(float(np.mean([f(lambda x: (x >= 34).sum(), q) for q in range(1992, y)]))), "run": round(f(lambda x: run(x >= 34), y)), "run_max": round(max(past)), "run_y": 1992 + int(np.argmax(past)), "max": round(max(l[y].max() for l in L), 1), "d37": round(f(lambda x: (x >= 37).sum(), y))})
    out["limits"] = lim
    o = {"built": str(today), "observed_to": str(obs.date()), "from": str(s.date()), "to": str(end.date()), "season": y, "belts": {"KC": C.belt(H, kc, y, s, end), "SB": C.belt(H, CANE, y, s, end), "CT": C.belt(H, {"SapezalMT": 1, "SorrisoMT": 1, "PrimaveradoLesteMT": 1, "LuísEduardoMagalhãesBA": 1}, y, s, end),
         **({"CC": C.belt(H, {"IlhéusBA": 1}, y, s, end)} if "IlhéusBA" in H else {})}, "areas": A, "effect": out}
    words(o, end)
    (ROOT / "data/weather/brazil_heat.json").write_text(json.dumps(o, ensure_ascii=False, default=float, separators=(",", ":")))
    print(json.dumps(out, default=float)); [print(r) for r in A]


if __name__ == "__main__": main()
