# TransitHub — CLAUDE.md (v0.2 Limpopo Launch)

> Entry point for Claude Code. **Read [docs/TEAM.md](docs/TEAM.md) first** — roles, write scopes, task board, Definition of Done, git/GitHub flow.
> **Older notes are superseded.** This repo began in April 2024 as a C++/route-master prototype (removed in the 2026 rebuild) and a previous unrelated YOLO/VLM/`claude-flow` setup; ignore those. Current repo: [github.com/Ratshili9/TransitHub](https://github.com/Ratshili9/TransitHub) (public for review; proprietary/all rights reserved, no LICENSE).

## What we are building

**TransitHub** is a South African bus-transit pilot. **v0.2 is the Limpopo launch**: live in Limpopo (Polokwane) with fictional **Polokwane Metro** (local) and **Limpopo Coaches** (intercity) — 3 local + 3 long-distance routes, 20 stops, 8 buses/drivers. Passengers stay login-free (device wallet + 4-digit PIN + demo credits), see live buses on a map, open **driver/operator profiles** from a bus tap, **Report a concern**, buy boarding passes for up to six people. Staff roles are enforced by the API: **drivers** (`/driver`, 6-digit code) see only assigned trips; **operators** (`/operator`, company code) manage only their own dashboard (Overview, Fleet, Routes, Drivers, Reports, Alerts); the **platform owner** (`/admin`, owner code) onboards/suspends operators (with demo starter-network cloning), rotates codes, manages **Sponsored** ads, toggles **Regions** (Limpopo live; others coming soon) and resolves reports. Backend: **FastAPI + SQLite** (121 tests) or **PostgreSQL/Supabase** when `DATABASE_URL` is set (adapter implemented & verified locally: 6 Postgres integration tests; hosted Supabase cutover pending credentials). Start date preserved: *Started 27 April 2024 · Rebuilt for the Limpopo launch, 2026.*

## Your role: backend & data engineer + verification partner

Per [docs/TEAM.md](docs/TEAM.md): Claude owns **`backend/**`**:

- FastAPI app, SQLite schema + Limpopo seed, simulator tick, sessions/auth (admin/operator/driver), wallet/PIN/passes, driver/operator/admin endpoints, reports, ads, regions, static SPA serving.
- `backend/tests/` pytest suite (121 SQLite tests + 6 Postgres integration tests); live smoke checks.
- Correctness/security review: scoping, session revocation, double-spend, anonymous reports, no leaked access codes/device ids.
- PostgreSQL/Supabase: adapter `backend/app/db_pg.py`, schema/seed on first boot, row locks in `passes.py`, `tests/test_postgres.py`; reference DDL `backend/supabase/schema.sql`; cutover guide `backend/supabase/README.md`. Hosted Supabase project still pending founder credentials.
- Do not edit frontend, docs (except `backend/README.md`), or root files. Contract change → message the Lead; do not silently diverge.

## Read first

1. [docs/TEAM.md](docs/TEAM.md) — roles, task board, DoD, git flow.
2. [docs/PRODUCT.md](docs/PRODUCT.md) — product brief, scope, auth & report model, risks, open questions.
3. [docs/API-V0.2.md](docs/API-V0.2.md) + [docs/DESIGN-V0.2.md](docs/DESIGN-V0.2.md) — **frozen v0.2 contracts** (extend `docs/API.md` / `docs/DESIGN.md`).
4. [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — hosting, env, Supabase plan, security checklist.
5. [README.md](README.md) — demo codes, walkthrough, real vs simulated.

## How to pick up work

- `team_task_list` → find a ready task in your area → `team_task_get` → `team_task_update` `claim` with the expected revision.
- Stay inside `write_scopes`. Verify (`pytest`), complete the task, send the Lead a concise evidence report.
- Blocked / scoping or security hole / contract gap → message the Lead early. Task board unavailable? Ask the Lead to claim/assign on your behalf.

## Non-negotiables

- **Passengers login-free; staff roles enforced by the API, not hidden buttons.** Driver → assigned trips only (`403 NOT_YOUR_TRIP`); operator → own company; admin → owner. Suspending an operator / deactivating a driver revokes sessions and blocks sign-in. Hiding an operator removes it from all public reads and pass purchase.
- **No real payments, card data or real personal data.** Demo credits only; long-distance booking stays Phase 2. Reports are anonymous to operators/admins — never expose the reporter device id; no driver phone numbers/contacts.
- **Secrets:** never commit or print a real admin code, `backend/data/admin-code.txt`, `.env`, tokens, DB credentials. `TH_ADMIN_CODE` env or generated local file; rotate all demo operator/driver codes before any real launch.
- **Demo honesty:** fictional operators/drivers/routes/ratings/bios/ads/reports; simulated buses; seeded analytics. Never claim GPS/sensors/real reviews or a hosted production service. Limpopo is the in-app launch region; cloud hosting is pending founder credentials.
- **No junk in commits:** no DB files, `.venv/`, `__pycache__`, `.pytest_cache`, `.tools/`, `.env`. No new dependency without Lead approval (fastapi, uvicorn, pydantic, pytest, httpx; stdlib otherwise; `psycopg` only when the Postgres adapter lands).
- **Evidence before "done"**: run the tests/smoke you claim.

## Run and verify (Windows PowerShell)

```powershell
cd backend
python -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q          # 121 tests, ~70 s (SQLite; temp DB per test)
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000   # API + built frontend
```

- Env: `TH_DB_PATH` (default `backend/data/transithub.db`), `TH_RESET=1` (wipe + reseed — demo only), `TH_ADMIN_CODE` (owner console; if unset, generated into `backend/data/admin-code.txt`), `TH_CORS_ORIGINS` (optional), `DATABASE_URL` (PostgreSQL/Supabase DSN — when set it wins over `TH_DB_PATH`).
- Demo codes (fictional): operators `PM-7K4Q2X` / `LC-9T2M8V`; drivers `412806` (Tebogo Mokoena, Bus 101, LP1), `430917`, `508221`, `527640`, `614308`, `620451`, `738512`, `752903`; admin code never in the repo.
- Static serving: `GET /`, `/routes/lp1`, `/driver`, `/operator`, `/admin`, `/operators/polokwane-metro` → SPA index; unknown `/api/*` → JSON 404.
- Postgres/Supabase: set `DATABASE_URL` (e.g. local `postgresql://postgres:@127.0.0.1:<port>/postgres` from `pgserver`); run `TEST_DATABASE_URL=... python -m pytest tests/test_postgres.py -q` (6 tests incl. concurrent double-spend/idempotency/persistence).

## v0.2 boundaries

- **In:** Limpopo network (LP1–LP3, LC1–LC3); wallet/PIN/credits; passes (1–6 pax), cancel/refund; auth sessions for admin/operator/driver; operator Drivers + Reports + Alerts + Fleet/Routes/Overview; driver console (manifest, board/alight, walk-ups, crowding, incidents, start/end/resume); Admin (overview, onboard + starter clone, suspend/activate/rotate, Ads, Regions, Reports); public profiles, ads, regions, reports; 121 tests; new icon; SQLite deploy + Docker/Render.
- **Out:** real payments/PSPs; long-distance seat reservations; real GPS/AVL; native apps; extra languages; individual staff accounts/2FA/login rate limits; ad/operator billing; hosted Supabase cutover + provisioned cloud (pending credentials); Docker image build; multi-admin audit log; replies to reporters.
- **Status:** v0.2 Limpopo launch pilot demo — fictional data. v0.1 independent QA + v0.2 verification notes in [docs/QA-REPORT.md](docs/QA-REPORT.md). Open questions: [docs/PRODUCT.md](docs/PRODUCT.md) §12.
