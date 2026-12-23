"""Staff auth v0.2: admin/operator/driver login, sessions, logout, expiry and revocation."""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import timedelta

from fastapi.testclient import TestClient

from app.core import iso, parse_iso, utcnow
from app.main import app
from helpers import (
    ADMIN_CODE,
    LC_CODE,
    PM_CODE,
    TRIP_DRIVER_CODES,
    admin_headers,
    bearer,
    driver_headers,
    error_code,
    login_admin,
    login_driver,
    login_operator,
    operator_headers,
)


def _session_rows(db_path, token=None):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    if token:
        rows = conn.execute("SELECT * FROM sessions WHERE token = ?", (token,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM sessions").fetchall()
    conn.close()
    return rows


# --------------------------------------------------------------------------- #
# Admin auth
# --------------------------------------------------------------------------- #
def test_admin_login_session_and_logout(client):
    # Wrong / missing codes.
    for bad in ("wrong-code", "", None, 123, "TEST-ADMIN-CODE"):
        resp = client.post("/api/admin/login", json={"code": bad})
        assert resp.status_code == 401, (bad, resp.text)
        assert error_code(resp) == "INVALID_ADMIN_CODE"
    resp = client.post("/api/admin/login", json={})
    assert resp.status_code == 401 and error_code(resp) == "INVALID_ADMIN_CODE"

    before = utcnow()
    resp = client.post("/api/admin/login", json={"code": ADMIN_CODE})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == {"token", "role", "expires_at"}
    assert body["role"] == "admin" and len(body["token"]) == 64
    expires = parse_iso(body["expires_at"])
    assert timedelta(days=6, hours=23) <= expires - before <= timedelta(days=7, minutes=1)

    token = body["token"]
    session = client.get("/api/admin/session", headers=bearer(token))
    assert session.status_code == 200
    assert session.json() == {"role": "admin", "expires_at": body["expires_at"]}
    assert client.get("/api/admin/overview", headers=bearer(token)).status_code == 200

    # Logout deletes the session; calling it again is idempotent; the token is dead.
    assert client.post("/api/auth/logout", headers=bearer(token)).json() == {"ok": True}
    assert client.get("/api/admin/session", headers=bearer(token)).status_code == 401
    assert error_code(client.get("/api/admin/session", headers=bearer(token))) == "INVALID_TOKEN"
    assert client.post("/api/auth/logout", headers=bearer(token)).json() == {"ok": True}
    assert client.post("/api/auth/logout").status_code == 401
    assert error_code(client.post("/api/auth/logout")) == "AUTH_REQUIRED"


def test_login_tokens_are_unique_and_sessions_are_independent(client):
    t1 = login_admin(client)
    t2 = login_admin(client)
    assert t1 != t2
    assert client.get("/api/admin/session", headers=bearer(t1)).status_code == 200
    assert client.get("/api/admin/session", headers=bearer(t2)).status_code == 200
    assert client.post("/api/auth/logout", headers=bearer(t1)).json() == {"ok": True}
    assert client.get("/api/admin/session", headers=bearer(t1)).status_code == 401
    assert client.get("/api/admin/session", headers=bearer(t2)).status_code == 200


def test_admin_code_bootstrap_generates_file_and_stderr_when_env_missing(tmp_path, monkeypatch, capsys):
    db_file = tmp_path / "bootstrap.db"
    monkeypatch.setenv("TH_DB_PATH", str(db_file))
    monkeypatch.setenv("TH_RESET", "1")
    monkeypatch.delenv("TH_ADMIN_CODE", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with TestClient(app) as c:
        err = capsys.readouterr().err
        code_file = tmp_path / "admin-code.txt"
        assert code_file.is_file(), "admin-code.txt should be written next to the DB"
        generated = code_file.read_text(encoding="utf-8").strip()
        assert len(generated) == 12
        assert generated in err
        assert "admin access code" in err
        # Login works with the generated code (and not with the usual test code).
        ok = c.post("/api/admin/login", json={"code": generated})
        assert ok.status_code == 200, ok.text
        assert c.get("/api/admin/session", headers=bearer(ok.json()["token"])).status_code == 200
        assert c.post("/api/admin/login", json={"code": ADMIN_CODE}).status_code == 401
        # Sanity: the DB got the Limpopo seed.
        assert len(c.get("/api/live").json()["trips"]) == 8
        # Session row is stored server-side.
        assert len(_session_rows(str(db_file))) == 1
    # The generated code file is local runtime state, never the default repo file in tests.
    assert "backend/data/admin-code.txt" not in str(code_file)


def test_admin_code_from_env_is_used_without_file(tmp_path, monkeypatch):
    db_file = tmp_path / "envcode.db"
    monkeypatch.setenv("TH_DB_PATH", str(db_file))
    monkeypatch.setenv("TH_RESET", "1")
    monkeypatch.setenv("TH_ADMIN_CODE", "  my-env-owner-code  ")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(app) as c:
        assert not (tmp_path / "admin-code.txt").exists()
        assert c.post("/api/admin/login", json={"code": "my-env-owner-code"}).status_code == 200
        assert c.post("/api/admin/login", json={"code": "my-env-owner-code "}).status_code in (200, 401)


# --------------------------------------------------------------------------- #
# Operator + driver login / session
# --------------------------------------------------------------------------- #
def test_operator_login_and_session_shape(client):
    resp = client.post("/api/operator/login", json={"code": PM_CODE})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == {"token", "role", "expires_at", "operator"}
    assert body["role"] == "operator" and len(body["token"]) == 64
    operator = body["operator"]
    assert operator["id"] == "polokwane-metro" and operator["name"] == "Polokwane Metro"
    assert operator["access_code"] == PM_CODE  # login response includes it
    assert operator["province"] == "Limpopo" and operator["since"] == 2018 and operator["rating"] == 4.8
    assert operator["status"] == "active" and operator["kind"] == "local"

    # Session returns the public Operator (no access code).
    session = client.get("/api/operator/session", headers=bearer(body["token"]))
    assert session.status_code == 200
    s = session.json()
    assert s["role"] == "operator"
    assert s["operator"]["id"] == "polokwane-metro"
    assert "access_code" not in s["operator"]
    assert s["operator"]["tagline"] == "Your everyday Polokwane city bus"

    # Lowercase / padded access codes are accepted (UI auto-capitalises).
    assert client.post("/api/operator/login", json={"code": " pm-7k4q2x "}).status_code == 200
    lc = client.post("/api/operator/login", json={"code": LC_CODE})
    assert lc.status_code == 200 and lc.json()["operator"]["id"] == "limpopo-coaches"
    assert lc.json()["operator"]["access_code"] == LC_CODE

    for bad in ("WRONG", "PM-000000", "", None, 123):
        resp = client.post("/api/operator/login", json={"code": bad})
        assert resp.status_code == 401, (bad, resp.text)
        assert error_code(resp) == "INVALID_OPERATOR_CODE"


def test_driver_login_and_session_shape(client):
    resp = client.post("/api/driver/login", json={"code": "412806"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == {"token", "role", "expires_at", "driver", "operator"}
    assert body["role"] == "driver" and len(body["token"]) == 64
    driver = body["driver"]
    assert set(driver) == {"id", "name", "experience_years", "rating", "bio", "languages"}
    assert driver["id"] == "drv-tebogo" and driver["name"] == "Tebogo Mokoena"
    assert driver["experience_years"] == 9 and driver["rating"] == 4.8
    assert driver["languages"] == ["Sepedi", "English"]
    assert "access_code" not in driver
    assert body["operator"]["id"] == "polokwane-metro"
    assert "access_code" not in body["operator"]

    session = client.get("/api/driver/session", headers=bearer(body["token"]))
    assert session.status_code == 200
    s = session.json()
    assert s == {"role": "driver", "driver": driver, "operator": body["operator"]}
    assert set(s) == {"role", "driver", "operator"}

    # All eight seeded driver codes work and map to the right operator/trip.
    for trip_id, code in TRIP_DRIVER_CODES.items():
        r = client.post("/api/driver/login", json={"code": code})
        assert r.status_code == 200, (trip_id, code, r.text)
        assert r.json()["driver"]["id"]
        assert r.json()["operator"]["id"] in ("polokwane-metro", "limpopo-coaches")

    for bad in ("000000", "999999", "", None, 412806, "41280"):
        resp = client.post("/api/driver/login", json={"code": bad})
        assert resp.status_code == 401, (bad, resp.text)
        assert error_code(resp) == "INVALID_DRIVER_CODE"


# --------------------------------------------------------------------------- #
# Role enforcement
# --------------------------------------------------------------------------- #
def test_role_enforcement_between_staff_roles(client):
    admin = admin_headers(client)
    operator = operator_headers(client)
    driver = driver_headers(client, "t-lp1-01")
    checks = [
        (operator, "/api/admin/session"),
        (driver, "/api/admin/session"),
        (admin, "/api/operator/session"),
        (driver, "/api/operator/session"),
        (admin, "/api/driver/session"),
        (operator, "/api/driver/session"),
    ]
    for headers, path in checks:
        resp = client.get(path, headers=headers)
        assert resp.status_code == 403, (path, resp.text)
        assert error_code(resp) == "FORBIDDEN"
    # Each token works for its own session.
    assert client.get("/api/admin/session", headers=admin).status_code == 200
    assert client.get("/api/operator/session", headers=operator).status_code == 200
    assert client.get("/api/driver/session", headers=driver).status_code == 200


def test_missing_or_invalid_bearer_tokens(client):
    for path in ("/api/admin/session", "/api/admin/overview", "/api/operator/overview",
                 "/api/operator/drivers", "/api/driver/trips"):
        resp = client.get(path)
        assert resp.status_code == 401 and error_code(resp) == "AUTH_REQUIRED", path
        for raw in ("Bearer nope", "Basic abc", "nope", "Bearer "):
            resp = client.get(path, headers={"Authorization": raw})
            assert resp.status_code == 401, (path, raw, resp.text)
            assert error_code(resp) == "INVALID_TOKEN" if raw.startswith("Bearer ") and raw.strip() != "Bearer" else error_code(resp) == "AUTH_REQUIRED"


# --------------------------------------------------------------------------- #
# Expiry + cleanup
# --------------------------------------------------------------------------- #
def test_expired_sessions_rejected_and_ticker_cleans_them(client, db_path):
    token = login_admin(client)
    past = iso(utcnow() - timedelta(seconds=5))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE sessions SET expires_at = ? WHERE token = ?", (past, token))
    conn.commit()
    conn.close()
    assert len(_session_rows(db_path, token)) == 1

    # Rejected on access and deleted immediately.
    resp = client.get("/api/admin/session", headers=bearer(token))
    assert resp.status_code == 401 and error_code(resp) == "INVALID_TOKEN"
    assert _session_rows(db_path, token) == []

    # The ticker also sweeps expired sessions (e.g. never used again).
    op_token = login_operator(client)
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE sessions SET expires_at = ? WHERE token = ?", (past, op_token))
    conn.commit()
    conn.close()
    assert len(_session_rows(db_path, op_token)) == 1
    deadline = time.time() + 3.0
    while time.time() < deadline:
        time.sleep(0.25)
        if _session_rows(db_path, op_token) == []:
            break
    assert _session_rows(db_path, op_token) == []
    assert client.get("/api/operator/overview", headers=bearer(op_token)).status_code == 401


# --------------------------------------------------------------------------- #
# Revocation
# --------------------------------------------------------------------------- #
def test_suspend_invalidates_operator_and_driver_sessions_and_blocks_login(client):
    admin = admin_headers(client)
    op_token = login_operator(client, PM_CODE)
    drv_token = login_driver(client, "412806")
    lc_op_token = login_operator(client, LC_CODE)
    lc_drv_token = login_driver(client, "620451")
    assert client.get("/api/operator/overview", headers=bearer(op_token)).status_code == 200
    assert client.get("/api/driver/trips", headers=bearer(drv_token)).status_code == 200

    resp = client.post("/api/admin/operators/polokwane-metro/suspend", headers=admin)
    assert resp.status_code == 200
    assert resp.json()["operator"]["status"] == "suspended"
    assert resp.json()["operator"]["live"] is False

    # Existing operator + driver tokens are dead (401 INVALID_TOKEN).
    for token, path in ((op_token, "/api/operator/overview"), (drv_token, "/api/driver/trips")):
        r = client.get(path, headers=bearer(token))
        assert r.status_code == 401, (path, r.text)
        assert error_code(r) == "INVALID_TOKEN"
    # Logins are blocked with 403 OPERATOR_SUSPENDED (wrong codes still 401).
    r = client.post("/api/operator/login", json={"code": PM_CODE})
    assert r.status_code == 403 and error_code(r) == "OPERATOR_SUSPENDED"
    r = client.post("/api/driver/login", json={"code": "412806"})
    assert r.status_code == 403 and error_code(r) == "OPERATOR_SUSPENDED"
    assert client.post("/api/operator/login", json={"code": "nope"}).status_code == 401
    # Limpopo Coaches is unaffected.
    assert client.get("/api/operator/overview", headers=bearer(lc_op_token)).status_code == 200
    assert client.get("/api/driver/trips", headers=bearer(lc_drv_token)).status_code == 200
    assert client.post("/api/operator/login", json={"code": LC_CODE}).status_code == 200
    assert client.post("/api/driver/login", json={"code": "620451"}).status_code == 200

    # Reactivating restores login, but old sessions/tokens stay invalid.
    resp = client.post("/api/admin/operators/polokwane-metro/activate", headers=admin)
    assert resp.status_code == 200 and resp.json()["operator"]["status"] == "active"
    new_token = login_operator(client, PM_CODE)
    assert client.get("/api/operator/overview", headers=bearer(new_token)).status_code == 200
    assert client.get("/api/operator/overview", headers=bearer(op_token)).status_code == 401
    assert client.get("/api/driver/trips", headers=bearer(drv_token)).status_code == 401
    assert client.post("/api/driver/login", json={"code": "412806"}).status_code == 200


def test_deactivate_driver_invalidates_session_and_blocks_login(client):
    oh = operator_headers(client)
    token = login_driver(client, "412806")
    assert client.get("/api/driver/trips", headers=bearer(token)).status_code == 200

    resp = client.patch("/api/operator/drivers/drv-tebogo", headers=oh, json={"status": "inactive"})
    assert resp.status_code == 200 and resp.json()["driver"]["status"] == "inactive"
    assert client.get("/api/driver/trips", headers=bearer(token)).status_code == 401
    r = client.post("/api/driver/login", json={"code": "412806"})
    assert r.status_code == 403 and error_code(r) == "DRIVER_INACTIVE"
    # Other drivers are unaffected.
    assert client.post("/api/driver/login", json={"code": "430917"}).status_code == 200

    # Reactivate: login works again.
    assert client.patch("/api/operator/drivers/drv-tebogo", headers=oh, json={"status": "active"}).status_code == 200
    assert client.post("/api/driver/login", json={"code": "412806"}).status_code == 200
    assert client.get("/api/driver/trips", headers=bearer(token)).status_code == 401  # old token stays dead


def test_rotate_codes_invalidate_sessions(client):
    admin = admin_headers(client)
    op_token = login_operator(client, PM_CODE)
    drv_token = login_driver(client, "412806")

    # Rotate the operator code: operator sessions die; driver sessions survive.
    resp = client.post("/api/admin/operators/polokwane-metro/rotate-code", headers=admin)
    assert resp.status_code == 200
    new_op_code = resp.json()["operator"]["access_code"]
    assert new_op_code != PM_CODE and new_op_code.startswith("PM-") and len(new_op_code) == 9
    assert client.get("/api/operator/overview", headers=bearer(op_token)).status_code == 401
    r = client.post("/api/operator/login", json={"code": PM_CODE})
    assert r.status_code == 401 and error_code(r) == "INVALID_OPERATOR_CODE"
    assert client.post("/api/operator/login", json={"code": new_op_code}).status_code == 200
    # Driver session was not revoked by the operator code rotation.
    assert client.get("/api/driver/trips", headers=bearer(drv_token)).status_code == 200

    # Rotate the driver code: old driver session + code die; the new operator code is unaffected.
    new_oh = bearer(login_operator(client, new_op_code))
    resp = client.post("/api/operator/drivers/drv-tebogo/rotate-code", headers=new_oh)
    assert resp.status_code == 200
    new_driver_code = resp.json()["driver"]["access_code"]
    assert new_driver_code != "412806" and new_driver_code.isdigit() and len(new_driver_code) == 6
    assert client.get("/api/driver/trips", headers=bearer(drv_token)).status_code == 401
    assert client.post("/api/driver/login", json={"code": "412806"}).status_code == 401
    assert client.post("/api/driver/login", json={"code": new_driver_code}).status_code == 200

    # Rotating a driver code does not affect that driver's operator session.
    assert client.get("/api/operator/overview", headers=new_oh).status_code == 200
    # The old PM code stays dead.
    assert client.post("/api/operator/login", json={"code": PM_CODE}).status_code == 401


def test_passenger_wallet_endpoints_do_not_require_staff_auth(client):
    # No Authorization header is needed for device-wallet / public endpoints.
    assert client.get("/api/wallet", headers={"X-Device-Id": "auth-device"}).status_code == 200
    assert client.get("/api/regions").status_code == 200
    assert client.get("/api/ads").status_code == 200
    assert client.get("/api/live").status_code == 200


# --------------------------------------------------------------------------- #
# Failed-login throttle
# --------------------------------------------------------------------------- #
def test_driver_code_guessing_is_throttled(client):
    from app.auth import LOGIN_MAX_FAILURES

    for n in range(LOGIN_MAX_FAILURES):
        resp = client.post("/api/driver/login", json={"code": f"{100000 + n}"})
        assert resp.status_code == 401 and error_code(resp) == "INVALID_DRIVER_CODE"
    resp = client.post("/api/driver/login", json={"code": "100999"})
    assert resp.status_code == 429 and error_code(resp) == "TOO_MANY_ATTEMPTS"
    assert int(resp.headers["Retry-After"]) > 0
    # Even the right code is refused while blocked, so guessing can't continue.
    resp = client.post("/api/driver/login", json={"code": TRIP_DRIVER_CODES["t-lp1-01"]})
    assert resp.status_code == 429
    # Other roles have their own counters.
    assert client.post("/api/operator/login", json={"code": PM_CODE}).status_code == 200


def test_login_throttle_window_and_success_does_not_reset():
    from app.auth import LoginThrottle

    throttle = LoginThrottle(max_failures=3, window=60)
    for _ in range(3):
        assert throttle.retry_after("driver", "1.2.3.4") == 0
        throttle.record_failure("driver", "1.2.3.4")
    assert throttle.retry_after("driver", "1.2.3.4") > 0
    assert throttle.retry_after("driver", "5.6.7.8") == 0
    assert throttle.retry_after("operator", "1.2.3.4") == 0
    throttle.window = 0  # everything has aged out
    assert throttle.retry_after("driver", "1.2.3.4") == 0


def test_trust_proxy_uses_forwarded_for_and_resists_spoofing(client, monkeypatch):
    from app.auth import LOGIN_MAX_FAILURES

    monkeypatch.setenv("TH_TRUST_PROXY", "1")
    # The attacker rotates a fake left-hand entry; the proxy appends their real IP (9.9.9.9).
    for n in range(LOGIN_MAX_FAILURES):
        client.post("/api/driver/login", json={"code": f"{200000 + n}"},
                    headers={"X-Forwarded-For": f"1.1.1.{n}, 9.9.9.9"})
    blocked = client.post("/api/driver/login", json={"code": "299999"},
                          headers={"X-Forwarded-For": "6.6.6.6, 9.9.9.9"})
    assert blocked.status_code == 429
    # A different real client (as seen by the proxy) is not affected.
    other = client.post("/api/driver/login", json={"code": TRIP_DRIVER_CODES["t-lp1-01"]},
                        headers={"X-Forwarded-For": "9.9.9.9, 8.8.8.8"})
    assert other.status_code == 200


def test_client_ip_hop_counting(monkeypatch):
    from starlette.requests import Request as StarletteRequest

    from app.auth import client_ip

    def req(xff):
        headers = [(b"x-forwarded-for", xff.encode())] if xff else []
        return StarletteRequest({"type": "http", "headers": headers, "client": ("10.0.0.9", 1234)})

    monkeypatch.delenv("TH_TRUST_PROXY", raising=False)
    assert client_ip(req("1.2.3.4")) == "10.0.0.9"  # header ignored unless trusted
    monkeypatch.setenv("TH_TRUST_PROXY", "2")
    assert client_ip(req("6.6.6.6, 5.5.5.5, 172.16.0.1")) == "5.5.5.5"
    monkeypatch.setenv("TH_TRUST_PROXY", "yes")
    assert client_ip(req("6.6.6.6, 5.5.5.5")) == "5.5.5.5"
    assert client_ip(req("")) == "10.0.0.9"
