"""SQLite access layer: schema, connections, startup seeding and write transactions.

One short-lived connection per request (WAL mode). Writers use ``BEGIN IMMEDIATE``
through :func:`write_tx` so wallet deductions and pass creation are atomic.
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
# Bump when the schema or seed shape changes: an older DB file is rebuilt on startup.
SCHEMA_VERSION = 2

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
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
    on_time_percent INTEGER NOT NULL DEFAULT 90
);

CREATE TABLE IF NOT EXISTS stops (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    area TEXT NOT NULL,
    lat REAL NOT NULL,
    lng REAL NOT NULL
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
    path_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS route_stops (
    route_id TEXT NOT NULL REFERENCES routes(id),
    stop_id TEXT NOT NULL REFERENCES stops(id),
    ord INTEGER NOT NULL,
    minutes_from_origin INTEGER NOT NULL,
    frac REAL NOT NULL,
    PRIMARY KEY (route_id, ord)
);

CREATE TABLE IF NOT EXISTS trips (
    trip_id TEXT PRIMARY KEY,
    route_id TEXT NOT NULL REFERENCES routes(id),
    bus_id TEXT NOT NULL,
    bus_label TEXT NOT NULL,
    registration TEXT NOT NULL,
    driver_name TEXT NOT NULL,
    capacity INTEGER NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT,
    frozen_progress REAL NOT NULL DEFAULT 0,
    crowding TEXT NOT NULL DEFAULT 'seats',
    run_id INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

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
"""


def get_db_path() -> str:
    """Resolve the DB path at call time so ``TH_DB_PATH`` can be changed per run/test."""
    return os.environ.get("TH_DB_PATH") or str(DEFAULT_DB_PATH)


def connect(db_path: Optional[str] = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10.0, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def _remove_db_files(path: str) -> None:
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(path + suffix)
        except FileNotFoundError:
            pass
        except OSError:
            pass


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)


def init_db(db_path: Optional[str] = None, reset: bool = False) -> None:
    """Create/seed the database if needed. ``TH_RESET=1`` wipes and reseeds."""
    path = db_path or get_db_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if reset:
        _remove_db_files(path)

    conn = connect(path)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        has_rows = False
        if version == SCHEMA_VERSION:
            try:
                has_rows = conn.execute("SELECT COUNT(*) FROM trips").fetchone()[0] > 0
            except sqlite3.OperationalError:
                has_rows = False
        if version != SCHEMA_VERSION or not has_rows:
            # Fresh file, or an older incompatible schema: rebuild from scratch.
            conn.close()
            _remove_db_files(path)
            conn = connect(path)
            create_schema(conn)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            from .seed import seed_database

            seed_database(conn)
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass


@contextmanager
def write_tx(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Serialised write transaction. Rolls back on any exception."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    else:
        conn.execute("COMMIT")


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: per-request SQLite connection."""
    path = getattr(request.app.state, "db_path", None) or get_db_path()
    conn = connect(path)
    try:
        yield conn
    finally:
        conn.close()
