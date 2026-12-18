# TransitHub — backend (v0.2 Limpopo launch)

FastAPI + SQLite backend for the TransitHub pilot. It serves the JSON API under `/api` **and** the built frontend (`../frontend/dist`) on the same origin, so one process is the whole demo.

**Demo only:** operators, drivers, routes, schedules, ratings, bios, ads and reports are fictional; bus positions are simulated; credits are not money. Staff auth uses shared, rotatable access codes (pilot-grade) — not production SSO. Never expose the demo publicly without rotating the seed codes and setting a strong `TH_ADMIN_CODE`.

- Contracts: [docs/API.md](../docs/API.md) (v0.1 baseline) + [docs/API-V0.2.md](../docs/API-V0.2.md) (v0.2: auth, admin, profiles, reports, ads, regions, Limpopo seed)
- Product/UX: [docs/PRODUCT.md](../docs/PRODUCT.md), [docs/DESIGN-V0.2.md](../docs/DESIGN-V0.2.md)
- Deployment / live DB: [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md)
- Tests: 121 pytest tests in `tests/`

## Run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q          # 121 passed (SQLite, temp DB per test, ~25–70 s)
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health: `GET http://127.0.0.1:8000/api/health` → `{"status":"ok","version":"0.2.0"}`. From the repo root you can also run `.\scripts\start-demo.ps1` (builds frontend + serves everything).

### Environment

| Variable | Meaning |
|---|---|
| `TH_DB_PATH` | SQLite file (default `backend/data/transithub.db`). Parent directories are created. |
| `TH_RESET=1` | Wipe + reseed on next start (demo only; also clears staff sessions + wallets). |
| `TH_ADMIN_CODE` | Owner-console sign-in code for `/admin`. If unset, a random 12-char code is generated into `<db dir>/admin-code.txt` and printed to stderr. Set a strong value on any live/pitch host; never commit it. |
| `TH_CORS_ORIGINS` | Optional comma-separated origins (default `*` for local demos). The app is same-origin; restrict for live. |
| `DATABASE_URL` | **Not used in v0.2** — PostgreSQL/Supabase support is deferred (see below). |

On first boot the DB is created and seeded with the fictional **Limpopo** network (2 operators, 6 routes LP1–LP3 / LC1–LC3, 20 stops, 8 drivers/trips, 22 passes, 3 alerts, 2 demo ads, 3 seed reports, 9 regions, demo analytics). Schema version: **3** (`SCHEMA_VERSION` in `db.py`) — an older SQLite DB is rebuilt automatically.

## Auth (v0.2)

Opaque bearer tokens (32 random bytes hex) in a `sessions` table, 7-day expiry, sent as `Authorization: Bearer <token>`.

| Role | Login | Scope |
|---|---|---|
| Owner (admin) | `POST /api/admin/login {code}` | `/api/admin/*` — overview, operators (create + starter clone, suspend/activate/rotate), ads, regions, reports |
| Operator | `POST /api/operator/login {code}` — company access code | `/api/operator/*` — own company only (overview, alerts, drivers, reports) |
| Driver | `POST /api/driver/login {code}` — 6-digit code | `/api/driver/*` — only trips assigned to that driver (`403 NOT_YOUR_TRIP` otherwise) |

Suspending an operator hides it from every public read + blocks operator/driver logins; suspending/deactivating/rotating deletes existing sessions. `POST /api/auth/logout` revokes the bearer token. Session checks: `GET /api/{admin,operator,driver}/session`. Passengers stay login-free (`X-Device-Id` device wallet + PBKDF2-hashed 4-digit PIN).

**Demo credentials (fictional; rotate before any real launch):** operators `PM-7K4Q2X` (Polokwane Metro) / `LC-9T2M8V` (Limpopo Coaches); drivers `412806`, `430917`, `508221`, `527640`, `614308`, `620451`, `738512`, `752903` (see README table). Owner code: your `TH_ADMIN_CODE` (or local `data/admin-code.txt`). Seed codes are defined in `seed_data.py`.

## Modules

