import math
from datetime import datetime
from .vision import cosine, tokenize

def haversine_m(lat1, lng1, lat2, lng2):
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2-lat1); dl = math.radians(lng2-lng1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(a))

def jaccard(a, b):
    A, B = set(tokenize(a)), set(tokenize(b))
    if not A or not B: return 0.0
    return len(A & B) / len(A | B)

def attr_overlap(lost, found):
    hits, total, parts = 0, 0, []
    for field, label in [("category","category"),("brand","brand"),("color","color")]:
        lv, fv = (getattr(lost, field, "") or "").lower(), (getattr(found, field, "") or "").lower()
        if lv or fv:
            total += 1
            if lv and lv == fv: hits += 1; parts.append(f"same {label}")
    lm, fm = (lost.distinctive_marks or "").lower(), (found.distinctive_marks or "").lower()
    if lm or fm:
        total += 1
        if lm and fm and (lm.split()[0] in fm or fm.split()[0] in lm):
            hits += 1; parts.append("similar distinctive marks")
    return (hits/total if total else 0.0), parts

class MatchingAgent:
    name = "MatchingAgent"
    def score_pair(self, lost, found):
        emb = max(0.0, cosine(lost.embedding or [], found.embedding or []))
        txt = jaccard(f"{lost.title} {lost.description}", f"{found.title} {found.description}")
        att, parts = attr_overlap(lost, found)
        # time: found should be after lost; decay over 7 days
        gap_h = None
        try:
            gap_h = (found.created_at - lost.created_at).total_seconds()/3600
        except Exception: pass
        if gap_h is None: time_s = 0.5
        elif gap_h < -1: time_s = 0.1
        elif gap_h < 0: time_s = 0.3
        else: time_s = max(0.0, 1.0 - math.log1p(gap_h)/math.log1p(24*7))
        dist_m = haversine_m(lost.lat or 0, lost.lng or 0, found.lat or 0, found.lng or 0)
        loc_s = max(0.0, 1.0 - dist_m/2000.0)  # 0 at 2km+
        total = round(100*(0.35*emb + 0.20*txt + 0.20*att + 0.10*time_s + 0.15*loc_s), 1)
        reasons = list(parts)
        if emb > 0.5: reasons.append("high image/text embedding similarity")
        if dist_m < 500: reasons.append(f"found ~{int(dist_m)}m from last-seen place")
        elif dist_m < 2000: reasons.append(f"found ~{dist_m/1000:.1f}km from last-seen place")
        if gap_h is not None and 0 <= gap_h < 48: reasons.append(f"found {gap_h:.0f}h after it was lost")
        if found.brand and lost.brand and found.brand.lower()==lost.brand.lower(): reasons.append(f"same {found.brand} {found.category}")
        expl = "; ".join(reasons[:4]) if reasons else "partial attribute overlap"
        expl = expl[0].upper()+expl[1:] + f" — confidence {total:.0f}/100."
        return {"score": total, "explanation": expl,
                "breakdown": {"image_embedding": round(emb,3), "text": round(txt,3), "attributes": round(att,3),
                              "time": round(time_s,3), "location": round(loc_s,3),
                              "distance_m": round(dist_m), "gap_hours": (round(gap_h,1) if gap_h is not None else None)}}

    def rank(self, lost, candidates, top_n=5):
        scored = []
        for f in candidates:
            if f.kind != "found" or f.id == lost.id or f.status in ("RETURNED",): continue
            s = self.score_pair(lost, f)
            scored.append({"found_id": f.id, **s})
        return sorted(scored, key=lambda x: -x["score"])[:top_n]
