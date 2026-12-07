import requests, re, html
UA={"User-Agent":"Mozilla/5.0 (compatible; BMR-Com research desk; github.com/BMR-Com)"}
for u in ["https://www.commodityonline.com/robots.txt","https://www.commodityonline.com/mandiprices/cotton/gujarat","https://www.commodityonline.com/mandiprices/cotton/maharashtra",
          "https://www.napanta.com/robots.txt","https://agmarknet.gov.in/","https://api.agmarknet.gov.in/","https://enam.gov.in/web/dashboard/trade-data"]:
    try:
        r=requests.get(u,headers=UA,timeout=40); t=r.text
        print("==",u,r.status_code,len(t))
        if u.endswith("robots.txt"): print(t[:800])
        else:
            tabs=re.findall(r"<table.*?</table>",t,re.S); print(" tables",len(tabs))
            for tb in tabs[:1]:
                for tr in re.findall(r"<tr.*?</tr>",tb,re.S)[:6]: print("  |"," | ".join(re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",c))).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>",tr,re.S)))
            print(" links",sorted(set(re.findall(r'href="(/mandiprices/cotton/[^"]+)"',t)))[:15])
    except Exception as e: print("==",u,"ERR",repr(e)[:150])
