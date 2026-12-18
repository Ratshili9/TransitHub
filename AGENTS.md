# TransitHub — AGENTS.md (v0.2 Limpopo Launch)

> Entry point for OpenAI Codex, DeepSeek and general coding agents. **Read [docs/TEAM.md](docs/TEAM.md) before claiming any work** — roles, write scopes, task board, Definition of Done and git/GitHub etiquette live there.

**TransitHub** is a South African bus-transit pilot app. **v0.2 is the Limpopo launch**: live in Limpopo (Polokwane) with fictional **Polokwane Metro** (local) and **Limpopo Coaches** (intercity) — 3 local + 3 long-distance routes, 20 stops, 8 buses/drivers. Passengers stay login-free (device wallet + 4-digit PIN + demo credits), see live buses on a map, buy boarding passes for themselves and up to five friends, view public **driver/operator profiles**, and **Report a concern**. Staff roles are real: **drivers** sign in with a 6-digit code and see only assigned trips; **operators** sign in with a company access code and manage only their own dashboard (Overview, Fleet, Routes, Drivers, Reports, Alerts); the **platform owner** signs in at `/admin` to onboard/suspend/activate operators (with demo starter-network cloning), rotate codes, manage **Sponsored** home ads, toggle **Regions** (Limpopo live; Gauteng, Western Cape and the rest coming soon) and resolve reports. The backend runs on **SQLite** by default (laptop demo, 121 tests, single-host pilot) and on **PostgreSQL/Supabase** when `DATABASE_URL` is set — the adapter (`backend/app/db_pg.py`) is implemented and verified locally (6 Postgres integration tests, 78/78 API checks on a Postgres-backed server); only the hosted Supabase project is pending founder credentials. Original start date preserved: *Started 27 April 2024 · Rebuilt for the Limpopo launch, 2026.* Repo: [github.com/Ratshili9/TransitHub](https://github.com/Ratshili9/TransitHub) (public for review; proprietary/all rights reserved, no LICENSE).

> **Older notes are superseded.** Root files previously described an unrelated YOLO/VLM bus-stop auditing project with `claude-flow`/Ruflo, and the repo's original 2024 C++ route-master prototype is removed. Neither applies to TransitHub; ignore them.

## Read first (in order)

1. [docs/TEAM.md](docs/TEAM.md) — roles (Lead, Claude/backend, `db-migrate`, Gemini frontend, `admin`, QA, docs), ownership, task board, DoD, git/GitHub flow, run/verify.
2. [docs/PRODUCT.md](docs/PRODUCT.md) — product brief, Limpopo launch, personas/JTBD, auth & roles, reports/ads/regions, risks, roadmap, open questions.
3. [docs/API-V0.2.md](docs/API-V0.2.md) — **frozen** v0.2 API contract, auth, seed data (extends `docs/API.md`).
4. [docs/DESIGN-V0.2.md](docs/DESIGN-V0.2.md) — **frozen** v0.2 UX brief, new pages, ownership (extends `docs/DESIGN.md`).
5. [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — Supabase/Postgres, env, hosting, Google One vs Firebase/Supabase.
6. [README.md](README.md) — how to run, demo codes, walkthrough, what is real vs simulated.

## Your role (from docs/TEAM.md)

- **Lead — DeepSeek / Codex:** architecture, shared frontend scaffold (`api`/`auth`/`types`/`ReportSheet`), contracts, new icon, integration, deployment guide, final verification, git/tags/GitHub force-push.
- **Claude (`backend`):** backend & data engineer + verification partner — `backend/**` v0.2 (Limpopo seed, sessions/auth, operator/driver/admin endpoints, reports, ads, regions, tests).
- **`db-migrate` (delivered by Lead — 18 Dec 2026):** PostgreSQL/Supabase adapter `backend/app/db_pg.py`, row-lock concurrency in `passes.py`, `tests/test_postgres.py` (6 tests), schema/cutover docs. Remaining: hosted Supabase cutover once the founder supplies credentials.
- **Gemini — frontend/UX:** `passenger-browse` (incl. OperatorProfile), `passenger-wallet`, `driver` (login + scoped console), `operator` (login + Drivers/Reports); **`admin`** owns the new `/admin` console.
- **QA / docs:** v0.1 independent audit + v0.2 verification update in `docs/QA-REPORT.md` (v0.2 QA subagent transport failed; Lead ran the final verification); this charter, `PRODUCT.md`, `README.md` and agent entry files.
- If the model mix changes, the roles and write scopes stay. Do not assume a role beyond the task the Lead assigned you.

## How to pick up work

1. `team_task_list` → find a **ready, unowned** task in your area; read it in full (and its `blocked_by`).
2. `team_task_get` → `team_task_update` `claim` with the current `expected_revision`.
3. Work only inside the task's write scopes; message the owner (or Lead) for anything outside them.
4. Verify with the commands below, then `complete` the task and send the Lead a concise report: files, evidence, deviations, unverified items.
5. Blocked, need a contract/shared-component change, or found a scoping/security hole? Message the Lead early — do not fork the contract or hand-roll API clients.
6. No access to the task board from your CLI? Ask the Lead to claim/assign the task and record completion on your report.

## Non-negotiables

- **Passengers stay login-free; staff roles are enforced by the API.** Driver → assigned trips only (`403 NOT_YOUR_TRIP`); operator → own company only; admin → owner only. Hiding a button is not access control.
- **No real payments, no card data, no real personal data; demo credits only.** Long-distance seat reservations remain Phase 2.
- **Demo honesty:** "live in Limpopo" is the in-app launch region with fictional operators/drivers/routes/ratings/bios/ads, simulated buses and demo credits; cloud provisioning is pending founder credentials. Never claim GPS/sensors/real reviews/real sponsors or a hosted production service.
- **Secrets:** never commit or print a real admin code, `backend/data/admin-code.txt`, `.env`, `DATABASE_URL`/passwords, tokens or API keys. Demo operator/driver codes are demo-only; rotate before any live launch. Admin code comes from `TH_ADMIN_CODE` or a local generated file.
- **Reports are anonymous to operators/admins** — never expose the reporter's device ID; no driver phone numbers or contact details anywhere. Ads always labelled "Sponsored · Demo sponsor".
- **Frozen contracts & scope:** `docs/API-V0.2.md` + `docs/DESIGN-V0.2.md` are Lead-owned; shared scaffold (`src/lib/**`, `src/components/**`, tokens/base/ui/map/shell CSS, `App.tsx`, configs, `scripts/**`) is Lead-only; `db-migrate` coordinates with `backend` on the DB layer.
- **Limpopo-first, data-driven, no Jozi remnants** in UI or docs (Johannesburg Park Station is a legitimate LC1 stop).
- **Accessibility is a requirement:** semantic controls and labels, keyboard/focus, ≥48px primary targets, larger text, plain English, list equivalents for maps, errors announced — new login/report/admin forms included.
- **No secrets or generated junk in commits:** no `.env`, DB files, `.venv/`, `node_modules/`, `frontend/dist/`, `.tools/`. No new dependencies without Lead approval.
- **Evidence before "done":** run the build/tests/browser check and report what actually happened. Passengers first when trade-offs are needed.

## Run, test, verify (Windows PowerShell)

```powershell
# Backend (SQLite default), from backend/
python -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000   # serves API + built frontend
# PostgreSQL/Supabase instead of SQLite: set $env:DATABASE_URL=... and run the same command (TH_DB_PATH ignored); see docs/DEPLOYMENT.md
# Postgres integration tests: $env:TEST_DATABASE_URL=...; python -m pytest tests/test_postgres.py -q  (6 tests; needs a Postgres, e.g. pgserver)

# Frontend, from frontend/
npm install
npm run build     # tsc --noEmit && vite build → frontend/dist
npm run dev       # Vite on http://127.0.0.1:5173, proxies /api → :8000
```

- Demo URL: `http://127.0.0.1:8000`; health `/api/health`. DB: `backend/data/transithub.db`; `TH_DB_PATH` overrides; `TH_RESET=1` reseeds (also clears staff sessions). `/admin` owner login: code from `TH_ADMIN_CODE` or local `backend/data/admin-code.txt` (never commit; don't print a real code).
- **Demo codes (demo-only):** operator `PM-7K4Q2X` (Polokwane Metro) / `LC-9T2M8V` (Limpopo Coaches); driver codes in README/API-V0.2 §7.5 (e.g. `412806` = Tebogo Mokoena, Bus 101, LP1).
- Consoles: `/driver` (driver code), `/operator` (company code), `/admin` (owner code). Passengers: `/`, `/map`, `/routes/lp1`, `/operators/polokwane-metro`, `/guide`, `/alerts`, `/wallet`, `/profile`.
- Convenience wrappers: `scripts/start-demo.ps1` (`-Reset`, `-NoBuild`, `-Port`), `scripts/dev.ps1`; see `scripts/README.md`.

## v0.2 boundaries

- **In:** Limpopo network (LP1–LP3 local, LC1–LC3 long-distance; Polokwane Metro, Limpopo Coaches); passenger Home/Regions/Sponsored/Routes/RouteDetail/Map/OperatorProfile/Guide/Alerts/Book/Pass/Wallet/Profile; public driver/operator cards; Report a concern → operator + admin reports with resolve note; driver login + scoped console; operator login + scoped dashboard + Drivers + Reports + Alerts; Admin console (overview, onboard with starter-network cloning, suspend/activate/rotate, Ads, Regions, Reports); sessions/logout/revocation; PostgreSQL/Supabase support via `DATABASE_URL` (adapter + 6 integration tests; hosted cutover pending credentials); new "Sunrise Route" icon; PWA; larger text; English only.
- **Out:** real payments/PSPs, long-distance booking/seat inventory (Phase 2), real GPS/AVL, native apps, extra languages, real operator/driver/rating/ad data, individual staff accounts/2FA/login rate limiting, ad/operator billing, provisioned cloud hosting / hosted Supabase cutover (pending credentials), Docker image build, multi-admin audit log, replies to reporters.
- **Status:** v0.2 Limpopo launch pilot demo — fictional data; public repo for review, proprietary/all rights reserved; v0.2 verification notes and residual risks in [docs/QA-REPORT.md](docs/QA-REPORT.md). Product open questions: [docs/PRODUCT.md](docs/PRODUCT.md) §12.
