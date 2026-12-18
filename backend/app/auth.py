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
    code = _login_code(body, "INVALID_ADMIN_CODE")
    expected = getattr(request.app.state, "admin_code", None) or os.environ.get("TH_ADMIN_CODE") or ""
    if not expected or not hmac.compare_digest(code.encode("utf-8"), str(expected).encode("utf-8")):
        raise _unauthorized("INVALID_ADMIN_CODE", "That owner code doesn't match. Check the code and try again.")
    session = create_session(conn, "admin", "admin", None)
    return {"token": session["token"], "role": "admin", "expires_at": session["expires_at"]}


@router.post("/operator/login")
def operator_login(body: LoginBody, conn=Depends(get_db)):
    code = _login_code(body, "INVALID_OPERATOR_CODE").upper()
    operator = conn.execute(
        "SELECT * FROM operators WHERE UPPER(access_code) = ?", (code,)
    ).fetchone()
    if operator is None:
        raise _unauthorized("INVALID_OPERATOR_CODE", "That code doesn't match an operator on TransitHub.")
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
def driver_login(body: LoginBody, conn=Depends(get_db)):
    code = _login_code(body, "INVALID_DRIVER_CODE")
    driver = conn.execute("SELECT * FROM drivers WHERE access_code = ?", (code,)).fetchone()
    if driver is None:
        raise _unauthorized("INVALID_DRIVER_CODE", "That code doesn't match a driver on TransitHub.")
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
