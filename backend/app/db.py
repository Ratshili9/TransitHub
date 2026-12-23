"""SQLite access layer: schema, connections, startup seeding and write transactions.

One short-lived connection per request (WAL mode). Writers use ``BEGIN IMMEDIATE``
through :func:`write_tx` so wallet deductions, pass creation and rate-limited
report inserts are atomic. SQL is kept to common SQL (no SQLite-only upserts and
no ``rowid`` ordering) so the Postgres migration can adapt it cleanly.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from fastapi import Request

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "transithub.db"
# Bump when the schema or seed shape changes, and add the upgrade to MIGRATIONS. A
# database that already holds data is never rebuilt automatically: a known older
# version is upgraded in place; anything else stops startup with a clear error.
SCHEMA_VERSION = 4

# version -> columns to add to reach version + 1 (table, column, type). Only additive,
# nullable changes, so an upgrade never touches existing rows.
MIGRATIONS: dict[int, list[tuple[str, str, str]]] = {
    # v3 -> v4: operator-managed networks (stops, routes and buses entered by operators).
    3: [
        ("stops", "operator_id", "TEXT"),
        ("stops", "created_at", "TEXT"),
        ("routes", "archived_at", "TEXT"),
        ("trips", "retired_at", "TEXT"),
    ],
}

SCHEMA_SQL = """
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
    operator_id TEXT,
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
    archived_at TEXT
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
    retired_at TEXT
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
"""


def is_pg_target(target: Optional[str]) -> bool:
    """True when the DB target is a PostgreSQL DSN (Supabase / local Postgres)."""
    t = (target or "").strip().lower()
    return t.startswith("postgres://") or t.startswith("postgresql://")


def get_db_path() -> str:
    """Resolve the DB target at call time: ``DATABASE_URL`` (Postgres) wins over ``TH_DB_PATH`` (SQLite)."""
    dsn = os.environ.get("DATABASE_URL", "").strip()
    if dsn:
        return dsn
    return os.environ.get("TH_DB_PATH") or str(DEFAULT_DB_PATH)


def connect(db_path: Optional[str] = None):
    """Open a connection to the configured DB: PostgreSQL when the target is a DSN, else SQLite."""
    target = (db_path or get_db_path()).strip()
    if is_pg_target(target):
        from .db_pg import connect_pg

        return connect_pg(target)
    path = target
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10.0, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def is_pg(conn) -> bool:
    """True for the PostgreSQL adapter connection (used to add row locks)."""
    return getattr(conn, "dialect", None) == "postgres"


def lock_wallet(conn, wallet_id: str) -> None:
    """Serialize balance-changing work on one wallet (Postgres: SELECT ... FOR UPDATE).

    SQLite already serializes writers via ``BEGIN IMMEDIATE``; on Postgres this row
    lock stops two concurrent purchases/refunds from reading the same stale balance.
    Must be called inside ``write_tx(conn)``.
    """
    if is_pg(conn):
        conn.execute("SELECT id FROM wallets WHERE id = ? FOR UPDATE", (wallet_id,)).fetchone()


def lock_pass(conn, pass_id: str) -> None:
    """Serialize status changes on one pass (Postgres row lock) inside ``write_tx``."""
    if is_pg(conn):
        conn.execute("SELECT id FROM passes WHERE id = ? FOR UPDATE", (pass_id,)).fetchone()


def _remove_db_files(path: str) -> None:
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(path + suffix)
        except FileNotFoundError:
            pass
        except OSError:
            pass


def create_schema(conn) -> None:
    conn.executescript(SCHEMA_SQL)


class SchemaMismatchError(RuntimeError):
    """The database holds data written by a different schema version."""


def _schema_mismatch(found, location: str) -> SchemaMismatchError:
    return SchemaMismatchError(
        f"TransitHub database at {location} has schema version {found}, but this build "
        f"expects {SCHEMA_VERSION}. It already contains data, so it was NOT wiped. "
        "Back it up, then migrate it, or set TH_RESET=1 once if it is only demo data."
    )


def _column_names(conn, table: str, postgres: bool) -> set[str]:
    if postgres:
        rows = conn.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = ?",
            (table,),
        ).fetchall()
        return {r["column_name"] for r in rows}
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _can_migrate(version) -> bool:
    v = version
    while isinstance(v, int) and v in MIGRATIONS:
        v += 1
    return v == SCHEMA_VERSION


def _apply_migrations(conn, version: int, postgres: bool) -> None:
    """Upgrade from ``version`` to SCHEMA_VERSION in place (call inside write_tx)."""
    v = version
    while v != SCHEMA_VERSION:
        for table, column, sql_type in MIGRATIONS[v]:
            if column not in _column_names(conn, table, postgres):
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")
        v += 1


def _sqlite_is_empty(conn) -> bool:
    """True when the file has no TransitHub data worth keeping (fresh or half-built)."""
    tables = {
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    }
    for table in ("operators", "wallets"):
        if table in tables and conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] > 0:
            return False
    return True


def _init_sqlite(path: str, reset: bool) -> None:
    """Create + seed a new/empty database; never wipe one that holds data.

    Only ``TH_RESET=1`` deletes an existing database. A database on the current
    schema is kept as-is even if it has no trips (a real network can be empty).
    """
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if reset:
        _remove_db_files(path)
    conn = connect(path)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        empty = _sqlite_is_empty(conn)
        if version == SCHEMA_VERSION and not empty:
            return
        if not empty:
            if not _can_migrate(version):
                raise _schema_mismatch(version, path)
            with write_tx(conn):
                _apply_migrations(conn, version, postgres=False)
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            return
        # Fresh or half-built file with no data: build from scratch.
        conn.close()
        _remove_db_files(path)
        conn = connect(path)
        create_schema(conn)
        from .seed import seed_database

        seed_database(conn)
        # Mark the version only after seeding succeeded, so a failed seed is retried.
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass


def _init_postgres(dsn: str, reset: bool) -> None:
    """Create/seed the Postgres schema. Never drops tables that hold data unless reset.

    Only TransitHub's own tables are touched (on ``TH_RESET=1`` or when they are empty).
    """
    from .db_pg import drop_app_tables

    conn = connect(dsn)
    try:
        if reset:
            drop_app_tables(conn)
        has_tables = (
            conn.execute("SELECT to_regclass('public.trips') AS reg").fetchone()["reg"] is not None
        )
        version: Optional[int] = None
        empty = True
        if has_tables:
            try:
                row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
                version = int(row["value"]) if row is not None else None
            except Exception:
                version = None
            for table in ("operators", "wallets"):
                try:
                    n = conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]
                except Exception:
                    n = 0
                if n > 0:
                    empty = False
        if version == SCHEMA_VERSION and not empty:
            return
        if not empty:
            if not _can_migrate(version):
                raise _schema_mismatch(version, "DATABASE_URL")
            with write_tx(conn):
                _apply_migrations(conn, version, postgres=True)
                conn.execute(
                    "UPDATE meta SET value = ? WHERE key = 'schema_version'", (str(SCHEMA_VERSION),)
                )
            return
        drop_app_tables(conn)
        create_schema(conn)
        from .seed import seed_database

        seed_database(conn)
        # Record the version only after a successful seed so a failed seed is retried.
        conn.execute(
            "INSERT INTO meta(key, value) VALUES ('schema_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (str(SCHEMA_VERSION),),
        )
    finally:
        try:
            conn.close()
        except Exception:
            pass


def init_db(db_path: Optional[str] = None, reset: bool = False) -> None:
    """Create/seed the DB if needed. ``TH_RESET=1`` wipes and reseeds (demo only).

    ``DATABASE_URL`` (Postgres) takes precedence over ``TH_DB_PATH`` (SQLite).
    """
    target = (db_path or get_db_path()).strip()
    if is_pg_target(target):
        _init_postgres(target, reset)
    else:
        _init_sqlite(target, reset)


@contextmanager
def write_tx(conn) -> Iterator:
    """Atomic write transaction. Rolls back on any exception.

    SQLite: ``BEGIN IMMEDIATE`` takes the write lock up front.
    Postgres: ``BEGIN`` (the adapter maps BEGIN IMMEDIATE -> BEGIN); callers that
    read-then-write a balance/pass add row locks via ``lock_wallet`` / ``lock_pass``.
    """
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    else:
        conn.execute("COMMIT")


def get_db(request: Request) -> Iterator:
    """FastAPI dependency: per-request DB connection (SQLite or PostgreSQL)."""
    path = getattr(request.app.state, "db_path", None) or get_db_path()
    conn = connect(path)
    try:
        yield conn
    finally:
        conn.close()
