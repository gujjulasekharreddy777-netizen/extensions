# PITCH — Lost & Found Detective

**Problem.** Every campus loses thousands of items a year. Security desks run paper registers; owners waste hours re-asking; finders hear nothing back; and vague public descriptions let anyone claim anyone's phone. The result: low recovery, repeated desk visits, and zero trust.

**Solution.** One tap to report (photo + map pin). Five collaborating AI agents then do the detective work:
👁 *Vision* extracts brand/colour/marks and redacts sensitive numbers · 🧩 *Matching* scores every candidate 0–100 (image, text, attributes, time, distance) and explains itself in plain English · 🛡 *Verification* asks only the real owner could answer — hidden marks, wallpaper, contents — before any contact is revealed · 🔔 *Notification* quietly alerts both sides · 🤝 *Recovery* issues a pickup point, slot and one-time code. Judges/staff watch it all in the Agent Activity Timeline.

**Tech.** FastAPI + SQLAlchemy (SQLite→Postgres), Pydantic agent contracts, Gemini multimodal with deterministic mock fallback (demo never breaks), hashing/CLIP-ready embeddings, Leaflet/OSM campus map, mobile-first UI with dark mode + a Next.js App Router scaffold sharing the same API.

**Impact.** Faster returns (agents match in seconds, 24×7), fewer fraudulent claims (secret-question gate + rate limiting), happier finders (they get notified and thanked), and data the desk never had: recovery rate, time-to-return, loss hotspots and most-lost categories for targeted prevention.

**Future.** Real CLIP+vector DB at scale, on-device photo privacy filters, QR scan handover, SMS/WhatsApp alerts, multi-campus federation so an item lost at one gate can be found at another.
