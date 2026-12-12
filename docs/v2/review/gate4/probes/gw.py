import json, urllib.request, urllib.error, http.cookiejar
G = "http://127.0.0.1:4291/api/1"
def create(opener=None, hdr=None):
    req = urllib.request.Request(G + "/session", method="POST", data=b"{}", headers={"Content-Type": "application/json", **(hdr or {})})
    try:
        r = (opener.open(req) if opener else urllib.request.urlopen(req)); d = json.loads(r.read()); return 200, d["data"]["token"]
    except urllib.error.HTTPError as e:
        b = e.read()
        try: return e.code, json.loads(b).get("error", {}).get("code")
        except Exception: return e.code, b[:60]
def end(t):
    urllib.request.urlopen(urllib.request.Request(G + "/session", method="DELETE", headers={"Authorization": "Bearer " + t}))
toks = []
# 1) cookieless script, spoofing x-unspoken headers each time (all from 127.0.0.1)
res = []
for i in range(4):
    c, t = create(hdr={"X-Unspoken-Visitor": f"spoofed-visitor-{i:04d}", "X-Unspoken-Network": f"spoofed-network-{i:04d}"}); res.append(c if c != 200 else 200)
    if c == 200: toks.append(t)
print("[gateway] cookieless + spoofed headers x4:", res)
for t in toks: end(t)
toks = []
# 2) cookie-keeping browser: per-visitor 2
cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
res = []
for i in range(3):
    c, t = create(op); res.append(c if c != 200 else 200)
    if c == 200: toks.append(t)
print("[gateway] cookie browser x3:", res, "| cookies:", sorted(x.name for x in cj))
# 3) a second browser (new cookie jar) from the same address
op2 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
c, t = create(op2); print("[gateway] second browser same address:", c, t if c != 200 else ""); toks += [t] if c == 200 else []
c, t = create(urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))); print("[gateway] third browser same address:", c, t if c != 200 else ""); toks += [t] if c == 200 else []
for t in toks: end(t)
# 4) metrics blocked
try: urllib.request.urlopen(G + "/metrics"); print("[gateway] metrics: 200 (EXPOSED)")
except urllib.error.HTTPError as e: print("[gateway] metrics:", e.code)
