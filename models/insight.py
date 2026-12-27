#!/usr/bin/env python3
"""The case for each soft in plain language, from the desk's own data. Factors and wording rules: models/insight_core.py.
Writes data/insight/insight.json, read by the front page, the Outlook tabs and the line at the top of each tab.
models/overview.py uses fund_factors() for the sugar, coffee and cocoa fundamental score. Runs after overview.py."""
import re
import sys

from insight_core import J, P_, build, clip, date, day, f, fund_score, fund_text, mon, MO, ordn, safe, sg, side  # noqa: F401


# ---------------------------------------------------------------- cotton
def years_text(q, n):
    """'tighter than at this point in 14 of the last 15 years' from a percentile over n past years"""
    k = round((q if q > 50 else 100 - q) * n / 100)
    return f"{'tighter' if q > 50 else 'looser'} than at this point in {'each' if k >= n else k} of the last {n} years"


def cotton():
    F, B = [], ((J("data/derived/balance_sheets.json") or {}).get("markets") or {}).get("cotton") or {}

    def balance():
        b, u = B["summary"]["base"], B["usda_end"]; g = (u - b["end"]) / u; p = B["sim"]["p_below_usda"]
        return f("balance", "US balance sheet", g / .35, 1.5, f"the desk has US ending stocks near {b['end']:.1f} million bales against USDA's {u:.1f}",
                 f"The desk ends {B['cur']} with {b['end']:.2f} million bales, {b['su']:.0f}% of use; USDA has {u:.2f} million and {B['usda_su']:.0f}%. In {(p if g > 0 else 100 - p):.0f} of 100 simulated seasons stocks end {'below' if g > 0 else 'above'} USDA's number.", "ct-wasde")

    def exports():
        e, u = B["summary"]["base"]["exports"], B["exp_usda"]; g = e / u - 1
        return f("exports", "Exports", g / .1, 1.0, f"exports are heading for {e:.1f} million bales, {side(g, 'above', 'below')} USDA's {u:.1f}",
                 f"The sales pace alone projects {B['exp_weight']['proj']:.1f} million bales against USDA's {u:.1f}; with India's buying the desk has {e:.1f} million.", "ct-esr", "balance")

    def crop():
        c, u = B["summary"]["base"]["prod"], B["prod_usda"]; g = c / u - 1
        return f("crop", "US crop", -g / .05, .8, f"the US crop looks {abs(g) * 100:.0f}% {side(g, 'bigger', 'smaller')} than USDA has it",
                 f"Ginnings and classing by office point to {c:.2f} million bales against USDA's {u:.2f}.", "ct-crop")

    def fair():
        q = next(x for x in J("data/overview/overview.json")["markets"] if x["sym"] == "CT")["fair"]; g = q["gap_pct"]
        mo, lo, hi, px = re.search(r"fair (\w+) [\d.]+ \(range ([\d.]+)–([\d.]+)\).*?trades ([\d.]+)", q["text"]).groups()
        return f("fair", "Fair value", g / 12, 1.0, f"{mo} trades {abs(g):.0f}% {side(g, 'under', 'over')} the desk's fair value",
                 f"On the desk's balance sheet {mo} is worth {q['value']:.1f}¢ ({lo} to {hi}); it trades at {px}.", "ct-outlook")

    def india():
        I = J("data/india/india.json")["projection"]; x = B["foreign"]; g = I["m480"] / I["usda_m480"] - 1
        return f("india", "India", clip(-g / .1, -.8, .8), .9, "India is short of cotton after a dry monsoon" if g < 0 else "India's crop is bigger than USDA has it",
                 f"The desk has India's crop at {I['m480']:.1f} million bales against USDA's {I['usda_m480']:.1f}. Its buying adds about {x['base']:.1f} million bales to US exports; the duty waiver ends on {day(x['waiver_to'])}.", "ct-india")

    def oncall():
        q = J("data/cotton/oncall/brief.json")["latest"]; p = q["S_old_seas_pct"]
        return f("oncall", "Mill fixations", (p - 50) / 60, .7, f"mills still have {q['S_old'] / 1000:.0f},000 lots to fix, more than usual" if p >= 60 else f"mills have {q['S_old'] / 1000:.0f},000 lots left to fix",
                 f"Mills still have to buy {q['S_old']:,} lots of futures to fix this season's cotton, the {ordn(p)} percentile for the week. Growers have only {q['P_old']:,} lots left to sell.", "ct-oncall")

    def certs():
        E = J("data/derived/cert_economics.json")["markets"]["CT"]; b = sum(r["bales"] for r in E["cost"]["rows"])
        D = next(m for m in J("data/delivery/delivery.json")["markets"] if m["sym"] == "CT"); c = D["spread"]["carry"]
        return f("certs", "Certified stock", -clip(b / 100000, 0, .6), .5, f"{b / 1000:.0f},000 certified bales hang over March",
                 f"{b:,} bales are certified. The March/May spread pays {c['next_over_front']:.2f}¢, only {c['pct_of_full_carry']:.0f}% of the {c['full_carry']:.2f}¢ it costs to hold them, so holders lose by waiting.", "ct-certs")

    def china():
        L = J("data/china/landed.json"); e = L["est"]; M = J("data/china/cotton.json")["imports"]["cumulative"]["fibre"]["my"]; k = sorted(M)[-2:]; n = max(i for i, v in enumerate(M[k[1]]) if v is not None)
        g, h = e["base"] / e["usda"] - 1, M[k[1]][n] / M[k[0]][n] - 1; c = e["done"] / e["done_ly"] - 1
        return f("china", "China's imports", (g + h / 2) / .5, .6, f"China is heading for {e['base'] / 1000:.2f} million tonnes of imports against USDA's {e['usda'] / 1000:.2f}",
                 f"China took {e['done']} thousand tonnes of cotton from August to {next(m for m in MO if m.startswith(e['to']))}, {abs(c) * 100:.0f}% {side(c, 'more', 'less')} than a year earlier. At today's prices the desk has the season at {e['base'] / 1000:.2f} million against USDA's {e['usda'] / 1000:.2f}, unless the state buys for its reserve. Yarn still comes in at {L['yarn']['now']} thousand tonnes a month.", "ct-china")

    def aus():
        A = J("data/australia/australia.json"); m = re.search(r"([\d.]+) m bales.*?Last season ([\d.]+) m", A["brief"][0]["t"].replace("**", "")); a, b = float(m[1]), float(m[2])
        return f("aus", "Australia", clip(-(a / b - 1), -.4, .4), .3, f"Australia's next crop looks {abs(a / b - 1) * 100:.0f}% {side(a - b, 'bigger', 'smaller')}", f"The desk has Australia's next crop at {a:.1f} million bales against {b:.1f} million last season, because dams are low.", "ct-aus")
    def retail():
        Z = J("data/consumers/cotton.json")["census"]; r, q = Z["ratio"]["latest"], Z["sales"]["latest"]; p = r["pct_season"]
        return f("retail", "Clothing stores", (50 - p) / 100, .4, f"US clothing stores hold {'little' if p < 25 else 'plenty of' if p > 75 else 'normal'} stock",
                 f"US clothing stores held {r['val']:.2f} months of stock in {mon(r['month'])}, {'leaner than in ' + str(round(100 - p)) if p < 50 else 'heavier than in ' + str(round(p))} of 100 past {mon(r['month'])}s, with sales {P_(q['yoy_pct'])} on the year.", "ct-retail")
    def zce():
        q = J("data/china/zce.json"); k = q["rank"]
        return f("zce", "Zhengzhou and the import margin", (k - 50) / 50, 1.0, f"Chinese prices {'pay well' if k >= 67 else 'barely pay' if k <= 33 else 'pay about as usual'} for imported cotton",
                 f"At Zhengzhou's price, New York cotton earns an importer {q['margin']:.1f}¢ a pound before freight, against {q['margin_20']:.1f}¢ 20 sessions ago. It ranks in the {ordn(k)} percentile of three years. New York has done better over the next three months after a high margin than after a low one.", "ct-china")
    for g in (balance, exports, crop, fair, india, oncall, certs, china, zce, aus, retail): safe(F, g)
    return F


