"""Startup safety: a database that holds data is never wiped without TH_RESET."""
from __future__ import annotations

import sqlite3

import pytest

from app.db import SCHEMA_VERSION, SchemaMismatchError, init_db


def _count(path: str, sql: str) -> int:
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql).fetchone()[0]
    finally:
        conn.close()


def _exec(path: str, *statements: str) -> None:
    conn = sqlite3.connect(path)
    try:
        for statement in statements:
            conn.execute(statement)
        conn.commit()
    finally:
        conn.close()


def test_fresh_file_is_created_and_seeded(tmp_path):
    path = str(tmp_path / "fresh.db")
    init_db(path)
    assert _count(path, "PRAGMA user_version") == SCHEMA_VERSION
    assert _count(path, "SELECT COUNT(*) FROM operators") > 0


def test_database_without_trips_is_kept(tmp_path):
    """A real network with no buses yet must survive a restart (used to be reseeded)."""
    path = str(tmp_path / "no-trips.db")
    init_db(path)
    _exec(
        path,
        "INSERT INTO wallets(id, device_id, display_name, credits, created_at, updated_at) "
        "VALUES ('wal-real', 'dev-real', 'Real rider', 77, '2026-12-20T00:00:00.000Z', '2026-12-20T00:00:00.000Z')",
        "PRAGMA foreign_keys = OFF",
        "DELETE FROM trips",
    )
    init_db(path)
    assert _count(path, "SELECT COUNT(*) FROM trips") == 0
    assert _count(path, "SELECT credits FROM wallets WHERE id = 'wal-real'") == 77


def test_unknown_schema_version_with_data_refuses_instead_of_wiping(tmp_path):
    path = str(tmp_path / "old.db")
    init_db(path)
    _exec(path, "PRAGMA user_version = 2")  # no upgrade path from 2
    operators = _count(path, "SELECT COUNT(*) FROM operators")
    with pytest.raises(SchemaMismatchError):
        init_db(path)
    assert _count(path, "SELECT COUNT(*) FROM operators") == operators


def test_v3_database_is_upgraded_in_place(tmp_path):
    """A v0.2 (schema 3) database gains the v4 columns on startup and keeps its data."""
    path = str(tmp_path / "v3.db")
    init_db(path)
    _exec(
        path,
        "INSERT INTO wallets(id, device_id, display_name, credits, created_at, updated_at) "
        "VALUES ('wal-old', 'dev-old', 'Old rider', 64, '2026-12-01T00:00:00.000Z', '2026-12-01T00:00:00.000Z')",
        "ALTER TABLE stops DROP COLUMN operator_id",
        "ALTER TABLE stops DROP COLUMN created_at",
        "ALTER TABLE routes DROP COLUMN archived_at",
        "ALTER TABLE trips DROP COLUMN retired_at",
        "PRAGMA user_version = 3",
    )
    trips = _count(path, "SELECT COUNT(*) FROM trips")
    init_db(path)
    assert _count(path, "PRAGMA user_version") == SCHEMA_VERSION == 4
    assert _count(path, "SELECT credits FROM wallets WHERE id = 'wal-old'") == 64
    assert _count(path, "SELECT COUNT(*) FROM trips WHERE retired_at IS NULL") == trips
    assert _count(path, "SELECT COUNT(*) FROM routes WHERE archived_at IS NULL") > 0
    assert _count(path, "SELECT COUNT(*) FROM stops WHERE operator_id IS NULL") > 0
    init_db(path)  # idempotent on the next start
    assert _count(path, "PRAGMA user_version") == SCHEMA_VERSION


def test_reset_wipes_and_reseeds(tmp_path):
    path = str(tmp_path / "reset.db")
    init_db(path)
    _exec(path, "PRAGMA user_version = 2")
    init_db(path, reset=True)
    assert _count(path, "PRAGMA user_version") == SCHEMA_VERSION
    assert _count(path, "SELECT COUNT(*) FROM operators") > 0


def test_half_built_empty_file_is_rebuilt(tmp_path):
    """Tables but no data and no version (e.g. a seed that crashed) -> build again."""
    path = str(tmp_path / "half.db")
    _exec(path, "CREATE TABLE operators (id TEXT PRIMARY KEY)")
    init_db(path)
    assert _count(path, "PRAGMA user_version") == SCHEMA_VERSION
    assert _count(path, "SELECT COUNT(*) FROM trips") > 0
