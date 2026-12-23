# PostgreSQL / Supabase — supported in v0.2

> **Status (18 Dec 2026): implemented and verified against a local PostgreSQL instance.** Set `DATABASE_URL` (a `postgres://` or `postgresql://` connection string) and the same FastAPI app runs on PostgreSQL: startup creates the schema if missing (schema version in `meta`), seeds an empty database, and every v0.2 feature works — auth/sessions, wallet/PIN, passes + refunds, driver manifest/board/walk-ins/incidents, operator drivers/reports/alerts, admin onboarding/suspend/rotate, ads, regions, reports. Without `DATABASE_URL` the app stays on SQLite (`TH_DB_PATH`), which is what the local demo and the SQLite test suite use.
>
> **What is *not* done yet:** a hosted Supabase project. No Supabase account/credentials exist in the build environment, so the connection to a real Supabase instance is the first thing to do with the founder's project (steps below). The code path itself is tested — including a **live 78/78 API run against a Postgres-backed uvicorn** and the Postgres integration tests (13 on 20 Dec 2026: concurrency, idempotency, restart persistence, operator network management, v3→v4 upgrade).

## Files

| File | Purpose |
|---|---|
| [`schema.sql`](schema.sql) | Full PostgreSQL DDL for all 18 v0.2 tables/indexes (generated from `backend/app/db.py` `SCHEMA_SQL`). Use it in the Supabase SQL editor / `psql` if you want to create tables yourself; the app also auto-creates the same schema on first start (`CREATE TABLE IF NOT EXISTS`). |
| `README.md` | This guide + verification evidence + caveats. |

Implementation: `backend/app/db_pg.py` (adapter), `backend/app/db.py` (chooses Postgres vs SQLite, schema/seed, `lock_wallet`/`lock_pass`), `backend/app/passes.py` (row locks for purchase/refund), `backend/tests/test_postgres.py`.

## How it works

- `get_db_path()` returns **`DATABASE_URL`** when set, otherwise `TH_DB_PATH` (SQLite). `connect(target)` opens psycopg for a DSN or `sqlite3` for a file path — the rest of the app is unchanged.
- **Adapter:** `db_pg.py` wraps psycopg 3: `?` → `%s` placeholders (outside string literals), `BEGIN IMMEDIATE` → `BEGIN`, dict rows with positional `row[0]` support, `executescript` for the DDL. Connections run with `autocommit=True`; `write_tx` issues explicit `BEGIN` / `COMMIT` / `ROLLBACK`. `prepare_threshold=None` so the **transaction pooler** works too (session pooler is preferred).
- **Startup (`init_db`, updated 20 Dec 2026):** an empty database (no operators or wallets) gets the schema and the Limpopo demo seed. A database that holds data is **never dropped automatically**: on the current `SCHEMA_VERSION` (4) it is used as-is; a known older version (3) is **upgraded in place** (four nullable columns added, no rows changed); any other version stops startup with an error asking for a backup. Only `TH_RESET=1` drops TransitHub's own tables and reseeds (demo only — never on production data).
- **Concurrency / double-spend:** SQLite's `BEGIN IMMEDIATE` serialises writers. On Postgres, `create_pass` and `cancel_pass` take `SELECT … FOR UPDATE` on the wallet row (and the pass row for cancel) before re-checking balance/idempotency/status; `pass_idempotency` and `passes.reference` are unique as a backstop. Verified below under real concurrent threads.
- **Ticker:** the simulation tick opens a short-lived connection per tick (1/s). That is fine for one pilot instance; for scale, switch to a small pool. Keep **one uvicorn worker** for the pilot (the in-process ticker is not leader-elected).
- **Timestamps/flags** stay ISO-8601 UTC `TEXT` and integer 0/1 — the same SQL works on both databases.

## Run against Supabase (hosted) — the cutover

1. Create a project at <https://supabase.com> (region closest to South Africa; strong DB password).
2. **Project Settings → Database → Connection string**: copy the **Session pooler** URI (port 5432 on the pooler host; IPv4-friendly) — or the direct connection if your host has IPv6. The transaction pooler (6543) also works (prepared statements are disabled). Replace `[YOUR-PASSWORD]`; keep `?sslmode=require`.
3. On the API host set:
   ```powershell
   DATABASE_URL = "postgresql://postgres.<ref>:<password>@<pooler-host>:5432/postgres?sslmode=require"
   TH_ADMIN_CODE = "<long-random-owner-code>"     # mandatory on a live host
   TH_CORS_ORIGINS = "https://<your-app-domain>"   # optional; default *
   # do NOT set TH_DB_PATH or TH_RESET on the live host
   ```
