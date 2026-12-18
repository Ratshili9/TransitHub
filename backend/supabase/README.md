# Supabase / PostgreSQL — status & setup (v0.2)

> **Status (17 Dec 2026):** the v0.2 FastAPI backend runs on **SQLite** (`TH_DB_PATH`), which is what the local demo, the 121-test pytest suite and the single-host deployment use. `schema.sql` here is the **ready PostgreSQL reference schema** (same 18 tables as `backend/app/db.py`). The `DATABASE_URL` adapter is **not wired into the app code yet** — it is the first task of the live-DB migration (see the plan below). Nothing in this folder is used at runtime today; it is safe to ship and review.

## What is here

| File | Purpose |
|---|---|
| `schema.sql` | Full PostgreSQL DDL for all v0.2 tables/indexes (generated from `backend/app/db.py`; no SQLite-only syntax). Idempotent `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`. |
| `README.md` | This status + migration plan. |

## Why SQLite for the January pilot (and when Supabase)

- The passenger app, driver console, operator dashboard and Admin console all work end-to-end on SQLite today. For a **single-host pilot** (one FastAPI process serving the PWA + API) with a persistent disk and scheduled backups, SQLite is entirely adequate for a Limpopo launch audience and costs nothing extra.
- **Supabase (managed PostgreSQL)** is the recommended upgrade for: multiple app instances / autoscaling, managed backups & point-in-time recovery, concurrent writes from real operators, and Supabase Storage buckets for ad images, operator logos and driver documents.
- The data model is relational and already SQL — no redesign is needed. `schema.sql` mirrors it table-for-table.

## Migration plan (next sprint — about 1–2 days)

1. **DB adapter:** add `psycopg[binary]`; when `DATABASE_URL` is set, connect through a thin adapter exposing the same `execute(sql, params).fetchone()/fetchall()`, dict-like rows, `write_tx(conn)` and `init_db()` behaviour as SQLite. Translate `?` → `%s`; normalise the handful of SQLite-isms still in the query modules (grep `INSERT OR IGNORE`, `ON CONFLICT`, `PRAGMA`, `sqlite_master`, `strftime`; v0.2 already removed `rowid` ordering by adding explicit `sort_order` columns). Keep transactions atomic; use `SELECT … FOR UPDATE` on the wallet row in pass purchase / idempotency handling so concurrent taps cannot double-spend.
2. **Startup:** `init_db()` for Postgres → run `schema.sql` (or the same DDL) + seed only when empty; `TH_RESET=1` drops/recreates (never on production data). Keep SQLite behaviour unchanged.
3. **Tests:** add `backend/tests/test_postgres.py`, skipped unless `TEST_DATABASE_URL` is set; run the full suite against SQLite and a representative slice + a concurrency double-spend test against Postgres.
4. **Verify against Supabase:** create project → run `schema.sql` or let the app create it → set `DATABASE_URL` (session pooler preferred; transaction pooler needs `prepare_threshold=None`) → run the smoke list in `docs/DEPLOYMENT.md` §6 → restart persistence check.
5. **Production tiles & files:** move from the demo map provider to your own tile key; add Supabase Storage buckets for ad images / operator logos when those features land (v0.2 ads are text-only, icons ship in the bundle).

## Migration notes / caveats for whoever implements it

- **Connection strings:** Supabase offers Direct (`db.<ref>.supabase.co:5432`, IPv6), Session pooler (port 5432, IPv4-friendly) and Transaction pooler (port 6543). Prefer **Session pooler** for the FastAPI process (per-request connections); if using the transaction pooler, disable server-side prepared statements.
- **Timestamp format:** the app stores ISO-8601 UTC strings in `TEXT` columns (e.g. `2026-12-17T17:00:00.000Z`) and compares them lexicographically in queries (`created_at >= ? AND created_at < ?`). Keep them as `TEXT` in Postgres — zero-padded ISO UTC sorts correctly — or migrate to `timestamptz` and update every comparison. Do not mix formats.
- **Booleans/ints:** the app uses `INTEGER` 0/1 for flags (`active`, `booking_enabled`). Keep as integer/smallint in Postgres; do not switch to boolean without updating the code.
- **IDs:** all primary keys are application-generated `TEXT` (no sequences/serial), so no sequence resets are needed.
- **Seed data:** `seed.py` uses the same `conn.execute(...)` API today; only the seed insert statements run against Postgres after the adapter exists. Seeded operators/drivers/routes are demo content — replace before a real launch.
- **RLS / exposure:** the FastAPI backend should talk to Postgres directly with the database/service connection string. Do **not** put that string in the frontend. If you enable the Supabase Data API (PostgREST), enable RLS on every table and add policies deliberately — the current app does not use PostgREST.
- **Local validation:** `pip install pgserver` (bundled Postgres) gives a disposable local instance on Windows without Docker: start it on a spare port, create a DB, run `schema.sql`, then test the adapter with `TEST_DATABASE_URL`.
- **How to run `schema.sql` now:** Supabase Dashboard → SQL Editor → paste & run; or `psql "$DATABASE_URL" -f backend/supabase/schema.sql`. This only creates empty tables — the app does not read them until the adapter lands.

See `docs/DEPLOYMENT.md` for the full hosting plan, env vars, security checklist and the Google One 5 TB vs Firebase vs Supabase comparison.
