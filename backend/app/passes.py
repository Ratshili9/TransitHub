"""Pass endpoints: quote, purchase (atomic + idempotent), cancel/refund and detail."""
from __future__ import annotations

import sqlite3
from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, Request, Response

from .core import (
    ApiError,
    is_int,
    iso,
    new_boarding_code,
    new_id,
    new_reference,
    new_sortable_id,
    utcnow,
)
from .catalog import operator_available
from .db import get_db, lock_pass, lock_wallet, write_tx
from .schemas import PassCreateBody, QuoteBody
from .sim import build_live_trip
from .wallet_logic import (
    ensure_wallet,
    get_pass_row,
    get_wallet_pass_row,
    require_device_id,
    serialize_pass,
    serialize_wallet,
    verify_pin,
)

router = APIRouter(prefix="/api/passes", tags=["passes"])

PASS_VALID_MINUTES = 60
MAX_PASSENGERS = 6


# --------------------------------------------------------------------------- #
# Shared validation
# --------------------------------------------------------------------------- #
def _get_trip(conn, trip_id: Any) -> Any:
    if not isinstance(trip_id, str) or not trip_id.strip():
        raise ApiError(400, "VALIDATION", "trip_id is required.")
    trip = conn.execute("SELECT * FROM trips WHERE trip_id = ?", (trip_id.strip(),)).fetchone()
    if trip is None:
        raise ApiError(404, "TRIP_NOT_FOUND", "We couldn't find that bus trip.")
    return trip


def _validate_booking(
    conn,
    trip_id: Any,
    boarding_stop_id: Any,
    alighting_stop_id: Any,
    passengers: Any,
    *,
    require_running: bool,
) -> dict[str, Any]:
    """Validate a quote / purchase request; returns the resolved trip context."""
    trip = _get_trip(conn, trip_id)
    route = conn.execute("SELECT * FROM routes WHERE id = ?", (trip["route_id"],)).fetchone()

    # v0.2: suspended operators / non-live regions are unavailable to passengers.
    if route is None or not operator_available(conn, route["operator_id"]):
        raise ApiError(
            409,
            "OPERATOR_UNAVAILABLE",
            "This operator is temporarily unavailable on TransitHub.",
        )

    if require_running and trip["status"] != "running":
        raise ApiError(
            409,
            "TRIP_NOT_BOOKABLE",
            "This bus isn't taking new passes right now. Pick another bus or try again once it's running.",
        )

    if not route["booking_enabled"]:
        raise ApiError(
            409,
            "ROUTE_NOT_BOOKABLE",
            route["booking_note"]
            or "Seat reservations for this route aren't available in the app yet.",
        )

    if not is_int(passengers) or passengers < 1 or passengers > MAX_PASSENGERS:
        raise ApiError(400, "VALIDATION", "passengers must be a whole number between 1 and 6.")

    if not isinstance(boarding_stop_id, str) or not boarding_stop_id.strip():
        raise ApiError(400, "VALIDATION", "boarding_stop_id is required.")
    if not isinstance(alighting_stop_id, str) or not alighting_stop_id.strip():
        raise ApiError(400, "VALIDATION", "alighting_stop_id is required.")

    stops = conn.execute(
        """
        SELECT rs.ord, rs.stop_id, s.name
        FROM route_stops rs JOIN stops s ON s.id = rs.stop_id
        WHERE rs.route_id = ? ORDER BY rs.ord
        """,
        (route["id"],),
    ).fetchall()
    by_id = {row["stop_id"]: row for row in stops}

    boarding = by_id.get(boarding_stop_id.strip())
    if boarding is None:
        raise ApiError(
            404,
            "STOP_NOT_FOUND",
            f"That boarding stop isn't on route {route['code']}.",
        )
    alighting = by_id.get(alighting_stop_id.strip())
    if alighting is None:
        raise ApiError(
            404,
            "STOP_NOT_FOUND",
            f"That alighting stop isn't on route {route['code']}.",
        )
    if boarding["ord"] >= alighting["ord"]:
        raise ApiError(
            409,
            "STOP_ORDER",
            "Your getting-off stop needs to come after your boarding stop on this route.",
        )

    return {
        "trip": dict(trip),
        "route": dict(route),
        "boarding": dict(boarding),
        "alighting": dict(alighting),
    }


