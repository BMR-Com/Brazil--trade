"""Temporary probe: which data.gov.in (OGD) APIs answer from GitHub and what they hold for cotton. Prints a summary only."""
import json, time, requests
KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"   # public demo key published by data.gov.in
B = "https://api.data.gov.in/resource/"
R = {"current daily mandi prices": ("9ef84268-d588-465a-a308-a864a43d0070", {"filters[commodity]": "Cotton"}),
     "variety-wise daily prices (history)": ("35985678-0d79-46b4-9ed6-6f13308a1d24", {"filters[Commodity]": "Cotton"})}
for name, (rid, flt) in R.items():
    for extra in ({}, {"filters[state]": "Gujarat"} if "current" in name else {"filters[State]": "Gujarat"}):
        try:
            r = requests.get(B + rid, params={"api-key": KEY, "format": "json", "limit": 5, **flt, **extra}, timeout=60)
            j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            print(name, extra, r.status_code, "total", j.get("total"), "updated", j.get("updated_date"), "fields", [f.get("id") for f in j.get("field", [])][:14])
            for rec in j.get("records", [])[:3]: print("   ", json.dumps(rec)[:300])
        except Exception as e:
            print(name, "ERR", repr(e)[:200])
        time.sleep(2)
# catalog search for cotton datasets
try:
    r = requests.get("https://api.data.gov.in/lists", params={"format": "json", "filters[title]": "cotton", "limit": 50, "api-key": KEY}, timeout=60)
    print("lists", r.status_code, r.text[:200])
    for x in r.json().get("records", [])[:50]: print("  ", x.get("index_name"), "|", x.get("title"), "|", x.get("updated_date"))
except Exception as e:
    print("lists ERR", repr(e)[:200])
