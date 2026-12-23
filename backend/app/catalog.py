"""Read models for operators, routes and live trips (public + operator APIs).

Public visibility rule: an operator is visible only when ``operators.status = 'active'``
AND its province's region is ``live``.
"""
from __future__ import annotations

from typing import Any, Optional

from .shapes import serialize_operator  # re-exported for callers/tests
from .sim import (
    build_live_trip,
    eta_to_stop,
    get_active_alerts,
    load_geometry,
    trip_progress,
)

__all__ = [
    "serialize_operator",
    "visible_operator_rows",
    "visible_operator_row",
    "operator_available",
    "route_summary",
    "route_detail",
    "live_trips",
]


# --------------------------------------------------------------------------- #
# Visibility helpers
# --------------------------------------------------------------------------- #
def visible_operator_rows(conn, operator_id: Optional[str] = None) -> list:
    """Active operators whose province region is live (public reads only)."""
    sql = (
        "SELECT o.* FROM operators o JOIN regions rg ON rg.name = o.province "
        "WHERE o.status = 'active' AND rg.status = 'live'"
    )
    params: list[Any] = []
    if operator_id is not None:
        sql += " AND o.id = ?"
        params.append(operator_id)
    sql += " ORDER BY o.sort_order, o.id"
    return conn.execute(sql, params).fetchall()


def visible_operator_row(conn, operator_id: str):
    rows = visible_operator_rows(conn, operator_id)
    return rows[0] if rows else None


def operator_available(conn, operator_id: str) -> bool:
    """True when the operator is active and its province is a live region."""
    row = conn.execute(
        "SELECT o.status AS operator_status, rg.status AS region_status "
        "FROM operators o LEFT JOIN regions rg ON rg.name = o.province WHERE o.id = ?",
        (operator_id,),
    ).fetchone()
    return bool(
        row is not None and row["operator_status"] == "active" and row["region_status"] == "live"
    )


def _operator_for(conn, operator_id: str):
    return conn.execute("SELECT * FROM operators WHERE id = ?", (operator_id,)).fetchone()


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
def _running_trips(conn, route_id: str, sim_duration: float, now):
    rows = conn.execute(
        "SELECT * FROM trips WHERE route_id = ? AND status = 'running' ORDER BY sort_order, trip_id",
        (route_id,),
    ).fetchall()
    return rows, [trip_progress(dict(r), sim_duration, now) for r in rows]


def route_summary(conn, route_row, now, alert_count: Optional[int] = None) -> dict[str, Any]:
    """``RouteSummary`` per docs/API.md section 1 (unchanged shape in v0.2)."""
    route = dict(route_row)
    geo = load_geometry(conn, route["id"])
    stops = geo["stops"]
    sim_duration = route["sim_duration_seconds"]
    trip_rows, progresses = _running_trips(conn, route["id"], sim_duration, now)
    origin = stops[0]
    destination = stops[-1]
    operator = _operator_for(conn, route["operator_id"])

    next_departure = eta_to_stop(progresses, origin["frac"], sim_duration, minimum=0)
    crowding: Optional[str] = None
    if trip_rows:
        # The next/nearest bus at the origin = the trip closest to its next origin arrival.
        nearest_index = min(
            range(len(trip_rows)), key=lambda i: (origin["frac"] - progresses[i]) % 1.0
        )
        crowding = trip_rows[nearest_index]["crowding"]

    if alert_count is None:
        alert_count = len(get_active_alerts(conn, now, route_id=route["id"], visible_only=True))

    return {
        "id": route["id"],
        "code": route["code"],
        "name": route["name"],
        "kind": route["kind"],
        "operator_id": route["operator_id"],
        "operator_name": operator["name"] if operator else route["operator_id"],
        "operator_color": operator["color"] if operator else "#0E6B4F",
        "origin": origin["name"],
        "destination": destination["name"],
        "via": [s["name"] for s in stops[1:-1]],
        "fare_credits": int(route["fare_credits"]),
        "color": route["color"],
        "frequency_minutes": route["frequency_minutes"],
        "headway_text": route["headway_text"],
        "operates": route["operates"],
        "duration_minutes": int(route["duration_minutes"]),
        "live_buses": len(progresses),
        "next_departure_minutes": next_departure,
        "crowding": crowding,
        "alert_count": int(alert_count),
        "booking_enabled": bool(route["booking_enabled"]),
        "booking_note": route["booking_note"],
    }


def route_detail(conn, route_row, now) -> dict[str, Any]:
    """``RouteDetail`` = RouteSummary + schedule, stops, path, live trips and alerts."""
    route = dict(route_row)
    geo = load_geometry(conn, route["id"])
    stops = geo["stops"]
    sim_duration = route["sim_duration_seconds"]
    _trip_rows, progresses = _running_trips(conn, route["id"], sim_duration, now)
    summary = route_summary(conn, route, now)

    stop_payload = []
    for stop in stops:
        eta = eta_to_stop(progresses, stop["frac"], sim_duration, minimum=0)
        stop_payload.append(
            {
                "stop_id": stop["stop_id"],
                "name": stop["name"],
                "area": stop["area"],
                "lat": stop["lat"],
                "lng": stop["lng"],
                "order": int(stop["ord"]),
                "minutes_from_origin": int(stop["minutes_from_origin"]),
                "eta_minutes": eta,
            }
        )

    live_rows = conn.execute(
        "SELECT * FROM trips WHERE route_id = ? AND status IN ('running', 'suspended') "
        "ORDER BY CASE status WHEN 'running' THEN 0 ELSE 1 END, sort_order, trip_id",
        (route["id"],),
    ).fetchall()
    live_trip_payloads = [build_live_trip(conn, row, now, geo) for row in live_rows]
    alerts = get_active_alerts(conn, now, route_id=route["id"], visible_only=True)

    return {
        **summary,
        "description": route["description"],
        "first_bus": route["first_bus"],
        "last_bus": route["last_bus"],
        "days": route["days"],
        "stops": stop_payload,
        "path": geo["path"],
        "live_trips": live_trip_payloads,
        "alerts": alerts,
    }


def live_trips(conn, now) -> list[dict[str, Any]]:
    """Running/suspended trips of visible operators (active + live region)."""
    rows = conn.execute(
        """
        SELECT t.* FROM trips t
        JOIN routes r ON r.id = t.route_id
        JOIN operators o ON o.id = r.operator_id
        JOIN regions rg ON rg.name = o.province
        WHERE t.status IN ('running', 'suspended')
          AND o.status = 'active' AND rg.status = 'live'
          AND r.archived_at IS NULL AND t.retired_at IS NULL
        ORDER BY r.sort_order, t.sort_order, t.trip_id
        """
    ).fetchall()
    geometry_cache: dict[str, dict[str, Any]] = {}
    result = []
    for row in rows:
        geo = geometry_cache.get(row["route_id"])
        if geo is None:
            geo = load_geometry(conn, row["route_id"])
            geometry_cache[row["route_id"]] = geo
        result.append(build_live_trip(conn, row, now, geo))
    return result
