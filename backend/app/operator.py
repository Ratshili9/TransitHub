"""Operator dashboard endpoints (v0.2: bearer-token scoped to the token's operator).

Every endpoint derives the operator from the session - there is no operator_id
parameter or body field. Includes drivers management, trip assignment and rider
reports on top of the v0.1 overview / alerts.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query

from .auth import require_operator
from .core import (
    ApiError,
    is_int,
    iso,
    new_driver_code,
    new_id,
    require_str,
    sast_day_bounds,
    sast_hour,
    utcnow,
)
from .db import get_db, write_tx
from .driver import driver_trip_payload
from .reports_logic import (
    resolve_report_row,
    serialize_report,
    validate_resolution_note,
    validate_status_filter,
)
from .schemas import (
    AssignDriverBody,
    DriverCreateBody,
    DriverPatchBody,
    OperatorAlertBody,
    ResolveReportBody,
)
from .shapes import serialize_driver_public, serialize_operator
from .sim import (
    alert_dict,
    build_live_trip,
    get_active_alerts,
    get_alert_row,
    load_geometry,
    next_alert_id,
)

router = APIRouter(prefix="/api/operator", tags=["operator"])

ALERT_TYPES = ("breakdown", "accident", "delay", "diversion", "info")
ALERT_SEVERITY = {
    "breakdown": "critical",
    "accident": "critical",
    "delay": "warning",
    "diversion": "warning",
    "info": "info",
}
BOARDING_HOURS = list(range(5, 23))  # 05..22
DRIVER_STATUSES = ("active", "inactive")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _fleet_activity_rows(conn, op_id: str, now_iso: str, day_start: str, day_end: str):
    """Recent activity candidates: passes, top-ups, alerts and boardings (newest first)."""
    candidates: list[dict[str, Any]] = []

    pass_rows = conn.execute(
        """
        SELECT p.id, p.reference, p.passengers, p.created_at, r.code AS route_code
        FROM passes p JOIN routes r ON r.id = p.route_id
        WHERE r.operator_id = ? AND p.status NOT IN ('cancelled', 'expired')
          AND p.created_at >= ? AND p.created_at < ? AND p.created_at <= ?
        ORDER BY p.created_at DESC LIMIT 20
        """,
        (op_id, day_start, day_end, now_iso),
    ).fetchall()
    for row in pass_rows:
        candidates.append({
            "id": row["id"], "kind": "pass",
            "text": f"Pass {row['reference']} sold · {row['route_code']} · {row['passengers']} pax",
            "at": row["created_at"],
        })

    # Only the newest few top-ups: seeded group bookings create many small top-ups.
    topup_rows = conn.execute(
        """
        SELECT id, amount_credits, created_at FROM transactions
        WHERE type = 'topup' AND created_at >= ? AND created_at < ? AND created_at <= ?
          AND (operator_id = ? OR operator_id IS NULL)
        ORDER BY created_at DESC LIMIT 3
        """,
        (day_start, day_end, now_iso, op_id),
    ).fetchall()
    for row in topup_rows:
        candidates.append({
            "id": row["id"], "kind": "topup",
            "text": f"Top-up of {row['amount_credits']} credits (demo)",
            "at": row["created_at"],
        })

    alert_rows = conn.execute(
        "SELECT id, title, created_at FROM alerts WHERE operator_id = ? "
        "AND created_at <= ? ORDER BY created_at DESC LIMIT 10",
        (op_id, now_iso),
    ).fetchall()
    for row in alert_rows:
        candidates.append({
            "id": row["id"], "kind": "alert", "text": f"Alert · {row['title']}",
            "at": row["created_at"],
        })

    board_rows = conn.execute(
        """
        SELECT b.id, b.passengers, b.source, b.created_at, r.code AS route_code
        FROM boarding_log b JOIN routes r ON r.id = b.route_id
        WHERE b.operator_id = ? AND b.created_at >= ? AND b.created_at < ? AND b.created_at <= ?
        ORDER BY b.created_at DESC LIMIT 40
        """,
        (op_id, day_start, day_end, now_iso),
    ).fetchall()
    for row in board_rows:
        if row["source"] == "walkup":
            text = f"{row['passengers']} walk-up boardings · {row['route_code']}"
        else:
            text = f"{row['passengers']} passengers boarded · {row['route_code']}"
        candidates.append({
            "id": row["id"], "kind": "board", "text": text, "at": row["created_at"],
        })

    candidates.sort(key=lambda item: (item["at"], item["id"]), reverse=True)
    return candidates[:8]


def unique_driver_code(conn) -> str:
    for _ in range(100):
        code = new_driver_code()
        if conn.execute("SELECT 1 FROM drivers WHERE access_code = ?", (code,)).fetchone() is None:
            return code
    used = {r["access_code"] for r in conn.execute("SELECT access_code FROM drivers").fetchall()}
    for number in range(100000, 1000000):
        if str(number) not in used:
            return str(number)
    raise RuntimeError("No 6-digit driver codes left")


def _validate_languages(value: Any, *, allow_none: bool) -> list[str]:
    if value is None:
        if allow_none:
            return ["English"]
        raise ApiError(400, "VALIDATION", "languages must be a list of 1 to 5 languages.")
    if not isinstance(value, list) or not (1 <= len(value) <= 5):
        raise ApiError(400, "VALIDATION", "languages must be a list of 1 to 5 languages.")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ApiError(400, "VALIDATION", "Each language must be text between 2 and 20 characters.")
        text = item.strip()
        if len(text) < 2 or len(text) > 20:
            raise ApiError(400, "VALIDATION", "Each language must be text between 2 and 20 characters.")
        if text not in result:
            result.append(text)
    return result


def _validate_bio(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION", "bio must be text up to 160 characters.")
    text = value.strip()
    if len(text) > 160:
        raise ApiError(400, "VALIDATION", "bio must be at most 160 characters.")
    return text


def _validate_experience(value: Any) -> int:
    if not is_int(value) or value < 0 or value > 50:
        raise ApiError(400, "VALIDATION", "experience_years must be a whole number between 0 and 50.")
    return value


def _get_driver(conn, op_id: str, driver_id: str):
    row = conn.execute(
        "SELECT * FROM drivers WHERE id = ? AND operator_id = ?", (driver_id, op_id)
    ).fetchone()
    if row is None:
        raise ApiError(404, "DRIVER_NOT_FOUND", "We couldn't find that driver.")
    return row


def driver_admin_payload(conn, driver_row, now=None) -> dict[str, Any]:
    """``DriverAdmin``: public profile + operator/access code/status/assigned trips."""
    driver = dict(driver_row)
    trip_rows = conn.execute(
        """
        SELECT t.trip_id, t.bus_label, t.route_id, r.code AS route_code, r.name AS route_name
        FROM trips t JOIN routes r ON r.id = t.route_id
        WHERE t.driver_id = ? AND t.retired_at IS NULL
        ORDER BY r.sort_order, t.sort_order, t.trip_id
        """,
        (driver["id"],),
    ).fetchall()
    trips = [
        {
            "trip_id": r["trip_id"],
            "bus_label": r["bus_label"],
            "route_id": r["route_id"],
            "route_code": r["route_code"],
            "route_name": r["route_name"],
        }
        for r in trip_rows
    ]
    payload = serialize_driver_public(driver)
    payload.update({
        "operator_id": driver["operator_id"],
        "access_code": driver["access_code"],
        "status": driver["status"],
        "trip": trips[0] if trips else None,
        "trips": trips,
        "created_at": driver["created_at"],
    })
    return payload


def _get_own_trip(conn, op_id: str, trip_id: str):
    row = conn.execute(
        "SELECT t.* FROM trips t JOIN routes r ON r.id = t.route_id "
        "WHERE t.trip_id = ? AND r.operator_id = ?",
        (trip_id, op_id),
    ).fetchone()
    if row is None:
        raise ApiError(404, "TRIP_NOT_FOUND", "We couldn't find that trip.")
    if row["retired_at"]:
        raise ApiError(409, "BUS_RETIRED", "This bus is retired. Restore it in Fleet before assigning a driver.")
    return row


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
@router.get("/overview")
def get_overview(ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op = ctx["operator"]
    op_id = op["id"]
    now = utcnow()
    now_iso = iso(now)
    day_start, day_end = sast_day_bounds(now)

    route_rows = conn.execute(
        "SELECT * FROM routes WHERE operator_id = ? AND archived_at IS NULL ORDER BY sort_order, id",
        (op_id,),
    ).fetchall()
    trip_rows = conn.execute(
        """
        SELECT t.* FROM trips t JOIN routes r ON r.id = t.route_id
        WHERE r.operator_id = ? AND t.retired_at IS NULL
        ORDER BY CASE t.status WHEN 'running' THEN 0 WHEN 'suspended' THEN 1
                               WHEN 'scheduled' THEN 2 ELSE 3 END,
                 r.sort_order, t.sort_order, t.trip_id
        """,
        (op_id,),
    ).fetchall()
    geometry_cache: dict[str, dict[str, Any]] = {}
    fleet = []
    for row in trip_rows:
        geo = geometry_cache.get(row["route_id"])
        if geo is None:
            geo = load_geometry(conn, row["route_id"])
            geometry_cache[row["route_id"]] = geo
        live = build_live_trip(conn, row, now, geo)
        next_stop = live["next_stop"]
        fleet.append({
            "trip_id": row["trip_id"],
            "bus_id": row["bus_id"],
            "bus_label": row["bus_label"],
            "registration": row["registration"],
            "driver_name": live["driver_name"],
            "route_id": row["route_id"],
            "route_code": live["route_code"],
            "route_name": live["route_name"],
            "route_color": live["route_color"],
            "status": row["status"],
            "crowding": row["crowding"],
            "onboard": live["onboard"],
            "capacity": live["capacity"],
            "occupancy_percent": live["occupancy_percent"],
            "next_stop_name": next_stop["name"] if next_stop else None,
            "next_stop_eta_minutes": next_stop["eta_minutes"] if next_stop else None,
            "progress": live["progress"],
            "lat": live["lat"],
            "lng": live["lng"],
        })
    active_trip_count = sum(1 for row in trip_rows if row["status"] == "running")
    total_buses = len({row["bus_id"] for row in trip_rows})

    passengers_today = int(
        conn.execute(
            "SELECT COALESCE(SUM(passengers), 0) FROM boarding_log "
            "WHERE operator_id = ? AND created_at >= ? AND created_at < ?",
            (op_id, day_start, day_end),
        ).fetchone()[0]
    )
    sold_row = conn.execute(
        """
        SELECT COUNT(*) AS sold, COALESCE(SUM(p.total_credits), 0) AS credits
        FROM passes p JOIN routes r ON r.id = p.route_id
        WHERE r.operator_id = ? AND p.status NOT IN ('cancelled', 'expired')
          AND p.created_at >= ? AND p.created_at < ?
        """,
        (op_id, day_start, day_end),
    ).fetchone()
    passes_sold_today = int(sold_row["sold"])
    credits_redeemed_today = int(sold_row["credits"])
    topups_today_credits = int(
        conn.execute(
            """
            SELECT COALESCE(SUM(amount_credits), 0) FROM transactions
            WHERE type = 'topup' AND created_at >= ? AND created_at < ?
              AND (operator_id = ? OR operator_id IS NULL)
            """,
            (day_start, day_end, op_id),
        ).fetchone()[0]
    )

    board_by_route: dict[str, int] = {}
    for row in conn.execute(
        "SELECT route_id, COALESCE(SUM(passengers), 0) AS pax FROM boarding_log "
        "WHERE operator_id = ? AND created_at >= ? AND created_at < ? GROUP BY route_id",
        (op_id, day_start, day_end),
    ).fetchall():
        board_by_route[row["route_id"]] = int(row["pax"])
    credits_by_route: dict[str, int] = {}
    for row in conn.execute(
        """
        SELECT p.route_id, COALESCE(SUM(p.total_credits), 0) AS credits
        FROM passes p JOIN routes r ON r.id = p.route_id
        WHERE r.operator_id = ? AND p.status NOT IN ('cancelled', 'expired')
          AND p.created_at >= ? AND p.created_at < ?
        GROUP BY p.route_id
        """,
        (op_id, day_start, day_end),
    ).fetchall():
        credits_by_route[row["route_id"]] = int(row["credits"])

    alerts = get_active_alerts(conn, now, operator_id=op_id)

    routes_perf = []
    for row in route_rows:
        running = [t for t in trip_rows if t["route_id"] == row["id"] and t["status"] == "running"]
        routes_perf.append({
            "route_id": row["id"],
            "route_code": row["code"],
            "route_name": row["name"],
            "color": row["color"],
            "kind": row["kind"],
            "live_buses": len(running),
            "passengers_today": board_by_route.get(row["id"], 0),
            "credits_today": credits_by_route.get(row["id"], 0),
            "on_time_percent": int(row["on_time_percent"]),
        })

    hourly_counts = {hour: 0 for hour in BOARDING_HOURS}
    for row in conn.execute(
        "SELECT created_at, passengers FROM boarding_log "
        "WHERE operator_id = ? AND created_at >= ? AND created_at < ?",
        (op_id, day_start, day_end),
    ).fetchall():
        hour = sast_hour(row["created_at"])
        if hour in hourly_counts:
            hourly_counts[hour] += int(row["passengers"])
    hourly_boardings = [
        {"hour": f"{hour:02d}", "boardings": hourly_counts[hour]} for hour in BOARDING_HOURS
    ]

    return {
        "operator": serialize_operator(op),
        "generated_at": now_iso,
        "kpis": {
            "active_buses": active_trip_count,
            "total_buses": total_buses,
            "passengers_today": passengers_today,
            "passes_sold_today": passes_sold_today,
            "credits_redeemed_today": credits_redeemed_today,
            "topups_today_credits": topups_today_credits,
            "active_alerts": len(alerts),
            "on_time_percent": int(op["on_time_percent"]),
        },
        "routes": routes_perf,
        "fleet": fleet,
        "hourly_boardings": hourly_boardings,
        "alerts": alerts,
        "recent_activity": _fleet_activity_rows(conn, op_id, now_iso, day_start, day_end),
    }


# --------------------------------------------------------------------------- #
# Alerts (own operator only)
# --------------------------------------------------------------------------- #
@router.post("/alerts", status_code=201)
def create_alert(
    body: OperatorAlertBody,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    alert_type = body.type
    if alert_type not in ALERT_TYPES:
        raise ApiError(
            400, "VALIDATION", "type must be one of breakdown, accident, delay, diversion or info."
        )
    title = require_str(body.title, "title", 1, 100)
    message = require_str(body.message, "message", 3, 500)

    route_id: Optional[str] = None
    raw_route = body.route_id
    if raw_route is not None and not (isinstance(raw_route, str) and raw_route.strip() == ""):
        if not isinstance(raw_route, str):
            raise ApiError(400, "VALIDATION", "route_id must be a route id or null.")
        route_row = conn.execute(
            "SELECT * FROM routes WHERE id = ?", (raw_route.strip(),)
        ).fetchone()
        if route_row is None or route_row["operator_id"] != op_id:
            raise ApiError(400, "VALIDATION", "route_id doesn't belong to this operator.")
        if route_row["archived_at"]:
            raise ApiError(400, "VALIDATION", "This route is archived, so riders can't see alerts on it.")
        route_id = route_row["id"]

    expires_in = 60 if body.expires_in_minutes is None else body.expires_in_minutes
    if not is_int(expires_in) or expires_in < 5 or expires_in > 480:
        raise ApiError(400, "VALIDATION", "expires_in_minutes must be a whole number between 5 and 480.")

    now = utcnow()
    now_iso = iso(now)
    expires_iso = iso(now + timedelta(minutes=expires_in))
    severity = ALERT_SEVERITY[alert_type]

    with write_tx(conn):
        alert_id = next_alert_id(conn)
        conn.execute(
            """
            INSERT INTO alerts(id, operator_id, route_id, trip_id, type, severity, title, message,
                source, created_at, expires_at, active)
            VALUES (?, ?, ?, NULL, ?, ?, ?, ?, 'operator', ?, ?, 1)
            """,
            (alert_id, op_id, route_id, alert_type, severity, title, message, now_iso, expires_iso),
        )
    return {"alert": alert_dict(get_alert_row(conn, alert_id), now)}


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: str,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        existing = get_alert_row(conn, alert_id)
        if existing is None or existing["operator_id"] != op_id:
            raise ApiError(404, "ALERT_NOT_FOUND", "We couldn't find that alert.")
        conn.execute(
            "UPDATE alerts SET active = 0, expires_at = ? WHERE id = ?", (now_iso, alert_id)
        )
    return {"alert": alert_dict(get_alert_row(conn, alert_id), now)}


# --------------------------------------------------------------------------- #
# Drivers (own operator)
# --------------------------------------------------------------------------- #
@router.get("/drivers")
def list_drivers(ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    rows = conn.execute(
        "SELECT * FROM drivers WHERE operator_id = ? ORDER BY sort_order, id", (op_id,)
    ).fetchall()
    return {"drivers": [driver_admin_payload(conn, r) for r in rows]}


@router.post("/drivers", status_code=201)
def create_driver(
    body: DriverCreateBody,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    name = require_str(body.name, "name", 2, 60)
    experience_years = _validate_experience(body.experience_years)
    bio = _validate_bio(body.bio)
    languages = _validate_languages(body.languages, allow_none=True)

    trip_id: Optional[str] = None
    raw_trip = body.trip_id
    if raw_trip is not None and not (isinstance(raw_trip, str) and raw_trip.strip() == ""):
        if not isinstance(raw_trip, str):
            raise ApiError(400, "VALIDATION", "trip_id must be a trip id or null.")
        trip_id = raw_trip.strip()

    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        if trip_id is not None:
            _get_own_trip(conn, op_id, trip_id)
        driver_id = new_id("drv", 8)
        access_code = unique_driver_code(conn)
        max_sort = conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) AS m FROM drivers WHERE operator_id = ?", (op_id,)
        ).fetchone()["m"]
        conn.execute(
            """
            INSERT INTO drivers(id, operator_id, name, experience_years, rating, bio,
                languages_json, access_code, status, created_at, sort_order)
            VALUES (?, ?, ?, ?, 4.8, ?, ?, ?, 'active', ?, ?)
            """,
            (driver_id, op_id, name, experience_years, bio,
             json.dumps(languages), access_code, now_iso, int(max_sort) + 1),
        )
        if trip_id is not None:
            conn.execute("UPDATE trips SET driver_id = ? WHERE trip_id = ?", (driver_id, trip_id))
    driver_row = _get_driver(conn, op_id, driver_id)
    return {"driver": driver_admin_payload(conn, driver_row)}


@router.patch("/drivers/{driver_id}")
def update_driver(
    driver_id: str,
    body: DriverPatchBody,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    driver = _get_driver(conn, op_id, driver_id)
    provided = body.model_fields_set
    updates: dict[str, Any] = {}
    if "name" in provided:
        updates["name"] = require_str(body.name, "name", 2, 60)
    if "experience_years" in provided:
        updates["experience_years"] = _validate_experience(body.experience_years)
    if "bio" in provided:
        updates["bio"] = _validate_bio(body.bio)
    if "languages" in provided:
        updates["languages_json"] = json.dumps(_validate_languages(body.languages, allow_none=False))
    deactivate = False
    if "status" in provided:
        status = body.status
        if status not in DRIVER_STATUSES:
            raise ApiError(400, "VALIDATION", "status must be 'active' or 'inactive'.")
        updates["status"] = status
        deactivate = status == "inactive"

    with write_tx(conn):
        if updates:
            columns = ", ".join(f"{column} = ?" for column in updates)
            conn.execute(
                f"UPDATE drivers SET {columns} WHERE id = ? AND operator_id = ?",
                [*updates.values(), driver_id, op_id],
            )
        if deactivate:
            # Deactivating a driver unassigns all their trips and kills their sessions.
            conn.execute("UPDATE trips SET driver_id = NULL WHERE driver_id = ?", (driver_id,))
            conn.execute(
                "DELETE FROM sessions WHERE role = 'driver' AND subject_id = ?", (driver_id,)
            )
    return {"driver": driver_admin_payload(conn, _get_driver(conn, op_id, driver_id))}


@router.post("/drivers/{driver_id}/rotate-code")
def rotate_driver_code(
    driver_id: str,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    _get_driver(conn, op_id, driver_id)
    with write_tx(conn):
        new_code = unique_driver_code(conn)
        conn.execute("UPDATE drivers SET access_code = ? WHERE id = ?", (new_code, driver_id))
        conn.execute(
            "DELETE FROM sessions WHERE role = 'driver' AND subject_id = ?", (driver_id,)
        )
    return {"driver": driver_admin_payload(conn, _get_driver(conn, op_id, driver_id))}


@router.post("/trips/{trip_id}/assign-driver")
def assign_driver(
    trip_id: str,
    body: AssignDriverBody,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    _get_own_trip(conn, op_id, trip_id)
    raw_driver = body.driver_id
    driver_id: Optional[str] = None
    if raw_driver is not None and not (isinstance(raw_driver, str) and raw_driver.strip() == ""):
        if not isinstance(raw_driver, str):
            raise ApiError(400, "VALIDATION", "driver_id must be a driver id or null.")
        driver_id = raw_driver.strip()
    if driver_id is not None:
        driver = _get_driver(conn, op_id, driver_id)
        if driver["status"] != "active":
            raise ApiError(400, "VALIDATION", "This driver is inactive. Activate them before assigning a trip.")
    now = utcnow()
    with write_tx(conn):
        conn.execute("UPDATE trips SET driver_id = ? WHERE trip_id = ?", (driver_id, trip_id))
    fresh_trip = conn.execute("SELECT * FROM trips WHERE trip_id = ?", (trip_id,)).fetchone()
    driver_row = (
        conn.execute("SELECT * FROM drivers WHERE id = ?", (driver_id,)).fetchone()
        if driver_id is not None
        else None
    )
    return {
        "trip": driver_trip_payload(conn, fresh_trip, now),
        "driver": driver_admin_payload(conn, driver_row) if driver_row is not None else None,
    }


# --------------------------------------------------------------------------- #
# Rider reports (own operator only)
# --------------------------------------------------------------------------- #
@router.get("/reports")
def list_reports(
    status: Optional[str] = Query(default=None),
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    status_filter = validate_status_filter(status)
    sql = "SELECT * FROM reports WHERE operator_id = ?"
    params: list[Any] = [op_id]
    if status_filter != "all":
        sql += " AND status = ?"
        params.append(status_filter)
    sql += " ORDER BY created_at DESC, id DESC"
    rows = conn.execute(sql, params).fetchall()
    return {"reports": [serialize_report(r) for r in rows]}


@router.post("/reports/{report_id}/resolve")
def resolve_report(
    report_id: str,
    body: ResolveReportBody,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    note = validate_resolution_note(body.note)
    now = utcnow()
    with write_tx(conn):
        report = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if report is None or report["operator_id"] != op_id:
            raise ApiError(404, "REPORT_NOT_FOUND", "We couldn't find that report.")
        if report["status"] == "resolved":
            raise ApiError(409, "ALREADY_RESOLVED", "This report has already been resolved.")
        updated = resolve_report_row(conn, report, note, now)
    return {"report": serialize_report(updated)}
