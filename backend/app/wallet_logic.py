"""Wallet, PIN and pass serialisation logic shared by the routers.

PINs are stored only as a salted PBKDF2-HMAC-SHA256 hash; plaintext PINs are
never persisted or returned. The wallet is bound to the anonymous ``X-Device-Id``
header and auto-created on first contact with 120 welcome credits.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any, Optional

from fastapi import Request

from .core import DEVICE_HEADER, ApiError, iso, new_id, new_sortable_id, utcnow
from .db import write_tx

PIN_ITERATIONS = 120_000
PIN_SALT_BYTES = 16
WELCOME_CREDITS = 120
WELCOME_DESCRIPTION = "Welcome credits (demo)"
DEFAULT_DISPLAY_NAME = "Guest rider"
MAX_DEVICE_ID_LEN = 128


# --------------------------------------------------------------------------- #
# Device / wallet helpers
# --------------------------------------------------------------------------- #
def require_device_id(request: Request) -> str:
    """Read and validate the anonymous ``X-Device-Id`` header."""
    raw = request.headers.get(DEVICE_HEADER)
    if raw is None or not raw.strip():
        raise ApiError(
            400,
            "DEVICE_ID_REQUIRED",
            "This request needs a wallet. Send your device id in the X-Device-Id header.",
        )
    device_id = raw.strip()
    if len(device_id) > MAX_DEVICE_ID_LEN:
        raise ApiError(400, "VALIDATION", f"X-Device-Id must be at most {MAX_DEVICE_ID_LEN} characters.")
    return device_id


def ensure_wallet(conn, device_id: str) -> dict[str, Any]:
    """Return the wallet bound to ``device_id``; create it with welcome credits if new."""
    row = conn.execute("SELECT * FROM wallets WHERE device_id = ?", (device_id,)).fetchone()
    if row is not None:
        return dict(row)
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        # Re-check inside the write lock to avoid a duplicate wallet on races.
        row = conn.execute("SELECT * FROM wallets WHERE device_id = ?", (device_id,)).fetchone()
        if row is None:
            wallet_id = new_id("wal", 12)
            conn.execute(
                """
                INSERT INTO wallets(id, device_id, display_name, credits, pin_hash, pin_salt,
                    pin_iterations, created_at, updated_at)
                VALUES (?, ?, ?, ?, NULL, NULL, NULL, ?, ?)
                """,
                (wallet_id, device_id, DEFAULT_DISPLAY_NAME, WELCOME_CREDITS, now_iso, now_iso),
            )
            conn.execute(
                """
                INSERT INTO transactions(id, wallet_id, type, amount_credits, description,
                    reference, operator_id, created_at)
                VALUES (?, ?, 'welcome', ?, ?, NULL, NULL, ?)
                """,
                (new_sortable_id("txn"), wallet_id, WELCOME_CREDITS, WELCOME_DESCRIPTION, now_iso),
            )
            row = conn.execute("SELECT * FROM wallets WHERE id = ?", (wallet_id,)).fetchone()
    return dict(row)


def get_wallet_row(conn, wallet_id: str) -> Optional[dict[str, Any]]:
    row = conn.execute("SELECT * FROM wallets WHERE id = ?", (wallet_id,)).fetchone()
    return dict(row) if row is not None else None


# --------------------------------------------------------------------------- #
# PIN hashing (PBKDF2-HMAC-SHA256)
# --------------------------------------------------------------------------- #
def hash_pin(pin: str) -> tuple[str, str, int]:
    """Return (hash_hex, salt_hex, iterations) for a 4-digit PIN."""
    salt = secrets.token_bytes(PIN_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, PIN_ITERATIONS)
    return digest.hex(), salt.hex(), PIN_ITERATIONS


def verify_pin(pin: str, wallet: dict[str, Any]) -> bool:
    """Constant-time PIN verification against the stored hash."""
    pin_hash = wallet.get("pin_hash")
    pin_salt = wallet.get("pin_salt")
    if not pin_hash or not pin_salt:
        return False
    iterations = int(wallet.get("pin_iterations") or PIN_ITERATIONS)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), bytes.fromhex(pin_salt), iterations
    )
    return hmac.compare_digest(digest.hex(), pin_hash)


# --------------------------------------------------------------------------- #
# Pass serialisation (joined route / operator / stop names)
# --------------------------------------------------------------------------- #
PASS_SELECT = """
    SELECT p.*,
           r.code AS route_code,
           r.name AS route_name,
           r.kind AS route_kind,
           r.color AS route_color,
           o.name AS operator_name,
           bs.name AS boarding_stop_name,
           als.name AS alighting_stop_name
    FROM passes p
    JOIN routes r ON r.id = p.route_id
    JOIN operators o ON o.id = r.operator_id
    JOIN stops bs ON bs.id = p.boarding_stop_id
    JOIN stops als ON als.id = p.alighting_stop_id
