"""Data freshness for the softs desk: data/status.json, one row per source with its latest data date, expected cadence and
a late flag. Reads files in this repo (on-call: data/cotton/oncall/cotton_oncall.csv) plus a few public files of the
BMR-Com source repos whose dashboards the desk embeds.

Ages are counted in business days for daily sources and calendar days for the rest. A source is "late" when its age is
over the limit for its cadence (daily > 2 business days, weekly > 9 days, fortnightly > 20, monthly > 40 days; some
weekly reports carry an older reference date, e.g. COT positions are Monday's or Wednesday's, so their limit is set per source).
"""
import csv, io, json, re
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
TODAY = datetime.now(ZoneInfo("America/Chicago")).date()


HOL = json.loads((ROOT / "data" / "release_calendar.json").read_text())["holidays"]["ice_us_softs"]


def J(p):
    return json.loads((ROOT / p).read_text())


def d10(v):
    m = re.search(r"\d{4}-\d{2}-\d{2}", str(v or ""))
    return m.group(0) if m else None


def max_csv_date(p, col="date"):
    with open(ROOT / p) as f:
        return max((r[col] for r in csv.DictReader(f) if r.get(col)), default=None)


def cons_month(kind, key):
    b = next((x for x in J(f"data/consumers/{kind}.json")["stocks"] if x["key"] == key), None)
    return b and b["latest"]["month"] + "-28"


def cons_filing(kind, field):
    return max((p.get("period_end") or "" for c in J(f"data/consumers/{kind}.json")[field] for p in c.get("periods", [])), default=None)


def safras_last(site):
    with open(ROOT / "data/coffee/diffs/safras_quotes.csv") as f:
        return max((r["quote_date"] for r in csv.DictReader(f) if r.get("site") == site), default=None)


def stocks_last(src):
    with open(ROOT / "data/coffee/diffs/brazil_stocks.csv") as f:
        return max((r["date"] for r in csv.DictReader(f) if r.get("source") == src), default=None)


def tech_last(sym):
    T = J(f"data/technicals/{sym}.json")
    s = next((x for x in T["series"] if x["ticker"] == T.get("default")), T["series"][0])
    return s["bars"][-1][0]


def oncall():
    t = (D / "cotton" / "oncall" / "cotton_oncall.csv").read_text()
    ds = re.findall(r"(\d{2})/(\d{2})/(\d{4})", t[-20000:])
    return max(f"{y}-{m}-{d}" for m, d, y in ds) if ds else None


_RJ = {}
def RJ(repo_path):
    """Public JSON file of a BMR-Com source repo (raw.githubusercontent.com), cached per run."""
    if repo_path not in _RJ:
        import requests
        r = requests.get("https://raw.githubusercontent.com/BMR-Com/" + repo_path, timeout=60); r.raise_for_status()
        _RJ[repo_path] = r.json()
    return _RJ[repo_path]


def last_commit(repo, path):
    """Date of the last commit touching a file in a BMR-Com repo (for big files not worth downloading)."""
    import requests
    r = requests.get(f"https://api.github.com/repos/BMR-Com/{repo}/commits", params={"path": path, "per_page": 1}, timeout=30)
    r.raise_for_status()
    return r.json()[0]["commit"]["committer"]["date"]


_CP = {}
def crop_projection(key=None):
    """BMR-Com/cotton-crop-progress docs/data/crop_projection.json (shown on the Crop tab)."""
    if not _CP:
        import requests
        _CP.update(requests.get("https://raw.githubusercontent.com/BMR-Com/cotton-crop-progress/main/docs/data/crop_projection.json", timeout=30).json())
    return _CP.get("asof") if key is None else (_CP.get("inputs_through") or {}).get(key)


def wasde_release():
    idx = J("data/grains/derived/wasde_brief/index.json")
    rep = idx["reports"][0]["report"]                       # e.g. 2026-11
    try:
        b = J(f"data/grains/derived/wasde_brief/{rep}.json")
        r = d10(b.get("release") or b.get("date") or (b.get("cotton") or {}).get("release"))
        if r:
            return r
    except Exception:
        pass
    return rep + "-10"                                       # WASDE comes out around the 8th-12th; month is what matters


