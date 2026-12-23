"""Wallet endpoints: anonymous device wallet, demo top-ups and PIN management."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Request

from .core import PIN_RE, ApiError, is_int, iso, new_sortable_id, utcnow
from .db import get_db, write_tx
from .schemas import PinBody, TopupBody, WalletPatchBody
from .wallet_logic import (
    ensure_wallet,
    hash_pin,
    require_device_id,
    serialize_wallet,
    verify_pin,
)

router = APIRouter(prefix="/api", tags=["wallet"])

ALLOWED_TOPUPS = (20, 50, 100)


@router.get("/wallet")
def get_wallet(request: Request, conn: sqlite3.Connection = Depends(get_db)):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)
    return serialize_wallet(conn, wallet)


@router.patch("/wallet")
def patch_wallet(body: WalletPatchBody, request: Request, conn: sqlite3.Connection = Depends(get_db)):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)
    if not isinstance(body.display_name, str):
        raise ApiError(400, "VALIDATION", "display_name must be text between 1 and 40 characters.")
    name = body.display_name.strip()
    if len(name) < 1 or len(name) > 40:
        raise ApiError(400, "VALIDATION", "display_name must be between 1 and 40 characters once trimmed.")
    now_iso = iso(utcnow())
    with write_tx(conn):
        conn.execute(
            "UPDATE wallets SET display_name = ?, updated_at = ? WHERE id = ?",
            (name, now_iso, wallet["id"]),
        )
    return {"id": wallet["id"], "display_name": name}


@router.post("/wallet/topup")
def topup_wallet(body: TopupBody, request: Request, conn: sqlite3.Connection = Depends(get_db)):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)
    amount = body.amount_credits
    if not is_int(amount) or amount not in ALLOWED_TOPUPS:
        raise ApiError(400, "VALIDATION", "amount_credits must be one of 20, 50 or 100.")
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        conn.execute(
            "UPDATE wallets SET credits = credits + ?, updated_at = ? WHERE id = ?",
            (amount, now_iso, wallet["id"]),
        )
        conn.execute(
            "INSERT INTO transactions(id, wallet_id, type, amount_credits, description, reference, operator_id, created_at) "
            "VALUES (?, ?, 'topup', ?, 'Top-up (demo)', NULL, NULL, ?)",
            (new_sortable_id("txn"), wallet["id"], amount, now_iso),
        )
        wallet_row = conn.execute("SELECT * FROM wallets WHERE id = ?", (wallet["id"],)).fetchone()
    return {"wallet": serialize_wallet(conn, wallet_row)}


@router.post("/wallet/pin")
def set_pin(body: PinBody, request: Request, conn: sqlite3.Connection = Depends(get_db)):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)
    pin = body.pin
    if not isinstance(pin, str) or not PIN_RE.fullmatch(pin):
        raise ApiError(400, "VALIDATION", "PIN must be exactly 4 digits.")

    if wallet.get("pin_hash"):
        current = body.current_pin
        if current is None or (isinstance(current, str) and current.strip() == ""):
            raise ApiError(400, "PIN_REQUIRED", "Enter your current PIN to change it.")
        if not isinstance(current, str) or not verify_pin(current, wallet):
            raise ApiError(403, "INVALID_PIN", "That current PIN doesn't match. Try again.")

    pin_hash, pin_salt, iterations = hash_pin(pin)
    now_iso = iso(utcnow())
    with write_tx(conn):
        conn.execute(
            "UPDATE wallets SET pin_hash = ?, pin_salt = ?, pin_iterations = ?, updated_at = ? WHERE id = ?",
            (pin_hash, pin_salt, iterations, now_iso, wallet["id"]),
        )
    return {"pin_set": True}


@router.get("/wallet/pin/status")
def pin_status(request: Request, conn: sqlite3.Connection = Depends(get_db)):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)
    return {"pin_set": bool(wallet.get("pin_hash"))}
