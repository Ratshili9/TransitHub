# TransitHub — CLAUDE.md

> Entry point for Claude Code on TransitHub. **Read [docs/TEAM.md](docs/TEAM.md) before claiming work** — it is the canonical team charter (roles, write scopes, task board, Definition of Done, commits, run/verify).
> **Older notes are superseded.** This repo previously held an unrelated YOLO/VLM bus-stop auditing project and `claude-flow`/Ruflo instructions. Those do not apply to TransitHub; ignore `claude-flow`, VLM/ONNX and the old transit-infrastructure notes for this app.

## What we are building

**TransitHub** is a South African bus-transit pilot app for a founder pitch to bus operators. v0.1 is an installable mobile-first PWA + FastAPI backend: passengers see live buses on a map and route timelines, buy a pass with demo credits (1 credit = R1) and a 4-digit PIN, and can pay for friends without the app; drivers get a manifest of who is boarding and where they are getting off; operators get a dashboard and publish service alerts. It is a **demo** — no login, no real payments, simulated buses, fictional operators (Jozi Metro local; Highveld Coaches long-distance). Long-distance seat bookings and real payments are Phase 2. Tagline: *Buses, made easy.*

## Your role: backend & data engineer + verification partner

Per [docs/TEAM.md §1.2](docs/TEAM.md), Claude owns **`backend/**`**:

- FastAPI app, SQLite schema and deterministic seed data, asyncio simulator tick, static SPA serving when `frontend/dist` exists.
- Wallet / PIN (PBKDF2 hash, never returned) / credits / passes / idempotent purchase and cancellation logic.
- Driver and operator endpoints, alerts, walk-ups, crowding, incident → suspended-trip behaviour.
- `backend/tests/` pytest suite; live smoke check on port 8000.
- **Correctness and security review:** challenge contract ambiguities, verify the demo path end to end, flag open/unauthenticated endpoints and any wallet/PIN risks to the Lead.

Do not edit frontend files, `docs/API.md`, `docs/DESIGN.md` or the docs owned by others. If the contract is wrong or incomplete, message the Lead — do not silently diverge. Gemini owns the frontend/UX pages; the Lead owns the scaffold and contracts.

## Read first

1. [docs/TEAM.md](docs/TEAM.md) — roles, ownership, task board workflow, DoD, commit etiquette.
2. [docs/PRODUCT.md](docs/PRODUCT.md) — product brief, MVP scope, wallet model and risks.
3. [docs/API.md](docs/API.md) — **frozen** contract, status/error enums, seed data, backend acceptance list (§8).
4. [docs/DESIGN.md](docs/DESIGN.md) — UX brief so your data matches what the UI needs; §6 ownership map.
5. [README.md](README.md) — run commands and the demo walkthrough.

## How to pick up work

- `team_task_list` → pick a ready, unowned backend task → `team_task_get` → `team_task_update` `claim` with the current `expected_revision`.
- Stay inside the task's `write_scopes` (`backend/**` typically). Complete the task only after tests pass, then send the Lead a short report: files, command output/evidence, deviations, unverified items, follow-ups.
- Blocked or need a contract change? Message the Lead early. If your CLI cannot reach the task board, ask the Lead to claim/assign on your behalf.

## Non-negotiables

- **No login, no real payments, no card data, no real personal data** — founder cuts for v0.1.
- **Demo honesty:** simulated positions, demo credits, fictional operators, estimated occupancy; no claim of GPS, sensors or automatic passenger counting.
- **Frozen contract:** implement exact shapes, enums, status/error codes and seed data; Lead arbitrates changes.
- **No secrets or generated junk committed:** no `.env`, real credentials, DB files, `.venv/`, `__pycache__`, caches. No new dependency without Lead approval (fastapi, uvicorn, pydantic, pytest, httpx; stdlib otherwise).
- **Open by design, not production:** driver/operator endpoints have no auth in this demo; flag as a pilot blocker and never expose the build publicly.
- **Evidence before "done":** run `python -m pytest` and a live uvicorn smoke check after your last change.

## Run and verify (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# system Python works too: python -m pytest ; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Health: `Invoke-RestMethod http://127.0.0.1:8000/api/health`. API base `/api`; timestamps ISO-8601 UTC. DB: `backend/data/transithub.db`; `TH_DB_PATH` overrides, `TH_RESET=1` recreates and reseeds.
- Backend acceptance list: [docs/API.md §8](docs/API.md). Fresh-clone reset: delete the DB or set `TH_RESET=1`, then start uvicorn.
- Verify the real loop, not only unit tests: wallet auto-create + 120 welcome credits → set PIN → quote/buy (2 passengers) → driver manifest shows group + destination → board → walk-ups/crowding → incident suspends trip + alert visible in `/api/live` → operator overview reflects the sale; long-distance booking rejected; cancel refunds.
- Frontend (for reference, owned by Gemini/Lead): `cd frontend; npm run build`; full demo at `http://127.0.0.1:8000`; Vite dev at `http://127.0.0.1:5173` proxying `/api`.

## v0.1 boundaries

- **In:** everything listed in [docs/API.md](docs/API.md) — wallet/PIN/credits, passes (1–6 passengers), cancel/refund, driver console endpoints (start/end/resume, board/alight, walk-ups, crowding, incidents), operator overview + alerts, simulated live feed, static SPA serving, 3 local + 2 long-distance routes, 2 fictional operators.
- **Out:** logins, real payments/PSPs, long-distance booking/seat inventory (Phase 2), real AVL/GPS, native apps, operator billing, multi-city scale.
- **Status:** v0.1 pilot demo — fictional data; not for public distribution or commercial use. Independent QA (17 Dec 2026): **GO WITH CAVEATS** — 98/98 checks, no open defects, 77 backend tests passed; QA-01 contrast fixed and independently re-tested (0/614 below AA) — [docs/QA-REPORT.md](docs/QA-REPORT.md). Product open questions: [docs/PRODUCT.md §11](docs/PRODUCT.md); team workflow: [docs/TEAM.md](docs/TEAM.md).