def _unique_reference(conn) -> str:
    for _ in range(50):
        reference = new_reference()
        if conn.execute("SELECT 1 FROM passes WHERE reference = ?", (reference,)).fetchone() is None:
            return reference
    raise RuntimeError("Could not generate a unique pass reference")


def _unique_boarding_code(conn) -> str:
    for _ in range(100):
        code = new_boarding_code()
        if conn.execute("SELECT 1 FROM passes WHERE boarding_code = ?", (code,)).fetchone() is None:
            return code
    used = {row["boarding_code"] for row in conn.execute("SELECT boarding_code FROM passes").fetchall()}
    for number in range(1000, 10000):
        if str(number) not in used:
            return str(number)
    raise RuntimeError("No 4-digit boarding codes left")


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #
@router.post("/quote")
def quote_pass(body: QuoteBody, request: Request, conn: sqlite3.Connection = Depends(get_db)):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)
    ctx = _validate_booking(
        conn,
        body.trip_id,
        body.boarding_stop_id,
        body.alighting_stop_id,
        body.passengers,
        require_running=False,
    )
    route = ctx["route"]
    unit_fare = int(route["fare_credits"])
    passengers = int(body.passengers)
    total = unit_fare * passengers
    balance = int(
        conn.execute("SELECT credits FROM wallets WHERE id = ?", (wallet["id"],)).fetchone()[0]
    )
    return {
        "trip_id": ctx["trip"]["trip_id"],
        "route_id": route["id"],
        "route_code": route["code"],
        "route_name": route["name"],
        "route_kind": route["kind"],
        "boarding_stop_id": ctx["boarding"]["stop_id"],
        "boarding_stop_name": ctx["boarding"]["name"],
        "alighting_stop_id": ctx["alighting"]["stop_id"],
        "alighting_stop_name": ctx["alighting"]["name"],
        "passengers": passengers,
        "unit_fare_credits": unit_fare,
        "total_credits": total,
        "balance_credits": balance,
        "sufficient": balance >= total,
        "booking_enabled": True,
        "message": None,
    }