# ---------------------------------------------------------------- sugar
def sugar():
    F, S, W = [], J("sugar/data/sugar.json") or {}, J("data/sugar/world.json") or {}
    I = W.get("india") or {}; G, NX = I.get("signals") or {}, I.get("next_crop") or {}

    def world():
        P = S["psd"]["World"]; n = len(P["years"]) - 1; g = P["prod"][n] - P["cons"][n]; y = P["years"][n]
        return f("world", "World balance", -g / 6, .9, f"USDA still has the world making {g:.1f} million tonnes more than it uses" if g >= 0 else f"USDA has the world {abs(g):.1f} million tonnes short",
                 f"USDA has {y}/{(y + 1) % 100:02d} output at {P['prod'][n]:.0f} million tonnes, down from {P['prod'][n-1]:.0f} million, against {P['cons'][n]:.0f} million of use. Stocks go from {P['stu'][n-1]:.1f}% to {P['stu'][n]:.1f}% of use.", "su-bal")

    def cs():
        j = S["crush"]["projection"]; ly = j["history"][-1]; m = j["sugar"]; g = m["mid"] - ly["sugar"]
        return f("cs", "Centre-South crop", -g / 4, 1.0, f"Brazil's Centre-South will make about {m['mid']:.1f} million tonnes, {abs(g):.1f} million {side(g, 'more', 'less')} than last season",
                 f"The Centre-South had made {m['now']:.1f} million tonnes by {day(j['end'])} and is heading for {m['mid']:.1f} ({m['lo']:.1f} to {m['hi']:.1f}), against {ly['sugar']:.1f} last season.", "su-cs")

    def ethanol():
        p = J("data/sugar/parity_read.json")["now"]; g = p["gap"]
        return f("ethanol", "Ethanol parity", -g / 2.5, .8, f"sugar pays Brazil's mills {abs(g):.1f}¢ {side(g, 'more', 'less')} than ethanol" + (", so they make all the sugar they can" if g > .3 else ", which cuts output" if g < 0 else ""),
                 f"Raw sugar at {p['sb']:.2f}¢ is {abs(g):.2f}¢ {side(g, 'above', 'below')} what ethanol pays the mills ({p['parity']:.2f}¢). " + ("Mills only switch to ethanol below that." if g > 0 else "Mills shift cane to ethanol at this level."), "su-eth")

    def india_next():
        c = NX["central"] / 10
        return f("india_next", "India's next crop", (30 - c) / 8, 1.2, f"drought has already cut India's 2027/28 crop to about {c:.0f} million tonnes",
                 f"Drought has already cut cane planting in Maharashtra and Karnataka. The desk's 2027/28 case is {c:.0f} million tonnes ({NX['worst'] / 10:.0f} to {NX['best'] / 10:.0f}) against {NX['normal_year'] / 10:.0f} million in a normal year.", "su-india", "india")

    def india_now():
        g, p = (G.get("policy") or {})["govt"], G["prices"]; h = p["breakeven_c"] - p["sb"]
        return f("india_now", "India's imports", .6, 1.0, f"India plans {g['import_target_lo'] / 10:.0f} to {g['import_target_hi'] / 10:.0f} million tonnes of imports",
                 f"The government expects {g['production'] / 10:.0f} million tonnes of output against {g['consumption'] / 10:.0f} million of use and wants {g['import_target_lo'] / 10:.0f} to {g['import_target_hi'] / 10:.0f} million of imports. Importers break even at about {p['breakeven_c']:.1f}¢, "
                 + ("so dips should meet Indian buying." if h > -.6 else f"{-h:.1f}¢ under the market."), "su-india", "india")

    def white():
        w = S["white"]["curve"][0]; g = w["prem"]
        k = (J("data/london/W.json") or {"arb": {}})["arb"].get("pct3")
        return f("white", "Refiners' margin", (k - 50) / 50 if k is not None else (g - 90) / 45, .9, f"the white premium is {'high' if g > 105 else 'low' if g < 75 else 'normal'} at ${g:.0f} a tonne" + (", so refiners want raws" if g > 105 else ""),
                 f"White sugar trades ${g:.0f} a tonne over raws, the {ordn(w['pct_vs_hist'])} percentile of past years and ${sg(g - w['prem_1w']).lstrip('+−')} {side(g - w['prem_1w'], 'more', 'less')} than a week ago." + (f" It ranks in the {ordn(k)} percentile of three years; raws have done better over the next three to six months after a high premium than after a low one." if k is not None else ""), "su-white")

    def brazil_next():
        z = W["next_season"]; b = next(x for x in z["rows"] if x["name"].startswith("Brazil"))
        return f("brazil_next", "Brazil's next crop", -b["chg"] / 7, .7, f"Brazil's 2027/28 crop should rebound to about {b['next']:.0f} million tonnes",
                 f"Published forecasts put the Centre-South near {b['next']:.0f} million tonnes in 2027/28, {sg(b['chg'])} million on this season. India, Brazil and Thailand together change by {sg(z['net'], 1)} million.", "su-bal")
    def ship():
        X = S["exports"]; a, b = X["pace"][-1]["to_date"], X["pace"][-2]["to_date"]; g = a / b - 1
        return f("ship", "Brazil's exports", -g / .4, .5, f"Brazil has shipped {abs(g) * 100:.0f}% {side(g, 'more', 'less')} sugar than last season",
                 f"Brazil shipped {a:.1f} million tonnes from April to {mon(X['last'])}, {abs(g) * 100:.0f}% {side(g, 'more', 'less')} than a year earlier. China took {X['dest'][0]['t']:.1f} million against {X['dest'][0]['prev']:.1f} million." if X["dest"][0]["country"] == "China" else
                 f"Brazil shipped {a:.1f} million tonnes from April to {mon(X['last'])}, {abs(g) * 100:.0f}% {side(g, 'more', 'less')} than a year earlier.", "su-exp")

    def eu():
        P = S["psd"]["EU"]; a, b = P["prod"][-1], P["prod"][-2]; E = W["europe"]["ec"][-1]; g = a / b - 1
        return f("eu", "Europe's beet crop", -g / .4, .5, f"Europe's beet crop is {abs(g) * 100:.0f}% {side(g, 'bigger', 'smaller')}", f"The European Commission has the EU crop at {E['value']:.1f} million tonnes and USDA at {a:.1f} million, against {b:.1f} million last season. Europe will import more and export less.", "su-eu")
    for g in (world, cs, ethanol, india_next, india_now, white, brazil_next, ship, eu): safe(F, g)
    return F


