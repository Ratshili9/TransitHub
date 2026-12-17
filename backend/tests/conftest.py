"""Pytest fixtures: every test gets a fresh, seeded temp SQLite database.

FastAPI's TestClient only runs the app lifespan (seed + simulator ticker) when
used as a context manager, so the fixtures enter ``with TestClient(app)``.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    """Point the app at a temp DB and force a fresh seed on next startup."""
    path = str(tmp_path / "transithub-test.db")
    monkeypatch.setenv("TH_DB_PATH", path)
    monkeypatch.setenv("TH_RESET", "1")
    return path


@pytest.fixture()
def client(db_path):
    """TestClient with lifespan active (fresh seeded DB + simulation ticker)."""
    with TestClient(app) as test_client:
        yield test_client
    # Ensure env vars don't leak even if a test failed mid-way.
    assert os.environ.get("TH_DB_PATH") == db_path
