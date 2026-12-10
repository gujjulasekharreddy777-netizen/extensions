import httpx, json
B="http://127.0.0.1:8000"
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ")+name, extra)

h=httpx.get(B+"/api/health"); check("health", h.status_code==200, h.text[:80])
items=httpx.get(B+"/api/items").json(); check("items>=30", items["count"]>=30, str(items["count"]))
check("contacts masked", "***" in items["items"][0]["reporter_email"] or "@" not in items["items"][0]["reporter_email"], items["items"][0]["reporter_email"])
check("no secret leak", "secret_details" not in items["items"][0])

payload={"kind":"lost","title":"Test keys red tag","description":"keys red tag lost at hostel parking","category":"keys","color":"Silver","distinctive_marks":"Red round tag","secret_details":["red round tag","bottle opener keychain"],"location_name":"Hostel Parking","lat":28.6189,"lng":77.206,"reporter_name":"Test","reporter_email":"test@campus.edu","consent":True}
r=httpx.post(B+"/api/items", json=payload); check("create item", r.status_code==201, r.text[:200])
d=r.json(); iid=d["item"]["id"]; check("matches returned", len(d["matches"])>=1, str([m["score"] for m in d["matches"]][:3]))

mx=d["matches"][0]
v=httpx.post(B+"/api/verifications/start", json={"match_id":mx["id"],"claimant_name":"Test","claimant_email":"test@campus.edu"})
check("verification start", v.status_code==200, v.text[:200])
vd=v.json()
wrong=httpx.post(B+f"/api/verifications/{vd['verification_id']}/answer", json={"answers":["no idea","nothing","unknown"][:len(vd["questions"])]})
check("wrong answers rejected/needs-review", wrong.json()["verdict"] in ("rejected","needs-review"), wrong.text[:150])

demo=httpx.post(B+"/api/demo/run"); check("demo run", demo.status_code==200 and "86" in demo.text or demo.status_code==200, demo.text[:250])
logs=httpx.get(B+"/api/agent-logs?limit=5").json(); check("agent logs", len(logs["logs"])>0, logs["logs"][0]["agent"] if logs["logs"] else "")
stats=httpx.get(B+"/api/admin/stats").json(); check("stats", stats["total_items"]>=30, str(stats["total_items"]))
nots=httpx.get(B+"/api/notifications").json(); check("notifications logged", len(nots["notifications"])>0, str(len(nots["notifications"])))
home=httpx.get(B+"/"); check("frontend served", home.status_code==200 and "Detective" in home.text)
docs=httpx.get(B+"/docs"); check("openapi docs", docs.status_code==200)
print("SMOKE DONE")
