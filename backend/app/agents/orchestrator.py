from ..models import AgentLog, Item, Match
from .vision import VisionAgent
from .matching import MatchingAgent
from .verification import VerificationAgent
from .notification import NotificationAgent
from .recovery import RecoveryAgent

vision, matching, verification, notify_agent, recovery = VisionAgent(), MatchingAgent(), VerificationAgent(), NotificationAgent(), RecoveryAgent()

def log(db, agent, action, detail, item_id="", match_id=""):
    db.add(AgentLog(agent=agent, action=action, detail=detail, item_id=item_id, match_id=match_id))

def run_vision(db, item: Item):
    out = vision.analyze(item.title, item.description, item.image_url)
    item.category = item.category if item.category not in ("", "other") else out.category
    if not item.brand: item.brand = out.brand
    if not item.color: item.color = out.color
    if not item.distinctive_marks: item.distinctive_marks = out.distinctive_marks
    item.embedding = out.embedding
    item.attributes = {"brand": out.brand, "color": out.color, "material": out.material,
                       "condition": out.condition, "redacted": out.visible_text_redacted, "source": out.source}
    if out.visible_text_redacted:
        item.description = vision.redact(item.description)[0]
    log(db, "VisionAgent", "analyse",
        f"{out.category} · {out.brand} {out.color} · marks: {out.distinctive_marks or 'none'} · src={out.source}"
        + (" · sensitive visible text redacted" if out.visible_text_redacted else ""), item.id)
    return out

def find_matches(db, lost: Item, create=True):
    founds = db.query(Item).filter(Item.kind == "found").all()
    ranked = matching.rank(lost, founds, top_n=5)
    results = []
    for r in ranked:
        if create:
            m = Match(lost_id=lost.id, found_id=r["found_id"], score=r["score"],
                      explanation=r["explanation"], breakdown=r["breakdown"])
            db.add(m); db.flush()
            if r["score"] >= 50:
                lost.status = "MATCHED"
                found = db.get(Item, r["found_id"])
                if found and found.status == "REPORTED": found.status = "MATCHED"
                notify_agent.match_found(db, lost, found, r["score"]) if found else None
            log(db, "MatchingAgent", "score",
                f"{lost.title!r} vs found {r['found_id']}: {r['score']:.0f}/100 — {r['explanation']}", lost.id, m.id)
            results.append(m)
        else:
            results.append(r)
    return results

def on_item_created(db, item: Item):
    run_vision(db, item)
    log(db, "Orchestrator", "item_received", f"{item.kind.upper()} report: {item.title}", item.id)
    if item.kind == "lost":
        ms = find_matches(db, item)
        top = ms[0] if ms else None
        if top and top.score >= 50:
            log(db, "Orchestrator", "pipeline", f"Possible match {top.score:.0f}% — owner notified, verification available", item.id, top.id)
    else:
        # newly found: check against open lost items, best score wins
        losts = db.query(Item).filter(Item.kind == "lost", Item.status.in_(["REPORTED","MATCHED"])).all()
        for lost in losts:
            ranked = matching.rank(lost, [item], top_n=1)
            if ranked and ranked[0]["score"] >= 50:
                m = Match(lost_id=lost.id, found_id=item.id, score=ranked[0]["score"],
                          explanation=ranked[0]["explanation"], breakdown=ranked[0]["breakdown"])
                db.add(m); db.flush()
                item.status = "MATCHED"; lost.status = "MATCHED"
                notify_agent.match_found(db, lost, item, m.score)
                log(db, "MatchingAgent", "score", f"New found item matched a lost report: {m.score:.0f}/100 — {m.explanation}", item.id, m.id)
    db.commit()
