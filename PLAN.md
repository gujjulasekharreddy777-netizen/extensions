# Lost & Found Detective — Implementation Plan (Step 0)

## Problem
Campuses lose thousands of items yearly (IDs, phones, wallets, keys). Security desks
rely on paper registers and memory; owners lose hours, finders get no feedback, and
fraudulent claimants exploit vague descriptions. No single system estimates *how
confident* a match is, proves ownership safely, or coordinates handover.

## Architecture
```
Browser (mobile-first UI, Leaflet/OSM map)
  │  REST/JSON (fetch)                    ┌── VisionAgent ── attributes + embedding + redaction
  ▼                                       ├── MatchingAgent ─ hybrid score + explanation
FastAPI backend ──► Orchestrator ────────►├── VerificationAgent ─ questions + scoring + rate-limit
  │   (agents are pure-ish services       ├── NotificationAgent ─ in-app + mock email log
  │    with Pydantic in/out schemas)      └── RecoveryAgent ─ handover plan + code + status machine
  ├── SQLAlchemy ──► SQLite (MVP) / Postgres-compatible schema
  ├── Embeddings: deterministic token-vectors (mock) / CLIP/Gemini when key present
  └── Gemini API (optional, .env GEMINI_API_KEY) → graceful mock fallback
```
Every agent decision appends an `AgentLog` row → "Agent Activity Timeline" in UI.

## Folder structure
```
lost-found-detective/
  PLAN.md  README.md  PITCH.md  .env.example  docker-compose.yml
  backend/
    requirements.txt
    app/
      main.py        FastAPI app + all REST endpoints + static frontend hosting
      models.py      SQLAlchemy models (Postgres-compatible types only)
      schemas.py     Pydantic request/response + agent I/O schemas
      config.py      env loading (GEMINI_API_KEY, SMTP, DATABASE_URL)
      seed.py        30 items, 5 pre-built pairs, notifications
      agents/
        __init__.py  exports
        vision.py    VisionAgent: attrs, embedding, redaction, optional Gemini call
        matching.py  MatchingAgent: hybrid scoring + plain-language explanation
        verification.py VerificationAgent: question gen, answer scoring, anti-fraud
        notification.py NotificationAgent: in-app rows + mock email logger/SMTP
        recovery.py  RecoveryAgent: pickup points/slots, handover code, QR payload
        orchestrator.py wires agents: on-create & on-claim pipelines, timeline logging
  frontend/
    index.html       Primary runnable UI (Tailwind CDN + Leaflet) — zero-build demo
    nextjs-scaffold/ Next.js (App Router+TS) scaffold mirroring the same API for production
  docs/ARCHITECTURE.md
```

> Frontend note: the zero-build `frontend/index.html` is the demo surface (one-command
> start, never breaks). `frontend/nextjs-scaffold/` contains the Next.js App Router +
> TypeScript + Tailwind page structure against the identical REST API so the team can
> swap it in without backend changes.

## Data models (SQLAlchemy, Postgres-compatible)
- `Item` — id, kind(lost/found), title, description, category, brand, color, material,
  distinctive_marks (public), secret_details (JSON, owner-only, never serialized publicly),
  location_name, lat, lng, storage_location, reporter_name/email/phone (masked pre-verify),
  consent, image_url/data_url, embedding (JSON list), attributes (JSON), status, created_at
- `Match` — lost_id, found_id, score(0-100), explanation, breakdown(JSON), status, created_at
- `Verification` — match_id, claimant_name/email, questions(JSON), answers(JSON),
  score, verdict(verified/needs-review/rejected), attempts_key, created_at
- `Notification` — recipient_email, channel(in-app/email), subject, body, is_read, created_at
- `AgentLog` — agent, action, detail, item_id/match_id, created_at (timeline)
- `Handover` — match_id, pickup_point, slot, code, status, created_at

Status machine: `REPORTED → MATCHED → VERIFIED → HANDOVER_SCHEDULED → RETURNED` (+ `REJECTED`).

## Agent responsibilities (Pydantic I/O in `schemas.py`)
| Agent | Input | Output |
|---|---|---|
| Vision | image ref + title/desc | attributes, embedding, redacted preview flag |
| Matching | lost Item, found pool | top-N MatchOut with 0–100 score, breakdown, explanation |
| Verification | match + claimant | 3–5 secret questions; verdict + score after answers |
| Notification | event + recipients | Notification rows (+ email log), privacy-safe copy |
| Recovery | verified match | pickup options, handover code, status transitions |
| Orchestrator | any item/claim event | runs pipeline, writes AgentLog timeline, notifies |

Hybrid match score: `0.35·embedding cosine + 0.20·text similarity + 0.20·attribute overlap
+ 0.10·time proximity + 0.15·location proximity`, found must be ≥ lost time (soft penalty if not).

## Task list (executed in order, tested per milestone)
1. Backend core: models, schemas, CRUD, validation, file-size/type limits.
2. Agents + orchestrator + timeline + anti-fraud rate limiting.
3. Seed (30 items / 5 pairs) + Demo Mode end-to-end simulation.
4. Frontend: home choice, report forms + map pin, browse, match compare, verification
   chat, recovery/handover, admin dashboard + analytics + hotspots.
5. Docs (README w/ Mermaid, PITCH, .env.example, docker-compose), run + smoke test.

## Privacy & safety
Contact details masked until VERIFIED; `secret_details` never in public serialization;
ID/card numbers redacted by VisionAgent patterns; consent checkbox required; upload
limited to images ≤5MB; verification max 3 attempts per email+match (then `needs-review`).

## Demo script (<2 min)
Seed → pick "Demo Mode": creates a lost report → Vision extracts attrs → Matching finds
the planted pair (≥85) → Verification questions generated → auto-answer correctly →
verdict VERIFIED → notifications logged → handover code issued → timeline shows all agents.
