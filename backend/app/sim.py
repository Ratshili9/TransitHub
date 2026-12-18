"""Simulation clock, route geometry and shared read serialisers (v0.2).

The demo clock is fast: a full lap takes ``sim_duration_seconds`` (360-480 s for
local routes, 780-900 s for coaches). Running trips derive their progress at read
time from ``started_at``; suspended trips stay frozen on ``frozen_progress``.
The background ticker persists progress, expires alerts and cleans sessions.
"""
from __future__ import annotations

import asyncio
import json
import math
from datetime import datetime
from typing import Any, Optional

from .core import clamp, iso, parse_iso, round_half_up, utcnow
from .db import connect, write_tx
from .shapes import serialize_driver_public, serialize_operator, unassigned_driver


# --------------------------------------------------------------------------- #
# Geometry
# --------------------------------------------------------------------------- #
def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    earth_km = 6371.0088
    lat1, lng1 = math.radians(a[0]), math.radians(a[1])
    lat2, lng2 = math.radians(b[0]), math.radians(b[1])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 2 * earth_km * math.asin(math.sqrt(h))


def path_metrics(path: list[list[float]]) -> tuple[list[float], float]:
    """Cumulative distance (km) at every path vertex, plus total length."""
    cum = [0.0]
    for i in range(1, len(path)):
        cum.append(cum[-1] + haversine_km(tuple(path[i - 1]), tuple(path[i])))
    return cum, cum[-1]


