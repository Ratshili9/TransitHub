# TransitHub — AGENTS.md

> Entry point for OpenAI Codex, DeepSeek and general coding agents working in this repo.
> **Read [docs/TEAM.md](docs/TEAM.md) before claiming any work** — it defines roles, write scopes, the task board and Definition of Done.

**TransitHub** is a South African bus-transit pilot app for a founder pitch to bus operators. It is an installable mobile-first PWA plus a FastAPI backend: passengers see live buses on a map and route timelines, buy a pass with demo credits and a 4-digit PIN, and pay for friends without the app; drivers get a manifest of who is boarding and where they are getting off; operators get a dashboard and can publish service alerts. v0.1 has **no login, no real payments, simulated buses** and fictional operators (Jozi Metro, Highveld Coaches). Long-distance seat bookings and real payments are Phase 2. Tagline: *Buses, made easy.*

> **Older notes are superseded.** Root `AGENTS.md`/`CLAUDE.md` previously described an unrelated YOLO/VLM bus-stop auditing project with `claude-flow`/Ruflo orchestration. Those instructions do not apply to TransitHub; ignore `claude-flow`, VLM/ONNX and the old transit-infrastructure notes for this app.

## Read first (in order)

1. [docs/TEAM.md](docs/TEAM.md) — roles, ownership, task board, workflow, Definition of Done, run/verify, commit etiquette.
2. [docs/PRODUCT.md](docs/PRODUCT.md) — product brief, personas, v0.1 scope vs out-of-scope, wallet/PIN model, risks, roadmap.
3. [docs/API.md](docs/API.md) — **frozen** API contract, enums, error codes and seed data.
4. [docs/DESIGN.md](docs/DESIGN.md) — **frozen** UX brief, tokens, shared components, page specs, file ownership map.
5. [README.md](README.md) — how to run the demo and what is real vs simulated.

## Your role (from docs/TEAM.md)

- **Lead — DeepSeek / Codex:** architecture, shared frontend scaffold and design system, `API.md` + `DESIGN.md`, integration, product, final verification.
- **Claude:** backend & data engineer + verification partner — `backend/**` (FastAPI, SQLite, simulator, wallet/PIN, tests, security review).
- **Gemini:** frontend/UX engineer — passenger pages, driver console, operator dashboard, accessibility, visual polish.
- **QA / docs:** independent QA report (17 Dec 2026 — **GO WITH CAVEATS**, 98/98 checks, no open defects; QA-01 contrast fixed and independently re-tested) in [docs/QA-REPORT.md](docs/QA-REPORT.md); this charter, `PRODUCT.md`, `README.md` and agent entry files.
- If the model mix changes, the roles and write scopes stay. Do not assume a role beyond the task the Lead assigned you.

## How to pick up work

1. `team_task_list` → find a **ready, unowned** task in your area; read it in full (and its `blocked_by`).
2. `team_task_get` → `team_task_update` `claim` with the current `expected_revision`.
3. Work only inside the task's write scopes; message the owner (or Lead) for anything outside them.
4. Verify with the commands below, then `complete` the task and send the Lead a concise report: files, evidence, deviations, unverified items.
5. Blocked, or need a contract change? Message the Lead early — do not fork the contract.
6. No access to the task board from your CLI? Ask the Lead to claim/assign the task and record completion on your report.

## Non-negotiables

- **No login, no real payments, no card data, no real personal data.** These are explicit founder cuts for v0.1 — not "temporarily" added.
- **Demo honesty:** label simulated buses, demo credits, fictional operators and estimated occupancy. Never claim GPS, sensors, automatic passenger counting or real schedules.
- **Frozen contracts:** `docs/API.md` and `docs/DESIGN.md` are Lead-owned. Propose changes; never silently diverge or edit them.
- **Stay in your write scope.** Shared scaffold (`src/lib/**`, `src/components/**`, tokens/base/ui/map/shell CSS, `App.tsx`, configs, `scripts/**`) is Lead-only. Do not edit another owner's files.
- **Accessibility is a requirement:** semantic controls and labels, keyboard/focus, ≥48px primary touch targets, larger text, plain English ("getting off at"), and a list equivalent for every map. Never colour-only.
- **No secrets or generated junk in commits:** no `.env`, real credentials, `backend/data/*.db`, `.venv/`, `node_modules/`, `frontend/dist/`. No new dependencies without Lead approval.
- **Driver/operator endpoints and the demo wallet are open by design for the pitch.** Flag them as pilot blockers; never expose this build publicly.
- **Evidence before "done":** run the build/tests/browser check and report what actually happened. Passengers first when trade-offs are needed.

## Run, test, verify (Windows PowerShell)

```powershell
# Backend: from backend/
python -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000   # serves API + built frontend
# or system Python: python -m pytest ; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend: from frontend/
npm install
npm run build     # tsc --noEmit && vite build → frontend/dist
npm run dev       # Vite on http://127.0.0.1:5173, proxies /api → :8000
```

- Demo URL: `http://127.0.0.1:8000` (health: `/api/health`). DB: `backend/data/transithub.db`; `TH_DB_PATH` overrides, `TH_RESET=1` reseeds.
- Convenience wrappers: `scripts/start-demo.ps1` (build + serve), `scripts/dev.ps1` (backend + Vite).
- Driver console `/driver`; operator dashboard `/operator`. No login: passenger wallet is an anonymous device wallet (PIN set in-app); staff consoles are open for the demo.

## v0.1 boundaries

- **In:** passenger browse/map/guide/alerts/wallet/buy pass/boarding pass; pay for up to 6 passengers; 4-digit PIN; demo top-ups; cancel-before-boarding refunds; driver manifest, board/alight, walk-ups, crowding, incidents, start/end/resume; operator KPIs/fleet/routes/alerts; 3 local + 2 long-distance routes; English + larger-text setting; PWA installable.
- **Out:** logins, real payments/PSPs, seat reservations and long-distance booking (Phase 2), real GPS/AVL, automatic passenger counting, native apps, extra languages, operator billing, multi-city/multi-operator scale.
- **Status:** v0.1 pilot demo — fictional data; not for public distribution or commercial use. See [docs/PRODUCT.md](docs/PRODUCT.md) §11 for open questions and [docs/TEAM.md](docs/TEAM.md) for the workflow.