def brazil_last(series):
    """Latest day of one series in data/coffee/brazil_physical_raw.csv (plus the coffee fetch's co-op file)."""
    best = None
    for p, col, name in (("data/coffee/brazil_physical_raw.csv", "series", series),
                         ("coffee/data/br_physical.csv", "series", {"coop_cd": "coop_cd", "cepea_arabica": "cepea_arabica"}.get(series))):
        if not name or not (ROOT / p).exists():
            continue
        with open(ROOT / p) as f:
            m = max((r["date"] for r in csv.DictReader(f) if r.get(col) == name
                     and (not series.startswith("cepea") or r.get("source") in ("CEPEA file uploaded to inbox", "CEPEA indicator page (scheduled fetch)"))), default=None)
        best = max(filter(None, [best, m]), default=None)
    return best


# (group, name, cadence, limit, unit, manual, getter, note)
B, C = "bd", "d"
SOURCES = [
    ("London", "London robusta, cocoa and white sugar: daily closes", "daily", 3, "business days", False, lambda: max_csv_date("data/london/contracts_RC.csv"), "London tabs"),
    ("London", "ICE Europe positions (as of Tuesday, out Friday)", "weekly", 13, "days", False, lambda: max_csv_date("data/london/cot.csv"), "London tabs"),
    ("Prices", "Futures closes, all softs (Yahoo)", "daily", 2, B, False, lambda: tech_last("CT"), "technicals, overview, certs tab prices"),
    ("Prices", "Per-contract settlements (TradingView)", "daily", 2, B, False, lambda: max_csv_date("data/contracts/CT.csv"), "spreads, seasonality, carry history"),
    ("Prices", "ICE options settlements (uploaded ICE files)", "daily", 2, B, True, lambda: J("data/options/CT.json")["date"], "options pricer, vol, trade ideas"),
    ("Positions", "CFTC COT, positions date", "twice weekly (Mon out Wed, Wed out Fri)", 9, C, False, lambda: J("data/cot_desk/CT.json")["date"], "COT sections, overview"),
    ("Positions", "COT (full) tab, positions date", "twice weekly (Mon out Wed, Wed out Fri)", 9, C, False, lambda: J("cot/data/latest_summary.json")["report_date"], "COT (full) tab"),
    ("Positions", "Index flows: CFTC index trader positions", "twice weekly (Mon out Wed, Wed out Fri)", 9, C, False, lambda: max_csv_date("data/index_flows/positions.csv"), "Index flows tab"),
    ("Prices", "Index flows: closes of the contracts the indices hold", "with the CFTC report, twice weekly", 6, B, False, lambda: J("data/index_flows/index_flows.json")["prices"], "Index flows tab"),
    ("Positions", "CFTC cotton on-call (as of Fri, out next Thu)", "weekly", 13, C, False, oncall, "on-call tab, WASDE brief"),
    ("Cotton", "ICE quality grid (AMS daily spot quotes)", "daily", 2, B, False, lambda: J("data/cotton/ice_diffs.json")["date"], "certs tab"),
    ("Cotton", "ICE certs: stock by warehouse (upload)", "weekly (Mon)", 9, C, True, lambda: J("data/cotton/ice/latest.json").get("warehouse_date"), "certs tab"),
    ("Cotton", "ICE certs: grade / staple (upload)", "weekly (Mon)", 9, C, True, lambda: J("data/cotton/ice/latest.json").get("grade_date"), "certs tab premiums"),
    ("Cotton", "ICE certs: year of growth (upload)", "weekly (Mon)", 9, C, True, lambda: J("data/cotton/ice/latest.json").get("year_of_growth_date"), "certs tab"),
    ("Cotton", "ICE certs: strength (upload)", "weekly (Mon)", 9, C, True, lambda: J("data/cotton/ice/latest.json").get("strength_date"), "certs tab"),
    ("Cotton", "ICE certs: stock by delivery point (upload)", "daily", 2, B, True, lambda: J("data/cotton/ice/latest.json").get("stock_date"), "certs tab"),
    ("Cotton", "ICE certs: four months and older (upload)", "weekly (Mon)", 9, C, True, lambda: J("data/cotton/ice/latest.json").get("four_months_older_date"), "stored for the certs tab over-age allowance"),
    ("Cotton", "EWR receipts (upload)", "weekly", 9, C, True, lambda: J("data/cotton/ewr/latest.json").get("asof"), "certs tab"),
    ("Cotton", "Cotton basis, Chinese port offers", "weekly", 21, C, False, lambda: max_csv_date("data/cotton/basis/china_port.csv"), "China tab, cost by origin"),
    ("Cotton", "US cotton delivered Far East (USDA)", "monthly", 80, C, False, lambda: max_csv_date("data/cotton/basis/usda_fe.csv", "month") + "-28", "China tab, cost by origin"),
    ("Cotton", "CFR Far East quotes (upload)", "weekly", 9, C, True, lambda: J("data/cotton/cfr_compare.json").get("asof"), "certs tab export comparison"),
    ("Cotton", "Spread vs full carry history", "daily", 2, B, False, lambda: max_csv_date("data/cotton/carry_history.csv"), "certs tab"),
    ("Cotton", "AMS weekly cotton market review", "weekly (Fri)", 9, C, False, lambda: J("data/cotton_review/latest.json")["date"], "AMS review tab"),
    ("Cotton", "AMS daily classing", "daily", 3, B, False, lambda: J("data/cotton_review/classing_daily.json").get("as_of"), "AMS review tab"),
    ("Cotton", "US export sales (week ending)", "weekly (Thu)", 15, C, False, lambda: next(c["week"] for c in J("data/grains/derived/esr_brief.json")["commodities"] if c.get("key") == "cotton"), "export sales tab"),
    ("Cotton", "Crop projection (cotton-crop-progress)", "weekly, after crop progress / ginnings / drought", 9, C, False, crop_projection, "Crop tab"),
    ("Cotton", "Crop projection input: NASS ginnings", "twice a month Aug-Jan, monthly Feb-Mar (NASS dates)", 25, C, False, lambda: crop_projection("ginnings"), "Crop tab"),
    ("Cotton", "Crop projection input: crop progress", "weekly (Mon)", 9, C, False, lambda: crop_projection("crop_progress"), "Crop tab"),
    ("Cotton", "WASDE (latest report)", "monthly", 40, C, False, wasde_release, "WASDE tab, balance sheets"),
    ("Cotton", "WASDE brief, latest-data section", "daily", 2, B, False, lambda: d10(J("data/grains/derived/wasde_brief/index.json")["generated"]), "WASDE tab"),
    ("Cotton", "Cotton loan (FSA)", "weekly", 9, C, False, lambda: J("data/cotton_loan/loan.json")["state"]["as_of"], "loan tab"),
    ("Cotton", "US clothing stores sales and inventories (Census MRTS)", "monthly", 75, C, False, lambda: (J("data/consumers/cotton.json").get("census") or {}).get("inventory", {}).get("latest", {}).get("month", "") + "-28", "Retail inventory tab"),
    ("Cotton", "Apparel company fundamentals (quarterly)", "quarterly", 135, C, False, lambda: max((c["latest"]["end"] for c in J("data/consumers/cotton.json")["companies"] if c.get("latest")), default=None), "Retail inventory tab"),
    ("Cotton", "Brazil producers' hedge books (manual, quarterly)", "quarterly", 135, C, True, lambda: max_csv_date("data/consumers/manual/brazil_hedges.csv", "release_date"), "Retail inventory tab, Sugar hedge tab"),
    ("Cotton", "Zhengzhou cotton, every contract", "daily", 4, B, False, lambda: max_csv_date("data/china/cf_contracts.csv"), "China tab"),
    ("Cotton", "China", "daily", 2, B, False, lambda: d10(J("data/china/cotton.json")["generated"]), "China tab"),
    ("Cotton", "China landed cost by duty route", "daily", 4, B, False, lambda: J("data/china/landed.json")["asof"], "China tab"),
    ("Cotton", "China commercial and mill stocks", "monthly", 62, C, False, lambda: J("data/china/landed.json")["stock"]["month"] + "-28", "China tab"),
    ("Cotton", "India", "daily", 2, B, False, lambda: d10(J("data/india/india.json")["built"]), "India tab"),
    ("Cotton", "India season-to-date arrivals (trade reports)", "about weekly, Oct-Apr", 24, C, False, lambda: max_csv_date("data/india/arrivals_news.csv"), "India tab"),
    ("Cotton", "Australia (synced from US desk)", "daily", 2, B, False, lambda: d10(J("data/australia/australia.json")["built"]), "Australia tab"),
    ("Coffee", "Coffee desk (ICE certs, basis, origins)", "daily", 2, B, False, lambda: d10(J("coffee/data/coffee.json")["built"]), "coffee tabs"),
    ("Coffee", "ICE certs detail: pending, transition, passed/failed, rebagging (upload)", "daily", 2, B, True, lambda: max_csv_date("data/coffee/ice_certs_daily_detail.csv"), "Certs profile tab"),
    ("Coffee", "Japan green coffee stocks (JCA monthly)", "monthly", 75, C, False, lambda: cons_month("coffee", "jca"), "Consumer stocks tab"),
    ("Coffee", "Europe port stocks (ECF, every two months)", "bi-monthly", 120, C, False, lambda: cons_month("coffee", "ecf"), "Consumer stocks tab"),
    ("Coffee", "Roaster filings: inventory and hedging (manual, quarterly)", "quarterly", 135, C, True, lambda: cons_filing("coffee", "hedging"), "Consumer stocks tab"),
    ("Coffee", "ICE certs aging by port (upload)", "monthly", 40, C, True, lambda: max_csv_date("data/coffee/ice_aging_history.csv"), "Certs profile tab"),
    ("Coffee", "ICE end-of-month certs by port since 1996 (upload)", "monthly", 40, C, True, lambda: max_csv_date("data/coffee/ice_certs_eom_by_port.csv"), "Certs profile tab"),
    ("Coffee", "ICE grading summary by origin (upload)", "monthly", 40, C, True, lambda: max_csv_date("data/coffee/ice_grading_monthly.csv", "period_end"), "Certs profile tab"),
    ("Coffee", "Certs profile and delivery economics (built from the ICE files)", "daily", 2, B, False, lambda: d10(J("data/coffee/certs_profile.json")["current"]["daily_date"]), "Certs profile tab"),
    ("Coffee", "ICO group prices for the certs physical comparison", "monthly", 40, C, False, lambda: J("data/coffee/certs_profile.json")["physical"]["ico_month"] + "-28", "Certs profile tab"),
    ("Coffee", "CEPEA/ESALQ arabica index (scheduled fetch weekdays; Ma's inbox download as backup)", "daily", 4, C, False, lambda: brazil_last("cepea_arabica"), "Brazil basis history, KC spread model (Brazil leg, Lab)"),
    ("Coffee", "CEPEA/ESALQ robusta index (scheduled fetch weekdays; Ma's inbox download as backup)", "daily", 4, C, False, lambda: brazil_last("cepea_robusta"), "Brazil conilon vs London chart"),
    ("Coffee", "USD/BRL PTAX (Banco Central do Brasil)", "daily", 3, B, False, lambda: max_csv_date("data/coffee/usdbrl_ptax.csv"), "Brazil physical in US cents/lb"),
    ("Coffee", "Brazil tender parity (blend cost in Antwerp vs exchange value)", "daily (semi-washed modelled from CEPEA and B3 since the co-op quotes stopped on 11 Nov 2026)", 5, C, False, lambda: J("data/coffee/tender_parity.json")["live_cepea"]["date"], "Brazil tender parity card"),
    ("Coffee", "Brazil export differentials, public quotes (manual: data/coffee/manual/brazil_export_diffs.csv)", "as found", 120, C, True, lambda: max_csv_date("data/coffee/manual/brazil_export_diffs.csv", "quote_date"), "fine-cup proxy calibration (tender parity)"),
    ("Coffee", "Colombia production, FNC (monthly; out early next month)", "monthly", 45, C, False, lambda: J("data/coffee/colombia/colombia.json")["production"]["latest"]["month"] + "-28", "Centrals & Col tab"),
    ("Coffee", "Colombia exports, FNC (monthly; out mid next month)", "monthly", 60, C, False, lambda: J("data/coffee/colombia/colombia.json")["exports"]["latest"]["month"] + "-28", "Centrals & Col tab"),
    ("Coffee", "Colombia internal reference price, FNC (daily)", "daily", 3, B, False, lambda: J("data/coffee/colombia/colombia.json")["internal"]["now"]["date"], "Centrals & Col tab"),
    ("Coffee", "Honduras crop-year exports and forecast, ADECAFEH (page updated about weekly)", "weekly", 21, C, False, lambda: J("data/coffee/honduras/honduras.json")["latest"]["as_of"], "Centrals & Col tab"),
    ("Coffee", "Honduras export prices and sales by quality, IHCAFE (daily)", "daily", 4, B, False, lambda: max_csv_date("data/coffee/diffs/honduras_ihcafe_daily.csv"), "Differentials tab"),
    ("Coffee", "Brazil domestic quotes by quality, SAFRAS (2-3 a week)", "2-3 a week", 7, B, False, lambda: safras_last("pt"), "Differentials tab"),
    ("Coffee", "Brazil FOB differentials by quality, SAFRAS (about monthly)", "about monthly", 75, C, False, lambda: safras_last("en"), "Differentials tab"),
    ("Coffee", "Brazil coffee stocks, IBGE (half-yearly, about 4 months after)", "half-yearly", 320, C, False, lambda: stocks_last("IBGE"), "Differentials tab"),
    ("Coffee", "Vietnam coffee exports, NSO monthly report", "monthly", 45, C, False, lambda: max_csv_date("data/coffee/diffs/vietnam_exports.csv", "month") + "-28", "Differentials tab"),
    ("Coffee", "Cecafé daily registrations", "daily", 2, B, False, lambda: J("data/coffee/cecafe.json")["asof"], "Cecafé tab"),
    ("Coffee", "Brazil coffee weather (weighted)", "daily", 2, B, False, lambda: d10(J("data/coffee/weather_weighted.json")["generated"]), "weather tab"),
    ("Sugar", "Sugar desk", "daily", 2, B, False, lambda: d10(J("sugar/data/sugar.json")["built"]), "sugar tabs"),
    ("Sugar", "Centre-South crush (MAPA fortnightly)", "fortnightly", 25, C, False, lambda: J("sugar/data/sugar.json")["unica"]["implied_mix"][-1]["end"], "crush tab"),
    ("Sugar", "Cane-belt weather, stoppage days, season range (ERA5)", "daily", 3, B, False, lambda: J("data/sugar/world.json")["cane_weather"]["asof"], "sugar Brazil cane weather tab"),
    ("Sugar", "Cane-belt ensemble forecast (ECMWF ENS, GEFS)", "daily", 2, B, False, lambda: d10(J("data/sugar/wx/ens_latest.json")["generated"]), "sugar Brazil cane weather tab"),
    ("Sugar", "India releases: ISMA, DGFT, quotas, prices (manual)", "fortnightly", 20, C, True, lambda: max(r["date"] for r in J("data/sugar/world.json")["india"]["releases"]), "sugar India tab"),
    ("Sugar", "EC balance sheet and EU price (manual)", "monthly", 45, C, True, lambda: J("data/sugar/world.json")["europe"]["ec"][0]["release_date"], "sugar Europe tab"),
    ("Sugar", "ICE No. 11 expiry deliveries (news capture + hand entries)", "per expiry", 160, C, False, lambda: J("data/sugar/deliveries/sb_history.json")["latest_source_date"][:10], "sugar deliveries tab"),
    ("Sugar", "ICE No. 5 expiry deliveries (manual, from news)", "per expiry", 120, C, True, lambda: max(r["source_date"] for r in J("data/sugar/world.json")["deliveries"] if r["source_date"]), "sugar deliveries tab"),
    ("Sugar", "Conab cane and cotton surveys", "each survey", 5, C, False, lambda: J("data/brazil/conab_crops.json")["checked"], "conab crops"),
    ("Sugar", "Agency revisions: ISO, EC, USDA (manual)", "monthly", 45, C, True, lambda: max(r["release_date"] for r in J("data/sugar/world.json")["revisions"] if r["agency"] != "Conab"), "sugar revisions table"),
    ("Sugar", "Brazil fuel-policy log (manual)", "as announced", 35, C, True, lambda: max(r["date"] for r in J("data/sugar/world.json")["fuel_policy"]), "sugar Brazil cane weather tab"),
    ("Sugar", "India sugar production to date (ISMA / Maharashtra reports)", "weekly to fortnightly in the crush", 17, C, False, lambda: max_csv_date("data/sugar/india_crush_auto.csv", "as_of"), "sugar India detail tab"),
    ("Sugar", "India ex-mill prices (ChiniMandi daily update)", "daily", 4, B, False, lambda: J("data/sugar/india_prices_status.json")["latest"], "sugar India detail tab, import parity"),
    ("Sugar", "UNICA Centre-South report (last published)", "irregular", 120, C, False, lambda: J("data/sugar/unica_check.json")["latest_position"] or J("sugar/data/sugar.json")["unica"]["position"], "crush tab ATR; MAPA is the main series"),
    ("Sugar", "Weekly report input pack", "daily", 3, B, False, lambda: J("data/sugar/weekly_inputs.json")["built"], "weekly sugar research"),
    ("Sugar", "Brazil sugar export line-up (weekly)", "weekly", 9, C, False, lambda: J("data/sugar/flows.json")["weekly"]["asof"], "exports tab"),
    ("Cocoa", "Regional grinds (ECA, NCA, CAA quarterly; manual)", "quarterly", 110, C, True, lambda: max_csv_date("data/consumers/manual/cocoa_grinds.csv", "release_date"), "Grinds tab"),
    ("Cocoa", "Chocolate makers' filings (manual, quarterly)", "quarterly", 135, C, True, lambda: cons_filing("cocoa", "makers"), "Grinds tab"),
    ("Cocoa", "ICE cocoa certs and grading (upload)", "daily", 2, B, True, lambda: max_csv_date("data/cocoa/ice_certs_daily.csv"), "Certs profile tab"),
    ("Cocoa", "ICE cocoa grading results with discounts (upload)", "monthly", 40, C, True, lambda: max_csv_date("data/cocoa/ice_grading_monthly.csv", "period_end"), "Certs profile tab"),
    ("Cocoa", "Certs profile and delivery value (built from the ICE files)", "daily", 2, B, False, lambda: J("data/cocoa/certs_profile.json")["current"]["date"], "Certs profile tab"),
    ("Cocoa", "CC calendar-spread history (per-contract closes)", "daily", 3, B, False, lambda: max_csv_date("data/cocoa/cc_spreads_history.csv"), "Certs profile tab"),
    ("Coffee", "KC spread model: fair front spread from certified stocks", "daily", 3, B, False, lambda: J("data/coffee/spread_model.json")["asof"], "Certified stocks & structure tab"),
    ("Coffee", "Arabica − robusta spread, ¢/lb (KC minus RC, seasonality and percentiles)", "daily", 3, B, False, lambda: J("data/coffee/kc_rc_spread.json")["as_of"], "Arabica / robusta tab"),
    ("Coffee", "Spreads & arbs table (KC/RC switches, arabica-robusta arb, B3 arb)", "daily", 3, B, False, lambda: J("data/markets/spread_tables.json")["asof"], "Coffee and sugar Spreads & vol tabs"),
    ("Sugar", "Spreads & arbs table (No. 11 / No. 5 switches, white premium)", "daily", 3, B, False, lambda: J("data/markets/spread_tables.json")["asof"], "Sugar Spreads & vol tab"),
    ("Coffee", "Reports: Sucden coffee outlook (balance sheet and revisions)", "monthly", 200, C, True, lambda: J("data/coffee/reports/sucden.json")["latest"]["date"], "Coffee Reports tab"),
    ("Coffee", "Reports: CIC PNG weekly differential indications", "weekly", 10, C, True, lambda: J("data/coffee/reports/cic_png.json")["entries"][0]["date"], "Coffee Reports tab, png_diffs.csv"),
    ("Coffee", "Reports: Sucafina / StoneX / Rabobank key points (weekly read)", "weekly", 10, C, True, lambda: max(J(f"data/coffee/reports/{s}.json")["entries"][0]["date"] for s in ("sucafina", "stonex", "rabobank")), "Coffee Reports tab"),
    ("Sugar", "Reports: ED&F Man monthly note, Sucden technicals (monthly read)", "monthly", 40, C, True, lambda: max(J(f"data/sugar/reports/{s}.json")["entries"][0]["date"] for s in ("edfman", "sucden_technicals")), "Sugar Reports tab"),
    ("Cotton", "Reports: USDA attaché (GAIN), World Markets and Trade, ERS outlook (last full check)", "daily", 3, B, False, lambda: d10(J("data/research/usda_reports_state.json").get("last_ok")), "Cotton, coffee and sugar Reports tabs"),
    ("Coffee", "KC calendar-spread history (per-contract closes)", "daily", 3, B, False, lambda: max_csv_date("data/coffee/kc_spreads_history.csv"), "Certs profile tab"),
    ("Cocoa", "ICCO balance", "monthly", 40, C, False, lambda: J("data/cocoa/icco.json")["updated"], "cocoa balance tab"),
    ("Desk watch", "The case for each market (front page, Outlook tabs)", "every two hours on weekdays", 2, B, False, lambda: d10(J("data/insight/insight.json")["generated"]), "front page, Outlook tabs, first line of each tab"),
    ("Desk watch", "What changed strip (settlement date)", "daily", 2, B, False, lambda: J("data/overview/what_changed.json")["asof"], "overview what-changed strip"),
    ("Desk watch", "Delivery-period dashboard (settlement date)", "daily", 2, B, False, lambda: J("data/delivery/delivery.json")["asof"], "delivery tab"),
    ("Desk watch", "Alerts check", "daily", 2, B, False, lambda: J("data/alerts/state.json")["generated"], "overview alerts card, email"),
    ("Desk watch", "Desk call log / track record", "daily", 2, B, False, lambda: J("data/scorecard/scorecard.json")["asof"], "overview track record"),
    ("Sugar", "Ethanol price used for parity (CEPEA, else B3 futures)", "daily", 3, B, False, lambda: J("data/sugar/parity_read.json")["now"]["eth_date"], "ethanol parity tab"),
    ("Macro", "Markets snapshot", "hourly in trading hours", 1, B, False, lambda: d10(J("data/markets/markets.json")["generated"]), "markets tab"),
    ("Macro", "US economic data (BLS, BEA, Fed)", "daily", 2, B, False, lambda: d10(J("data/macro/us_econ.json")["generated"]), "markets tab"),
    ("Macro", "Events calendar", "daily", 2, B, False, lambda: d10(J("data/calendar/calendar.json")["generated"]), "calendars on each tab"),
    ("Macro", "Contract calendar (notice and roll dates)", "daily", 2, B, False, lambda: J("data/specs/calendar.json")["generated"], "primers, certs delivery pair"),
    ("Macro", "News", "every few hours", 1, B, False, lambda: d10(J("data/news/news.json")["generated"]), "news sections"),
    ("Embedded dashboards", "COT positioning dashboard (BMR-Com/cftc-cot-full), positions date", "twice weekly (Mon out Wed, Wed out Fri)", 9, C, False, lambda: RJ("cftc-cot-full/main/data/latest_summary.json")["report_date"], "Cotton: Futures, options & COT (COT desk link)"),
    ("Embedded dashboards", "Export sales dashboard (BMR-Com/usd-export-sales-email), week ending", "weekly (Thu)", 15, C, False, lambda: RJ("usd-export-sales-email/main/data/brief.json")["commodities"][0]["week"], "Cotton: Export sales tab"),
    ("Embedded dashboards", "Crop progress dashboard: crop conditions (BMR-Com/cotton-crop-progress)", "weekly (Mon, Apr-Nov)", 9, C, False, lambda: RJ("cotton-crop-progress/main/docs/data/crop.json")["asof"]["conditions"], "Cotton: Crop progress tab"),
    ("Embedded dashboards", "US Drought Monitor, cotton area (BMR-Com/cotton-crop-progress)", "weekly (Thu, as of Tue)", 10, C, False, lambda: RJ("cotton-crop-progress/main/docs/data/crop.json")["asof"]["drought"], "Cotton: Crop progress tab"),
    ("Embedded dashboards", "Spot basis dashboard (BMR-Com/cotton-crop-progress)", "daily", 3, B, False, lambda: RJ("cotton-crop-progress/main/docs/data/basis.json")["as_of"], "Cotton: Basis & ideas tab"),
    ("Embedded dashboards", "WASDE dashboard (BMR-Com/wasde-analytics), last cotton update", "monthly", 40, C, False, lambda: last_commit("wasde-analytics", "data/Cotton.json"), "Cotton: WASDE tab (full dashboard)"),
    ("Embedded dashboards", "Options terminal, cotton (BMR-Com/softs--options-)", "daily", 3, B, False, lambda: RJ("softs--options-/main/data/web/CT_desk.json")["date"], "options terminal, Delivery tab options"),
    ("Embedded dashboards", "Options terminal, coffee (BMR-Com/softs--options-)", "daily", 3, B, False, lambda: RJ("softs--options-/main/data/web/KC_desk.json")["date"], "options terminal"),
]


