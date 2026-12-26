"""Crop-region weather vs history for the main producing and exporting countries (Open-Meteo, free, no key).

For each region (a representative point in the main growing area) and its crop season:
- rain over the last 30 / 60 / 90 days and season to date vs the 2011-2025 average, with the percentile among
  those years (low percentile = drier than most years);
- water balance (rain minus FAO reference evapotranspiration) over the last 60 days vs normal;
- max temperature anomaly and hot days (>= 35 C) in the last 30 days;
- soil moisture (ERA5-Land, 0-7 cm and 28-100 cm) over the last 7 days vs the same dates in past years (percentile);
- next 16 days of rain and max temperature (forecast) vs normal for those dates;
- weekly cumulative season rain and weekly root-zone soil moisture vs the historical range, for charts.

History (2011-2025) is fetched once per region and kept in data/geo/weather_hist/<id>.csv.gz (it never changes);
each run fetches only the last ~400 days and the forecast. Open-Meteo limits free use, so at most
GEO_WX_NEW (default 12) regions without history are added per run; the rest show "history pending".
Writes data/geo/weather.json. ERA5 data run about 5 days behind real time; the forecast fills the gap.
"""
import json, os, time
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "geo"
HIST = OUT / "weather_hist"
H0, H1 = "2011-01-01", "2025-12-31"
VARS = ["precipitation_sum", "temperature_2m_max", "temperature_2m_min", "et0_fao_evapotranspiration",
        "soil_moisture_0_to_7cm_mean", "soil_moisture_28_to_100cm_mean"]
SHORT = {"precipitation_sum": "rain", "temperature_2m_max": "tmax", "temperature_2m_min": "tmin", "et0_fao_evapotranspiration": "et0",
         "soil_moisture_0_to_7cm_mean": "sm7", "soil_moisture_28_to_100cm_mean": "sm100"}