"""


def serialize_pass(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "reference": row["reference"],
        "wallet_id": row["wallet_id"],
        "trip_id": row["trip_id"],
        "route_id": row["route_id"],
        "route_code": row["route_code"],
        "route_name": row["route_name"],
        "route_kind": row["route_kind"],
        "operator_name": row["operator_name"],
        "route_color": row["route_color"],
        "boarding_stop_id": row["boarding_stop_id"],
        "boarding_stop_name": row["boarding_stop_name"],
        "alighting_stop_id": row["alighting_stop_id"],
        "alighting_stop_name": row["alighting_stop_name"],
        "passengers": int(row["passengers"]),
        "unit_fare_credits": int(row["unit_fare_credits"]),
        "total_credits": int(row["total_credits"]),
        "status": row["status"],
        "boarding_code": row["boarding_code"],
        "created_at": row["created_at"],
        "boarded_at": row["boarded_at"],
        "completed_at": row["completed_at"],
        "valid_until": row["valid_until"],
    }


def get_pass_row(conn, pass_id: str):
    return conn.execute(PASS_SELECT + " WHERE p.id = ?", (pass_id,)).fetchone()


def get_wallet_pass_row(conn, wallet_id: str, pass_id: str):
    return conn.execute(
        PASS_SELECT + " WHERE p.id = ? AND p.wallet_id = ?", (pass_id, wallet_id)
    ).fetchone()


def pass_rows_for_wallet(conn, wallet_id: str, limit: int = 30) -> list:
    return conn.execute(
        PASS_SELECT + " WHERE p.wallet_id = ? ORDER BY p.created_at DESC, p.id DESC LIMIT ?",
        (wallet_id, limit),
    ).fetchall()


def active_pass_row(conn, wallet_id: str):
    return conn.execute(
        PASS_SELECT
        + " WHERE p.wallet_id = ? AND p.status IN ('active', 'boarded')"
        " ORDER BY p.created_at DESC, p.id DESC LIMIT 1",
        (wallet_id,),
    ).fetchone()


# --------------------------------------------------------------------------- #
# Transactions + wallet response
# --------------------------------------------------------------------------- #
def serialize_transaction(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "type": row["type"],
        "amount_credits": int(row["amount_credits"]),
        "description": row["description"],
        "reference": row["reference"],
        "created_at": row["created_at"],
    }


def serialize_wallet(conn, wallet_row: dict[str, Any]) -> dict[str, Any]:
    """Build the full ``WalletResponse`` (transactions newest first, max 50)."""
    wallet = dict(wallet_row)
    txn_rows = conn.execute(
        "SELECT * FROM transactions WHERE wallet_id = ? ORDER BY created_at DESC, id DESC LIMIT 50",
        (wallet["id"],),
    ).fetchall()
    pass_rows = pass_rows_for_wallet(conn, wallet["id"], limit=30)
    active = active_pass_row(conn, wallet["id"])
    return {
        "id": wallet["id"],
        "display_name": wallet["display_name"],
        "credits": int(wallet["credits"]),
        "pin_set": bool(wallet.get("pin_hash")),
        "created_at": wallet["created_at"],
        "transactions": [serialize_transaction(r) for r in txn_rows],
        "passes": [serialize_pass(r) for r in pass_rows],
        "active_pass": serialize_pass(active) if active is not None else None,
    }