# ---------------------------------------------------------------- coffee
def coffee():
    F, K, M = [], J("coffee/data/coffee.json") or {}, J("data/coffee/spread_model.json") or {}
    now = (K.get("certs_ice") or {}).get("now") or {}

    def world():
        P = K["psd"]["World"]; n = len(P["years"]) - 1; g = P["prod"][n] - P["cons"][n]; y = P["years"][n]
        return f("world", "World balance", -g / 15, 1.1, f"USDA has the world {abs(g):.0f} million bags {side(g, 'in surplus', 'short')} this season",
                 f"USDA has {y}/{(y + 1) % 100:02d} output at {P['prod'][n]:.0f} million bags against {P['cons'][n]:.0f} million of use, with stocks {side(P['end'][n] - P['end'][n-1], 'rising', 'falling')} to {P['end'][n]:.0f} million.", "kc-bal")

    def europe():
        D = J("data/consumers/coffee.json")["stocks"]; c = next(x for x in D if x["key"] == "ecf_arabica")["latest"]
        return f("europe", "Europe's stocks", (40 - c["pct_all"]) / 40, 1.0, f"Europe's arabica stocks are the lowest in {c['n_all']} months of data" if c["pct_all"] <= 1 else f"Europe's arabica stocks are {abs(c['vs5y_pct']):.0f}% {side(c['vs5y_pct'], 'above', 'below')} normal",
                 f"European ports held {c['val'] / 60000:.1f} million bags of arabica at the end of {mon(c['month'])}, {P_(c['yoy_pct'])} on the year and {abs(c['vs5y_pct']):.0f}% {side(c['vs5y_pct'], 'above', 'below')} the five-year average.", "kc-cons")

    def thin():
        n = M["now"]; q = n["cover_pct_all"]
        return f("thin", "Certified stock", (50 - q) / 50, .9, f"certified stocks cover only {n['cover']:.1f}% of open interest" if q < 40 else f"certified stocks cover {n['cover']:.1f}% of open interest",
                 f"ICE holds {n['certs']:,.0f} certified bags, {n['cover']:.1f}% of open interest. Cover was {'thinner' if q < 50 else 'higher'} at only {(q if q < 50 else 100 - q):.0f} of 100 past deliveries.", "kc-certs", "certs")

    def rebuild():
        a = now["total"]; g = a / (a - now["chg_1m"]) - 1; m = J("data/coffee/tender_parity.json")["live_cepea"]["stack"]["w30"]["margin"]
        return f("rebuild", "New tenders", -clip(g / .7) * .6 - clip(m / 30) * .4, .9, f"Brazil still makes about {m:.0f}¢ by tendering, and certified stocks are up {g * 100:.0f}% in a month" if g > .05 and m > 0 else f"certified stocks are {P_(g * 100)} in a month",
                 f"Certified stocks are {side(g, 'up', 'down')} {abs(g) * 100:.0f}% in a month and {now['pending']:,.0f} bags wait for grading. Tendering a Brazil blend in Antwerp {side(m, 'earns', 'loses')} about {abs(m):.0f}¢ on the desk's costs, so {'more should come' if m > 5 else 'new tenders should slow'}.", "kc-newc", "certs")

    def curve():
        s = K["structure"]["now"]; g = s["spread"]
        return f("curve", "Front spread", g / 12, .7, f"nearby coffee costs {abs(g):.0f}¢ {side(g, 'more', 'less')} than the next month", f"March trades {abs(g):.1f}¢ {side(g, 'over', 'under')} May, the {ordn(s['pct_regime'])} percentile since the grading rules changed: buyers {'still pay up for nearby coffee' if g > 0 else 'are in no hurry'}.", "kc-rv")

    def belgium():
        b = K["br_exports"]["belgium"]["now"]; g = b["vs_avg"]
        return f("belgium", "Coffee for Antwerp", -g / 120, .7, f"Brazil shipped {abs(g):.0f}% {side(g, 'more', 'less')} than normal to Belgium",
                 f"Brazil shipped {b['last3'] / 1000:.1f} million bags to Belgium in the three months to {mon(b['months'].split(' to ')[-1])}, {P_(g)} against the three-year average. Much of that flow ends up in ICE warehouses.", "kc-br", "certs")

    def cecafe():
        c = J("data/coffee/cecafe.json"); a, p = c["mtd"]["total"], c["same_point_prev_month"]["total"]; g = a / p - 1; m, pm = mon(c["month"]), mon(c["prev_month"])
        return f("cecafe", "Brazil's shipments now", -g / .4, .6, f"Brazil's {m} registrations run {abs(g) * 100:.0f}% {side(g, 'ahead of', 'behind')} {pm}",
                 f"Exporters had registered {a / 1e6:.2f} million bags by {day(c['asof'])}, {P_(g * 100)} against the same point of {pm}.", "kc-cecafe")

    def rain():
        h = J("data/weather/brazil_heat.json") or {}
        if h.get("effect") and (date.today() - date.fromisoformat(h["built"])).days <= 6:
            a, c = h["effect"]["arabica"], h["effect"]["conilon"]; l = -a["loss"]["mid"]; g = -c["chg"]
            return f("rain", "Brazil weather", (l * .7 + g * .3) / 12, 1.0, f"heat and dryness could cost Brazil about {l:.0f}% of its arabica" + (f" and {g:.0f}% of Espírito Santo's conilon" if g > 3 else "") if l > 2 else "Brazil's coffee has had enough rain despite the heat",
                     f"Rain so far and in the forecast points to an arabica loss of about {l:.0f}% against a normal season, and {abs(a['dry']):.0f}% if it stays dry to March. Espírito Santo's conilon is more exposed: {c['hotdry']:.0f} hot, dry days there since October, against a usual {c['hotdry_n']:.0f}, point to a crop about {abs(c['chg']):.0f}% smaller than last year's.", "kc-wx")
        w = J("data/coffee/weather_weighted.json")["types"]; a, c = w["arabica"], w["conilon"]; dry = a["f16_rain_pct_normal"] < 50 and c["f16_rain_pct_normal"] < 50
        d = (100 - a["r60_pct_normal"]) / 60 * .7 + (100 - c["r60_pct_normal"]) / 60 * .3
        return f("rain", "Brazil weather", d + (.3 if dry else 0), .9, "the next two weeks look dry in Brazil while the beans fill" if dry else f"Brazil's arabica belt has had {a['r60_pct_normal']:.0f}% of normal rain in 60 days",
                 f"Arabica areas had {a['r60_pct_normal']:.0f}% of normal rain over 60 days and conilon {c['r60_pct_normal']:.0f}%. The 16-day forecast is {a['f16_rain_pct_normal']:.0f}% and {c['f16_rain_pct_normal']:.0f}% of normal" + (", while the beans fill." if dry else "."), "kc-wx")

    def arb():
        a = K["arb"]["now"]
        return f("arb", "Arabica over robusta", -(a["pct5y"] - 50) / 60, .5, f"arabica costs {a['ratio']:.1f} times robusta" + (", which pushes roasters to blend down" if a["pct5y"] > 75 else ""), f"Arabica costs ${a['arb']:,.0f} a tonne more than robusta, the {ordn(a['pct5y'])} percentile of five years. Roasters can blend down.", "kc-arb")
    def colombia():
        t = J("data/coffee/colombia/colombia.json")["brief"][0]; m = re.search(r"Last 12 months: ([\d.]+)m bags \(a year earlier ([\d.]+)m", t); a, b = float(m[1]), float(m[2]); g = a / b - 1
        return f("colombia", "Colombia's crop", -g / .3, .6, f"Colombia's crop is {abs(g) * 100:.0f}% {side(g, 'bigger', 'smaller')} than a year ago", f"Colombia grew {a:.1f} million bags in the last 12 months against {b:.1f} million a year earlier" + (", and the total is still falling." if "still falling" in " ".join(J("data/coffee/colombia/colombia.json")["brief"]) else "."), "kc-col")
    for g in (world, europe, thin, rebuild, curve, belgium, cecafe, rain, arb, colombia): safe(F, g)
    return F


