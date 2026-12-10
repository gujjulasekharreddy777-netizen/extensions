import hashlib
from ..config import PICKUP_POINTS

TIME_SLOTS = ["Today 12–2 PM", "Today 4–6 PM", "Tomorrow 10 AM–12 PM", "Tomorrow 3–5 PM"]

class RecoveryAgent:
    name = "RecoveryAgent"
    def plan(self, match):
        nearest = PICKUP_POINTS[0]
        return {"pickup_points": PICKUP_POINTS, "suggested": nearest, "time_slots": TIME_SLOTS,
                "flow": ["REPORTED","MATCHED","VERIFIED","HANDOVER_SCHEDULED","RETURNED"]}
    def make_code(self, match_id):
        h = hashlib.sha256(match_id.encode()).hexdigest()[:6].upper()
        return f"LF-{h[:3]}-{h[3:]}"
    def qr_payload(self, handover):
        return f"LOSTFND|code={handover.code}|match={handover.match_id}|point={handover.pickup_point}|slot={handover.slot}"
