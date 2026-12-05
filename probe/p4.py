import re, json, requests, subprocess, tempfile
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
o={}
for f in ["cn_engish_30_0425-04_12_2026_-_Copy.pdf","cn_engish_30_0425-30_11_2026_-_Copy.pdf","cn_engish_30_0425-29_10_2026.pdf","277542.pdf"]:
    r=requests.get("https://www.caionline.in/uploads/cards/doc/"+f,headers=H,timeout=60)
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(r.content); t.flush()
        txt=subprocess.run(["pdftotext","-layout",t.name,"-"],capture_output=True,text=True).stdout
    o[f]={"status":r.status_code,"arriv":[l for l in txt.splitlines() if re.search(r'arriv',l,re.I)][:25],"head":txt[:2500]}
r=requests.get("https://tradestat.commerce.gov.in/meidb/commodity_wise_all_countries_import",headers=H,timeout=60)
t=r.text
o["tradestat_forms"]=[re.sub(r"\s+"," ",x)[:3000] for x in re.findall(r"<form.*?</form>",t,re.S)][:2]
o["tradestat_scripts"]=[x[:1500] for x in re.findall(r"<script[^>]*>(.*?)</script>",t,re.S) if 'ajax' in x or 'fetch' in x or 'url' in x][:4]
o["tradestat_links"]=sorted(set(re.findall(r'href="(/meidb/[^"]+)"',t)))[:60]
json.dump(o,open("probe/p4_out.json","w"),indent=1)
