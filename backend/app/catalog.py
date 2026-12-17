"""Read models for operators, routes and live trips (shared by public + operator APIs)."""
from __future__ import annotations

from typing import Any, Optional

from .sim import (
    build_live_trip,
    eta_to_stop,
    get_active_alerts,
    load_geometry,
    trip_progress,
)


def serialize_operator(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "short_name": row["short_name"],
        "tagline": row["tagline"],
        "color": row["color"],
        "kind": row["kind"],
        "description": row["description"],
        "operating_area": row["operating_area"],
    }


def _running_trips(conn, route_id: str, sim_duration: float, now):
    rows = conn.execute(
        "SELECT * FROM trips WHERE route_id = ? AND status = 'running' ORDER BY trip_id", (route_id,)
    ).fetchall()
    return rows, [trip_progress(dict(r), sim_duration, now) for r in rows]


def route_summary(
    conn, route_row, now, alert_count: Optional[int] = None
) -> dict[str, Any]:
    """``RouteSummary`` per docs/API.md section 1."""
    route = dict(route_row)
    geo = load_geometry(conn, route["id"])
    stops = geo["stops"]
    sim_duration = route["sim_duration_seconds"]
    trip_rows, progresses = _running_trips(conn, route["id"], sim_duration, now)
    origin = stops[0]
    destination = stops[-1]
    operator = conn.execute(
        "SELECT name FROM operators WHERE id = ?", (route["operator_id"],)
    ).fetchone()

    next_departure = eta_to_stop(progresses, origin["frac"], sim_duration, minimum=0)
    crowding: Optional[str] = None
    if trip_rows:
        # The next/nearest bus at the origin = the trip closest to its next origin arrival.
        nearest_index = min(
            range(len(trip_rows)), key=lambda i: (origin["frac"] - progresses[i]) % 1.0
        )
        crowding = trip_rows[nearest_index]["crowding"]

    if alert_count is None:
        alert_count = len(get_active_alerts(conn, now, route_id=route["id"]))

    return {
        "id": route["id"],
        "code": route["code"],
        "name": route["name"],
        "kind": route["kind"],
        "operator_id": route["operator_id"],
        "operator_name": operator["name"] if operator else route["operator_id"],
        "operator_color": _operator_color(conn, route["operator_id"]),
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


def _operator_color(conn, operator_id: str) -> str:
    row = conn.execute("SELECT color FROM operators WHERE id = ?", (operator_id,)).fetchone()
    return row["color"] if row else "#0E6B4F"


def route_detail(conn, route_row, now) -> dict[str, Any]:
    """``RouteDetail`` = RouteSummary + schedule, stops, path, live trips and alerts."""
    route = dict(route_row)
    geo = load_geometry(conn, route["id"])
    stops = geo["stops"]
    sim_duration = route["sim_duration_seconds"]
    trip_rows, progresses = _running_trips(conn, route["id"], sim_duration, now)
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
        "ORDER BY CASE status WHEN 'running' THEN 0 ELSE 1 END, trip_id",
        (route["id"],),
    ).fetchall()
    live_trips = [build_live_trip(conn, row, now, geo) for row in live_rows]
    alerts = get_active_alerts(conn, now, route_id=route["id"])

    return {
        **summary,
        "description": route["description"],
        "first_bus": route["first_bus"],
        "last_bus": route["last_bus"],
        "days": route["days"],
        "stops": stop_payload,
        "path": geo["path"],
        "live_trips": live_trips,
        "alerts": alerts,
    }


def live_trips(conn, now) -> list[dict[str, Any]]:
    """All trips with status running or suspended (suspended buses stay on the map)."""
    rows = conn.execute(
        """
        SELECT t.* FROM trips t JOIN routes r ON r.id = t.route_id
        WHERE t.status IN ('running', 'suspended')
        ORDER BY r.rowid, t.trip_id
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