# id, region, country, lat, lon, commodities, season start (MM-DD), note
R = [
    # United States (for comparison; Drought Monitor and NOAA cover the US in detail)
    ("us_ia", "Central Iowa", "United States", 42.03, -93.62, ["corn", "soybeans"], "04-15", "Corn Belt"),
    ("us_il", "Central Illinois", "United States", 40.12, -88.24, ["corn", "soybeans"], "04-15", "Corn Belt"),
    ("us_ne", "South-central Nebraska", "United States", 40.92, -98.34, ["corn", "soybeans", "beef"], "04-15", "Corn Belt west, feedlots"),
    ("us_ks", "Southwest Kansas", "United States", 37.75, -100.02, ["wheat", "beef"], "09-15", "HRW wheat, feedlots"),
    ("us_nd", "Red River Valley, ND", "United States", 46.88, -96.79, ["wheat"], "04-15", "spring wheat"),
    ("us_tx", "Lubbock, West Texas", "United States", 33.58, -101.85, ["cotton"], "05-01", "dryland/irrigated cotton"),
    ("us_wi", "Wisconsin dairy belt", "United States", 44.5, -89.5, ["milk", "cheese"], "04-01", "pasture/forage"),
    # Brazil
    ("br_mt", "Sorriso, Mato Grosso", "Brazil", -12.55, -55.72, ["soybeans", "corn", "cotton"], "09-15", "soy, safrinha corn, cotton"),
    ("br_go", "Rio Verde, Goiás", "Brazil", -17.79, -50.92, ["soybeans", "corn", "beef"], "09-15", "soy, corn, pasture"),
    ("br_pr", "Cascavel, Paraná", "Brazil", -24.96, -53.46, ["soybeans", "corn", "pork"], "09-01", "soy, corn, hogs/poultry"),
    ("br_rs", "Passo Fundo, Rio Grande do Sul", "Brazil", -28.26, -52.41, ["soybeans", "wheat"], "10-15", "soy (late), wheat"),
    ("br_ba", "LEM, western Bahia", "Brazil", -12.09, -45.80, ["soybeans", "cotton"], "10-15", "soy, cotton"),
    # Argentina
    ("ar_ba", "Pergamino, N Buenos Aires", "Argentina", -33.89, -60.57, ["soybeans", "corn", "meal", "oil"], "10-01", "core zone"),
    ("ar_cd", "Marcos Juárez, Córdoba", "Argentina", -32.70, -62.10, ["soybeans", "corn", "wheat", "meal", "oil"], "10-01", "core zone"),
    ("ar_sb", "Bahía Blanca, S Buenos Aires", "Argentina", -38.72, -62.27, ["wheat", "beef"], "05-15", "wheat, cattle"),
    # China
    ("cn_hlj", "Harbin, Heilongjiang", "China", 45.75, 126.65, ["corn", "soybeans"], "04-25", "NE corn/soy"),
    ("cn_jl", "Changchun, Jilin", "China", 43.88, 125.32, ["corn"], "04-25", "NE corn belt"),
    ("cn_hn", "Zhengzhou, Henan", "China", 34.75, 113.62, ["wheat", "corn", "pork"], "10-01", "winter wheat / summer corn"),
    ("cn_sd", "Jinan, Shandong", "China", 36.65, 117.0, ["wheat", "corn", "pork"], "10-01", "winter wheat / summer corn"),
    ("cn_xj", "Aksu, Xinjiang", "China", 41.17, 80.26, ["cotton"], "04-01", "irrigated cotton: heat and water supply matter, rain little"),
    # India
    ("in_pb", "Ludhiana, Punjab", "India", 30.90, 75.85, ["wheat"], "11-01", "rabi wheat (irrigated)"),
    ("in_up", "Kanpur, Uttar Pradesh", "India", 26.45, 80.33, ["wheat", "milk"], "11-01", "rabi wheat"),
    ("in_mp", "Indore, Madhya Pradesh", "India", 22.72, 75.86, ["wheat", "soybeans"], "06-15", "kharif soy / rabi wheat"),
    ("in_gj", "Rajkot, Gujarat", "India", 22.30, 70.80, ["cotton", "milk"], "06-01", "kharif cotton (monsoon)"),
    ("in_mh", "Akola, Maharashtra", "India", 20.70, 77.00, ["cotton", "soybeans"], "06-01", "kharif cotton/soy (monsoon)"),
    # Pakistan, Australia
    ("pk_ml", "Multan, Punjab (Pakistan)", "Pakistan", 30.20, 71.47, ["cotton"], "04-15", "cotton"),
    ("au_nsw", "Moree, New South Wales", "Australia", -29.47, 149.85, ["wheat", "cotton"], "05-01", "wheat, irrigated cotton"),
    ("au_wa", "Merredin, Western Australia", "Australia", -31.48, 118.28, ["wheat"], "05-01", "export wheat belt"),
    ("au_qld", "Roma, Queensland", "Australia", -26.57, 148.79, ["beef"], "10-01", "cattle pasture"),
    # Europe
    ("eu_fr", "Beauce, France", "European Union", 48.45, 1.50, ["wheat", "corn"], "10-01", "soft wheat"),
    ("eu_de", "Saxony-Anhalt, Germany", "European Union", 52.0, 11.6, ["wheat", "pork", "milk"], "10-01", "wheat, hogs, dairy"),
    ("eu_ro", "Constanța, Romania", "European Union", 44.17, 28.63, ["wheat", "corn"], "10-01", "Black Sea EU exporter"),
    ("eu_pl", "Central Poland", "European Union", 52.2, 19.0, ["wheat", "milk"], "10-01", "wheat, dairy"),
    ("eu_nl", "Friesland, Netherlands", "European Union", 53.1, 5.8, ["milk", "cheese", "butter"], "03-01", "dairy pasture"),
    ("eu_ie", "Cork, Ireland", "European Union", 51.9, -8.5, ["milk", "butter", "beef"], "03-01", "grass-based dairy"),
    # Black Sea
    ("ru_kr", "Krasnodar, Russia", "Russia", 45.04, 38.98, ["wheat", "corn"], "09-01", "winter wheat, south"),
    ("ru_ro", "Rostov, Russia", "Russia", 47.23, 39.72, ["wheat"], "09-01", "winter wheat, south"),
    ("ru_st", "Stavropol, Russia", "Russia", 45.04, 41.97, ["wheat"], "09-01", "winter wheat"),
    ("ru_vo", "Saratov, Volga", "Russia", 51.53, 46.03, ["wheat"], "09-01", "Volga winter/spring wheat"),
    ("ru_si", "Barnaul, Altai (Siberia)", "Russia", 53.35, 83.77, ["wheat"], "05-01", "spring wheat"),
    ("ua_od", "Odesa, Ukraine", "Ukraine", 46.48, 30.73, ["wheat", "corn"], "09-01", "south: wheat"),
    ("ua_dn", "Dnipro, Ukraine", "Ukraine", 48.46, 35.04, ["wheat", "corn"], "09-01", "central: wheat, corn"),
    ("ua_pl", "Poltava, Ukraine", "Ukraine", 49.59, 34.55, ["corn", "wheat"], "04-15", "corn belt"),
    # Canada, New Zealand
    ("ca_sk", "Regina, Saskatchewan", "Canada", 50.45, -104.61, ["wheat"], "04-20", "spring wheat, canola"),
    ("ca_ab", "Lethbridge, Alberta", "Canada", 49.69, -112.84, ["wheat", "beef"], "04-20", "wheat, feedlots"),
    ("nz_wk", "Waikato, New Zealand", "New Zealand", -37.79, 175.28, ["milk", "butter", "nfdm", "cheese"], "07-01", "pasture dairy (top dairy exporter)"),
    # softs desk: sugar and coffee origins
    ("br_sp", "Ribeirão Preto, São Paulo", "Brazil", -21.18, -47.81, ["sugar"], "10-01", "Centre-South cane: rainy season Oct-Mar grows next year's cane; dry Apr-Nov crush"),
    ("br_gos", "Rio Verde, Goiás (cane)", "Brazil", -17.80, -50.92, ["sugar"], "10-01", "cane on the western frontier; frost-free but drought-prone"),
    ("in_up", "Muzaffarnagar, Uttar Pradesh", "India", 29.47, 77.70, ["sugar"], "06-01", "north Indian cane (irrigated; monsoon recharges water)"),
    ("in_kol", "Kolhapur, Maharashtra", "India", 16.70, 74.24, ["sugar"], "06-01", "Maharashtra cane: monsoon rain fills the reservoirs that irrigate it"),
    ("th_ns", "Nakhon Sawan, Thailand", "Thailand", 15.70, 100.14, ["sugar"], "05-01", "rain-fed cane: monsoon May-Oct; crush Dec-Apr"),
    ("au_mk", "Mackay, Queensland", "Australia", -21.14, 149.19, ["sugar"], "11-01", "cane: wet season Dec-Mar; crush Jun-Nov"),
    ("cn_gx", "Nanning, Guangxi", "China", 22.82, 108.32, ["sugar"], "04-01", "China's main cane province; winter frost risk"),
    ("eu_fr_b", "Amiens, northern France (beet)", "European Union", 49.89, 2.30, ["sugar"], "03-15", "sugar beet: spring sowing, summer root growth"),
    # Brazil coffee: one point per Conab producing region (models/coffee_weather.py weights them by Conab production)
    ("br_mg", "Varginha, Sul de Minas", "Brazil", -21.55, -45.43, ["coffee"], "09-01", "arabica: flowering with Sep-Oct rains; frost Jun-Aug"),
    ("br_cer", "Patrocínio, Cerrado Mineiro", "Brazil", -18.94, -46.99, ["coffee"], "09-01", "arabica (Cerrado): dry winter, irrigated in part"),
    ("br_zm", "Manhuaçu, Zona da Mata (MG)", "Brazil", -20.26, -42.03, ["coffee"], "09-01", "arabica, mountain coffee; some conilon"),
    ("br_nmg", "Capelinha, Jequitinhonha (MG)", "Brazil", -17.69, -42.52, ["coffee"], "09-01", "arabica, northern Minas"),
    ("br_spc", "Franca, Alta Mogiana (SP)", "Brazil", -20.54, -47.40, ["coffee"], "09-01", "arabica, Mogiana"),
    ("br_esa", "Venda Nova do Imigrante, ES mountains", "Brazil", -20.34, -41.13, ["coffee"], "09-01", "arabica, Espírito Santo highlands"),
    ("br_prc", "Carlópolis, Norte Pioneiro (PR)", "Brazil", -23.43, -49.72, ["coffee"], "09-01", "arabica; the most frost-exposed area"),
    ("br_bac", "Luís Eduardo Magalhães, Bahia cerrado", "Brazil", -12.09, -45.80, ["coffee"], "09-01", "irrigated arabica"),
    ("br_bapl", "Vitória da Conquista, Bahia plateau", "Brazil", -14.86, -40.84, ["coffee"], "09-01", "arabica, Planalto da Bahia"),
    ("br_es", "Linhares, Espírito Santo", "Brazil", -19.39, -40.07, ["coffee"], "07-01", "conilon (robusta), coastal ES; drought and heat"),
    ("br_esn", "São Gabriel da Palha, north ES", "Brazil", -19.02, -40.54, ["coffee"], "07-01", "conilon heartland (north Espírito Santo)"),
    ("br_baa", "Itabela, south Bahia (Atlântico)", "Brazil", -16.57, -39.56, ["coffee"], "07-01", "irrigated conilon"),
    ("br_ro", "Cacoal, Rondônia", "Brazil", -11.44, -61.45, ["coffee"], "07-01", "robusta/conilon (Amazon clones)"),
    ("vn_dl", "Buon Ma Thuot, Dak Lak", "Vietnam", 12.67, 108.04, ["coffee"], "05-01", "robusta: rainy season May-Oct, harvest Nov-Jan, irrigation in the dry season"),
    ("co_cz", "Manizales, Colombian coffee belt", "Colombia", 5.07, -75.52, ["coffee"], "03-01", "washed arabica: two flowerings, main crop Oct-Jan, mitaca Apr-Jun"),
    ("hn_cp", "Santa Rosa de Copán, Honduras", "Honduras", 14.77, -88.78, ["coffee"], "05-01", "Central American washed arabica; harvest Nov-Mar"),
    ("mx_ch", "Jaltenango, Chiapas", "Mexico", 15.87, -92.72, ["coffee"], "05-01", "Mexico's largest arabica state; harvest Nov-Mar"),
    ("ug_el", "Mbale, Mount Elgon", "Uganda", 1.10, 34.30, ["coffee"], "03-01", "Uganda's washed arabica (Bugisu); harvest Oct-Feb"),
    ("pe_ja", "Jaén, Cajamarca", "Peru", -5.71, -78.81, ["coffee"], "10-01", "northern Peru washed arabica; flowering and fruit growth Oct-Mar, harvest Apr-Sep"),
    ("et_jm", "Jimma, Ethiopia", "Ethiopia", 7.67, 36.83, ["coffee"], "03-01", "arabica: main rains Jun-Sep, harvest Oct-Jan"),
    ("id_lp", "Lampung, Sumatra", "Indonesia", -5.10, 104.90, ["coffee"], "10-01", "robusta: harvest Apr-Aug"),
    ("ug_ms", "Masaka, Uganda", "Uganda", -0.33, 31.73, ["coffee"], "03-01", "robusta: two rainy seasons, two harvests"),
    # sugar by producing state/region (models/weighted_weather.py weights them by production)
    ("br_spw", "Araçatuba, western São Paulo", "Brazil", -21.21, -50.43, ["sugar"], "10-01", "west São Paulo cane: hotter and drier than the north-east of the state"),
    ("br_mgc", "Uberaba, Triângulo Mineiro", "Brazil", -19.75, -47.93, ["sugar"], "10-01", "Minas Gerais cane (Triângulo)"),
    ("br_ms", "Nova Alvorada do Sul, Mato Grosso do Sul", "Brazil", -21.47, -54.38, ["sugar"], "10-01", "Mato Grosso do Sul cane; frost-exposed in the south"),
    ("br_prs", "Paranavaí, north-west Paraná", "Brazil", -23.07, -52.46, ["sugar"], "10-01", "Paraná cane; the most frost-exposed cane area"),
    ("br_al", "São Miguel dos Campos, Alagoas", "Brazil", -9.78, -36.09, ["sugar"], "04-01", "North-North-East cane: rains Apr-Aug, crush Sep-Mar"),
    ("br_pe", "Vitória de Santo Antão, Pernambuco", "Brazil", -8.12, -35.29, ["sugar"], "04-01", "Pernambuco Zona da Mata cane"),
    ("th_kk", "Khon Kaen, upper Northeast Thailand", "Thailand", 16.43, 102.83, ["sugar"], "05-01", "upper Northeast: largest cane area, rain-fed"),
    ("th_kr", "Nakhon Ratchasima, lower Northeast Thailand", "Thailand", 14.97, 102.10, ["sugar"], "05-01", "lower Northeast (Korat, Buriram, Surin)"),
    ("th_kp", "Kamphaeng Phet, lower North Thailand", "Thailand", 16.48, 99.52, ["sugar"], "05-01", "lower North cane"),
    ("th_kb", "Kanchanaburi, West Thailand", "Thailand", 14.02, 99.53, ["sugar"], "05-01", "West (Kanchanaburi, Ratchaburi)"),
    ("th_sp", "Suphan Buri, Central Thailand", "Thailand", 14.47, 100.12, ["sugar"], "05-01", "Central plains cane"),
    ("th_sk", "Sa Kaeo, East Thailand", "Thailand", 13.82, 102.07, ["sugar"], "05-01", "East (Sa Kaeo, Chonburi)"),
    ("in_lk", "Lakhimpur Kheri, central Uttar Pradesh", "India", 27.95, 80.78, ["sugar"], "06-01", "central/east UP cane belt"),
    ("in_sl", "Solapur, Maharashtra", "India", 17.66, 75.91, ["sugar"], "06-01", "Marathwada/Solapur cane: rain-shadow, drought-prone"),
    ("in_ah", "Ahilyanagar (Ahmednagar), Maharashtra", "India", 19.09, 74.74, ["sugar"], "06-01", "western Maharashtra cane (dam-fed)"),
    ("in_bg", "Belagavi, north Karnataka", "India", 15.85, 74.50, ["sugar"], "06-01", "north Karnataka cane"),
    ("in_su", "Bardoli, south Gujarat", "India", 21.12, 73.11, ["sugar"], "06-01", "south Gujarat cane (co-operatives)"),
    ("in_er", "Erode, Tamil Nadu", "India", 11.34, 77.72, ["sugar"], "06-01", "Tamil Nadu cane; north-east monsoon Oct-Dec"),
    # coffee: Vietnam provinces and Colombian departments
    ("vn_ld", "Bảo Lộc / Di Linh, Lâm Đồng", "Vietnam", 11.55, 107.81, ["coffee"], "05-01", "Lam Dong robusta (and Da Lat arabica)"),
    ("vn_dn", "Gia Nghĩa, Đắk Nông", "Vietnam", 12.00, 107.69, ["coffee"], "05-01", "Dak Nong robusta (now part of Lam Dong)"),
    ("vn_gl", "Pleiku, Gia Lai", "Vietnam", 13.98, 108.00, ["coffee"], "05-01", "Gia Lai robusta (with Kon Tum)"),
    ("co_hu", "Pitalito, Huila", "Colombia", 1.85, -76.05, ["coffee"], "01-01", "Huila: the largest department; main crop Apr-Jul in the south"),
    ("co_an", "Andes, south-west Antioquia", "Colombia", 5.66, -75.88, ["coffee"], "01-01", "Antioquia; main crop Sep-Dec"),
    ("co_to", "Chaparral, south Tolima", "Colombia", 3.72, -75.48, ["coffee"], "01-01", "Tolima"),
    ("co_ca", "Popayán, Cauca", "Colombia", 2.44, -76.61, ["coffee"], "01-01", "Cauca (with Nariño to the south); one main harvest Mar-Jun"),
    # cocoa belt: main crop Oct-Mar grows on the Apr-Jul and Sep-Nov rains; mid crop Apr-Sep; harmattan Dec-Feb
    ("ci_sb", "Soubré, Nawa (Côte d'Ivoire)", "Côte d'Ivoire", 5.78, -6.60, ["cocoa"], "04-01", "the largest cocoa region: south-west, ships via San-Pédro"),
    ("ci_dl", "Daloa, Haut-Sassandra (Côte d'Ivoire)", "Côte d'Ivoire", 6.88, -6.45, ["cocoa"], "04-01", "centre-west cocoa; drier, harmattan-exposed"),
    ("ci_dv", "Divo, Lôh-Djiboua (Côte d'Ivoire)", "Côte d'Ivoire", 5.84, -5.36, ["cocoa"], "04-01", "centre-south cocoa; ships via Abidjan"),
    ("ci_ab", "Abengourou, Indénié (Côte d'Ivoire)", "Côte d'Ivoire", 6.73, -3.49, ["cocoa"], "04-01", "east: older trees, swollen-shoot affected"),
    ("gh_sf", "Sefwi Wiawso, Western North (Ghana)", "Ghana", 6.21, -2.49, ["cocoa"], "04-01", "Ghana's top cocoa region; swollen shoot and galamsey losses"),
    ("gh_ku", "Kumasi, Ashanti (Ghana)", "Ghana", 6.69, -1.62, ["cocoa"], "04-01", "Ashanti cocoa"),
    ("gh_su", "Sunyani, Bono (Ghana)", "Ghana", 7.34, -2.33, ["cocoa"], "04-01", "northern edge of the belt; harmattan-exposed"),
    ("cm_mb", "Mbalmayo, Centre (Cameroon)", "Cameroon", 3.52, 11.50, ["cocoa"], "03-01", "Cameroon cocoa (bimodal rains)"),
    ("ng_ak", "Akure, Ondo (Nigeria)", "Nigeria", 7.25, 5.19, ["cocoa"], "04-01", "Nigeria's main cocoa state"),
    ("ec_lr", "Quevedo, Los Ríos (Ecuador)", "Ecuador", -1.03, -79.46, ["cocoa"], "12-01", "CCN-51 and fine-flavour cocoa; rainy season Dec-May"),
]
R = [r for r in R if set(r[5]) & {"cotton", "sugar", "coffee", "cocoa"}]   # softs desk: cotton, sugar, coffee and cocoa regions only


