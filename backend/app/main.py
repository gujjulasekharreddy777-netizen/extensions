import os, json, hashlib, statistics
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .models import Base, engine, SessionLocal, Item, Match, Verification, Notification, AgentLog, Handover, User
from .schemas import ItemCreate, StatusUpdate, VerificationStart, VerificationAnswer, ScheduleHandover
from .config import GEMINI_API_KEY, MAX_IMAGE_BYTES, ALLOWED_IMAGE_TYPES
from .agents.orchestrator import on_item_created, vision, matching, verification, notify_agent, recovery, log as agent_log, find_matches
from .agents.verification import VerificationAgent

app = FastAPI(title="Lost & Found Detective", version="1.0.0", description="Multi-agent lost & found platform (Vision · Matching · Verification · Notification · Recovery)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
Base.metadata.create_all(bind=engine)

# uploads folder (created if missing) + auto-seed empty DB on startup
UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
try:
    _db = SessionLocal()
    if _db.query(Item).count() == 0:
        from .seed import seed as _seed; _seed(force=True); print("[startup] empty DB seeded with demo data")
    _db.close()
except Exception as _e:
    print(f"[startup] auto-seed skipped: {_e}")

FRONTEND = Path(__file__).resolve().parent.parent.parent / "frontend"

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def item_public(db_item, verified=False):
    return db_item.public_dict(verified=False)  # contacts masked until VERIFIED status

@app.get("/api/health")
@app.get("/health")
def health(): return {"ok": True, "ai_mode": "gemini" if GEMINI_API_KEY else "mock", "items": None}

@app.get("/api/items")
def list_items(kind: str = "", status: str = "", q: str = "", db: Session = Depends(get_db)):
    qq = db.query(Item)
    if kind: qq = qq.filter(Item.kind == kind)
    if status: qq = qq.filter(Item.status == status)
    if q: qq = qq.filter(Item.title.contains(q) | Item.description.contains(q) | Item.category.contains(q))
    items = qq.order_by(Item.created_at.desc()).limit(200).all()
    return {"items": [i.public_dict() for i in items], "count": len(items)}

@app.post("/api/items", status_code=201)
def create_item(payload: ItemCreate, db: Session = Depends(get_db)):
    if not payload.consent: raise HTTPException(400, "Consent is required to store your report.")
    created = None
    if payload.occurred_at:
        try: created = datetime.fromisoformat(payload.occurred_at.replace("Z","+00:00"))
        except Exception: created = None
    item = Item(kind=payload.kind, title=payload.title, description=payload.description, category=payload.category,
                brand=payload.brand, color=payload.color, material=payload.material,
                distinctive_marks=payload.distinctive_marks, secret_details=payload.secret_details,
                location_name=payload.location_name, lat=payload.lat, lng=payload.lng,
                storage_location=payload.storage_location, reporter_name=payload.reporter_name,
                reporter_email=payload.reporter_email, reporter_phone=payload.reporter_phone,
                consent=1 if payload.consent else 0, image_url=payload.image_url, image_note=payload.image_note,
                created_at=created or datetime.now(timezone.utc))
    db.add(item); db.commit(); db.refresh(item)
    on_item_created(db, item)
    db.refresh(item)
    matches = db.query(Match).filter(Match.lost_id == item.id).order_by(Match.score.desc()).all() if item.kind=="lost" else \
              db.query(Match).filter(Match.found_id == item.id).order_by(Match.score.desc()).all()
    return {"item": item.public_dict(), "matches": [match_dict(db, m) for m in matches]}

@app.post("/api/items/upload", status_code=201)
async def upload_item(file: UploadFile = File(...), title: str = Form(...), kind: str = Form("lost"),
                      description: str = Form(""), category: str = Form("other"), location_name: str = Form(""),
                      reporter_email: str = Form(""), reporter_name: str = Form(""), consent: bool = Form(True),
                      brand: str = Form(""), color: str = Form(""), distinctive_marks: str = Form(""),
                      secret_details: str = Form(""), storage_location: str = Form(""), occurred_at: str = Form(""),
                      lat: float = Form(28.6139), lng: float = Form(77.2090), db: Session = Depends(get_db)):
    if file.content_type not in ALLOWED_IMAGE_TYPES: raise HTTPException(400, "Only JPG/PNG/WebP/GIF images allowed.")
    data = await file.read()
    if len(data) > MAX_IMAGE_BYTES: raise HTTPException(400, "Image exceeds 5MB limit.")
    if not consent: raise HTTPException(400, "Consent required.")
    import base64, uuid as _uuid
    ext = {"image/jpeg":".jpg","image/png":".png","image/webp":".webp","image/gif":".gif"}.get(file.content_type, ".img")
    (UPLOAD_DIR / f"{_uuid.uuid4().hex}{ext}").write_bytes(data)  # original kept on disk, preview in DB
    data_url = f"data:{file.content_type};base64," + base64.b64encode(data).decode()[:200000]  # capped preview
    _secrets = [s.strip() for s in secret_details.split(",") if s.strip()]
    _created = None
    if occurred_at:
        try: _created = datetime.fromisoformat(occurred_at.replace("Z","+00:00"))
        except Exception: _created = None
    item = Item(kind=kind, title=title, description=description, category=category, location_name=location_name,
                lat=lat, lng=lng, reporter_email=reporter_email, reporter_name=reporter_name, consent=1,
                brand=brand, color=color, distinctive_marks=distinctive_marks, secret_details=_secrets,
                storage_location=storage_location, created_at=_created or datetime.now(timezone.utc),
                image_url=data_url, image_note="📸")
    db.add(item); db.commit(); db.refresh(item)
    on_item_created(db, item); db.refresh(item)
    return {"item": item.public_dict(), "note": "Photo analysed by VisionAgent; preview stored truncated for MVP."}

def match_dict(db, m):
    lost = db.get(Item, m.lost_id); found = db.get(Item, m.found_id)
    return {"id": m.id, "score": m.score, "explanation": m.explanation, "breakdown": m.breakdown,
            "status": m.status, "created_at": m.created_at.isoformat() if m.created_at else None,
            "lost": lost.public_dict() if lost else None, "found": found.public_dict() if found else None}

@app.get("/api/items/{item_id}")
def get_item(item_id: str, db: Session = Depends(get_db)):
    it = db.get(Item, item_id)
    if not it: raise HTTPException(404, "Item not found")
    return it.public_dict()

@app.get("/api/items/{item_id}/matches")
def item_matches(item_id: str, db: Session = Depends(get_db)):
    it = db.get(Item, item_id)
    if not it: raise HTTPException(404, "Item not found")
    if it.kind == "lost":
        ms = db.query(Match).filter(Match.lost_id == item_id).order_by(Match.score.desc()).all()
        if not ms:
            ranked = matching.rank(it, db.query(Item).filter(Item.kind=="found").all(), top_n=5)
            return {"matches": [{**r, "lost": it.public_dict(), "found": db.get(Item, r["found_id"]).public_dict() if db.get(Item, r["found_id"]) else None} for r in ranked]}
    else:
        ms = db.query(Match).filter(Match.found_id == item_id).order_by(Match.score.desc()).all()
    return {"matches": [match_dict(db, m) for m in ms]}

@app.post("/api/items/{item_id}/status")
def set_status(item_id: str, body: StatusUpdate, db: Session = Depends(get_db)):
    it = db.get(Item, item_id)
    if not it: raise HTTPException(404, "Item not found")
    allowed = {"REPORTED","MATCHED","VERIFIED","HANDOVER_SCHEDULED","RETURNED","REJECTED"}
    if body.status not in allowed: raise HTTPException(400, f"status must be one of {allowed}")
    it.status = body.status; db.commit()
    agent_log(db, "Orchestrator", "status_override", f"Admin set {item.title if False else it.title} -> {body.status}", it.id); db.commit()
    return {"ok": True, "item": it.public_dict()}

# ---- Verification ----
@app.post("/api/verifications/start")
def start_verification(body: VerificationStart, db: Session = Depends(get_db)):
    m = db.get(Match, body.match_id)
    if not m: raise HTTPException(404, "Match not found")
    lost, found = db.get(Item, m.lost_id), db.get(Item, m.found_id)
    if not found: raise HTTPException(404, "Found item missing")
    email = (body.claimant_email or lost.reporter_email or "").lower()
    prior = db.query(Verification).filter(Verification.match_id==m.id, Verification.claimant_email==email).count()
    if prior >= VerificationAgent.MAX_ATTEMPTS:
        agent_log(db, "VerificationAgent", "rate_limited", f"Blocked claimant {email}: {prior} attempts on match {m.id}", lost.id if lost else "", m.id); db.commit()
        raise HTTPException(429, "Too many verification attempts for this match. Contact the security desk (needs-review).")
    questions, expected = verification.generate_questions(found, lost)
    v = Verification(match_id=m.id, claimant_name=body.claimant_name, claimant_email=email,
                     questions=questions, expected=expected, attempts=prior+1)
    db.add(v); db.commit(); db.refresh(v)
    agent_log(db, "VerificationAgent", "questions_generated", f"{len(questions)} ownership questions generated (answers hidden)", lost.id if lost else "", m.id); db.commit()
    return {"verification_id": v.id, "questions": questions, "attempt": v.attempts, "max_attempts": VerificationAgent.MAX_ATTEMPTS}

@app.post("/api/verifications/{ver_id}/answer")
def answer_verification(ver_id: str, body: VerificationAnswer, db: Session = Depends(get_db)):
    v = db.get(Verification, ver_id)
    if not v: raise HTTPException(404, "Verification not found")
    score, verdict = verification.score_answers(v.expected or [], body.answers)
    v.answers, v.score, v.verdict = body.answers, score, verdict
    m = db.get(Match, v.match_id); lost = db.get(Item, m.lost_id) if m else None; found = db.get(Item, m.found_id) if m else None
    if verdict == "verified" and lost and found:
        lost.status = "VERIFIED"; found.status = "VERIFIED"; m.status = "VERIFIED"
        notify_agent.verified(db, lost, found)
    agent_log(db, "VerificationAgent", "verdict", f"Score {score:.0f}/100 -> {verdict} (attempt {v.attempts}/{VerificationAgent.MAX_ATTEMPTS})", lost.id if lost else "", m.id if m else "")
    db.commit()
    return {"verification_id": v.id, "score": score, "verdict": verdict,
            "message": {"verified":"Ownership verified. You can now schedule handover — contacts are shared only with the desk.",
                        "needs-review":"Partial match. A security-desk review is needed before handover.",
                        "rejected":"Answers did not match. Contact details remain protected."}[verdict],
            "recovery_plan": recovery.plan(m) if verdict=="verified" else None}

# ---- Recovery ----
@app.post("/api/recovery/{match_id}/schedule")
def schedule(match_id: str, body: ScheduleHandover, db: Session = Depends(get_db)):
    m = db.get(Match, match_id)
    if not m: raise HTTPException(404, "Match not found")
    if m.status not in ("VERIFIED", "HANDOVER_SCHEDULED"): raise HTTPException(400, "Verification must pass before scheduling handover.")
    code = recovery.make_code(match_id)
    h = Handover(match_id=match_id, pickup_point=body.pickup_point, slot=body.slot, code=code)
    db.add(h)
    lost, found = db.get(Item, m.lost_id), db.get(Item, m.found_id)
    if lost: lost.status = "HANDOVER_SCHEDULED"
    if found: found.status = "HANDOVER_SCHEDULED"
    m.status = "HANDOVER_SCHEDULED"
    if lost and found: notify_agent.handover(db, lost, found, code)
    agent_log(db, "RecoveryAgent", "handover_scheduled", f"{body.pickup_point} · {body.slot} · code {code}", lost.id if lost else "", m.id); db.commit()
    db.refresh(h)
    return {"handover_id": h.id, "code": code, "pickup_point": h.pickup_point, "slot": h.slot,
            "qr_payload": recovery.qr_payload(h), "plan": recovery.plan(m)}

@app.post("/api/recovery/{match_id}/complete")
def complete_handover(match_id: str, code: str = "", db: Session = Depends(get_db)):
    h = db.query(Handover).filter(Handover.match_id==match_id).order_by(Handover.created_at.desc()).first()
    if not h: raise HTTPException(404, "No handover for match")
    if code and code != h.code: raise HTTPException(400, "Invalid handover code")
    h.status = "RETURNED"; m = db.get(Match, match_id); m.status = "RETURNED"
    for it_id in (m.lost_id, m.found_id):
        it = db.get(Item, it_id)
        if it: it.status = "RETURNED"
    lost = db.get(Item, m.lost_id); found = db.get(Item, m.found_id)
    agent_log(db, "RecoveryAgent", "returned", f"Item returned via code {h.code}", lost.id if lost else "", m.id); db.commit()
    notify_agent.notify(db, lost.reporter_email if lost else "", "Item returned", "Your item was handed over successfully. Thank you for using Lost & Found Detective.")
    db.commit()
    return {"ok": True, "status": "RETURNED", "lost": lost.public_dict() if lost else None, "found": found.public_dict() if found else None}

# ---- Observability / admin ----
@app.get("/api/agent-logs")
def agent_logs(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.query(AgentLog).order_by(AgentLog.created_at.desc()).limit(limit).all()
    return {"logs": [{"id": r.id, "agent": r.agent, "action": r.action, "detail": r.detail,
                      "item_id": r.item_id, "match_id": r.match_id,
                      "at": r.created_at.isoformat() if r.created_at else None} for r in rows]}

@app.get("/api/notifications")
def notifications(email: str = "", db: Session = Depends(get_db)):
    q = db.query(Notification).order_by(Notification.created_at.desc()).limit(100)
    if email: q = q.filter(Notification.recipient_email == email)
    rows = q.all()
    return {"notifications": [{"id": r.id, "to": r.recipient_email, "channel": r.channel, "subject": r.subject,
                               "body": r.body, "read": bool(r.is_read), "at": r.created_at.isoformat() if r.created_at else None} for r in rows]}

@app.get("/api/admin/stats")
def admin_stats(db: Session = Depends(get_db)):
    items = db.query(Item).all(); matches = db.query(Match).all()
    returned = [i for i in items if i.status=="RETURNED"]
    lost = [i for i in items if i.kind=="lost"]; found = [i for i in items if i.kind=="found"]
    cats = Counter(i.category for i in lost)
    hotspots = Counter(i.location_name.split()[0] if i.location_name else "Unknown" for i in items)
    # avg time to return approx from matched->returned using created_at spread (MVP metric)
    # avg time to return from completed handovers (fallback: 0)
    avg_return_hours = 0
    try:
        hs = db.query(Handover).filter(Handover.status=="RETURNED").all()
        gaps = []
        for h in hs:
            m = db.get(Match, h.match_id); lost_i = db.get(Item, m.lost_id) if m else None
            if lost_i and h.created_at and lost_i.created_at:
                gaps.append((h.created_at - lost_i.created_at).total_seconds()/3600)
        if gaps: avg_return_hours = round(statistics.mean(gaps), 1)
    except Exception: pass
    # weekly trend: items per day, last 7 days
    weekly = []
    today = datetime.now(timezone.utc).date()
    for d_off in range(6, -1, -1):
        day = today - timedelta(days=d_off)
        c = sum(1 for i in items if i.created_at and i.created_at.date() == day)
        weekly.append({"day": day.strftime("%a"), "date": str(day), "count": c})
    return {"total_items": len(items), "lost": len(lost), "found": len(found), "returned": len(returned),
            "recovery_rate_pct": round(100*len(returned)/max(1,len(lost)),1),
            "avg_return_hours": avg_return_hours, "weekly_trend": weekly,
            "by_category": dict(Counter(i.category for i in items)),
            "matches": len(matches), "avg_match_score": round(statistics.mean([m.score for m in matches]),1) if matches else 0,
            "status_pipeline": dict(Counter(i.status for i in items)),
            "most_lost_categories": cats.most_common(5),
            "hotspots": [{"name": k, "count": v} for k,v in hotspots.most_common(8)],
            "top_matches": [{"id": m.id, "score": m.score, "lost_id": m.lost_id, "found_id": m.found_id, "explanation": m.explanation}
                            for m in sorted(matches, key=lambda x:-x.score)[:5]]}

@app.get("/api/hotspots")
def hotspots(db: Session = Depends(get_db)):
    items = db.query(Item).all()
    return {"pins": [{"id": i.id, "kind": i.kind, "title": i.title, "lat": i.lat, "lng": i.lng,
                      "location": i.location_name, "status": i.status, "emoji": i.image_note or "📦"} for i in items]}

# ---- Demo mode (end-to-end in <2 min) ----
@app.post("/api/demo/run")
def demo_run(db: Session = Depends(get_db)):
    from .seed import seed
    steps = []
    if db.query(Item).count() < 5:
        seed(force=True); steps.append("Seeded 30 campus items (5 built-in matching pairs).")
    else:
        steps.append(f"Using existing {db.query(Item).count()} items.")
    # pick/create the Dell laptop pair
    lost = db.query(Item).filter(Item.kind=="lost", Item.title.contains("Dell")).first()
    found = db.query(Item).filter(Item.kind=="found", Item.title.contains("Dell")).first()
    if not lost or not found:
        raise HTTPException(400, "Demo pair not found — run seed first (POST /api/seed).")
    if not lost.embedding: on_item_created(db, lost)
    ranked = matching.rank(lost, [found], top_n=1)
    if not ranked:
        steps.append("No candidate found item."); return {"steps": steps}
    r = ranked[0]
    steps.append(f"VisionAgent: extracted attrs from both photos (Dell · Black · laptop).")
    steps.append(f"MatchingAgent: {r['score']:.0f}/100 — {r['explanation']}")
    m = db.query(Match).filter(Match.lost_id==lost.id, Match.found_id==found.id).first()
    if not m:
        m = Match(lost_id=lost.id, found_id=found.id, score=r["score"], explanation=r["explanation"], breakdown=r["breakdown"])
        db.add(m); db.flush()
    lost.status = "MATCHED"; found.status = "MATCHED"
    agent_log(db, "MatchingAgent", "demo_score", f"Demo match {r['score']:.0f}/100 — {r['explanation']}", lost.id, m.id)
    # verification with correct answers (from secrets — in real flow owner types these)
    questions, expected = verification.generate_questions(found, lost)
    score, verdict = verification.score_answers(expected, expected)
    v = Verification(match_id=m.id, claimant_name="Demo Owner", claimant_email=lost.reporter_email,
                     questions=questions, expected=expected, answers=expected, score=score, verdict=verdict, attempts=1)
    db.add(v); db.flush()
    steps.append(f"VerificationAgent: {len(questions)} secret questions → owner answered correctly → {score:.0f}/100 ({verdict}).")
    if verdict == "verified":
        lost.status = "VERIFIED"; found.status = "VERIFIED"; m.status = "VERIFIED"
        notify_agent.verified(db, lost, found)
        steps.append("NotificationAgent: owner + finder notified (in-app + mock email logged). Contacts stay masked in public API.")
    code = recovery.make_code(m.id)
    h = Handover(match_id=m.id, pickup_point="Main Security Desk", slot="Today 4–6 PM", code=code)
    db.add(h); lost.status="HANDOVER_SCHEDULED"; found.status="HANDOVER_SCHEDULED"; m.status="HANDOVER_SCHEDULED"
    if lost and found: notify_agent.handover(db, lost, found, code)
    agent_log(db, "RecoveryAgent", "demo_handover", f"Demo handover {code} at Main Security Desk, Today 4–6 PM", lost.id, m.id)
    agent_log(db, "Orchestrator", "demo_complete", "End-to-end demo pipeline finished in seconds.", lost.id, m.id)
    db.commit()
    steps.append(f"RecoveryAgent: handover {code} scheduled at Main Security Desk (Today 4–6 PM). Open the match to complete pickup.")
    return {"steps": steps, "match_id": m.id, "lost_id": lost.id, "found_id": found.id,
            "score": r["score"], "explanation": r["explanation"], "verification": {"score": score, "verdict": verdict, "questions": questions},
            "handover": {"code": code, "pickup_point": "Main Security Desk", "slot": "Today 4–6 PM", "qr_payload": recovery.qr_payload(h)}}

@app.post("/api/seed")
def seed_endpoint(db: Session = Depends(get_db)):
    from .seed import seed
    seed(force=True)
    return {"ok": True, "items": db.query(Item).count(), "matches": db.query(Match).count()}

# ---- Auth (university email, MVP token) + dashboard + admin actions ----
import hashlib as _hl, base64 as _b64
def _token(email): return _b64.urlsafe_b64encode(email.encode()).decode() + "." + _hl.sha256((email+"lf-detective-secret").encode()).hexdigest()[:16]
def _user_dict(u): return {"id": u.id, "name": u.name, "email": u.email, "role": u.role}

@app.post("/api/auth/login")
def login(body: dict, db: Session = Depends(get_db)):
    email = (body.get("email") or "").strip().lower(); name = (body.get("name") or "").strip()
    if "@" not in email: raise HTTPException(400, "Enter a valid university email.")
    u = db.query(User).filter(User.email == email).first()
    role = "security" if email.startswith(("security","admin")) else "student"
    if not u:
        u = User(name=name or email.split("@")[0].title(), email=email, role=role); db.add(u); db.commit(); db.refresh(u)
    return {"token": _token(email), "user": _user_dict(u)}

@app.get("/api/auth/me")
def me(token: str = "", db: Session = Depends(get_db)):
    if "." not in token: raise HTTPException(401, "Login required")
    try: email = _b64.urlsafe_b64decode(token.split(".")[0]).decode()
    except Exception: raise HTTPException(401, "Invalid token")
    u = db.query(User).filter(User.email == email).first()
    if not u or _token(email) != token: raise HTTPException(401, "Invalid token")
    return _user_dict(u)

@app.get("/api/me/dashboard")
def my_dashboard(email: str = "", db: Session = Depends(get_db)):
    if not email: raise HTTPException(400, "email required")
    mine = db.query(Item).filter(Item.reporter_email == email).order_by(Item.created_at.desc()).all()
    notifs = db.query(Notification).filter(Notification.recipient_email == email).order_by(Notification.created_at.desc()).limit(30).all()
    return {"lost": [i.public_dict() for i in mine if i.kind=="lost"],
            "found": [i.public_dict() for i in mine if i.kind=="found"],
            "notifications": [{"id": n.id, "subject": n.subject, "body": n.body, "channel": n.channel, "at": n.created_at.isoformat() if n.created_at else None} for n in notifs]}

@app.post("/api/matches/{match_id}/decision")
def match_decision(match_id: str, body: dict, db: Session = Depends(get_db)):
    m = db.get(Match, match_id)
    if not m: raise HTTPException(404, "Match not found")
    d = (body.get("decision") or "").lower()
    if d == "approve": m.status = "APPROVED"
    elif d == "reject": m.status = "REJECTED"
    else: raise HTTPException(400, "decision must be approve|reject")
    lost = db.get(Item, m.lost_id)
    agent_log(db, "Orchestrator", f"match_{d}d", f"Security desk {d}d match {m.id} ({m.score:.0f}/100)", lost.id if lost else "", m.id); db.commit()
    return {"ok": True, "match": match_dict(db, m)}

@app.get("/api/admin/export")
def export_csv(db: Session = Depends(get_db)):
    from fastapi.responses import PlainTextResponse
    import csv as _csv, io as _io
    buf = _io.StringIO(); w = _csv.writer(buf)
    w.writerow(["id","kind","title","category","brand","color","location","status","created_at","reporter_email_masked"])
    for i in db.query(Item).order_by(Item.created_at.desc()).all():
        w.writerow([i.id, i.kind, i.title, i.category, i.brand, i.color, i.location_name, i.status,
                    i.created_at.isoformat() if i.created_at else "", (i.reporter_email or "")[:2]+"***"])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=lostfound-export.csv"})

# ---- Frontend hosting ----
@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    from fastapi.responses import Response
    svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🔍</text></svg>"
    return Response(svg, media_type="image/svg+xml")
@app.get("/")
def home():
    idx = FRONTEND / "index.html"
    return FileResponse(idx) if idx.exists() else JSONResponse({"service":"Lost & Found Detective API","docs":"/docs"})

if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND)), name="static")
