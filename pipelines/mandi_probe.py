import requests, re, json
UA={"User-Agent":"Mozilla/5.0 (compatible; BMR-Com research desk; github.com/BMR-Com)"}
s=requests.Session(); s.headers.update(UA)
r=s.get("https://enam.gov.in/robots.txt",timeout=40); print("robots",r.status_code,r.text[:600])
h=s.get("https://enam.gov.in/web/dashboard/trade-data",timeout=40).text
print("ajax refs",sorted(set(re.findall(r"(?:url\s*:\s*|\.post\(|ajax\()['\"]([^'\"]+)['\"]",h)))[:20])
print("js",re.findall(r'src="([^"]+\.js[^"]*)"',h)[:12])
for path,data in [("/web/Ajax_ctrl/trade_data_list",{"language":"en","stateName":"GUJARAT","apmcName":"-- Select APMCs --","commodityName":"COTTON","fromDate":"2026-12-01","toDate":"2026-12-05"}),
                  ("/web/Ajax_ctrl/trade_data_list",{"language":"en","stateName":"-- All --","apmcName":"-- Select APMCs --","commodityName":"-- Select Commodity --","fromDate":"2026-12-04","toDate":"2026-12-04"})]:
    try:
        x=s.post("https://enam.gov.in"+path,data=data,timeout=60); print(path,x.status_code,x.text[:700])
        try:
            j=x.json(); rows=j.get("data",[]); print(" n",len(rows)); print(" commodities",sorted({r.get("commodity") for r in rows})[:400] if rows and isinstance(rows,list) else "")
            cot=[r for r in rows if "COTTON" in str(r.get("commodity","")).upper() or "KAPAS" in str(r.get("commodity","")).upper()]; print(" cotton rows",len(cot), cot[:3])
        except Exception as e: print(" not json",e)
    except Exception as e: print(path,"ERR",e)