LIMITED = {"hit": False}
PRIORITY = ["br_spw", "br_mgc", "br_ms", "in_lk", "in_kol", "in_sl", "in_ah", "in_bg", "in_su", "in_er", "br_prs", "br_al", "br_pe"]


def get(url, params, tries=3):
    """Open-Meteo free tier: 600 weighted calls/min, 5,000/hour, 10,000/day (a call weighs ~days/14 for history).
    On a rate limit, stop asking (keep last run's numbers) instead of retrying in a loop."""
    if LIMITED["hit"]:
        return None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=40)  # the archive sometimes stalls right after a large request
            if r.status_code == 200:
                return r.json()
            print("  HTTP", r.status_code, r.text[:150], flush=True)
            if r.status_code == 429:
                LIMITED["hit"] = True
                return None
        except Exception as e:
            print("  err", e, flush=True)
        time.sleep(10 * (i + 1))
    return None


def to_df(j, keys=VARS):
    if not j or "daily" not in j:
        return None
    d = pd.DataFrame({SHORT.get(k, k): j["daily"].get(k) for k in keys if k in j["daily"]}, index=pd.to_datetime(j["daily"]["time"]))
    return d


def season_start(d, mmdd):
    m, dd = map(int, mmdd.split("-"))
    s = date(d.year, m, dd)
    return s if s <= d else date(d.year - 1, m, dd)