@router.post("")
def create_pass(
    body: PassCreateBody,
    request: Request,
    response: Response,
    conn: sqlite3.Connection = Depends(get_db),
):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)

    idem_key = request.headers.get("Idempotency-Key")
    idem_key = idem_key.strip() if isinstance(idem_key, str) else ""
    if len(idem_key) > 200:
        raise ApiError(400, "VALIDATION", "Idempotency-Key must be at most 200 characters.")

    # Retry with the same key: return the original pass without charging again.
    if idem_key:
        existing = conn.execute(
            "SELECT pass_id FROM pass_idempotency WHERE wallet_id = ? AND key = ?",
            (wallet["id"], idem_key),
        ).fetchone()
        if existing is not None:
            pass_row = get_pass_row(conn, existing["pass_id"])
            if pass_row is not None:
                response.status_code = 201
                return {
                    "pass": serialize_pass(pass_row),
                    "wallet": serialize_wallet(conn, wallet),
                }

    ctx = _validate_booking(
        conn,
        body.trip_id,
        body.boarding_stop_id,
        body.alighting_stop_id,
        body.passengers,
        require_running=True,
    )
    route = ctx["route"]
    trip = ctx["trip"]
    passengers = int(body.passengers)
    unit_fare = int(route["fare_credits"])
    total = unit_fare * passengers

    # PIN checks use the wallet state at request start.
    if not wallet.get("pin_hash"):
        raise ApiError(
            401,
            "PIN_NOT_SET",
            "Set your 4-digit PIN before paying. It protects payments on this device.",
        )
    pin = body.pin
    if not isinstance(pin, str) or not verify_pin(pin, wallet):
        raise ApiError(401, "INVALID_PIN", "That PIN doesn't match. Try again.")

    now = utcnow()
    now_iso = iso(now)
    valid_until = iso(now + timedelta(minutes=PASS_VALID_MINUTES))

    with write_tx(conn):
        # Postgres: serialize purchases for this wallet before re-checking idempotency /
        # balance so two concurrent taps cannot both spend the same credits. (No-op on
        # SQLite, where BEGIN IMMEDIATE already holds the write lock.)
        lock_wallet(conn, wallet["id"])
        # Re-check idempotency inside the write lock (two concurrent retries).
        if idem_key:
            existing = conn.execute(
                "SELECT pass_id FROM pass_idempotency WHERE wallet_id = ? AND key = ?",
                (wallet["id"], idem_key),
            ).fetchone()
            if existing is not None:
                pass_row = get_pass_row(conn, existing["pass_id"])
                if pass_row is not None:
                    wallet_row = conn.execute(
                        "SELECT * FROM wallets WHERE id = ?", (wallet["id"],)
                    ).fetchone()
                    response.status_code = 201
                    return {
                        "pass": serialize_pass(pass_row),
                        "wallet": serialize_wallet(conn, wallet_row),
                    }

        fresh_wallet = conn.execute(
            "SELECT credits FROM wallets WHERE id = ?", (wallet["id"],)
        ).fetchone()
        balance = int(fresh_wallet["credits"])
        if balance < total:
            raise ApiError(
                402,
                "INSUFFICIENT_CREDITS",
                f"This pass costs {total} credits but your wallet has {balance}. Top up and try again.",
            )

        # The trip may have ended/suspended between validation and the lock.
        fresh_trip = conn.execute(
            "SELECT status, run_id FROM trips WHERE trip_id = ?", (trip["trip_id"],)
        ).fetchone()
        if fresh_trip is None or fresh_trip["status"] != "running":
            raise ApiError(
                409,
                "TRIP_NOT_BOOKABLE",
                "This bus isn't taking new passes right now. Pick another bus.",
            )

        reference = _unique_reference(conn)
        boarding_code = _unique_boarding_code(conn)
        pass_id = new_id("pass", 12)

        conn.execute(
            """
            INSERT INTO passes(id, reference, wallet_id, trip_id, route_id, boarding_stop_id,
                alighting_stop_id, passengers, unit_fare_credits, total_credits, status,
                boarding_code, created_at, boarded_at, completed_at, valid_until, run_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, NULL, NULL, ?, ?)
            """,
            (
                pass_id, reference, wallet["id"], trip["trip_id"], route["id"],
                ctx["boarding"]["stop_id"], ctx["alighting"]["stop_id"], passengers,
                unit_fare, total, boarding_code, now_iso, valid_until, fresh_trip["run_id"],
            ),
        )
        conn.execute(
            "UPDATE wallets SET credits = credits - ?, updated_at = ? WHERE id = ?",
            (total, now_iso, wallet["id"]),
        )
        passenger_word = "passenger" if passengers == 1 else "passengers"
        conn.execute(
            "INSERT INTO transactions(id, wallet_id, type, amount_credits, description, reference, operator_id, created_at) "
            "VALUES (?, ?, 'fare', ?, ?, ?, ?, ?)",
            (
                new_sortable_id("txn"), wallet["id"], -total,
                f"Pass {reference} · {route['code']} · {passengers} {passenger_word}",
                reference, route["operator_id"], now_iso,
            ),
        )
        if idem_key:
            conn.execute(
                "INSERT INTO pass_idempotency(wallet_id, key, pass_id, created_at) VALUES (?, ?, ?, ?)",
                (wallet["id"], idem_key, pass_id, now_iso),
            )
        wallet_row = conn.execute("SELECT * FROM wallets WHERE id = ?", (wallet["id"],)).fetchone()
        pass_row = conn.execute(
            """
            SELECT p.*, r.code AS route_code, r.name AS route_name, r.kind AS route_kind,
                   r.color AS route_color, o.name AS operator_name,
                   bs.name AS boarding_stop_name, als.name AS alighting_stop_name
            FROM passes p
            JOIN routes r ON r.id = p.route_id
            JOIN operators o ON o.id = r.operator_id
            JOIN stops bs ON bs.id = p.boarding_stop_id
            JOIN stops als ON als.id = p.alighting_stop_id
            WHERE p.id = ?
            """,
            (pass_id,),
        ).fetchone()

    response.status_code = 201
    return {"pass": serialize_pass(pass_row), "wallet": serialize_wallet(conn, wallet_row)}