def bearing_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Initial compass bearing in degrees (0-360) from point a to point b."""
    lat1, lng1 = math.radians(a[0]), math.radians(a[1])
    lat2, lng2 = math.radians(b[0]), math.radians(b[1])
    dlng = lng2 - lng1
    y = math.sin(dlng) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlng)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def point_at(
    path: list[list[float]], cum: list[float], total: float, progress: float
) -> tuple[float, float, float]:
    """Interpolate (lat, lng, bearing) at ``progress`` (0..1) along the path."""
    if not path:
        return 0.0, 0.0, 0.0
    if len(path) == 1 or total <= 0:
        return float(path[0][0]), float(path[0][1]), 0.0
    target = min(max(progress, 0.0), 0.999999999) * total
    for i in range(len(path) - 1):
        if target <= cum[i + 1] or i == len(path) - 2:
            seg = cum[i + 1] - cum[i]
            t = 0.0 if seg <= 0 else (target - cum[i]) / seg
            t = min(max(t, 0.0), 1.0)
            a = (path[i][0], path[i][1])
            b = (path[i + 1][0], path[i + 1][1])
            lat = a[0] + (b[0] - a[0]) * t
            lng = a[1] + (b[1] - a[1]) * t
            bearing = bearing_between(a, b)
            if seg <= 0 and i > 0:
                # Degenerate segment: keep the direction of the previous leg.
                bearing = bearing_between((path[i - 1][0], path[i - 1][1]), a)
            return lat, lng, bearing
    last = path[-1]
    return float(last[0]), float(last[1]), 0.0


def load_geometry(conn, route_id: str) -> Optional[dict[str, Any]]:
    """Route row + path + stops (with distance fractions) for simulation/serialising."""
    route = conn.execute("SELECT * FROM routes WHERE id = ?", (route_id,)).fetchone()
    if route is None:
        return None
    path = json.loads(route["path_json"])
    cum, total = path_metrics(path)
    stops = [
        dict(r)
        for r in conn.execute(
            """
            SELECT rs.ord, rs.frac, rs.minutes_from_origin,
                   s.id AS stop_id, s.name, s.area, s.lat, s.lng
            FROM route_stops rs JOIN stops s ON s.id = rs.stop_id
            WHERE rs.route_id = ? ORDER BY rs.ord
            """,
            (route_id,),
        ).fetchall()
    ]
    return {"route": dict(route), "path": path, "cum": cum, "total": total, "stops": stops}


# --------------------------------------------------------------------------- #
# Progress / stop state
# --------------------------------------------------------------------------- #
def trip_progress(trip: dict[str, Any], sim_duration_seconds: float, now: datetime) -> float:
    """Derive progress (0..1) for a trip without mutating state."""
    if trip.get("status") == "running":
        started = trip.get("started_at")
        if not started:
            return 0.0
        elapsed = (now - parse_iso(started)).total_seconds()
        if elapsed < 0:
            elapsed = 0.0
        duration = sim_duration_seconds or 1
        progress = (elapsed / duration) % 1.0
        if progress >= 1.0:  # floating point edge at an exact lap boundary
            progress = 0.0
        return progress
    return float(trip.get("frozen_progress") or 0.0)


def stop_state(
    stops: list[dict[str, Any]], progress: float, sim_duration_seconds: float
) -> tuple[Optional[dict[str, str]], Optional[dict[str, Any]]]:
    """Return (current_stop, next_stop) for a progress value, per API section 6."""
    current: Optional[dict[str, Any]] = None
    next_stop: Optional[dict[str, Any]] = None
    for stop in stops:
        if stop["frac"] <= progress + 1e-9:
            current = stop
        else:
            next_stop = stop
            break
    current_out = {"stop_id": current["stop_id"], "name": current["name"]} if current else None
    next_out = None
    if next_stop is not None:
        wait_frac = next_stop["frac"] - progress
        eta = max(1, round_half_up(wait_frac * sim_duration_seconds / 60.0))
        next_out = {"stop_id": next_stop["stop_id"], "name": next_stop["name"], "eta_minutes": eta}
    return current_out, next_out


def eta_to_stop(
    running_progresses: list[float], stop_frac: float, sim_duration_seconds: float, minimum: int = 0
) -> Optional[int]:
    """Minutes until the next running bus reaches a stop (section 6 formula)."""
    if not running_progresses:
        return None
    wait = min(((stop_frac - p) % 1.0) for p in running_progresses)
    return max(minimum, round_half_up(wait * sim_duration_seconds / 60.0))


# --------------------------------------------------------------------------- #
# Live trip / alert serialisers
# --------------------------------------------------------------------------- #
def build_live_trip(
    conn,
    trip,
    now: datetime,
    geometry: Optional[dict[str, Any]] = None,
    boarded_passengers: Optional[int] = None,
) -> dict[str, Any]:
    """Build the ``LiveTrip`` payload (v0.2: embeds public driver + operator)."""
    trip = dict(trip)
    geo = geometry or load_geometry(conn, trip["route_id"])
    route = geo["route"]
    stops = geo["stops"]
    sim_duration = route["sim_duration_seconds"]
    progress = trip_progress(trip, sim_duration, now)
    lat, lng, bearing = point_at(geo["path"], geo["cum"], geo["total"], progress)
    current_stop, next_stop = stop_state(stops, progress, sim_duration)

    if boarded_passengers is None:
        boarded_passengers = conn.execute(
            "SELECT COALESCE(SUM(passengers), 0) FROM passes WHERE trip_id = ? AND status = 'boarded'",
            (trip["trip_id"],),
        ).fetchone()[0]
    walk = conn.execute(
        "SELECT boardings, alightings FROM walkups WHERE trip_id = ?", (trip["trip_id"],)
    ).fetchone()
    walkup_boardings = int(walk["boardings"]) if walk else 0
    walkup_alightings = int(walk["alightings"]) if walk else 0

    onboard = max(0, int(boarded_passengers) + walkup_boardings - walkup_alightings)
    capacity = int(trip["capacity"])
    occupancy = clamp(round_half_up(onboard / capacity * 100.0), 0, 100) if capacity > 0 else 0

    operator_row = conn.execute(
        "SELECT * FROM operators WHERE id = ?", (route["operator_id"],)
    ).fetchone()
    operator_payload = (
        serialize_operator(operator_row)
        if operator_row is not None
        else {
            "id": route["operator_id"], "name": route["operator_id"], "short_name": route["operator_id"],
            "tagline": "", "color": route["color"], "kind": route["kind"], "description": "",
            "operating_area": "", "province": "", "since": 0, "rating": 0.0, "status": "active",
        }
    )
    driver_row = None
    if trip.get("driver_id"):
        driver_row = conn.execute(
            "SELECT * FROM drivers WHERE id = ?", (trip["driver_id"],)
        ).fetchone()
    driver_payload = serialize_driver_public(driver_row) if driver_row is not None else unassigned_driver()
    driver_name = driver_row["name"] if driver_row is not None else "Unassigned"
    bearing_rounded = round(bearing, 1) % 360.0

    return {
        "trip_id": trip["trip_id"],
        "route_id": route["id"],
        "route_code": route["code"],
        "route_name": route["name"],
        "route_kind": route["kind"],
        "route_color": route["color"],
        "operator_id": route["operator_id"],
        "operator_name": operator_payload["name"],
        "operator": operator_payload,
        "bus_id": trip["bus_id"],
        "bus_label": trip["bus_label"],
        "registration": trip["registration"],
        "driver_name": driver_name,
        "driver": driver_payload,
        "status": trip["status"],
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "bearing": bearing_rounded,
        "progress": round(progress, 5),
        "current_stop": current_stop,
        "next_stop": next_stop,
        "crowding": trip["crowding"],
        "onboard": onboard,
        "capacity": capacity,
        "occupancy_percent": occupancy,
        "updated_at": iso(now),
    }


def alert_dict(row, now: datetime) -> dict[str, Any]:
    expires_at = row["expires_at"]
    active = bool(row["active"]) and (expires_at is None or expires_at > iso(now))
    return {
        "id": row["id"],
        "operator_id": row["operator_id"],
        "operator_name": row["operator_name"],
        "route_id": row["route_id"],
        "route_code": row["route_code"],
        "trip_id": row["trip_id"],
        "type": row["type"],
        "severity": row["severity"],
        "title": row["title"],
        "message": row["message"],
        "source": row["source"],
        "created_at": row["created_at"],
        "expires_at": expires_at,
        "active": active,
    }


_ALERT_SELECT = """
    SELECT a.*, o.name AS operator_name, r.code AS route_code
    FROM alerts a
    JOIN operators o ON o.id = a.operator_id
    LEFT JOIN regions rg ON rg.name = o.province
    LEFT JOIN routes r ON r.id = a.route_id
