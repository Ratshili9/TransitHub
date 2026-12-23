"""Driver console endpoints (v0.2: bearer-token scoped to the driver's assigned trips).

Every endpoint requires a driver session and only allows trips where
``trips.driver_id`` equals the token's driver - otherwise ``403 NOT_YOUR_TRIP``.
Shapes and behaviour are otherwise unchanged from v0.1.
"""
from __future__ import annotations

import sqlite3
from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, Response

from .auth import require_driver
from .core import (
    ApiError,
    clamp,
    iso,
    is_int,
    new_id,
    new_sortable_id,
    require_str,
    round_half_up,
    utcnow,
)
from .db import get_db, lock_wallet, write_tx
from .schemas import CrowdingBody, IncidentBody, WalkupBody
from .sim import (
    alert_dict,
    build_live_trip,
    get_active_alerts,
    get_alert_row,
    load_geometry,
    next_alert_id,
    trip_progress,
)
from .wallet_logic import (
    PASS_SELECT,
    get_pass_row,
    serialize_pass,
)

router = APIRouter(prefix="/api/driver", tags=["driver"])

CROWDING_VALUES = ("seats", "standing", "full")
INCIDENT_TYPES = ("breakdown", "accident", "delay", "diversion")
INCIDENT_SEVERITY = {
    "breakdown": "critical",
    "accident": "critical",
    "delay": "warning",
    "diversion": "warning",
}
INCIDENT_TITLES = {
    "breakdown": "Breakdown",
    "accident": "Accident",
    "delay": "Delay",
    "diversion": "Diversion",
}
SUSPENDING_INCIDENTS = ("breakdown", "accident", "diversion")


# --------------------------------------------------------------------------- #
# Shared helpers
# --------------------------------------------------------------------------- #
def _require_trip(conn, trip_id: str, driver_id: str):
    """Return the trip row only when it is assigned to this driver (else 403)."""
    row = conn.execute("SELECT * FROM trips WHERE trip_id = ?", (trip_id,)).fetchone()
    if row is None or row["driver_id"] != driver_id:
        raise ApiError(403, "NOT_YOUR_TRIP", "This trip isn't assigned to you.")
    return row


def _expire_and_refund_unboarded(conn, trip_id: str, now_iso: str) -> None:
    """Close a run's not-yet-boarded passes: mark them expired and refund the rider.

    The rider paid for a bus that finished its run without them, so the full fare goes
    back to their wallet (a ``refund`` transaction, same wording as a cancellation).
    Must run inside ``write_tx``.
    """
    rows = conn.execute(
        "SELECT p.id, p.wallet_id, p.reference, p.total_credits, r.operator_id "
        "FROM passes p JOIN routes r ON r.id = p.route_id "
        "WHERE p.trip_id = ? AND p.status = 'active' ORDER BY p.created_at, p.id",
        (trip_id,),
    ).fetchall()
    for row in rows:
        lock_wallet(conn, row["wallet_id"])
        total = int(row["total_credits"])
        conn.execute("UPDATE passes SET status = 'expired' WHERE id = ? AND status = 'active'", (row["id"],))
        conn.execute(
            "UPDATE wallets SET credits = credits + ?, updated_at = ? WHERE id = ?",
            (total, now_iso, row["wallet_id"]),
        )
        conn.execute(
            "INSERT INTO transactions(id, wallet_id, type, amount_credits, description, reference, operator_id, created_at) "
            "VALUES (?, ?, 'refund', ?, ?, ?, ?, ?)",
            (
                new_sortable_id("txn"), row["wallet_id"], total,
                f"Refund · Pass {row['reference']}", row["reference"], row["operator_id"], now_iso,
            ),
        )


def _fresh_trip(conn, trip_id: str):
    return conn.execute("SELECT * FROM trips WHERE trip_id = ?", (trip_id,)).fetchone()


def _get_router(conn, route_id: str):
    return conn.execute("SELECT * FROM routes WHERE id = ?", (route_id,)).fetchone()