def age(d, unit):
    if not d:
        return None
    x = date.fromisoformat(d)
    return max(0, int(np.busday_count(x, TODAY, holidays=HOL)) if unit == B else (TODAY - x).days)   # UTC-stamped files can be a day ahead of Chicago


INBOX_ORDER = ["CT_options", "CT_futures", "KC_options", "KC_futures", "SB_options", "SB_futures", "CC_options", "CC_futures",
               "ct_stock", "ct_grade", "ct_warehouse", "ct_yog", "ct_strength", "ct_four_months", "kc_certs", "kc_aging", "kc_eom",
               "kc_grading", "cc_certs", "cc_grading", "kc_warehouses", "kc_rates", "cepea_arabica", "cepea_robusta"]


def inbox():
    """ICE drop box (pipelines/ice_inbox.py): last file received per type and the files it could not recognise."""
    try:
        L = J("data/ice_inbox/log.json")
    except Exception:
        return None
    last = [dict(type=k, **v) for k, v in L.get("last", {}).items()]
    last.sort(key=lambda r: INBOX_ORDER.index(r["type"]) if r["type"] in INBOX_ORDER else 99)
    return {"updated": L.get("updated"), "last": last, "unrecognised": L.get("unrecognised", [])}


def seasons():
    """status source -> calendar entry, for the off-season check (data/release_calendar.json)."""
    try:
        import sys; sys.path.insert(0, str(ROOT / "pipelines"))
        import release_rules as RR
        return RR, {e["status_source"]: e for e in RR.load_calendar()["reports"]}
    except Exception as e:
        print("release calendar unreadable:", repr(e)[:100]); return None, {}


def main():
    out = []
    RR, CALE = seasons()
    for grp, name, cad, lim, unit, manual, get, used in SOURCES:
        try:
            d = d10(get())
        except Exception as e:
            d = None; print("status:", name, "unreadable:", repr(e)[:100])
        a = age(d, unit)
        state = "missing" if d is None else "late" if a > lim else "ok"
        if state != "ok" and RR and name in CALE and not RR.in_season(CALE[name], TODAY):
            state = "off season"
        out.append({"group": grp, "source": name, "latest": d, "cadence": cad, "age": a, "age_unit": "business days" if unit == B else "days",
                    "limit": lim, "state": state, "manual": manual, "used_in": used})
        print(f"{state:7s} {str(d):10s} age {a} ({lim}) {name}")
    ib = inbox()            # kept in status.json for the repo; not shown on the site
    if ib is not None:
        print(f"inbox: {len(ib['unrecognised'])} unrecognised file(s)")
    J_ = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "today": TODAY.isoformat(), "sources": out,
          "late": sum(r["state"] not in ("ok", "off season") for r in out), "inbox": ib}
    (D / "status.json").write_text(json.dumps(J_, indent=1))


if __name__ == "__main__":
    main()