| File | Responsibility |
|---|---|
| `app/main.py` | FastAPI app, lifespan (init DB + simulation ticker), CORS, error format, routers, SPA static serving + `/api` fallback |
| `app/db.py` | SQLite access (`connect`, `write_tx` with `BEGIN IMMEDIATE`, `init_db`, `get_db`), schema (18 tables, `SCHEMA_VERSION`) |
| `app/seed_data.py` / `seed.py` | Limpopo demo data (stops, routes/paths, operators, drivers, trips, passes, alerts, ads, regions, reports, analytics) + seeding |
| `app/sim.py` | Route geometry, live positions/ETAs (demo fast clock, loop at destination), alerts helpers, background ticker |
| `app/auth.py` | Admin/operator/driver login, bearer sessions, role dependencies, code generation/rotation, admin-code bootstrap |
| `app/wallet.py` / `wallet_logic.py` | Device wallet, PIN (PBKDF2-HMAC-SHA256), top-ups, ledger |
| `app/passes.py` | Quote / create / cancel passes (atomic debit, idempotency, stop-order + operator visibility validation), pass detail |
| `app/driver.py` | Driver trips (scoped), manifest, board/alight, walk-ups, crowding, incidents, start/end/resume |
| `app/operator.py` | Operator overview, alerts, drivers CRUD/assign/rotate, reports list/resolve |
| `app/admin.py` | Admin overview, operators (list/create/slug/starter-network clone/suspend/activate/rotate), all-operator reports |
| `app/ads.py`, `app/public.py` | Ads CRUD + public feed/click counter; public operators/routes/regions/ads/reports/operator profile |
| `app/catalog.py`, `app/shapes.py`, `app/core.py` | Serializers, route/trip shapes, time/error helpers |
| `app/schemas.py` | Pydantic request models |

## Test suite

`tests/` — 121 tests, fresh temp SQLite DB per test (`conftest.py` sets `TH_DB_PATH` + `TH_RESET=1` and `TH_ADMIN_CODE`, uses `TestClient` as a context manager so lifespan runs):
`test_public` (seed + public reads), `test_public_v02` (operator profiles, ads, regions, reports), `test_auth` (logins, sessions, revocation, role boundaries, admin-code bootstrap), `test_wallet`, `test_passes`, `test_driver` (manifest, board/alight, walk-ups, crowding, incidents, scoping), `test_operator` (overview, drivers, reports, alerts, scoping), `test_admin` (overview, onboarding + starter cloning, suspend/activate/rotate, ads, regions, reports), `test_sim` (positions, ETAs, loops, suspension/resume, ticker, expiry), `test_spa`, `test_flow` (full passenger→driver→operator→admin loop).

Run a live check too: `python scripts/qa-api-v02.py` (repo root) expects a fresh temporary server on `:8021` — 78/78 checks, see [docs/QA-REPORT.md](../docs/QA-REPORT.md) Part A.

## SQLite vs PostgreSQL / Supabase

- **v0.2 runs on SQLite.** Single process + a file on a persistent disk is the recommended January-pilot deployment (see `Dockerfile` / `render.yaml` / `docs/DEPLOYMENT.md`).
- **PostgreSQL/Supabase is not wired into the app yet** — `DATABASE_URL` is ignored. Reference DDL: [`backend/supabase/schema.sql`](supabase/schema.sql) (18 tables, PostgreSQL syntax, generated from `db.py`); migration plan + caveats: [`backend/supabase/README.md`](supabase/README.md). This was deferred because no Supabase project/credentials were available and the DB-migration workstream hit repeated subagent transport failures.
- When implementing: add `psycopg[binary]`, a dialect adapter keeping the `execute`/`fetchone`/`write_tx` interface, `SELECT … FOR UPDATE` on wallet rows for atomic pass purchase/idempotency, `init_db` seeding for Postgres, `tests/test_postgres.py` (skippable without `TEST_DATABASE_URL`), then smoke-test against Supabase and retire SQLite in production. Details in `supabase/README.md`.

## Notes / known pilot limitations

- Staff auth = shared rotatable codes (no individual accounts, 2FA or login rate limiting); single owner code; no audit log.
- Reports are anonymous to operator/admin (reporter device id is never returned); no reply channel to riders; rate limit 5 reports/device/hour.
- Seed data is fictional; a real launch needs real operators/routes and rotated codes.
- Map tiles are a frontend concern (Esri demo tiles, see `frontend/src/components/TransitMap.tsx`).
- `TH_RESET=1` destroys all data in the target SQLite file — demo only.
