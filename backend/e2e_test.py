import httpx
B = "http://127.0.0.1:8000"
ok = True
def check(name, cond, extra=""):
    global ok; ok = ok and bool(cond)
    print(("PASS " if cond else "FAIL ") + name, str(extra)[:180])

r = httpx.post(B + "/api/seed"); check("reseed 30 items", r.json().get("items") == 30, r.text[:120])
for p in ["/health", "/api/health", "/favicon.ico", "/"]:
    r = httpx.get(B + p); check(f"GET {p}", r.status_code == 200, r.status_code)

# 1) report a lost item identical to the seeded found Dell laptop
payload = {"kind": "lost", "title": "Black Dell laptop", "description": "Black Dell laptop lost near library. Sticker on lid, scratch on corner.",
           "category": "laptop", "brand": "Dell", "color": "Black", "distinctive_marks": "Sticker on lid, scratch on corner",
           "secret_details": ["space sticker on lid", "scratch on bottom right corner", "charger cable in side pocket"],
           "location_name": "Central Library", "lat": 28.6149, "lng": 77.2110,
           "reporter_name": "E2E Tester", "reporter_email": "e2e@campus.edu", "consent": True}
r = httpx.post(B + "/api/items", json=payload); check("report lost -> 201", r.status_code == 201, r.text[:160])
d = r.json(); lost_id = d["item"]["id"]
check("matches returned", len(d["matches"]) >= 1, [m["score"] for m in d["matches"][:3]])
top = d["matches"][0]
check("top match is Dell found", "Dell" in (top["found"]["title"] or ""), top["found"]["title"])
check("score >=60", top["score"] >= 60, top["score"])
check("explanation present", bool(top.get("explanation")), top.get("explanation", "")[:80])

# 2) schedule BEFORE verification must be rejected (400), not crash
r = httpx.post(B + f"/api/recovery/{top['id']}/schedule", json={})
check("schedule pre-verify -> 400", r.status_code == 400, r.text[:120])

# 3) verification chat with correct owner answers
v = httpx.post(B + "/api/verifications/start", json={"match_id": top["id"], "claimant_name": "E2E Tester", "claimant_email": "e2e@campus.edu"})
check("verification start", v.status_code == 200, v.text[:160]); vd = v.json()
check("3-5 questions, no answers leaked", 3 <= len(vd["questions"]) <= 5 and "expected" not in vd, str(len(vd["questions"])))
answers = ["space sticker on lid", "scratch on bottom right corner", "charger cable in side pocket"][:len(vd["questions"])]
a = httpx.post(B + f"/api/verifications/{vd['verification_id']}/answer", json={"answers": answers})
check("answers -> verified", a.json().get("verdict") == "verified", a.text[:160])

# 4) schedule handover + complete pickup
s = httpx.post(B + f"/api/recovery/{top['id']}/schedule", json={"pickup_point": "Main Security Desk", "slot": "Today 4-6 PM"})
check("handover scheduled + code", s.status_code == 200 and s.json()["code"].startswith("LF-"), s.text[:160])
c = httpx.post(B + f"/api/recovery/{top['id']}/complete?code={s.json()['code']}")
check("handover complete -> RETURNED", c.json().get("status") == "RETURNED", c.text[:160])

# 5) timeline (the #timeline section data source)
logs = httpx.get(B + "/api/agent-logs?limit=40").json()
check("timeline logs renderable", isinstance(logs.get("logs"), list) and len(logs["logs"]) > 5, len(logs.get("logs", [])))
agents = {l["agent"] for l in logs["logs"]}
check("all 5 agents appear", {"VisionAgent","MatchingAgent","VerificationAgent","NotificationAgent","RecoveryAgent"} <= agents, agents)

# 6) auth + dashboard + csv + stats
au = httpx.post(B + "/api/auth/login", json={"name": "E2E", "email": "e2e@campus.edu"})
check("auth login + token", au.status_code == 200 and bool(au.json().get("token")), au.text[:140])
db_ = httpx.get(B + "/api/me/dashboard?email=e2e@campus.edu")
check("my dashboard has lost report", db_.status_code == 200 and len(db_.json()["lost"]) >= 1, str(len(db_.json().get("lost", []))))
csv_r = httpx.get(B + "/api/admin/export")
check("CSV export", csv_r.status_code == 200 and "title" in csv_r.text.splitlines()[0], csv_r.text.splitlines()[0][:80])
st = httpx.get(B + "/api/admin/stats").json()
check("stats: avg_return + weekly", "avg_return_hours" in st and len(st.get("weekly_trend", [])) == 7, st.get("avg_return_hours"))

# 7) photo upload (validates type/size + writes to uploads/)
png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")
up = httpx.post(B + "/api/items/upload", files={"file": ("x.png", png, "image/png")},
                data={"title": "Upload test phone", "kind": "lost", "consent": "true", "reporter_email": "e2e@campus.edu"})
check("photo upload -> 201", up.status_code == 201, up.text[:160])
bad = httpx.post(B + "/api/items/upload", files={"file": ("x.exe", b"MZ", "application/octet-stream")},
                 data={"title": "Bad upload", "kind": "lost", "consent": "true"})
check("bad file type -> 400", bad.status_code == 400, bad.status_code)

print("\nE2E RESULT:", "ALL PASS" if ok else "FAILURES PRESENT — see FAIL lines above")
