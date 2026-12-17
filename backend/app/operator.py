"""Operator dashboard endpoints (no auth - open by design for the pilot demo)."""
from __future__ import annotations

import sqlite3
from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query

from .catalog import serialize_operator
from .core import (
    ApiError,
    is_int,
    iso,
    require_str,
    sast_day_bounds,
    sast_hour,
    utcnow,
)
from .db import get_db, write_tx
from .schemas import OperatorAlertBody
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


def _require_operator(conn, operator_id: Optional[str]):
    if not isinstance(operator_id, str) or not operator_id.strip():
        raise ApiError(404, "OPERATOR_NOT_FOUND", "operator_id is required.")
    row = conn.execute(
        "SELECT * FROM operators WHERE id = ?", (operator_id.strip(),)
    ).fetchone()
    if row is None:
        raise ApiError(404, "OPERATOR_NOT_FOUND", "We couldn't find that operator.")
    return row


def _recent_activity(
    conn, operator_id: str, now_iso: str, day_start: str, day_end: str
) -> list[dict[str, Any]]:
    """Newest-first feed derived from passes, top-ups, alerts and boardings (max 8)."""
    candidates: list[dict[str, Any]] = []

    pass_rows = conn.execute(
        """
        SELECT p.id, p.reference, p.passengers, p.created_at, r.code AS route_code
        FROM passes p JOIN routes r ON r.id = p.route_id
        WHERE r.operator_id = ? AND p.status != 'cancelled'
          AND p.created_at >= ? AND p.created_at < ? AND p.created_at <= ?
        ORDER BY p.created_at DESC LIMIT 20
        """,
        (operator_id, day_start, day_end, now_iso),
    ).fetchall()
    for row in pass_rows:
        candidates.append({
            "id": row["id"],
            "kind": "pass",
            "text": f"Pass {row['reference']} sold · {row['route_code']} · {row['passengers']} pax",
            "at": row["created_at"],
        })

    # Only the newest few top-ups: seeded group bookings create many small top-ups and
    # would otherwise crowd out passes, boardings and alerts in the feed.
    topup_rows = conn.execute(
        """
        SELECT id, amount_credits, created_at FROM transactions
        WHERE type = 'topup' AND created_at >= ? AND created_at < ? AND created_at <= ?
          AND (operator_id = ? OR operator_id IS NULL)
        ORDER BY created_at DESC LIMIT 3
        """,
        (day_start, day_end, now_iso, operator_id),
    ).fetchall()
    for row in topup_rows:
        candidates.append({
            "id": row["id"],
            "kind": "topup",
            "text": f"Top-up of {row['amount_credits']} credits (demo)",
            "at": row["created_at"],
        })

    alert_rows = conn.execute(
        "SELECT id, title, created_at FROM alerts WHERE operator_id = ? "
        "AND created_at <= ? ORDER BY created_at DESC LIMIT 10",
        (operator_id, now_iso),
    ).fetchall()
    for row in alert_rows:
        candidates.append({
            "id": row["id"],
            "kind": "alert",
            "text": f"Alert · {row['title']}",
            "at": row["created_at"],
        })

    board_rows = conn.execute(
        """
        SELECT b.id, b.passengers, b.source, b.created_at, r.code AS route_code
        FROM boarding_log b JOIN routes r ON r.id = b.route_id
        WHERE b.operator_id = ? AND b.created_at >= ? AND b.created_at < ? AND b.created_at <= ?
        ORDER BY b.created_at DESC LIMIT 40
        """,
        (operator_id, day_start, day_end, now_iso),
    ).fetchall()
    for row in board_rows:
        if row["source"] == "walkup":
            text = f"{row['passengers']} walk-up boardings · {row['route_code']}"
        else:
            text = f"{row['passengers']} passengers boarded · {row['route_code']}"
        candidates.append({
            "id": row["id"],
            "kind": "board",
            "text": text,
            "at": row["created_at"],
        })

    candidates.sort(key=lambda item: (item["at"], item["id"]), reverse=True)
    return candidates[:8]


@router.get("/overview")
def get_overview(
    operator_id: Optional[str] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db),
):
    op = _require_operator(conn, operator_id)
    op_id = op["id"]
    now = utcnow()
    now_iso = iso(now)
    day_start, day_end = sast_day_bounds(now)

    route_rows = conn.execute(
        "SELECT * FROM routes WHERE operator_id = ? ORDER BY rowid", (op_id,)
    ).fetchall()
    route_ids = [row["id"] for row in route_rows]

    # ---- trips / fleet -------------------------------------------------
    trip_rows = conn.execute(
        """
        SELECT t.* FROM trips t JOIN routes r ON r.id = t.route_id
        WHERE r.operator_id = ?
        ORDER BY CASE t.status WHEN 'running' THEN 0 WHEN 'suspended' THEN 1
                               WHEN 'scheduled' THEN 2 ELSE 3 END,
                 r.rowid, t.trip_id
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
            "driver_name": row["driver_name"],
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

    # ---- today's analytics --------------------------------------------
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
        WHERE r.operator_id = ? AND p.status != 'cancelled'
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

    # Per-route today stats.
    board_by_route: dict[str, int] = {}
    for row in conn.execute(
        "SELECT route_id, COALESCE(SUM(passengers), 0) AS pax FROM boarding_log "
        "WHERE operator_id = ? AND created_at >= ? AND created_at < ? GROUP BY route_id",
        (op_id, day_start, day_end),
    ).fetchall():
        board_by_route[row["route_id"]] = int(row["pax"])
    credits_by_route: dict[str, tuple[int, int]] = {}
    for row in conn.execute(
        """
        SELECT p.route_id, COUNT(*) AS cnt, COALESCE(SUM(p.total_credits), 0) AS credits
        FROM passes p JOIN routes r ON r.id = p.route_id
        WHERE r.operator_id = ? AND p.status != 'cancelled'
          AND p.created_at >= ? AND p.created_at < ?
        GROUP BY p.route_id
        """,
        (op_id, day_start, day_end),
    ).fetchall():
        credits_by_route[row["route_id"]] = (int(row["cnt"]), int(row["credits"]))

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
            "credits_today": credits_by_route.get(row["id"], (0, 0))[1],
            "on_time_percent": int(row["on_time_percent"]),
        })

    # Hourly boardings 05..22, zero-filled.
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
        "recent_activity": _recent_activity(conn, op_id, now_iso, day_start, day_end),
    }


@router.post("/alerts", status_code=201)
def create_alert(body: OperatorAlertBody, conn: sqlite3.Connection = Depends(get_db)):
    if not isinstance(body.operator_id, str) or not body.operator_id.strip():
        raise ApiError(400, "VALIDATION", "operator_id is required.")
    op = _require_operator(conn, body.operator_id)
    op_id = op["id"]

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
def resolve_alert(alert_id: str, conn: sqlite3.Connection = Depends(get_db)):
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        existing = get_alert_row(conn, alert_id)
        if existing is None:
            raise ApiError(404, "ALERT_NOT_FOUND", "We couldn't find that alert.")
        conn.execute(
            "UPDATE alerts SET active = 0, expires_at = ? WHERE id = ?", (now_iso, alert_id)
        )
    return {"alert": alert_dict(get_alert_row(conn, alert_id), now)}