4. Start the app once (first boot creates + seeds the schema if empty) — or run `schema.sql` first (SQL Editor / `psql "$DATABASE_URL" -f schema.sql`). Then start the app; it detects the schema and seeds only if `trips` is empty. **First boot with a real Supabase project should be followed by the smoke list in `docs/DEPLOYMENT.md` §6.**
5. Remove `TH_RESET` if you used it once. Rotate all demo codes (`/admin`, `/operator → Drivers`) and replace/suspend the fictional demo operators before real riders.
6. Keep `DATABASE_URL` server-side only. The backend connects directly to Postgres (service privileges). Do **not** put the connection string in the frontend; do not expose tables through the Supabase Data API unless you design RLS policies deliberately (the app doesn't use PostgREST).
7. Backups: Supabase Pro daily backups; take a manual snapshot before onboarding real data. `TH_RESET` drops only TransitHub's tables (`APP_TABLES` in `db_pg.py`) — still demo-only.

**Verified locally, not yet on hosted Supabase** (no account/credentials in the build environment). If anything fails on the hosted project, check the pooler note / SSL / IPv6 first (see `docs/DEPLOYMENT.md` §7).

## Verify locally (no Docker needed)

```powershell
cd backend
.\.venv\Scripts\python -m pip install -r requirements-dev.txt   # psycopg + bundled PostgreSQL (pgserver)
# Terminal A — disposable Postgres (prints a postgresql://... URI on 127.0.0.1:<port>):
python -c "import pgserver, pathlib, time; s=pgserver.get_server(pathlib.Path('data/pgdata').resolve(), cleanup_mode=None); print(s.get_uri(), flush=True); time.sleep(36000)"
# Terminal B — run the Postgres integration tests against that URI:
$env:TEST_DATABASE_URL = "postgresql://postgres:@127.0.0.1:<port>/postgres"
python -m pytest tests/test_postgres.py -q
# Optional — run the whole API on Postgres:
$env:DATABASE_URL = $env:TEST_DATABASE_URL; $env:TH_RESET = "1"; $env:TH_ADMIN_CODE = "TH-OWNER-4821"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# then, from the repo root: $env:QA_BASE_URL = "http://127.0.0.1:8000"; python scripts/qa-api-v02.py   (78/78)
```

Or with Docker: `docker run --rm -e POSTGRES_PASSWORD=postgres -p 55432:5432 postgres:16` → `TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:55432/postgres`.

### Evidence from the 18 Dec 2026 verification run

- **`pytest tests/test_postgres.py -q` → 6 passed** against a local bundled PostgreSQL (pgserver, port 61757), fresh schema each test via `DATABASE_URL` + `TH_RESET=1`:
  1. seed/public reads, operator profile, admin/operator/driver logins + driver-trip scoping (`403 NOT_YOUR_TRIP`) + role boundaries;
  2. wallet → PIN → quote → buy (2 pax, 30 credits) → manifest → board (onboard 38, 84%) → cancel-after-board rejected → rider report → operator resolve (other operator 404) → unboarded cancel refund → wrong PIN / long-distance / stop-order validation;
  3. admin overview, ads create/click/pause/delete, region toggle, onboard "Mopani Bus Co" from the Polokwane Metro starter (3 routes, 5 buses, 5 drivers), operator login, driver rotate, suspend (hidden from public + old token 401 + login 403 `OPERATOR_SUSPENDED`) → activate, operator code rotate, owner resolves a seeded report;
  4. **concurrent double-spend:** wallet with 30 credits; two simultaneous 30-credit purchases (threads) → exactly one `201`, one `402 INSUFFICIENT_CREDITS`, final balance 0, only 2 passes total (6-pax + one 2-pax);
  5. **concurrent idempotent retry:** two simultaneous buys with the same `Idempotency-Key` → both 201, same pass id, one −15 fare, balance 105;
  6. **restart persistence:** buy a pass, restart the app without `TH_RESET` → wallet 105 + pass + PIN persist; restart with `TH_RESET=1` → fresh seed (wallet 120, no passes, 8 trips).
- **Full API suite on Postgres:** `scripts/qa-api-v02.py` pointed at a Postgres-backed uvicorn (`:8022`, fresh PG DB) → **TOTAL 78 PASS 78 FAIL 0** (same script as the SQLite run: auth/scoping, booking→manifest→board, reports, admin onboarding/suspend/activate/rotate, ads, regions, driver incidents/resume).
- SQLite suite unchanged: `python -m pytest -q` → **121 passed** (plus the 6 Postgres tests skipped when `TEST_DATABASE_URL` is unset).
- `pgserver` is a **dev/test-only** dependency (`requirements-dev.txt`); production needs only `psycopg[binary]` (in `requirements.txt`).

## Caveats / next steps

- **Hosted Supabase cutover is untested** — needs the founder's project. Follow §"Run against Supabase" and the smoke list; budget 15–30 min.
- The demo seed runs on first boot of an empty DB; for a public launch, onboard real operators/routes and remove the fictional demo companies (or replace `seed_data.py`).
- `schema.sql` is generated from `db.py` `SCHEMA_SQL`; if the schema changes, regenerate: `python -c "import sys; sys.path.insert(0,'backend'); from app.db import SCHEMA_SQL; ..."` (keep the header comment).
- The ticker uses one connection per second; fine for the pilot, consider pooling/leader election if scaling to several instances.
- `TH_RESET=1` is destructive for TransitHub tables — never set it on a live database.
- **Concurrency scope:** wallet purchase/refund + idempotent retries are row-locked and stress-tested with real threads; driver manifest actions (board/alight, walk-up counters) do read-modify-write inside `write_tx` but were **not** stress-tested under concurrent taps. Keep one pilot instance; add `FOR UPDATE` on the trip row if driver concurrency becomes real.
