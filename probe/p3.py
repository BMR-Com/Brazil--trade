import re, json, requests, datetime as dt
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
o={}
def g(u, **k):
    try: r=requests.get(u,headers=H,timeout=40,**k); return r.status_code, r
    except Exception as e: return repr(e)[:80], None
# 1 CAI pages that may list daily-arrivals PDFs
found=set()
for u in ["https://www.caionline.in/","https://www.caionline.in/news/more","https://www.caionline.in/reports/cai/monthly","https://www.caionline.in/details/cai/daily-arrivals"]:
    c,r=g(u); 
    if r is not None: found|=set(re.findall(r'uploads/[^"\'<> ]+\.pdf',r.text,re.I))
o["pdfs_listed"]=sorted(found)[:80]
# 2 guess recent daily PDFs
def ordn(n): return f"{n}{'th' if 11<=n%100<=13 else {1:'st',2:'nd',3:'rd'}.get(n%10,'th')}"
hits=[]
for back in range(0,40):
    d=dt.date(2026,12,5)-dt.timedelta(days=back)
    for pat in [f"{ordn(d.day)}_{d.strftime('%B')}_{d.year}-Daily_Arrivals_of_Cotton_Bales-State-wise_Estimates.pdf", f"{ordn(d.day)}_{d.strftime('%B')}_{d.year}-Daily_Arrivals_of_Cotton_Bales-State-wise_Estimate.pdf"]:
        c,r=g("https://www.caionline.in/uploads/cards/doc/"+pat)
        if c==200 and r.content[:4]==b"%PDF": hits.append(pat)
o["daily_pdf_hits"]=hits
# also 2024-25 check pattern
c,r=g("https://www.caionline.in/uploads/cards/doc/26th_March_2025-Daily_Arrivals_of_Cotton_Bales-State-wise_Estimates.pdf"); o["known_pdf"]=c
# 3 old monthly reports in press/doc
for f in ["CAI_Monthly_Report_Dec-2025.pdf","CAI_Monthly_Report_Dec-2022.pdf","03-(CAI_Monthly_Report_Dec-2022).pdf","CAI_Monthly_Report_Dec-2019.pdf","CAI_Monthly_Report_Nov-2026.pdf"]:
    c,r=g("https://www.caionline.in/uploads/press/doc/"+f); o["press_"+f]=c
# 4 data.gov.in
KEY="579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
for rid in ["9ef84268-d588-465a-a308-a864a43d0070","35985678-0d79-46b4-9ed6-6f13308a1d24"]:
    c,r=g(f"https://api.data.gov.in/resource/{rid}",params={"api-key":KEY,"format":"json","limit":2,"filters[commodity]":"Cotton"})
    o["dgi_"+rid]=(c, r.text[:600] if r is not None else None)
c,r=g("https://api.data.gov.in/lists",params={"api-key":KEY,"format":"json","filters[title]":"arrival","limit":10}); o["dgi_lists"]=(c, r.text[:800] if r is not None else None)
# 5 CEDA, TradeStat, CITI
for u in ["https://agmarknet.ceda.ashoka.edu.in/","https://tradestat.commerce.gov.in/eidb/default.asp","https://tradestat.commerce.gov.in/meidb/commodity_wise_all_countries_import","https://citiindia.org/statistics/production-of-major-textile-items/","https://agmarknet.gov.in/"]:
    c,r=g(u); o[u]=(c, r.text[:300] if r is not None else None)
json.dump(o,open("probe/p3_out.json","w"),indent=1); print(json.dumps(o,indent=1)[:4000])
