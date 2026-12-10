# Lost & Found Detective 🔍

AI-powered campus lost & found: **Vision → Matching → Verification → Notification → Recovery** agents match reports by photo/description, location and time, prove ownership with secret questions, and coordinate a coded handover. Demo-ready in **one command**, works with **zero API keys** (mock AI fallback).

```mermaid
flowchart LR
  U[Student] -->|lost/found report + photo| FE[Next-ready web UI<br/>Leaflet campus map]
  FE -->|REST| API[FastAPI + Orchestrator]
  API --> V[👁 VisionAgent<br/>attrs + embedding + redaction]
  API --> M[🧩 MatchingAgent<br/>hybrid 0–100 + explanation]
  API --> VE[🛡 VerificationAgent<br/>secret Qs · rate-limited]
  API --> N[🔔 NotificationAgent<br/>in-app + email/mock]
  API --> R[🤝 RecoveryAgent<br/>pickup point · code · QR]
  V & M & VE & N & R --> LOG[(AgentLog timeline<br/>+ SQLite)]
  V -.->|GEMINI_API_KEY optional| G[Gemini multimodal]
```

## Quick start (one command)
```bash
# 1. backend (Python 3.10+)
cd backend && pip install -r requirements.txt
cp ../.env.example .env   # optional: add GEMINI_API_KEY for live AI
python -m app.seed        # 30 items, 5 matched pairs
python -m uvicorn app.main:app --port 8000
# 2. open http://localhost:8000  → click ▶ Demo Mode
#    API docs: http://localhost:8000/docs
```
Windows one-liner: `start.ps1` (repo root) does the same. Docker: `docker compose up` → http://localhost:8000.

## Demo script (<2 min)
Hit **▶ Demo Mode**: Vision extracts *Dell·Black·laptop* → Matching scores the planted pair **86/100** with a plain-language reason → Verification generates 3 secret questions (sticker, scratch, wallpaper…) → owner answers → **verified** → owner+finder notified → handover code `LF-XXX-XXX` issued. Watch every step land in the **Agent Activity Timeline**.

## Features
- **Report lost/found**: photo upload (≤5MB, type-checked) or JSON, category/brand/colour, tap-to-pin campus map (Leaflet/OSM), storage location for found items, consent required.
- **Hybrid matching**: embedding cosine (35%) + text (20%) + attributes (20%) + time (10%, found-after-lost, decay) + location (15%, haversine). Top-5 with 0–100 score, breakdown JSON, and human explanation.
- **Privacy**: emails/phones masked (`se***@campus.edu`) and `secret_details` **never** serialized until VERIFIED; ID/card numbers redacted by VisionAgent.
- **Verification chat**: 3–5 owner-only questions, LLM-style token scoring, verdicts `verified / needs-review / rejected`, max 3 attempts per claimant+match (429 + needs-review beyond).
- **Recovery**: pickup points + time slots, `LF-` handover code + QR payload, status machine `REPORTED → MATCHED → VERIFIED → HANDOVER_SCHEDULED → RETURNED`.
- **Security-desk dashboard**: pipeline counts, recovery rate, avg match score, most-lost categories, hotspots; manual status override (`POST /api/items/{id}/status`).
- **Multi-agent transparency**: every decision in `/api/agent-logs` → live timeline in UI.

## API (selected)
| Endpoint | Purpose |
|---|---|
| `GET /api/items?kind=&q=` | board (masked contacts) |
| `POST /api/items` / `/api/items/upload` | report (JSON / multipart photo) |
| `GET /api/items/{id}/matches` | ranked matches + explanations |
| `POST /api/verifications/start` → `/{id}/answer` | ownership chat |
| `POST /api/recovery/{match_id}/schedule` · `/complete?code=` | handover |
| `GET /api/agent-logs` · `/api/notifications` · `/api/admin/stats` · `/api/hotspots` | observability |
| `POST /api/demo/run` · `POST /api/seed` | demo / reseed |

Full interactive docs at `/docs` (FastAPI OpenAPI).

## Tech & structure
FastAPI + SQLAlchemy (SQLite MVP, Postgres-compatible schema) · Pydantic agent I/O schemas (`backend/app/schemas.py`) · agents in `backend/app/agents/` (vision/matching/verification/notification/recovery/orchestrator) · embeddings: deterministic hashing vectors in mock mode, Gemini call when `GEMINI_API_KEY` set, CLIP/ChromaDB drop-in noted in `requirements.txt` · frontend: zero-build mobile-first UI in `frontend/index.html` (Tailwind+Leaflet, dark/light) served by the API for bulletproof demos, plus a Next.js App Router scaffold in `frontend/nextjs-scaffold/` against the same API for production.

## Tests
```bash
cd backend && python smoke_test.py   # 13 checks: masking, CRUD, verification, demo, timeline…
```

## Roadmap
Real CLIP+ChromaDB embeddings, Gemini vision on uploaded bytes, Postgres+Alembic, SMTP/SMS providers, Next.js frontend, QR scan-to-complete handover, multi-campus tenancy.