# ---------------------------------------------------------------- cocoa
def cocoa():
    F, M = [], J("data/cocoa/model/forecast.json") or {}

    def arrivals():
        a = M["arrivals"]; g = a["vs_ly_pct"]
        return f("arrivals", "Ivory Coast arrivals", -g / 25, 1.4, f"Ivory Coast arrivals run {abs(g):.0f}% {side(g, 'ahead of', 'behind')} last year",
                 f"Ports had taken in {a['kt']:,.0f} thousand tonnes by {day(a['date'])} against {a['last_year']:,.0f} thousand a year earlier" + (", the slowest start in the desk's record." if a.get("slowest") else "."), "cc-prod")

    def world():
        w = M["world"]; b, lo, hi = (w[x]["balance"] for x in ("mid", "low", "high"))
        ot = [x for x in (J("data/cocoa/icco.json") or {}).get("others", []) if x.get("surplus") is not None and x.get("season") == M["season"]]; av = sum({x["source"]: x["surplus"] for x in ot}.values()) / len({x["source"] for x in ot}) if ot else None
        return f("world", "World balance", -b / 250, 1.4, f"the desk has the world {abs(b):,.0f} thousand tonnes {side(b, 'in surplus', 'short')} in {M['season']}",
                 f"The desk has the world {abs(b):,.0f} thousand tonnes {side(b, 'over', 'short')} in {M['season']} (range {sg(lo)} to {sg(hi)})" + (f". Outside forecasts average {sg(av)} thousand" + (", so the desk is well away from the consensus." if b < -100 and av > -100 else ".") if av is not None else "."), "cc-bal")

    def grind():
        q = J("data/consumers/cocoa.json")["grinds"]; L = {x["region"]: x["latest"] for x in q}; t = sum(x["tonnes"][-1] for x in q); y = sum(x["tonnes"][-1] / (1 + x["yoy"][-1] / 100) for x in q); g = t / y - 1
        r = lambda k: P_(L[k]["yoy_pct"])
        return f("grind", "Grinding", g / .1, 1.0, f"factories ground {abs(g) * 100:.0f}% {side(g, 'more', 'less')} cocoa than a year earlier" + (", led by Asia" if L["Asia"]["yoy_pct"] > 10 else ""),
                 f"Third-quarter grinds were {r('Europe')} in Europe, {r('North America')} in North America and {r('Asia')} in Asia on the year. " + ("Lower prices are bringing demand back." if g > .02 else "Demand has not recovered."), "cc-grind")

    def rain():
        r = {k: M["rain"][k]["pct"][-1] for k in ("CI", "GH")}; m = mon(r["CI"][0]); a = (r["CI"][1] + r["GH"][1]) / 2
        return f("rain", "West Africa rain", -a / 50, .6, f"{m} rain is {abs(a):.0f}% {side(a, 'above', 'below')} normal in Ivory Coast and Ghana",
                 f"{m} rain so far is {P_(r['CI'][1])} against normal in Ivory Coast and {P_(r['GH'][1])} in Ghana. Rain from November to March decides the mid-crop.", "cc-wx")

    def certs():
        P = J("data/cocoa/certs_profile.json"); h = P["history"]["daily"]; T = [sum((v[i] or 0) for v in h["series"].values()) for i in range(len(h["dates"]))]; g = T[-1] / T[max(0, len(T) - 22)] - 1; c = P["current"]
        return f("certs", "Certified stock", -g / .3, .7, f"US certified stocks are {side(g, 'up', 'down')} {abs(g) * 100:.0f}% in a month", f"ICE has {c['tonnes'] / 1000:.0f} thousand tonnes certified, {P_(g * 100)} in a month and up from {c['first_lots'] / 100:.0f} thousand on {day(c['first_report'])}. Sellers have cocoa to deliver.", "cc-certs")
    for g in (arrivals, world, grind, rain, certs): safe(F, g)
    return F


