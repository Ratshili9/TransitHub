-- TransitHub v0.2 — PostgreSQL / Supabase schema (DDL matching backend/app/db.py)
--
-- STATUS (v0.2, 18 Dec 2026): PostgreSQL/Supabase support IS implemented in the
-- backend. Set DATABASE_URL (postgres:// or postgresql://) and startup creates this
-- schema if missing (schema_version stored in meta) and seeds an empty database.
-- Verified against a local PostgreSQL instance (backend/tests/test_postgres.py).
-- SQLite stays the default when DATABASE_URL is unset. Hosted Supabase project
-- provisioning is pending founder credentials. See backend/supabase/README.md
-- and docs/DEPLOYMENT.md.
--
-- Schema version 4 (v3 databases are upgraded in place on startup: the four v4
-- columns below are added; no rows change).
--
-- How to use: Supabase Dashboard -> SQL Editor -> paste/run this file, or
--   psql "$DATABASE_URL" -f schema.sql
-- Then set DATABASE_URL to the project's Session pooler connection string and start the app
-- (auto schema/seed) or run this file first with psql.
-- The backend connects with the direct Postgres connection string (service role
-- privileges); never expose DATABASE_URL or DB credentials to the frontend.
-- Keep Row Level Security enabled with no public policies unless you deliberately
-- expose a table through the Supabase Data API.
-- NOTE: seed data is inserted by the app (seed.py), not by this file.

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS operators (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    short_name TEXT NOT NULL,
    tagline TEXT NOT NULL,
    color TEXT NOT NULL,
    kind TEXT NOT NULL,
    description TEXT NOT NULL,
    operating_area TEXT NOT NULL,
    province TEXT NOT NULL,
    since INTEGER NOT NULL,
    rating REAL NOT NULL DEFAULT 4.8,
    status TEXT NOT NULL DEFAULT 'active',
    access_code TEXT NOT NULL UNIQUE,
    on_time_percent INTEGER NOT NULL DEFAULT 90,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS stops (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    area TEXT NOT NULL,
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    operator_id TEXT,          -- v4: NULL = platform stop; else the operator that added it
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS routes (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    operator_id TEXT NOT NULL REFERENCES operators(id),
    fare_credits INTEGER NOT NULL,
    color TEXT NOT NULL,
    frequency_minutes INTEGER,
    headway_text TEXT NOT NULL,
    operates TEXT NOT NULL,
    days TEXT NOT NULL,
    first_bus TEXT NOT NULL,
    last_bus TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL,
    sim_duration_seconds INTEGER NOT NULL,
    description TEXT NOT NULL,
    booking_enabled INTEGER NOT NULL,
    booking_note TEXT,
    on_time_percent INTEGER NOT NULL DEFAULT 90,
    path_json TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    archived_at TEXT           -- v4: set when the operator archives the route
);

CREATE TABLE IF NOT EXISTS route_stops (
    route_id TEXT NOT NULL REFERENCES routes(id),
    stop_id TEXT NOT NULL REFERENCES stops(id),
    ord INTEGER NOT NULL,
    minutes_from_origin INTEGER NOT NULL,
    frac REAL NOT NULL,
    PRIMARY KEY (route_id, ord)
);

CREATE TABLE IF NOT EXISTS drivers (
    id TEXT PRIMARY KEY,
    operator_id TEXT NOT NULL REFERENCES operators(id),
    name TEXT NOT NULL,
    experience_years INTEGER NOT NULL DEFAULT 0,
    rating REAL NOT NULL DEFAULT 4.8,
    bio TEXT NOT NULL DEFAULT '',
    languages_json TEXT NOT NULL DEFAULT '[]',
    access_code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_drivers_operator ON drivers(operator_id);

CREATE TABLE IF NOT EXISTS trips (
    trip_id TEXT PRIMARY KEY,
    route_id TEXT NOT NULL REFERENCES routes(id),
    bus_id TEXT NOT NULL,
    bus_label TEXT NOT NULL,
    registration TEXT NOT NULL,
    driver_id TEXT REFERENCES drivers(id),
    capacity INTEGER NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT,
    frozen_progress REAL NOT NULL DEFAULT 0,
    crowding TEXT NOT NULL DEFAULT 'seats',
    run_id INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    retired_at TEXT            -- v4: set when the operator retires the bus
);
CREATE INDEX IF NOT EXISTS idx_trips_driver ON trips(driver_id);

CREATE TABLE IF NOT EXISTS wallets (
    id TEXT PRIMARY KEY,
    device_id TEXT UNIQUE,
    display_name TEXT NOT NULL,
    credits INTEGER NOT NULL,
    pin_hash TEXT,
    pin_salt TEXT,
    pin_iterations INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    id TEXT PRIMARY KEY,
    wallet_id TEXT NOT NULL REFERENCES wallets(id),
    type TEXT NOT NULL,
    amount_credits INTEGER NOT NULL,
    description TEXT NOT NULL,
    reference TEXT,
    operator_id TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_transactions_wallet ON transactions(wallet_id, created_at);

CREATE TABLE IF NOT EXISTS passes (
    id TEXT PRIMARY KEY,
    reference TEXT NOT NULL UNIQUE,
    wallet_id TEXT NOT NULL REFERENCES wallets(id),
    trip_id TEXT NOT NULL REFERENCES trips(trip_id),
    route_id TEXT NOT NULL REFERENCES routes(id),
    boarding_stop_id TEXT NOT NULL REFERENCES stops(id),
    alighting_stop_id TEXT NOT NULL REFERENCES stops(id),
    passengers INTEGER NOT NULL,
    unit_fare_credits INTEGER NOT NULL,
    total_credits INTEGER NOT NULL,
    status TEXT NOT NULL,
    boarding_code TEXT NOT NULL,
    created_at TEXT NOT NULL,
    boarded_at TEXT,
    completed_at TEXT,
    valid_until TEXT,
    run_id INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_passes_wallet ON passes(wallet_id, created_at);
CREATE INDEX IF NOT EXISTS idx_passes_trip ON passes(trip_id, status);

CREATE TABLE IF NOT EXISTS walkups (
    trip_id TEXT PRIMARY KEY REFERENCES trips(trip_id),
    boardings INTEGER NOT NULL DEFAULT 0,
    alightings INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY,
    operator_id TEXT NOT NULL,
    route_id TEXT,
    trip_id TEXT,
    type TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS boarding_log (
    id TEXT PRIMARY KEY,
    operator_id TEXT NOT NULL,
    route_id TEXT NOT NULL,
    trip_id TEXT,
    source TEXT NOT NULL,
    passengers INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_boarding_log_day ON boarding_log(operator_id, created_at);

CREATE TABLE IF NOT EXISTS pass_idempotency (
    wallet_id TEXT NOT NULL,
    key TEXT NOT NULL,
    pass_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (wallet_id, key)
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    operator_id TEXT,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);
CREATE INDEX IF NOT EXISTS idx_sessions_operator ON sessions(operator_id);

CREATE TABLE IF NOT EXISTS ads (
    id TEXT PRIMARY KEY,
    advertiser TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    cta_label TEXT NOT NULL,
    cta_url TEXT NOT NULL,
    placement TEXT NOT NULL DEFAULT 'home_banner',
    status TEXT NOT NULL DEFAULT 'active',
    starts_at TEXT,
    ends_at TEXT,
    click_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    reference TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    resolution_note TEXT,
    operator_id TEXT NOT NULL,
    operator_name TEXT NOT NULL,
    driver_id TEXT,
    driver_name TEXT,
    trip_id TEXT,
    bus_label TEXT,
    route_id TEXT,
    route_code TEXT,
    route_name TEXT,
    reporter_device_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_reports_operator ON reports(operator_id, created_at);
CREATE INDEX IF NOT EXISTS idx_reports_device ON reports(reporter_device_id, created_at);