@router.post("/{pass_id}/cancel")
def cancel_pass(pass_id: str, request: Request, conn: sqlite3.Connection = Depends(get_db)):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)
    with write_tx(conn):
        # Serialize cancel/refund on this wallet + pass (Postgres row locks; no-op on SQLite).
        lock_wallet(conn, wallet["id"])
        lock_pass(conn, pass_id)
        pass_row = get_wallet_pass_row(conn, wallet["id"], pass_id)
        if pass_row is None:
            raise ApiError(404, "PASS_NOT_FOUND", "We couldn't find that pass on this device.")
        if pass_row["status"] != "active":
            raise ApiError(
                409,
                "PASS_NOT_CANCELLABLE",
                "This pass can't be cancelled any more. Only passes that haven't been boarded can be cancelled.",
            )
        now_iso = iso(utcnow())
        total = int(pass_row["total_credits"])
        conn.execute("UPDATE passes SET status = 'cancelled' WHERE id = ?", (pass_id,))
        conn.execute(
            "UPDATE wallets SET credits = credits + ?, updated_at = ? WHERE id = ?",
            (total, now_iso, wallet["id"]),
        )
        conn.execute(
            "INSERT INTO transactions(id, wallet_id, type, amount_credits, description, reference, operator_id, created_at) "
            "VALUES (?, ?, 'refund', ?, ?, ?, ?, ?)",
            (
                new_sortable_id("txn"), wallet["id"], total,
                f"Refund · Pass {pass_row['reference']}", pass_row["reference"],
                _route_operator(conn, pass_row["route_id"]), now_iso,
            ),
        )
        updated = get_pass_row(conn, pass_id)
        wallet_row = conn.execute("SELECT * FROM wallets WHERE id = ?", (wallet["id"],)).fetchone()
    return {"pass": serialize_pass(updated), "wallet": serialize_wallet(conn, wallet_row)}


def _route_operator(conn, route_id: str) -> Optional[str]:
    row = conn.execute("SELECT operator_id FROM routes WHERE id = ?", (route_id,)).fetchone()
    return row["operator_id"] if row else None


@router.get("/{pass_id}")
def get_pass(pass_id: str, request: Request, conn: sqlite3.Connection = Depends(get_db)):
    device_id = require_device_id(request)
    wallet = ensure_wallet(conn, device_id)
    pass_row = get_wallet_pass_row(conn, wallet["id"], pass_id)
    if pass_row is None:
        raise ApiError(404, "PASS_NOT_FOUND", "We couldn't find that pass on this device.")

    now = utcnow()
    route_row = conn.execute(
        """
        SELECT r.*, o.name AS operator_name
        FROM routes r JOIN operators o ON o.id = r.operator_id WHERE r.id = ?
        """,
        (pass_row["route_id"],),
    ).fetchone()
    trip_row = conn.execute(
        "SELECT * FROM trips WHERE trip_id = ?", (pass_row["trip_id"],)
    ).fetchone()
    trip = None
    # v0.2: hide the live trip snapshot while the operator is suspended / region not live.
    if (
        trip_row is not None
        and trip_row["status"] != "completed"
        and operator_available(conn, route_row["operator_id"])
    ):
        trip = build_live_trip(conn, trip_row, now)

    stops = conn.execute(
        """
        SELECT rs.stop_id, s.name, s.area, rs.ord
        FROM route_stops rs JOIN stops s ON s.id = rs.stop_id
        WHERE rs.route_id = ? ORDER BY rs.ord
        """,
        (pass_row["route_id"],),
    ).fetchall()
    route = {
        "id": route_row["id"],
        "code": route_row["code"],
        "name": route_row["name"],
        "color": route_row["color"],
        "kind": route_row["kind"],
        "operator_name": route_row["operator_name"],
        "stops": [
            {"stop_id": s["stop_id"], "name": s["name"], "area": s["area"], "order": int(s["ord"])}
            for s in stops
        ],
    }
    return {"pass": serialize_pass(pass_row), "trip": trip, "route": route}