FUND = {"CT": cotton, "SB": sugar, "KC": coffee, "CC": cocoa}
def fund_factors(sym): return FUND[sym]() if sym in FUND else []


TABS = {"CT": {"funds": "ct-flows", "trend": "ct-outlook", "season": "ct-seas"}, "SB": {"funds": "su-flows", "trend": "su-outlook", "season": "su-seas"},
        "KC": {"funds": "kc-flows", "trend": "kc-outlook", "season": "kc-seas"}, "CC": {"funds": "cc-flows", "trend": "cc-outlook", "season": "cc-seas"}}


def extra_tabs(sym):
    """first line for tabs whose subject is not a price factor"""
    X = {}
    def put(k, fn):
        try:
            v = fn()
            if v: X[k] = v
        except Exception as e: print("  tab line skipped:", k, type(e).__name__, e)
    D = {m["sym"]: m for m in (J("data/delivery/delivery.json") or {}).get("markets", [])}
    def deliv():
        m = D[sym]; s, fn = m["spread"], m["calendar"][0]
        return f"{m['label']} {'expires' if 'xpir' in fn['event'] or 'trading' in fn['event'].lower() else 'goes to first notice'} on {day(fn['date'])}, {fn['bd']} business days from now. It trades {'$' + format(abs(s['now']), ',.0f') if sym == 'CC' else format(abs(s['now']), '.2f') + '¢'} {side(s['now'], 'over', 'under')} the next month."
    put({"CT": "ct-deliv", "SB": "su-deliv", "KC": "kc-deliv", "CC": "cc-deliv"}[sym], deliv)
    if sym in ("CT", "SB", "CC"):       # coffee uses the front-spread factor: its history before the 2023 grading rules is not comparable
        def rv():
            L = [x for x in J("data/grains/derived/rv.json")["markets"][sym]["spreads"] if x.get("pctile") is not None]; x = max(L, key=lambda x: abs(x["pctile"] - 50)); q = x["pctile"]
            a, b = re.sub(r"\s*\(.*", "", x["pair"]).split(" / "); v = f"${abs(x['spread']):,.0f}" if sym == "CC" else f"{abs(x['spread']):.2f}¢"; return f"{a} trades {v} {side(x['spread'], 'over', 'under')} {b}, " + (years_text(q, x["hist_n"]) + ": the spread furthest from normal." if abs(q - 50) > 25 else "and no calendar spread is far from its usual level.")
        put({"CT": "ct-rv", "SB": "su-rv", "CC": "cc-rv"}[sym], rv)
    if sym == "KC":
        put("kc-cprof", lambda: J("data/coffee/spread_model.json")["brief"][0])
        put("kc-diffs", lambda: re.sub(r" Colombian coffee is not expected.*", "", next(t for t in J("data/coffee/colombia/colombia.json")["brief"] if "differential" in t)))
    if sym == "CC":
        def farm():
            P = {x["country"]: x for x in J("data/cocoa/model/forecast.json")["farm_prices"]}; a, b = P["Ivory Coast"]["share_pct"], P["Ghana"]["share_pct"]
            return f"Farmers in Ivory Coast get {a}% of the world price and in Ghana {b}%, so beans cross the border {'east' if b > a else 'west'} and arrivals {'understate' if b > a else 'overstate'} the Ivorian crop."
        put("cc-tree", farm)
    if sym == "CT":
        def ams():
            b = {x["h"]: x["t"].replace("**", "") for x in J("data/derived/outlook_brief.json")["markets"]["cotton"]["items"]}
            return next(v for h, v in b.items() if h.startswith("Grower forward"))
        put("ct-ams", ams)
        def loan():
            y = J("data/cotton_loan/loan.json")["yoy"]; a, b = y["now"], y["year_ago"]; g = a["put"] / b["put"] - 1
            return f"Growers had put {a['put'] / 1e6:.1f} million bales of the {a['crop_year']} crop into the government loan by {day(a['date'])}, {abs(g) * 100:.0f}% {side(g, 'more', 'less')} than a year earlier. Cotton in the loan cannot ship until it is redeemed."
        put("ct-loan", loan)
    if sym == "SB":
        def asia():
            I = J("data/sugar/world.json")["india"]["signals"]["production"]
            return f"India had made {I['to_date'] / 10:.1f} million tonnes by {day(I['as_of'])}, {P_(I['yoy_headline_pct'])} on the year. Maharashtra started {I['mh_early_days']} days early, so like for like the crush is {P_(I['yoy_lfl_pct'])}."
        put("su-asia", asia)
    return X


if __name__ == "__main__":
    build(sys.modules[__name__])
