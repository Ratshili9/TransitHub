# TransitHub — backend (v0.2 Limpopo launch)

FastAPI + SQLite backend for the TransitHub pilot. It serves the JSON API under `/api` **and** the built frontend (`../frontend/dist`) on the same origin, so one process is the whole demo.

**Demo only:** operators, drivers, routes, schedules, ratings, bios, ads and reports are fictional; bus positions are simulated; credits are not money. Staff auth uses shared, rotatable access codes (pilot-grade) — not production SSO. Never expose the demo publicly without rotating the seed codes and setting a strong `TH_ADMIN_CODE`.

- Contracts: [docs/API.md](../docs/API.md) (v0.1 baseline) + [docs/API-V0.2.md](../docs/API-V0.2.md) (v0.2: auth, admin, profiles, reports, ads, regions, Limpopo seed)
- Product/UX: [docs/PRODUCT.md](../docs/PRODUCT.md), [docs/DESIGN-V0.2.md](../docs/DESIGN-V0.2.md)
- Deployment / live DB: [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md)
- Tests: 140 pytest tests in `tests/` (+ 13 Postgres tests, skipped without `TEST_DATABASE_URL`)

## Run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q          # 140 passed + 13 skipped (SQLite; temp DB per test; ~25 s)
# Postgres integration tests (optional): pip install -r requirements-dev.txt; start a local Postgres (pgserver/Docker), then:
# $env:TEST_DATABASE_URL="postgresql://postgres:@127.0.0.1:<port>/postgres"; python -m pytest tests/test_postgres.py -q   # 13 passed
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
| `DATABASE_URL` | PostgreSQL/Supabase DSN (e.g. Supabase session pooler). When set it wins over `TH_DB_PATH`: startup creates the schema, seeds an empty DB and runs on Postgres. Verified locally (6 integration tests). |
| `TH_TRUST_PROXY` | Number of proxies in front of the app (Render, Fly.io, a load balancer: usually `1`). **Set it on any hosted deploy**: the staff-login throttle then reads the client address from `X-Forwarded-For`, counting from the right (entries a client can't forge). Unset → the direct peer address is used, so behind a proxy every visitor shares one address and 10 wrong codes would block that role's sign-in for everyone for 10 minutes. |

On first boot the DB is created and seeded with the fictional **Limpopo** network (2 operators, 6 routes LP1–LP3 / LC1–LC3, 20 stops, 8 drivers/trips, 22 passes, 3 alerts, 2 demo ads, 3 seed reports, 9 regions, demo analytics). Schema version: **4** (`SCHEMA_VERSION` in `db.py`). A v0.2 database (version 3) is upgraded in place on startup: four nullable columns are added (`stops.operator_id`, `stops.created_at`, `routes.archived_at`, `trips.retired_at`); no rows change.

**Startup never wipes data.** A new or empty database is created and seeded; a database that holds operators or wallets on the current schema is kept as-is (even with no trips). If it was written by a different `SCHEMA_VERSION`, startup **stops with an error** instead of rebuilding: back it up, then migrate it, or set `TH_RESET=1` once if it is only demo data. Same rules on Postgres.

## Auth (v0.2)

Opaque bearer tokens (32 random bytes hex) in a `sessions` table, 7-day expiry, sent as `Authorization: Bearer <token>`.

| Role | Login | Scope |
|---|---|---|
| Owner (admin) | `POST /api/admin/login {code}` | `/api/admin/*` — overview, operators (create + starter clone, suspend/activate/rotate), ads, regions, reports |
| Operator | `POST /api/operator/login {code}` — company access code | `/api/operator/*` — own company only (overview, alerts, drivers, reports) |
| Driver | `POST /api/driver/login {code}` — 6-digit code | `/api/driver/*` — only trips assigned to that driver (`403 NOT_YOUR_TRIP` otherwise) |

**Login throttle:** 10 wrong codes per role per client address within 10 minutes → `429 TOO_MANY_ATTEMPTS` with `Retry-After` (in memory, per process; a successful login does not reset it). Set `TH_TRUST_PROXY` behind a proxy (see Environment).

**Ending or restarting a run** (`POST /api/driver/trips/{id}/end` or `/start`) marks that run's never-boarded passes `expired` **and refunds them in full** (a `refund` transaction, "Refund · Pass TH-…"); boarded passes become `completed`. Expired passes no longer count as sales in operator/admin KPIs.

Suspending an operator hides it from every public read + blocks operator/driver logins; suspending/deactivating/rotating deletes existing sessions. `POST /api/auth/logout` revokes the bearer token. Session checks: `GET /api/{admin,operator,driver}/session`. Passengers stay login-free (`X-Device-Id` device wallet + PBKDF2-hashed 4-digit PIN).

**Demo credentials (fictional; rotate before any real launch):** operators `PM-7K4Q2X` (Polokwane Metro) / `LC-9T2M8V` (Limpopo Coaches); drivers `412806`, `430917`, `508221`, `527640`, `614308`, `620451`, `738512`, `752903` (see README table). Owner code: your `TH_ADMIN_CODE` (or local `data/admin-code.txt`). Seed codes are defined in `seed_data.py`.

## Modules

| File | Responsibility |
|---|---|
| `app/main.py` | FastAPI app, lifespan (init DB + simulation ticker), CORS, error format, routers, SPA static serving + `/api` fallback |
| `app/db.py` | DB selection (`DATABASE_URL` → Postgres, else `TH_DB_PATH` SQLite), `connect`, `write_tx`, `init_db` (SQLite file or Postgres schema/seed), `lock_wallet`/`lock_pass`, schema (18 tables, `SCHEMA_VERSION`) |
| `app/db_pg.py` | PostgreSQL adapter (psycopg 3): `?`→`%s`, `BEGIN`, dict/positional rows, `executescript`, `drop_app_tables`; lazily imported |
| `app/seed_data.py` / `seed.py` | Limpopo demo data (stops, routes/paths, operators, drivers, trips, passes, alerts, ads, regions, reports, analytics) + seeding |
| `app/sim.py` | Route geometry, live positions/ETAs (demo fast clock, loop at destination), alerts helpers, background ticker |
| `app/auth.py` | Admin/operator/driver login, bearer sessions, role dependencies, code generation/rotation, admin-code bootstrap |
| `app/wallet.py` / `wallet_logic.py` | Device wallet, PIN (PBKDF2-HMAC-SHA256), top-ups, ledger |
| `app/passes.py` | Quote / create / cancel passes (atomic debit, idempotency, stop-order + operator visibility validation), pass detail |
| `app/driver.py` | Driver trips (scoped), manifest, board/alight, walk-ups, crowding, incidents, start/end/resume |
| `app/operator.py` | Operator overview, alerts, drivers CRUD/assign/rotate, reports list/resolve |
| `app/network.py` | Operator network management: stops, routes (fares + timetable), buses; archive/retire/restore |
| `app/admin.py` | Admin overview, operators (list/create/slug/starter-network clone/suspend/activate/rotate), all-operator reports |
| `app/ads.py`, `app/public.py` | Ads CRUD + public feed/click counter; public operators/routes/regions/ads/reports/operator profile |
| `app/catalog.py`, `app/shapes.py`, `app/core.py` | Serializers, route/trip shapes, time/error helpers |
| `app/schemas.py` | Pydantic request models |

## Test suite

`tests/` — 140 SQLite tests + `test_postgres.py` (13 PostgreSQL tests, skipped unless `TEST_DATABASE_URL`), fresh temp DB per test (`conftest.py` sets `TH_DB_PATH` + `TH_RESET=1` and `TH_ADMIN_CODE`, uses `TestClient` as a context manager so lifespan runs):
`test_public` (seed + public reads), `test_public_v02` (operator profiles, ads, regions, reports), `test_auth` (logins, sessions, revocation, role boundaries, admin-code bootstrap), `test_wallet`, `test_passes`, `test_driver` (manifest, board/alight, walk-ups, crowding, incidents, scoping), `test_operator` (overview, drivers, reports, alerts, scoping), `test_admin` (overview, onboarding + starter cloning, suspend/activate/rotate, ads, regions, reports), `test_sim` (positions, ETAs, loops, suspension/resume, ticker, expiry), `test_spa`, `test_startup` (never auto-wipe a DB with data; v3→v4 upgrade), `test_network` (operator stops/routes/buses: validation, scoping, edits, archive/retire, riders using a new network), `test_flow` (full passenger→driver→operator→admin loop), and `test_postgres` (same flows + concurrent double-spend, idempotent retry, restart persistence on Postgres).

Run a live check too: `python scripts/qa-api-v02.py` (repo root) expects a fresh temporary server on `:8021` — 78/78 checks, see [docs/QA-REPORT.md](../docs/QA-REPORT.md) Part A.

## Operator network management (new — not yet in docs/API-V0.2.md)

Lets an operator enter its real network (stops, routes, fares, timetable, buses) instead of cloning the demo starter. All endpoints need an operator bearer token and only touch that operator's data (another operator's route/bus → `404`; another operator's stop → `403 STOP_NOT_YOURS`). Errors use the usual `{"error": {"code", "message"}}` shape; bad input → `400 VALIDATION`.

| Method + path | Body / notes |
|---|---|
| `GET /api/operator/stops` | Shared stop catalogue: `{stops: [{id, name, area, lat, lng, owned, platform, routes_using, editable}]}`. Seed stops are `platform` and usable by everyone. |
| `POST /api/operator/stops` | `{name 2–60, area 2–60, lat, lng}` (decimal degrees inside South Africa) → `201 {stop}`. A stop within 25 m of an existing one → `409 STOP_EXISTS` (message names it). |
| `PATCH /api/operator/stops/{id}` | Any of `name, area, lat, lng`. Own stops only; `409 STOP_SHARED` if another operator's route uses it. Moving a stop redraws every route through it. |
| `DELETE /api/operator/stops/{id}` | Own, unused stops only (`409 STOP_IN_USE` if on a route or in pass history). |
| `GET /api/operator/routes`, `GET /api/operator/routes/{id}` | `RouteAdmin`: route fields + `days` key, `days_text`, `operates`, `stops [{stop_id, name, area, lat, lng, order, minutes_from_origin}]`, `buses`, `running_buses`, `active_passes`, `stops_editable`, `archived`. Archived routes are listed last. |
| `POST /api/operator/routes` | `{code (1–8, A–Z 0–9 -; unique among live routes, else 409 ROUTE_CODE_TAKEN), name 3–80, kind? (local\|long_distance, default operator's), fare_credits 1–2000, color? (#RRGGBB, default operator colour), frequency_minutes 1–720 \| null, headway_text? (required when frequency is null, e.g. "3 departures daily"), days (daily\|weekdays\|mon_sat\|weekends), first_bus/last_bus "HH:MM", description 10–300, stops: [{stop_id, minutes_from_origin}] (2–40 stops in riding order, first 0, strictly increasing, no repeats)}` → `201 {route}`. Id `<operator>-<code>`. Visible to riders at once (if the operator's region is live). Long-distance routes are info-only (booking stays Phase 2). |
| `PATCH /api/operator/routes/{id}` | Any route field except `kind`. Fares/names/timetable change any time (new passes use the new fare). `stops` → `409 ROUTE_HAS_ACTIVE_PASSES` while riders hold active/boarded passes on the route. Archived → `409 ROUTE_ARCHIVED`. Works on seeded routes too. |
| `POST /api/operator/routes/{id}/archive` / `restore` | Archive hides the route from riders, the map, counts and the starter clone, and ends its alerts. Needs no non-retired buses on it (`409 ROUTE_HAS_BUSES`). Restore re-checks the code (`409 ROUTE_CODE_TAKEN`). |
| `GET /api/operator/buses` | `{buses: [{trip_id, bus_id, bus_label, registration, capacity, status, route {id, code, name, archived}, driver {id, name, status} \| null, active_passes, retired, retired_at, created_at}]}`. |
| `POST /api/operator/buses` | `{route_id, bus_label 1–30 (unique per operator: 409 BUS_LABEL_TAKEN), registration (normalised upper-case; unique on TransitHub: 409 REGISTRATION_TAKEN), capacity 1–150, driver_id?}` → `201 {bus}`, status `scheduled` (not on the map until its driver presses Start). |
| `PATCH /api/operator/buses/{trip_id}` | Any of `bus_label, registration, capacity, route_id`. Moving route needs the bus parked (`409 BUS_RUNNING` / `409 BUS_HAS_ACTIVE_PASSES`). Driver changes stay on `POST /api/operator/trips/{trip_id}/assign-driver` (retired bus → `409 BUS_RETIRED`). |
| `POST /api/operator/buses/{trip_id}/retire` / `restore` | Retire (parked buses only) unassigns the driver and hides the bus from drivers, fleet and counts. Restore → `scheduled`; needs a live route and a free label/registration. |

Timing: the map line joins the stops in order. Buses on operator-created routes move in **real time** (one lap = journey minutes); seeded demo routes keep their fast demo clock, and editing a route's times keeps its clock speed. Positions remain simulated (no GPS yet).

## SQLite vs PostgreSQL / Supabase

- **Default: SQLite** (`TH_DB_PATH`, default `backend/data/transithub.db`) — laptop demo, 140 tests and the single-host pilot deployment (`Dockerfile`, `render.yaml`, `docs/DEPLOYMENT.md`).
- **PostgreSQL/Supabase: supported** — set `DATABASE_URL` to a `postgres://` / `postgresql://` DSN (Supabase session pooler preferred; the transaction pooler also works because `prepare_threshold=None`).
  - `get_db_path()` returns `DATABASE_URL` when set (`TH_DB_PATH` ignored); `connect()` returns the `db_pg.PgConnection` adapter for a DSN, otherwise SQLite — the rest of the app is unchanged.
  - **Startup:** creates the schema if `trips` is missing or `meta.schema_version` ≠ `SCHEMA_VERSION` (only TransitHub's own tables are dropped), seeds an empty DB; existing data persists across restarts. `TH_RESET=1` forces a rebuild (demo only).
  - **Concurrency:** `write_tx` is `BEGIN IMMEDIATE` on SQLite; on Postgres `passes.py` takes `SELECT … FOR UPDATE` on the wallet row (and the pass row for cancel) before re-checking idempotency/balance/status, so concurrent purchases/refunds cannot double-spend. `pass_idempotency` + unique `passes.reference` are the backstop.
  - **Verified locally (18 Dec 2026, pgserver):** `pytest tests/test_postgres.py -q` → 6 passed (seed/auth/scoping; pass→manifest→board→report→refund; admin onboarding/suspend/rotate/ads/regions/reports; concurrent double-spend → one 201 + one 402; concurrent same-key retry → one pass/one fare; restart persistence + reset); `scripts/qa-api-v02.py` (repo root, `QA_BASE_URL=http://127.0.0.1:8022`) → 78/78 on a Postgres-backed uvicorn.
  - **Cutover:** follow [`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md) §2 and [`backend/supabase/README.md`](supabase/README.md); reference DDL in [`backend/supabase/schema.sql`](supabase/schema.sql). **Hosted Supabase project is pending founder credentials** — only local PostgreSQL has been exercised.
  - Local test tooling: `requirements-dev.txt` adds `pgserver` (bundled Postgres, no Docker needed). `psycopg[binary]` is in `requirements.txt`.
  - Ticker opens one short-lived connection per second — fine for one pilot instance; keep one uvicorn worker and consider pooling/leader election for multi-instance.

## Notes / known pilot limitations

- Staff auth = shared rotatable codes (no individual accounts or 2FA; failed logins are throttled per client address); single owner code; no audit log.
- Reports are anonymous to operator/admin (reporter device id is never returned); no reply channel to riders; rate limit 5 reports/device/hour.
- Seed data is fictional; a real launch needs real operators/routes and rotated codes.
- Map tiles are a frontend concern (Esri demo tiles, see `frontend/src/components/TransitMap.tsx`).
- `TH_RESET=1` destroys all data in the target database — demo only.
- Hosted Supabase cutover, Docker image build and independent QA of v0.2's new UI flows are still open (see `docs/QA-REPORT.md` Part A).
