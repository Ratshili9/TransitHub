"""Staff auth v0.2: opaque bearer sessions for admin / operator / driver roles.

- Tokens are 32 random bytes (hex), stored in the ``sessions`` table, valid 7 days.
- Admin signs in with ``TH_ADMIN_CODE`` (or a generated code written to
  ``<db dir>/admin-code.txt`` + stderr when the env var is unset).
- Operators sign in with their rotatable company access code; drivers with a
  unique 6-digit code. Suspending an operator / deactivating a driver / rotating
  a code deletes the affected sessions immediately.
"""
from __future__ import annotations

import hmac
import os
import secrets
import sys
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, Request

from . import __version__
from .catalog import operator_available
from .core import REFERENCE_ALPHABET, ApiError, iso, utcnow
from .db import get_db, get_db_path, write_tx
from .schemas import LoginBody
from .shapes import serialize_driver_public, serialize_operator, serialize_operator_with_code

router = APIRouter(prefix="/api", tags=["auth"])

SESSION_TTL_DAYS = 7
ADMIN_CODE_LENGTH = 12
ROLES = ("admin", "operator", "driver")

# Failed-login throttle (per role + client IP, sliding window, in memory per process).
LOGIN_MAX_FAILURES = 10
LOGIN_WINDOW_SECONDS = 600


class LoginThrottle:
    """Blocks a client after too many wrong access codes for one role.

    Driver codes are 6 digits, so unlimited guessing would find a valid one in
    minutes. Failures are counted per (role, client IP) in a sliding window; a
    successful login does NOT clear the count (someone holding one valid code could
    otherwise reset it between guesses). Reset on process restart.
    """

    def __init__(self, max_failures: int = LOGIN_MAX_FAILURES, window: float = LOGIN_WINDOW_SECONDS):
        self.max_failures = max_failures
        self.window = window
        self._failures: dict[tuple[str, str], deque] = {}
        self._lock = threading.Lock()

    def _prune(self, key, now: float) -> deque:
        q = self._failures.get(key)
        if q is None:
            return deque()
        while q and now - q[0] >= self.window:
            q.popleft()
        if not q:
            self._failures.pop(key, None)
        return q

    def retry_after(self, role: str, client: str) -> int:
        """Seconds until this client may try again (0 = allowed now)."""
        now = time.monotonic()
        with self._lock:
            q = self._prune((role, client), now)
            if len(q) < self.max_failures:
                return 0
            return max(1, int(self.window - (now - q[0])) + 1)

    def record_failure(self, role: str, client: str) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._failures) > 10000:  # bound memory under a spray of IPs
                for key in list(self._failures):
                    self._prune(key, now)
            self._failures.setdefault((role, client), deque()).append(now)


def _trusted_proxy_hops() -> int:
    raw = os.environ.get("TH_TRUST_PROXY", "").strip().lower()
    if raw in ("", "0", "false", "no"):
        return 0
    if raw in ("true", "yes"):
        return 1
    try:
        return max(0, min(int(raw), 5))
    except ValueError:
        return 0


def client_ip(request: Request) -> str:
    """Client address for throttling.

    Behind a hosting proxy (Render, Fly.io, a load balancer) every request comes
    from the proxy, so set ``TH_TRUST_PROXY`` to the number of proxies in front of
    the app (usually 1). The address is then read from ``X-Forwarded-For`` counting
    from the RIGHT: those entries were appended by your proxies, whereas anything on
    the left could have been typed by the client to dodge the limit.
    """
    hops = _trusted_proxy_hops()
    if hops:
        parts = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(parts) >= hops:
            return parts[-hops]
        if parts:
            return parts[0]
    return request.client.host if request.client else "unknown"


def _throttle(request: Request) -> LoginThrottle:
    state = request.app.state
    throttle = getattr(state, "login_throttle", None)
    if throttle is None:
        throttle = LoginThrottle()
        state.login_throttle = throttle
    return throttle


def _check_login_allowed(request: Request, role: str) -> None:
    wait = _throttle(request).retry_after(role, client_ip(request))
    if wait:
        minutes = max(1, (wait + 59) // 60)
        raise ApiError(
            429,
            "TOO_MANY_ATTEMPTS",
            f"Too many wrong codes. Wait about {minutes} minute{'s' if minutes != 1 else ''} and try again.",
            headers={"Retry-After": str(wait)},
        )


def _login_failed(request: Request, role: str, error_code: str, message: str) -> ApiError:
    _throttle(request).record_failure(role, client_ip(request))
    return _unauthorized(error_code, message)


# --------------------------------------------------------------------------- #
# Admin code bootstrap
# --------------------------------------------------------------------------- #
def admin_code_path(db_path: Optional[str] = None) -> Path:
    """Local generated admin code lives next to the SQLite DB (default backend/data)."""
    return Path(db_path or get_db_path()).parent / "admin-code.txt"


def bootstrap_admin_code(db_path: Optional[str] = None) -> str:
    """Use ``TH_ADMIN_CODE`` if set; otherwise generate a 12-char code, save + log it."""
    env_code = os.environ.get("TH_ADMIN_CODE")
    if env_code is not None and env_code.strip():
        return env_code.strip()
    code = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(ADMIN_CODE_LENGTH))
    path = admin_code_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code + "\n", encoding="utf-8")
    print(
        f"[TransitHub] TH_ADMIN_CODE not set - generated admin access code: {code} "
        f"(saved to {path})",
        file=sys.stderr,
    )
    return code