def pctile(v, arr):
    arr = [a for a in arr if a is not None and not np.isnan(a)]
    if v is None or np.isnan(v) or len(arr) < 5:
        return None
    return round(100 * (np.sum(np.array(arr) < v) + 0.5 * np.sum(np.array(arr) == v)) / len(arr))


def window(df, end, days, col, how="sum"):
    s = df.loc[pd.Timestamp(end - timedelta(days=days - 1)):pd.Timestamp(end), col]
    if len(s) < days * 0.8:
        return None
    return float(s.sum() if how == "sum" else s.mean())


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if np.isnan(o) or np.isinf(o) else round(float(o), 3)
    if isinstance(o, np.integer):
        return int(o)
    return o


def main():
    HIST.mkdir(parents=True, exist_ok=True)
    budget = int(os.environ.get("GEO_WX_NEW", "12"))
    today = date.today()
    out = []
    prev = {r["id"]: r for r in (json.loads((OUT / "weather.json").read_text()).get("regions", []) if (OUT / "weather.json").exists() else [])}
    # stalest regions first, so a run that hits the time limit still rotates through every region over a few days
    # histories still missing are fetched in PRIORITY order first (Brazil cane top 5 states, then India cane states)
    rank = {k: i for i, k in enumerate(PRIORITY)}
    order = sorted(R, key=lambda r: (prev.get(r[0], {}).get("history", False), rank.get(r[0], 99), prev.get(r[0], {}).get("data_through", "")))
    hold = [h for h in os.environ.get("GEO_WX_HOLD", "cn_").split(",") if h]
    for rid, name, country, lat, lon, comms, sstart, note in order:
        if any(rid.startswith(h) for h in hold) and rid in prev:   # on hold to save Open-Meteo quota: keep last reading
            out.append(prev[rid])
            continue
        hp = HIST / f"{rid}.csv.gz"
        hist = None
        if hp.exists():
            hist = pd.read_csv(hp, index_col=0, parse_dates=True)
        elif budget > 0:
            j = get("https://archive-api.open-meteo.com/v1/archive", {"latitude": lat, "longitude": lon, "start_date": H0, "end_date": H1,
                                                                     "daily": ",".join(VARS), "timezone": "auto"})
            hist = to_df(j)
            if hist is not None:
                hist.round(3).to_csv(hp, compression="gzip")
                budget -= 1
                print("history", rid, len(hist), flush=True)
            time.sleep(50)  # a 15-year request weighs ~390 calls; stay under 600/min
        rec = to_df(get("https://archive-api.open-meteo.com/v1/archive", {"latitude": lat, "longitude": lon, "start_date": (today - timedelta(days=400)).isoformat(),
                                                                           "end_date": (today - timedelta(days=1)).isoformat(), "daily": ",".join(VARS), "timezone": "auto"}))
        fc = to_df(get("https://api.open-meteo.com/v1/forecast", {"latitude": lat, "longitude": lon, "daily": "precipitation_sum,temperature_2m_max,temperature_2m_min,et0_fao_evapotranspiration",
                                                                  "forecast_days": 16, "past_days": 7, "timezone": "auto"}),
                   ["precipitation_sum", "temperature_2m_max", "temperature_2m_min", "et0_fao_evapotranspiration"])
        time.sleep(4)
        if rec is not None:                     # keep the recent daily series so season curves can be rebuilt (models/coffee_weather.py)
            (HIST / "recent").mkdir(exist_ok=True)
            rec.round(3).to_csv(HIST / "recent" / f"{rid}.csv.gz", compression="gzip")
        if rec is None:
            print("no recent data", rid, "(kept last run's reading)" if rid in prev else "", flush=True)
            if rid in prev:
                out.append(prev[rid])
            continue
        # observed series: ERA5 recent, gap to yesterday filled by the forecast model's past days
        obs = rec.dropna(subset=["rain"])
        last_obs = obs.index.max().date()
        if fc is not None:
            gap = fc[(fc.index.date > last_obs) & (fc.index.date < today)]
            obs = pd.concat([obs, gap])
        end = obs.index.max().date()
        fut = fc[fc.index.date >= today] if fc is not None else None
        o = {"id": rid, "name": name, "country": country, "lat": lat, "lon": lon, "commodities": comms, "note": note, "season_start": sstart,
             "data_through": end.isoformat(), "era5_through": last_obs.isoformat(), "history": hist is not None}
        ss = season_start(end, sstart)
        o["season_from"] = ss.isoformat()
        for k, days in (("r30", 30), ("r60", 60), ("r90", 90)):
            o[k] = window(obs, end, days, "rain")
        o["rstd"] = float(obs.loc[pd.Timestamp(ss):pd.Timestamp(end), "rain"].sum())
        o["wb60"] = None if o["r60"] is None else o["r60"] - (window(obs, end, 60, "et0") or 0)
        o["tmax30"] = window(obs, end, 30, "tmax", "mean")
        o["hot30"] = int((obs.loc[pd.Timestamp(end - timedelta(days=29)):, "tmax"] >= 35).sum())
        if "tmin" in obs:   # frost watch (coffee, cane): coldest night and nights at or below 3 °C (2 m air; leaf frost forms a few degrees higher)
            t30 = obs.loc[pd.Timestamp(end - timedelta(days=29)):, "tmin"].dropna()
            o["tmin30"] = float(t30.min()) if len(t30) else None
            o["cold30"] = int((t30 <= 3).sum())
        sm_end = last_obs
        o["sm7"] = window(rec, sm_end, 7, "sm7", "mean")
        o["sm100"] = window(rec, sm_end, 7, "sm100", "mean")
        if fut is not None and len(fut):
            o["f16_rain"] = float(fut.rain.sum())
            o["f16_tmax"] = float(fut.tmax.mean())
            o["f16_days"] = len(fut)
            o["f16_from"] = fut.index.min().date().isoformat()
            if "tmin" in fut:
                o["f16_tmin"] = float(fut.tmin.min())
                o["f16_cold"] = int((fut.tmin <= 3).sum())
        if hist is not None:
            yrs = sorted(set(hist.index.year))
            def hy(fn):
                vals = []
                for y in yrs:
                    try:
                        e = date(y, end.month, min(end.day, 28 if end.month == 2 else end.day))
                    except ValueError:
                        continue
                    if pd.Timestamp(e) > hist.index.max():
                        continue
                    v = fn(e)
                    if v is not None:
                        vals.append(v)
                return vals
            for k, days in (("r30", 30), ("r60", 60), ("r90", 90)):
                arr = hy(lambda e: window(hist, e, days, "rain"))
                o[k + "_n"] = float(np.mean(arr)) if arr else None
                o[k + "_p"] = pctile(o[k], arr)
            arr = hy(lambda e: float(hist.loc[pd.Timestamp(season_start(e, sstart)):pd.Timestamp(e), "rain"].sum()) if pd.Timestamp(season_start(e, sstart)) >= hist.index.min() else None)
            o["rstd_n"], o["rstd_p"] = (float(np.mean(arr)) if arr else None), pctile(o["rstd"], arr)
            arr = hy(lambda e: (window(hist, e, 60, "rain") or 0) - (window(hist, e, 60, "et0") or 0))
            o["wb60_n"], o["wb60_p"] = (float(np.mean(arr)) if arr else None), pctile(o["wb60"], arr)
            arr = hy(lambda e: window(hist, e, 30, "tmax", "mean"))
            o["tmax30_n"] = float(np.mean(arr)) if arr else None
            arr = hy(lambda e: int((hist.loc[pd.Timestamp(e - timedelta(days=29)):pd.Timestamp(e), "tmax"] >= 35).sum()))
            o["hot30_n"] = float(np.mean(arr)) if arr else None
            for k in ("sm7", "sm100"):
                arr = []
                for y in yrs:
                    try:
                        e = date(y, sm_end.month, min(sm_end.day, 28))
                    except ValueError:
                        continue
                    v = window(hist, e, 7, k, "mean")
                    if v is not None:
                        arr.append(v)
                o[k + "_n"] = float(np.mean(arr)) if arr else None
                o[k + "_p"] = pctile(o[k], arr)
            if fut is not None and len(fut):
                arr = []
                for y in yrs:
                    s = pd.Timestamp(date(y, fut.index.min().month, min(fut.index.min().day, 28)))
                    seg = hist.loc[s:s + pd.Timedelta(days=len(fut) - 1)]
                    if len(seg) == len(fut):
                        arr.append(float(seg.rain.sum()))
                o["f16_rain_n"] = float(np.mean(arr)) if arr else None
                o["f16_rain_p"] = pctile(o["f16_rain"], arr)
            # weekly charts: cumulative season rain (this season vs history min/mean/max) and root-zone soil moisture
            weeks = list(range(0, ((end - ss).days // 7) + 1))
            cur = [float(obs.loc[pd.Timestamp(ss):pd.Timestamp(ss + timedelta(days=7 * w + 6)), "rain"].sum()) for w in weeks]
            band = []
            for y in yrs:
                s0 = season_start(date(y, end.month, min(end.day, 28)), sstart)
                if pd.Timestamp(s0) < hist.index.min() or pd.Timestamp(s0 + timedelta(days=7 * len(weeks))) > hist.index.max() + pd.Timedelta(days=1):
                    continue
                band.append([float(hist.loc[pd.Timestamp(s0):pd.Timestamp(s0 + timedelta(days=7 * w + 6)), "rain"].sum()) for w in weeks])
            if band:
                b = np.array(band)
                o["chart_rain"] = {"weeks": weeks, "cur": [round(v) for v in cur], "mean": [round(v) for v in b.mean(0)],
                                   "p10": [round(v) for v in np.percentile(b, 10, 0)], "p90": [round(v) for v in np.percentile(b, 90, 0)],
                                   "min": [round(v) for v in b.min(0)], "max": [round(v) for v in b.max(0)]}
            # soil moisture: last 52 weeks vs same weeks in history
            sm = rec["sm100"].dropna()
            wk = sm.resample("W").mean().iloc[-52:]
            hs = hist["sm100"].dropna()
            hw = hs.groupby(hs.index.isocalendar().week).agg(["mean", lambda x: x.quantile(.1), lambda x: x.quantile(.9)])
            hw.columns = ["mean", "p10", "p90"]
            iw = [int(d.isocalendar()[1]) for d in wk.index]
            o["chart_sm"] = {"dates": [d.date().isoformat() for d in wk.index], "cur": [round(float(v), 3) for v in wk.values],
                             "mean": [round(float(hw["mean"].get(w, np.nan)), 3) for w in iw], "p10": [round(float(hw["p10"].get(w, np.nan)), 3) for w in iw],
                             "p90": [round(float(hw["p90"].get(w, np.nan)), 3) for w in iw]}
        # one-line read
        flags = []
        if o.get("r60_p") is not None:
            if o["r60_p"] <= 20:
                flags.append(f"dry: 60-day rain in the driest {max(o['r60_p'], 5)}% of 2011-25")
            elif o["r60_p"] >= 80:
                flags.append("wet: 60-day rain among the wettest 20% of years")
        if o.get("sm100_p") is not None and o["sm100_p"] <= 20:
            flags.append("root-zone soil moisture low for the date")
        if o.get("hot30_n") is not None and o["hot30"] >= o["hot30_n"] + 5:
            flags.append(f"{o['hot30']} days >= 35 C in 30 days (normal {o['hot30_n']:.0f})")
        if o.get("f16_rain_p") is not None:
            flags.append("next 16 days " + ("dry" if o["f16_rain_p"] <= 25 else "wet" if o["f16_rain_p"] >= 75 else "near normal"))
        o["flags"] = flags
        out.append({k: (round(v, 2) if isinstance(v, float) else v) for k, v in o.items()})
        save(out + [prev[r[0]] for r in R if r[0] in prev and r[0] not in {x["id"] for x in out}])  # write as we go (a timeout keeps what is done)
        print(rid, o.get("r60"), o.get("r60_p"), o.get("sm100_p"), flags, flush=True)
    save(out)


def save(out):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "weather.json").write_text(json.dumps({"generated": date.today().isoformat(), "history": f"{H0[:4]}-{H1[:4]}",
                                                   "source": "Open-Meteo (ERA5 / ERA5-Land reanalysis for history and recent days; best-match forecast model for 16 days)",
                                                   "regions": clean(out)}))


if __name__ == "__main__":
    main()