def _pass_counts(conn, trip_id: str) -> dict[str, tuple[int, int]]:
    """(count, passengers) of active and boarded passes for a trip."""
    counts = {"active": (0, 0), "boarded": (0, 0)}
    rows = conn.execute(
        "SELECT status, COUNT(*) AS cnt, COALESCE(SUM(passengers), 0) AS pax "
        "FROM passes WHERE trip_id = ? AND status IN ('active', 'boarded') GROUP BY status",
        (trip_id,),
    ).fetchall()
    for row in rows:
        counts[row["status"]] = (int(row["cnt"]), int(row["pax"]))
    return counts


def _walkups(conn, trip_id: str) -> tuple[int, int]:
    row = conn.execute(
        "SELECT boardings, alightings FROM walkups WHERE trip_id = ?", (trip_id,)
    ).fetchone()
    if row is None:
        return 0, 0
    return int(row["boardings"]), int(row["alightings"])


def driver_trip_payload(
    conn, trip_row, now, geometry: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    """LiveTrip plus the driver-console expected/boarded counts (``DriverTrip``)."""
    trip = dict(trip_row)
    geo = geometry or load_geometry(conn, trip["route_id"])
    live = build_live_trip(conn, trip, now, geo)
    counts = _pass_counts(conn, trip["trip_id"])
    live["expected_boardings"] = counts["active"][0]
    live["expected_passengers"] = counts["active"][1]
    live["boarded_passengers"] = counts["boarded"][1]
    return live


def _summary(conn, trip_row, now) -> dict[str, Any]:
    """Manifest summary block (shared by manifest / walk-ups / crowding)."""
    trip = dict(trip_row)
    trip_id = trip["trip_id"]
    run_id = int(trip["run_id"])

    rows = conn.execute(
        "SELECT status, passengers, alighting_stop_id FROM passes "
        "WHERE trip_id = ? AND run_id = ? AND status IN ('active', 'boarded')",
        (trip_id, run_id),
    ).fetchall()
    expected_boardings = 0
    boarded_passengers = 0
    alight_counts: dict[str, int] = {}
    for row in rows:
        if row["status"] == "active":
            expected_boardings += int(row["passengers"])
        elif row["status"] == "boarded":
            boarded_passengers += int(row["passengers"])
        alight_counts[row["alighting_stop_id"]] = alight_counts.get(row["alighting_stop_id"], 0) + int(
            row["passengers"]
        )

    stop_rows = conn.execute(
        """
        SELECT rs.stop_id, s.name FROM route_stops rs JOIN stops s ON s.id = rs.stop_id
        WHERE rs.route_id = ? ORDER BY rs.ord
        """,
        (trip["route_id"],),
    ).fetchall()
    expected_alightings = [
        {"stop_id": row["stop_id"], "stop_name": row["name"], "passengers": alight_counts[row["stop_id"]]}
        for row in stop_rows
        if alight_counts.get(row["stop_id"], 0) > 0
    ]

    walkup_boardings, walkup_alightings = _walkups(conn, trip_id)
    onboard = max(0, boarded_passengers + walkup_boardings - walkup_alightings)
    capacity = int(trip["capacity"])
    occupancy = clamp(round_half_up(onboard / capacity * 100.0), 0, 100) if capacity > 0 else 0
    return {
        "expected_boardings": expected_boardings,
        "expected_alightings": expected_alightings,
        "boarded_passengers": boarded_passengers,
        "walkup_boardings": walkup_boardings,
        "walkup_alightings": walkup_alightings,
        "onboard": onboard,
        "capacity": capacity,
        "occupancy_percent": occupancy,
        "crowding": trip["crowding"],
    }


def _manifest(conn, trip_row, now) -> dict[str, Any]:
    """Full DriverManifest payload for a trip (re-read fresh after mutations)."""
    trip = dict(trip_row)
    trip_id = trip["trip_id"]
    geo = load_geometry(conn, trip["route_id"])
    route = geo["route"]
    operator = conn.execute(
        "SELECT name FROM operators WHERE id = ?", (route["operator_id"],)
    ).fetchone()
    live = build_live_trip(conn, trip, now, geo)

    pass_rows = conn.execute(
        PASS_SELECT
        + """
        WHERE p.trip_id = ? AND p.run_id = ? AND p.status IN ('active', 'boarded', 'completed')
        ORDER BY (SELECT rs.ord FROM route_stops rs
                  WHERE rs.route_id = p.route_id AND rs.stop_id = p.boarding_stop_id),
                 p.created_at, p.id
        """,
        (trip_id, int(trip["run_id"])),
    ).fetchall()

    walkup_boardings, walkup_alightings = _walkups(conn, trip_id)
    alerts = get_active_alerts(conn, now, route_or_trip=(trip["route_id"], trip_id))
    return {
        "trip": live,
        "route": {
            "id": route["id"],
            "code": route["code"],
            "name": route["name"],
            "kind": route["kind"],
            "color": route["color"],
            "operator_id": route["operator_id"],
            "operator_name": operator["name"] if operator else route["operator_id"],
            "stops": [
                {
                    "stop_id": s["stop_id"],
                    "name": s["name"],
                    "area": s["area"],
                    "lat": s["lat"],
                    "lng": s["lng"],
                    "order": int(s["ord"]),
                }
                for s in geo["stops"]
            ],
        },
        "passes": [serialize_pass(r) for r in pass_rows],
        "walkups": {"boardings": walkup_boardings, "alightings": walkup_alightings},
        "summary": _summary(conn, trip_row, now),
        "alerts": alerts,
    }


# --------------------------------------------------------------------------- #
# Trips + manifest
# --------------------------------------------------------------------------- #
@router.get("/trips")
def list_driver_trips(ctx: dict = Depends(require_driver), conn: sqlite3.Connection = Depends(get_db)):
    driver_id = ctx["driver"]["id"]
    now = utcnow()
    rows = conn.execute(
        """
        SELECT t.* FROM trips t JOIN routes r ON r.id = t.route_id
        WHERE t.driver_id = ? AND t.retired_at IS NULL
        ORDER BY CASE t.status WHEN 'running' THEN 0 WHEN 'suspended' THEN 1
                               WHEN 'scheduled' THEN 2 ELSE 3 END,
                 r.sort_order, t.sort_order, t.trip_id
        """,
        (driver_id,),
    ).fetchall()
    geometry_cache: dict[str, dict[str, Any]] = {}
    trips = []
    for row in rows:
        geo = geometry_cache.get(row["route_id"])
        if geo is None:
            geo = load_geometry(conn, row["route_id"])
            geometry_cache[row["route_id"]] = geo
        trips.append(driver_trip_payload(conn, row, now, geo))
    return {"trips": trips}


@router.get("/trips/{trip_id}/manifest")
def get_manifest(
    trip_id: str, ctx: dict = Depends(require_driver), conn: sqlite3.Connection = Depends(get_db)
):
    trip = _require_trip(conn, trip_id, ctx["driver"]["id"])
    return _manifest(conn, trip, utcnow())


# --------------------------------------------------------------------------- #
# Run lifecycle
# --------------------------------------------------------------------------- #
@router.post("/trips/{trip_id}/start")
def start_trip(
    trip_id: str, ctx: dict = Depends(require_driver), conn: sqlite3.Connection = Depends(get_db)
):
    driver_id = ctx["driver"]["id"]
    trip = _require_trip(conn, trip_id, driver_id)
    if trip["status"] == "running":
        raise ApiError(409, "ALREADY_RUNNING", "This trip is already running.")
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        current = _fresh_trip(conn, trip_id)
        if current is None or current["driver_id"] != driver_id:
            raise ApiError(403, "NOT_YOUR_TRIP", "This trip isn't assigned to you.")
        if current["status"] == "running":
            raise ApiError(409, "ALREADY_RUNNING", "This trip is already running.")
        new_run = int(current["run_id"]) + 1
        # Close out the previous run's passes.
        _expire_and_refund_unboarded(conn, trip_id, now_iso)
        conn.execute(
            "UPDATE passes SET status = 'completed', completed_at = ? WHERE trip_id = ? AND status = 'boarded'",
            (now_iso, trip_id),
        )
        conn.execute(
            "UPDATE trips SET status = 'running', started_at = ?, frozen_progress = 0, "
            "crowding = 'seats', run_id = ? WHERE trip_id = ?",
            (now_iso, new_run, trip_id),
        )
        conn.execute(
            "INSERT INTO walkups(trip_id, boardings, alightings) VALUES (?, 0, 0) "
            "ON CONFLICT(trip_id) DO UPDATE SET boardings = 0, alightings = 0",
            (trip_id,),
        )
    return {"trip": driver_trip_payload(conn, _fresh_trip(conn, trip_id), now)}


@router.post("/trips/{trip_id}/end")
def end_trip(
    trip_id: str, ctx: dict = Depends(require_driver), conn: sqlite3.Connection = Depends(get_db)
):
    driver_id = ctx["driver"]["id"]
    trip = _require_trip(conn, trip_id, driver_id)
    if trip["status"] not in ("running", "suspended"):
        raise ApiError(409, "TRIP_NOT_RUNNING", "This trip isn't running, so there's nothing to end.")
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        current = _fresh_trip(conn, trip_id)
        if current is None or current["driver_id"] != driver_id:
            raise ApiError(403, "NOT_YOUR_TRIP", "This trip isn't assigned to you.")
        if current["status"] not in ("running", "suspended"):
            raise ApiError(409, "TRIP_NOT_RUNNING", "This trip isn't running, so there's nothing to end.")
        route = _get_router(conn, current["route_id"])
        progress = trip_progress(dict(current), route["sim_duration_seconds"], now)
        conn.execute(
            "UPDATE trips SET status = 'completed', frozen_progress = ? WHERE trip_id = ?",
            (progress, trip_id),
        )
        _expire_and_refund_unboarded(conn, trip_id, now_iso)
        conn.execute(
            "UPDATE passes SET status = 'completed', completed_at = ? WHERE trip_id = ? AND status = 'boarded'",
            (now_iso, trip_id),
        )
        conn.execute("UPDATE walkups SET boardings = 0, alightings = 0 WHERE trip_id = ?", (trip_id,))
    return {"trip": driver_trip_payload(conn, _fresh_trip(conn, trip_id), now)}


@router.post("/trips/{trip_id}/resume")
def resume_trip(
    trip_id: str, ctx: dict = Depends(require_driver), conn: sqlite3.Connection = Depends(get_db)
):
    driver_id = ctx["driver"]["id"]
    trip = _require_trip(conn, trip_id, driver_id)
    if trip["status"] != "suspended":
        raise ApiError(409, "TRIP_NOT_SUSPENDED", "This trip isn't suspended, so there's nothing to resume.")
    now = utcnow()
    with write_tx(conn):
        current = _fresh_trip(conn, trip_id)
        if current is None or current["driver_id"] != driver_id:
            raise ApiError(403, "NOT_YOUR_TRIP", "This trip isn't assigned to you.")
        if current["status"] != "suspended":
            raise ApiError(409, "TRIP_NOT_SUSPENDED", "This trip isn't suspended, so there's nothing to resume.")
        route = _get_router(conn, current["route_id"])
        frozen = float(current["frozen_progress"] or 0.0)
        # Continue from the frozen progress: pretend the run started `frozen` laps ago.
        started_at = now - timedelta(seconds=frozen * route["sim_duration_seconds"])
        conn.execute(
            "UPDATE trips SET status = 'running', started_at = ?, frozen_progress = ? WHERE trip_id = ?",
            (iso(started_at), frozen, trip_id),
        )
    return {"trip": build_live_trip(conn, _fresh_trip(conn, trip_id), now)}


# --------------------------------------------------------------------------- #
# Boarding / alighting passes
# --------------------------------------------------------------------------- #
@router.post("/trips/{trip_id}/passes/{pass_id}/board")
def board_pass(
    trip_id: str,
    pass_id: str,
    ctx: dict = Depends(require_driver),
    conn: sqlite3.Connection = Depends(get_db),
):
    _require_trip(conn, trip_id, ctx["driver"]["id"])
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        pass_row = get_pass_row(conn, pass_id)
        if pass_row is None or pass_row["trip_id"] != trip_id:
            raise ApiError(404, "PASS_NOT_FOUND", "We couldn't find that pass on this trip.")
        if pass_row["status"] != "active":
            raise ApiError(
                409,
                "PASS_NOT_BOARDABLE",
                f"This pass can't be boarded right now (it is {pass_row['status']}).",
            )
        conn.execute(
            "UPDATE passes SET status = 'boarded', boarded_at = ? WHERE id = ?", (now_iso, pass_id)
        )
        route = _get_router(conn, pass_row["route_id"])
        # Analytics: pass passengers count as boarded today.
        conn.execute(
            "INSERT INTO boarding_log(id, operator_id, route_id, trip_id, source, passengers, created_at) "
            "VALUES (?, ?, ?, ?, 'pass', ?, ?)",
            (new_id("bl"), route["operator_id"], pass_row["route_id"], trip_id,
             int(pass_row["passengers"]), now_iso),
        )
    updated = get_pass_row(conn, pass_id)
    trip_row = _fresh_trip(conn, trip_id)
    return {"pass": serialize_pass(updated), "manifest": _manifest(conn, trip_row, now)}


@router.post("/trips/{trip_id}/passes/{pass_id}/alight")
def alight_pass(
    trip_id: str,
    pass_id: str,
    ctx: dict = Depends(require_driver),
    conn: sqlite3.Connection = Depends(get_db),
):
    _require_trip(conn, trip_id, ctx["driver"]["id"])
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        pass_row = get_pass_row(conn, pass_id)
        if pass_row is None or pass_row["trip_id"] != trip_id:
            raise ApiError(404, "PASS_NOT_FOUND", "We couldn't find that pass on this trip.")
        if pass_row["status"] != "boarded":
            raise ApiError(
                409,
                "PASS_NOT_ONBOARD",
                "This pass isn't on board right now, so it can't be alighted.",
            )
        conn.execute(
            "UPDATE passes SET status = 'completed', completed_at = ? WHERE id = ?", (now_iso, pass_id)
        )
    updated = get_pass_row(conn, pass_id)
    trip_row = _fresh_trip(conn, trip_id)
    return {"pass": serialize_pass(updated), "manifest": _manifest(conn, trip_row, now)}


# --------------------------------------------------------------------------- #
# Walk-ups, crowding, incidents
# --------------------------------------------------------------------------- #
@router.post("/trips/{trip_id}/walkups")
def add_walkups(
    trip_id: str,
    body: WalkupBody,
    ctx: dict = Depends(require_driver),
    conn: sqlite3.Connection = Depends(get_db),
):
    driver_id = ctx["driver"]["id"]
    trip = _require_trip(conn, trip_id, driver_id)
    walkup_type = body.type
    if walkup_type not in ("board", "alight"):
        raise ApiError(400, "VALIDATION", "type must be 'board' or 'alight'.")
    count = body.count
    if not is_int(count) or count < 1 or count > 10:
        raise ApiError(400, "VALIDATION", "count must be a whole number between 1 and 10.")
    if trip["status"] != "running":
        raise ApiError(409, "TRIP_NOT_RUNNING", "Walk-ups can only be counted while the trip is running.")
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        current = _fresh_trip(conn, trip_id)
        if current is None or current["driver_id"] != driver_id:
            raise ApiError(403, "NOT_YOUR_TRIP", "This trip isn't assigned to you.")
        if current["status"] != "running":
            raise ApiError(409, "TRIP_NOT_RUNNING", "Walk-ups can only be counted while the trip is running.")
        boardings, alightings = _walkups(conn, trip_id)
        if walkup_type == "board":
            boardings += count
            route = _get_router(conn, current["route_id"])
            conn.execute(
                "INSERT INTO boarding_log(id, operator_id, route_id, trip_id, source, passengers, created_at) "
                "VALUES (?, ?, ?, ?, 'walkup', ?, ?)",
                (new_id("bl"), route["operator_id"], current["route_id"], trip_id, count, now_iso),
            )
        else:
            counts = _pass_counts(conn, trip_id)
            onboard = max(0, counts["boarded"][1] + boardings - alightings)
            if count > onboard:
                raise ApiError(
                    409,
                    "NOT_ENOUGH_ONBOARD",
                    f"Only {onboard} people are estimated on board, so you can't alight {count}.",
                )
            alightings += count
        conn.execute(
            "INSERT INTO walkups(trip_id, boardings, alightings) VALUES (?, ?, ?) "
            "ON CONFLICT(trip_id) DO UPDATE SET boardings = excluded.boardings, alightings = excluded.alightings",
            (trip_id, boardings, alightings),
        )
    trip_row = _fresh_trip(conn, trip_id)
    return {
        "walkups": {"boardings": boardings, "alightings": alightings},
        "summary": _summary(conn, trip_row, now),
        "trip": build_live_trip(conn, trip_row, now),
    }


@router.post("/trips/{trip_id}/crowding")
def set_crowding(
    trip_id: str,
    body: CrowdingBody,
    ctx: dict = Depends(require_driver),
    conn: sqlite3.Connection = Depends(get_db),
):
    driver_id = ctx["driver"]["id"]
    trip = _require_trip(conn, trip_id, driver_id)
    crowding = body.crowding
    if crowding not in CROWDING_VALUES:
        raise ApiError(400, "VALIDATION", "crowding must be one of 'seats', 'standing' or 'full'.")
    if trip["status"] not in ("running", "suspended"):
        raise ApiError(409, "TRIP_NOT_RUNNING", "Crowding can only be updated while the trip is active.")
    with write_tx(conn):
        current = _fresh_trip(conn, trip_id)
        if current is None or current["driver_id"] != driver_id:
            raise ApiError(403, "NOT_YOUR_TRIP", "This trip isn't assigned to you.")
        if current["status"] not in ("running", "suspended"):
            raise ApiError(409, "TRIP_NOT_RUNNING", "Crowding can only be updated while the trip is active.")
        conn.execute("UPDATE trips SET crowding = ? WHERE trip_id = ?", (crowding, trip_id))
    now = utcnow()
    trip_row = _fresh_trip(conn, trip_id)
    return {"trip": build_live_trip(conn, trip_row, now), "summary": _summary(conn, trip_row, now)}


@router.post("/trips/{trip_id}/incidents", status_code=201)
def report_incident(
    trip_id: str,
    body: IncidentBody,
    response: Response,
    ctx: dict = Depends(require_driver),
    conn: sqlite3.Connection = Depends(get_db),
):
    driver_id = ctx["driver"]["id"]
    trip = _require_trip(conn, trip_id, driver_id)
    incident_type = body.type
    if incident_type not in INCIDENT_TYPES:
        raise ApiError(400, "VALIDATION", "type must be one of breakdown, accident, delay or diversion.")
    message = require_str(body.message, "message", 3, 240)
    route = _get_router(conn, trip["route_id"])

    title: Optional[str] = None
    if body.title is not None:
        if not isinstance(body.title, str):
            raise ApiError(400, "VALIDATION", "title must be text.")
        if body.title.strip():
            title = require_str(body.title, "title", 1, 100)
    if not title:
        title = f"{INCIDENT_TITLES[incident_type]} on {route['code']}"

    if trip["status"] not in ("running", "suspended"):
        raise ApiError(409, "TRIP_NOT_RUNNING", "Incidents can only be reported while the trip is active.")

    now = utcnow()
    now_iso = iso(now)
    expires_iso = iso(now + timedelta(hours=2))
    severity = INCIDENT_SEVERITY[incident_type]
    with write_tx(conn):
        current = _fresh_trip(conn, trip_id)
        if current is None or current["driver_id"] != driver_id:
            raise ApiError(403, "NOT_YOUR_TRIP", "This trip isn't assigned to you.")
        if current["status"] not in ("running", "suspended"):
            raise ApiError(409, "TRIP_NOT_RUNNING", "Incidents can only be reported while the trip is active.")
        if incident_type in SUSPENDING_INCIDENTS and current["status"] == "running":
            frozen = trip_progress(dict(current), route["sim_duration_seconds"], now)
            conn.execute(
                "UPDATE trips SET status = 'suspended', frozen_progress = ? WHERE trip_id = ?",
                (frozen, trip_id),
            )
        alert_id = next_alert_id(conn)
        conn.execute(
            """
            INSERT INTO alerts(id, operator_id, route_id, trip_id, type, severity, title, message,
                source, created_at, expires_at, active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'driver', ?, ?, 1)
            """,
            (alert_id, route["operator_id"], trip["route_id"], trip_id, incident_type,
             severity, title, message, now_iso, expires_iso),
        )
    alert_row = get_alert_row(conn, alert_id)
    trip_row = _fresh_trip(conn, trip_id)
    response.status_code = 201
    return {"alert": alert_dict(alert_row, now), "trip": build_live_trip(conn, trip_row, now)}