# --------------------------------------------------------------------------- #
# Session helpers
# --------------------------------------------------------------------------- #
def create_session(
    conn,
    role: str,
    subject_id: str,
    operator_id: Optional[str] = None,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    now = now or utcnow()
    token = secrets.token_hex(32)
    expires_at = iso(now + timedelta(days=SESSION_TTL_DAYS))
    with write_tx(conn):
        conn.execute(
            "INSERT INTO sessions(token, role, subject_id, operator_id, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (token, role, subject_id, operator_id, iso(now), expires_at),
        )
    return {"token": token, "role": role, "expires_at": expires_at}


def delete_session(conn, token: str) -> None:
    with write_tx(conn):
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def delete_operator_sessions(conn, operator_id: str) -> None:
    """Delete operator + driver sessions of a company (used on suspend)."""
    conn.execute("DELETE FROM sessions WHERE operator_id = ?", (operator_id,))


def delete_role_sessions(conn, role: str, subject_id: str) -> None:
    """Delete sessions for one role subject (operator/driver code rotation, deactivation)."""
    conn.execute("DELETE FROM sessions WHERE role = ? AND subject_id = ?", (role, subject_id))


def get_bearer(request: Request) -> Optional[str]:
    """Extract the bearer token from the Authorization header (None if absent/malformed)."""
    raw = request.headers.get("authorization")
    if not raw:
        return None
    parts = raw.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    token = parts[1].strip()
    return token or None


def _unauthorized(code: str, message: str) -> ApiError:
    return ApiError(401, code, message)


def authenticate(request: Request, conn, role: str) -> dict[str, Any]:
    """Resolve the bearer token to a session for ``role``; returns a context dict."""
    token = get_bearer(request)
    if token is None:
        raise _unauthorized("AUTH_REQUIRED", "Sign in to continue.")
    row = conn.execute("SELECT * FROM sessions WHERE token = ?", (token,)).fetchone()
    if row is None:
        raise _unauthorized("INVALID_TOKEN", "Your session is invalid. Please sign in again.")
    now = utcnow()
    if row["expires_at"] <= iso(now):
        delete_session(conn, token)
        raise _unauthorized("INVALID_TOKEN", "Your session has expired. Please sign in again.")
    if row["role"] != role:
        raise ApiError(403, "FORBIDDEN", "This account doesn't have access to that area.")

    session = dict(row)
    if role == "admin":
        return {"session": session}

    if role == "operator":
        operator = conn.execute(
            "SELECT * FROM operators WHERE id = ?", (session["operator_id"] or session["subject_id"],)
        ).fetchone()
        if operator is None:
            delete_session(conn, token)
            raise _unauthorized("INVALID_TOKEN", "Your session is invalid. Please sign in again.")
        if operator["status"] != "active":
            delete_operator_sessions(conn, operator["id"])
            raise ApiError(403, "OPERATOR_SUSPENDED", "This operator is suspended. Contact TransitHub.")
        return {"session": session, "operator": dict(operator)}

    # role == "driver"
    driver = conn.execute(
        "SELECT * FROM drivers WHERE id = ?", (session["subject_id"],)
    ).fetchone()
    if driver is None:
        delete_session(conn, token)
        raise _unauthorized("INVALID_TOKEN", "Your session is invalid. Please sign in again.")
    if driver["status"] != "active":
        delete_role_sessions(conn, "driver", driver["id"])
        raise ApiError(403, "DRIVER_INACTIVE", "This driver account is inactive. Ask your operator to reactivate it.")
    operator = conn.execute(
        "SELECT * FROM operators WHERE id = ?", (driver["operator_id"],)
    ).fetchone()
    if operator is None or operator["status"] != "active":
        if operator is not None:
            delete_operator_sessions(conn, operator["id"])
        else:
            delete_role_sessions(conn, "driver", driver["id"])
        raise ApiError(403, "OPERATOR_SUSPENDED", "This operator is suspended. Contact TransitHub.")
    return {"session": session, "driver": dict(driver), "operator": dict(operator)}


def require_admin(request: Request, conn=Depends(get_db)) -> dict[str, Any]:
    return authenticate(request, conn, "admin")


def require_operator(request: Request, conn=Depends(get_db)) -> dict[str, Any]:
    return authenticate(request, conn, "operator")


def require_driver(request: Request, conn=Depends(get_db)) -> dict[str, Any]:
    return authenticate(request, conn, "driver")


# --------------------------------------------------------------------------- #
# Login / logout / session endpoints
# --------------------------------------------------------------------------- #
def _login_code(body: LoginBody, error_code: str) -> str:
    code = body.code
    if not isinstance(code, str) or not code.strip():
        raise _unauthorized(error_code, "That access code doesn't match. Check the code and try again.")
    return code.strip()


@router.post("/admin/login")
def admin_login(body: LoginBody, request: Request, conn=Depends(get_db)):
    _check_login_allowed(request, "admin")
    code = _login_code(body, "INVALID_ADMIN_CODE")
    expected = getattr(request.app.state, "admin_code", None) or os.environ.get("TH_ADMIN_CODE") or ""
    if not expected or not hmac.compare_digest(code.encode("utf-8"), str(expected).encode("utf-8")):
        raise _login_failed(request, "admin", "INVALID_ADMIN_CODE", "That owner code doesn't match. Check the code and try again.")
    session = create_session(conn, "admin", "admin", None)
    return {"token": session["token"], "role": "admin", "expires_at": session["expires_at"]}


@router.post("/operator/login")
def operator_login(body: LoginBody, request: Request, conn=Depends(get_db)):
    _check_login_allowed(request, "operator")
    code = _login_code(body, "INVALID_OPERATOR_CODE").upper()
    operator = conn.execute(
        "SELECT * FROM operators WHERE UPPER(access_code) = ?", (code,)
    ).fetchone()
    if operator is None:
        raise _login_failed(request, "operator", "INVALID_OPERATOR_CODE", "That code doesn't match an operator on TransitHub.")
    if operator["status"] != "active":
        raise ApiError(403, "OPERATOR_SUSPENDED", "This operator is suspended. Contact TransitHub.")
    session = create_session(conn, "operator", operator["id"], operator["id"])
    return {
        "token": session["token"],
        "role": "operator",
        "expires_at": session["expires_at"],
        "operator": serialize_operator_with_code(operator),
    }


@router.post("/driver/login")
def driver_login(body: LoginBody, request: Request, conn=Depends(get_db)):
    _check_login_allowed(request, "driver")
    code = _login_code(body, "INVALID_DRIVER_CODE")
    driver = conn.execute("SELECT * FROM drivers WHERE access_code = ?", (code,)).fetchone()
    if driver is None:
        raise _login_failed(request, "driver", "INVALID_DRIVER_CODE", "That code doesn't match a driver on TransitHub.")
    operator = conn.execute(
        "SELECT * FROM operators WHERE id = ?", (driver["operator_id"],)
    ).fetchone()
    if operator is None or operator["status"] != "active":
        raise ApiError(403, "OPERATOR_SUSPENDED", "This operator is suspended. Contact TransitHub.")
    if driver["status"] != "active":
        raise ApiError(403, "DRIVER_INACTIVE", "This driver account is inactive. Ask your operator to reactivate it.")
    session = create_session(conn, "driver", driver["id"], driver["operator_id"])
    return {
        "token": session["token"],
        "role": "driver",
        "expires_at": session["expires_at"],
        "driver": serialize_driver_public(driver),
        "operator": serialize_operator(operator),
    }


@router.post("/auth/logout")
def logout(request: Request, conn=Depends(get_db)):
    token = get_bearer(request)
    if token is None:
        raise _unauthorized("AUTH_REQUIRED", "Send your session token to sign out.")
    with write_tx(conn):
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    return {"ok": True}


@router.get("/admin/session")
def admin_session(ctx: dict = Depends(require_admin)):
    return {"role": "admin", "expires_at": ctx["session"]["expires_at"]}


@router.get("/operator/session")
def operator_session(ctx: dict = Depends(require_operator)):
    return {"role": "operator", "operator": serialize_operator(ctx["operator"])}


@router.get("/driver/session")
def driver_session(ctx: dict = Depends(require_driver)):
    return {
        "role": "driver",
        "driver": serialize_driver_public(ctx["driver"]),
        "operator": serialize_operator(ctx["operator"]),
    }


# Keep a couple of helpers importable for admin/operator modules without cycles.
__all__ = [
    "router",
    "bootstrap_admin_code",
    "admin_code_path",
    "create_session",
    "delete_session",
    "delete_operator_sessions",
    "delete_role_sessions",
    "get_bearer",
    "authenticate",
    "require_admin",
    "require_operator",
    "require_driver",
    "operator_available",
    "__version__",
]