"""


def get_active_alerts(
    conn,
    now: datetime,
    operator_id: Optional[str] = None,
    route_id: Optional[str] = None,
    trip_id: Optional[str] = None,
    route_or_trip: Optional[tuple[str, str]] = None,
    visible_only: bool = False,
    active_operators_only: bool = False,
    limit: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Active (unexpired) alerts, newest first, filtered as requested.

    ``visible_only`` keeps alerts of active operators in live regions (public reads);
    ``active_operators_only`` keeps alerts of active operators (admin overview).
    """
    clauses = ["a.active = 1", "(a.expires_at IS NULL OR a.expires_at > ?)"]
    params: list[Any] = [iso(now)]
    if operator_id is not None:
        clauses.append("a.operator_id = ?")
        params.append(operator_id)
    if route_id is not None:
        clauses.append("a.route_id = ?")
        params.append(route_id)
    if trip_id is not None:
        clauses.append("a.trip_id = ?")
        params.append(trip_id)
    if route_or_trip is not None:
        clauses.append("(a.route_id = ? OR a.trip_id = ?)")
        params.extend([route_or_trip[0], route_or_trip[1]])
    if visible_only:
        clauses.append("o.status = 'active' AND rg.status = 'live'")
    if active_operators_only:
        clauses.append("o.status = 'active'")
    rows = conn.execute(
        _ALERT_SELECT + " WHERE " + " AND ".join(clauses) + " ORDER BY a.created_at DESC, a.id DESC",
        params,
    ).fetchall()
    alerts = [alert_dict(r, now) for r in rows]
    if limit is not None:
        alerts = alerts[:limit]
    return alerts


def get_alert_row(conn, alert_id: str):
    return conn.execute(_ALERT_SELECT + " WHERE a.id = ?", (alert_id,)).fetchone()


def next_alert_id(conn) -> str:
    rows = conn.execute("SELECT id FROM alerts").fetchall()
    highest = 0
    for row in rows:
        value = row["id"]
        if value.startswith("alert-"):
            try:
                highest = max(highest, int(value.split("-", 1)[1]))
            except ValueError:
                continue
    return f"alert-{highest + 1:03d}"


# --------------------------------------------------------------------------- #
# Background ticker
# --------------------------------------------------------------------------- #
def tick_once(db_path: Optional[str] = None, now: Optional[datetime] = None) -> None:
    """Persist running progress, expire stale alerts and clean expired sessions."""
    now = now or utcnow()
    now_iso = iso(now)
    conn = connect(db_path)
    try:
        with write_tx(conn):
            rows = conn.execute(
                "SELECT t.trip_id, t.route_id, t.started_at, t.frozen_progress, t.status, r.sim_duration_seconds "
                "FROM trips t JOIN routes r ON r.id = t.route_id WHERE t.status = 'running'"
            ).fetchall()
            for row in rows:
                progress = trip_progress(
                    {"status": "running", "started_at": row["started_at"]},
                    row["sim_duration_seconds"],
                    now,
                )
                conn.execute(
                    "UPDATE trips SET frozen_progress = ? WHERE trip_id = ?",
                    (progress, row["trip_id"]),
                )
            conn.execute(
                "UPDATE alerts SET active = 0 WHERE active = 1 AND expires_at IS NOT NULL AND expires_at <= ?",
                (now_iso,),
            )
            conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now_iso,))
    finally:
        conn.close()


async def simulation_ticker(db_path: str, interval: float = 1.0) -> None:
    """Asyncio task: tick every second. Never lets a transient error kill the loop."""
    while True:
        try:
            tick_once(db_path)
        except asyncio.CancelledError:
            raise
        except Exception:  # pragma: no cover - defensive: keep the simulator alive
            pass
        await asyncio.sleep(interval)
