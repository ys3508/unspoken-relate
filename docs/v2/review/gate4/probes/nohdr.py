import json, urllib.request, urllib.error
B = "http://127.0.0.1:8799/api/1"; out = []; toks = []
for i in range(7):
    req = urllib.request.Request(B + "/session", method="POST", data=b"{}", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r: d = json.loads(r.read()); toks.append(d["data"]["token"]); out.append(200)
    except urllib.error.HTTPError as e: out.append((e.code, json.loads(e.read()).get("error", {}).get("code")))
print("[F4-01 service direct, no gateway keys] 7 creates:", out)
for t in toks: urllib.request.urlopen(urllib.request.Request(B + "/session", method="DELETE", headers={"Authorization": "Bearer " + t}))
