"""Operator network management: stops, routes (fares + timetable) and buses.

Lets an operator enter its real network instead of cloning the demo starter.

- **Stops** are one shared catalogue. Platform/seed stops (``operator_id`` NULL) can be
  used by anyone. An operator can add stops and edit or delete only its own, and only
  while no other operator's route uses them.
- **Routes**: code, name, fare, colour, frequency, service days, first/last bus and the
  ordered stops with scheduled minutes from the first stop. The map line joins the
  stops in order. Buses on routes created here move in real time (one lap = the
  journey time); seeded demo routes keep their fast demo clock.
- **Buses** (rows in ``trips``): label, registration, capacity, route and an optional
  driver. A new bus is ``scheduled`` (not on the map) until its driver presses Start.
- Nothing that riders may have used is hard-deleted: routes are **archived** and buses
  **retired**. Both disappear from riders, drivers, counts and the starter clone, and
  can be restored.

Every endpoint is scoped to the signed-in operator (``require_operator``).
"""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, Optional

from fastapi import APIRouter, Depends

from .auth import require_operator
from .core import (
    HEX_COLOR_RE,
    ApiError,
    is_int,
    is_number,
    iso,
    new_id,
    require_str,
    slugify,
    utcnow,
)
from .db import get_db, write_tx
from .schemas import BusBody, RouteBody, StopBody
from .seed_data import LONG_DISTANCE_BOOKING_NOTE
from .sim import haversine_km, path_metrics

router = APIRouter(prefix="/api/operator", tags=["operator-network"])

ROUTE_KINDS = ("local", "long_distance")
# key -> (long text shown on the route page, short text used in "operates")
SERVICE_DAYS = {
    "daily": ("Monday – Sunday", "Mon–Sun"),
    "weekdays": ("Monday – Friday", "Mon–Fri"),
    "mon_sat": ("Monday – Saturday", "Mon–Sat"),
    "weekends": ("Saturday – Sunday", "Sat–Sun"),
}
ROUTE_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{0,7}$")
REGISTRATION_RE = re.compile(r"^[A-Z0-9][A-Z0-9 -]{1,19}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
# Mainland South Africa (generous box) - catches swapped or missing minus signs.
LAT_RANGE = (-35.5, -21.5)
LNG_RANGE = (16.0, 33.5)
MIN_STOPS, MAX_STOPS = 2, 40
MAX_ROUTE_MINUTES = 24 * 60
DUPLICATE_STOP_KM = 0.025  # a new stop within 25 m of an existing one is a duplicate
MIN_STOP_GAP_KM = 0.02
MAX_FARE_CREDITS = 2000
MAX_CAPACITY = 150
LIVE_PASS_STATUSES = "('active', 'boarded')"


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def _optional_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION", "Expected an id or null.")
    return value.strip()


def _coordinates(lat: Any, lng: Any) -> tuple[float, float]:
    if not is_number(lat) or not is_number(lng):
        raise ApiError(400, "VALIDATION", "lat and lng must be numbers (decimal degrees).")
    lat, lng = float(lat), float(lng)
    if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1]) or not (LNG_RANGE[0] <= lng <= LNG_RANGE[1]):
        raise ApiError(
            400,
            "VALIDATION",
            "That location isn't in South Africa. Latitude is negative there (e.g. -23.90, 29.45).",
        )
    return round(lat, 6), round(lng, 6)


def _live_pass_count(conn, column: str, value: str) -> int:
    assert column in ("route_id", "trip_id")
    return int(
        conn.execute(
            f"SELECT COUNT(*) AS n FROM passes WHERE {column} = ? AND status IN {LIVE_PASS_STATUSES}",
            (value,),
        ).fetchone()["n"]
    )


def _next_sort(conn, sql: str, params: tuple) -> int:
    return int(conn.execute(sql, params).fetchone()["m"]) + 1


# --------------------------------------------------------------------------- #
# Stops
# --------------------------------------------------------------------------- #
def _stop_route_counts(conn, stop_id: str, op_id: str) -> tuple[int, int]:
    """(routes of this operator using the stop, routes of other operators using it)."""
    rows = conn.execute(
        "SELECT r.operator_id, COUNT(DISTINCT r.id) AS n FROM route_stops rs "
        "JOIN routes r ON r.id = rs.route_id WHERE rs.stop_id = ? GROUP BY r.operator_id",
        (stop_id,),
    ).fetchall()
    own = sum(int(r["n"]) for r in rows if r["operator_id"] == op_id)
    other = sum(int(r["n"]) for r in rows if r["operator_id"] != op_id)
    return own, other


def _stop_payload(conn, row, op_id: str) -> dict[str, Any]:
    own, other = _stop_route_counts(conn, row["id"], op_id)
    return {
        "id": row["id"],
        "name": row["name"],
        "area": row["area"],
        "lat": row["lat"],
        "lng": row["lng"],
        "owned": row["operator_id"] == op_id,
        "platform": row["operator_id"] is None,
        "routes_using": own + other,
        "editable": row["operator_id"] == op_id and other == 0,
    }


def _nearby_stop(conn, lat: float, lng: float, exclude_id: Optional[str] = None):
    # Cheap bounding box first (about 0.0005 deg = 55 m), then exact distance.
    rows = conn.execute(
        "SELECT * FROM stops WHERE lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?",
        (lat - 0.0005, lat + 0.0005, lng - 0.0005, lng + 0.0005),
    ).fetchall()
    for row in rows:
        if row["id"] != exclude_id and haversine_km((lat, lng), (row["lat"], row["lng"])) <= DUPLICATE_STOP_KM:
            return row
    return None


def _get_stop(conn, stop_id: str):
    row = conn.execute("SELECT * FROM stops WHERE id = ?", (stop_id,)).fetchone()
    if row is None:
        raise ApiError(404, "STOP_NOT_FOUND", "We couldn't find that stop.")
    return row


def _require_own_editable_stop(conn, stop_id: str, op_id: str):
    row = _get_stop(conn, stop_id)
    if row["operator_id"] != op_id:
        raise ApiError(403, "STOP_NOT_YOURS", "Only the operator that added this stop can change it.")
    _own, other = _stop_route_counts(conn, stop_id, op_id)
    if other:
        raise ApiError(
            409, "STOP_SHARED", "Another operator's route uses this stop, so it can't be changed or removed."
        )
    return row


@router.get("/stops")
def list_stops(ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    rows = conn.execute("SELECT * FROM stops ORDER BY name, area, id").fetchall()
    return {"stops": [_stop_payload(conn, row, op_id) for row in rows]}


@router.post("/stops", status_code=201)
def create_stop(
    body: StopBody, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)
):
    op_id = ctx["operator"]["id"]
    name = require_str(body.name, "name", 2, 60)
    area = require_str(body.area, "area", 2, 60)
    lat, lng = _coordinates(body.lat, body.lng)
    with write_tx(conn):
        existing = _nearby_stop(conn, lat, lng)
        if existing is not None:
            raise ApiError(
                409,
                "STOP_EXISTS",
                f"There's already a stop here: {existing['name']} ({existing['area']}). Use that one instead.",
            )
        stop_id = f"stop-{slugify(name)[:24]}-{new_id('s', 6)[2:]}"
        conn.execute(
            "INSERT INTO stops(id, name, area, lat, lng, operator_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (stop_id, name, area, lat, lng, op_id, iso(utcnow())),
        )
    return {"stop": _stop_payload(conn, _get_stop(conn, stop_id), op_id)}


@router.patch("/stops/{stop_id}")
def update_stop(
    stop_id: str,
    body: StopBody,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op_id = ctx["operator"]["id"]
    provided = body.model_fields_set
    with write_tx(conn):
        row = _require_own_editable_stop(conn, stop_id, op_id)
        name = require_str(body.name, "name", 2, 60) if "name" in provided else row["name"]
        area = require_str(body.area, "area", 2, 60) if "area" in provided else row["area"]
        lat, lng = row["lat"], row["lng"]
        moved = "lat" in provided or "lng" in provided
        if moved:
            lat, lng = _coordinates(
                body.lat if "lat" in provided else row["lat"], body.lng if "lng" in provided else row["lng"]
            )
            existing = _nearby_stop(conn, lat, lng, exclude_id=stop_id)
            if existing is not None:
                raise ApiError(
                    409, "STOP_EXISTS", f"There's already a stop here: {existing['name']} ({existing['area']})."
                )
        conn.execute(
            "UPDATE stops SET name = ?, area = ?, lat = ?, lng = ? WHERE id = ?", (name, area, lat, lng, stop_id)
        )
        if moved:
            for r in conn.execute(
                "SELECT DISTINCT route_id FROM route_stops WHERE stop_id = ?", (stop_id,)
            ).fetchall():
                _rebuild_path(conn, r["route_id"])
    return {"stop": _stop_payload(conn, _get_stop(conn, stop_id), op_id)}


@router.delete("/stops/{stop_id}")
def delete_stop(
    stop_id: str, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)
):
    op_id = ctx["operator"]["id"]
    with write_tx(conn):
        _require_own_editable_stop(conn, stop_id, op_id)
        used = conn.execute("SELECT 1 FROM route_stops WHERE stop_id = ? LIMIT 1", (stop_id,)).fetchone()
        ridden = conn.execute(
            "SELECT 1 FROM passes WHERE boarding_stop_id = ? OR alighting_stop_id = ? LIMIT 1", (stop_id, stop_id)
        ).fetchone()
        if used is not None or ridden is not None:
            raise ApiError(
                409, "STOP_IN_USE", "This stop is on a route or in riders' pass history, so it can't be deleted."
            )
        conn.execute("DELETE FROM stops WHERE id = ?", (stop_id,))
    return {"ok": True}


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
def _get_own_route(conn, op_id: str, route_id: str):
    row = conn.execute("SELECT * FROM routes WHERE id = ? AND operator_id = ?", (route_id, op_id)).fetchone()
    if row is None:
        raise ApiError(404, "ROUTE_NOT_FOUND", "We couldn't find that route.")
    return row


def _route_stop_rows(conn, route_id: str) -> list:
    return conn.execute(
        "SELECT rs.ord, rs.minutes_from_origin, rs.frac, s.id AS stop_id, s.name, s.area, s.lat, s.lng "
        "FROM route_stops rs JOIN stops s ON s.id = rs.stop_id WHERE rs.route_id = ? ORDER BY rs.ord",
        (route_id,),
    ).fetchall()


def _days_key(days_text: str) -> Optional[str]:
    for key, (long_text, _short) in SERVICE_DAYS.items():
        if long_text == days_text:
            return key
    return None


def _route_payload(conn, row) -> dict[str, Any]:
    route = dict(row)
    stops = _route_stop_rows(conn, route["id"])
    bus_counts = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(CASE WHEN status = 'running' THEN 1 ELSE 0 END), 0) AS running "
        "FROM trips WHERE route_id = ? AND retired_at IS NULL",
        (route["id"],),
    ).fetchone()
    live_passes = _live_pass_count(conn, "route_id", route["id"])
    return {
        "id": route["id"],
        "code": route["code"],
        "name": route["name"],
        "kind": route["kind"],
        "fare_credits": int(route["fare_credits"]),
        "color": route["color"],
        "frequency_minutes": route["frequency_minutes"],
        "headway_text": route["headway_text"],
        "days": _days_key(route["days"]),
        "days_text": route["days"],
        "operates": route["operates"],
        "first_bus": route["first_bus"],
        "last_bus": route["last_bus"],
        "duration_minutes": int(route["duration_minutes"]),
        "description": route["description"],
        "booking_enabled": bool(route["booking_enabled"]),
        "booking_note": route["booking_note"],
        "stops": [
            {
                "stop_id": s["stop_id"],
                "name": s["name"],
                "area": s["area"],
                "lat": s["lat"],
                "lng": s["lng"],
                "order": int(s["ord"]),
                "minutes_from_origin": int(s["minutes_from_origin"]),
            }
            for s in stops
        ],
        "buses": int(bus_counts["n"]),
        "running_buses": int(bus_counts["running"]),
        "active_passes": live_passes,
        "stops_editable": live_passes == 0,
        "archived": route["archived_at"] is not None,
        "archived_at": route["archived_at"],
    }


def _headway_text(minutes: int) -> str:
    if minutes < 60:
        return f"Every {minutes} min"
    hours, rest = divmod(minutes, 60)
    return f"Every {hours} h" + (f" {rest} min" if rest else "")


def _parse_stop_list(conn, raw: Any) -> list[tuple[Any, int]]:
    """Validate ``[{stop_id, minutes_from_origin}, ...]`` -> [(stop_row, minutes)]."""
    if not isinstance(raw, list) or not (MIN_STOPS <= len(raw) <= MAX_STOPS):
        raise ApiError(400, "VALIDATION", f"stops must list {MIN_STOPS}–{MAX_STOPS} stops in riding order.")
    result: list[tuple[Any, int]] = []
    seen: set[str] = set()
    previous_minutes = -1
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ApiError(400, "VALIDATION", "Each stop needs a stop_id and minutes_from_origin.")
        stop_id = item.get("stop_id")
        minutes = item.get("minutes_from_origin")
        if not isinstance(stop_id, str) or not stop_id.strip():
            raise ApiError(400, "VALIDATION", f"Stop {index + 1}: stop_id is required.")
        stop_id = stop_id.strip()
        if stop_id in seen:
            raise ApiError(400, "VALIDATION", "A stop can appear only once on a route.")
        seen.add(stop_id)
        row = conn.execute("SELECT * FROM stops WHERE id = ?", (stop_id,)).fetchone()
        if row is None:
            raise ApiError(400, "VALIDATION", f"Stop {index + 1}: we couldn't find stop '{stop_id}'.")
        if not is_int(minutes) or minutes < 0 or minutes > MAX_ROUTE_MINUTES:
            raise ApiError(
                400, "VALIDATION", f"Stop {index + 1}: minutes_from_origin must be a whole number of minutes."
            )
        if index == 0 and minutes != 0:
            raise ApiError(400, "VALIDATION", "The first stop is the start of the route: its minutes must be 0.")
        if index > 0 and minutes <= previous_minutes:
            raise ApiError(400, "VALIDATION", "Each stop's minutes must be later than the stop before it.")
        previous_minutes = minutes
        result.append((row, int(minutes)))
    for (a, _), (b, _) in zip(result, result[1:]):
        if haversine_km((a["lat"], a["lng"]), (b["lat"], b["lng"])) < MIN_STOP_GAP_KM:
            raise ApiError(400, "VALIDATION", f"{a['name']} and {b['name']} are at the same place.")
    return result


def _path_and_fracs(points: list[tuple[float, float]]) -> tuple[list[list[float]], list[float]]:
    """Map line joining the stops in order + each stop's fraction of the distance."""
    path = [[float(lat), float(lng)] for lat, lng in points]
    cum, total = path_metrics(path)
    fracs = [round(c / total, 8) if total > 0 else 0.0 for c in cum]
    fracs[-1] = 1.0 if total > 0 else fracs[-1]
    return path, fracs


def _write_route_stops(conn, route_id: str, stops: list[tuple[Any, int]]) -> None:
    path, fracs = _path_and_fracs([(row["lat"], row["lng"]) for row, _ in stops])
    conn.execute("DELETE FROM route_stops WHERE route_id = ?", (route_id,))
    for order, ((row, minutes), frac) in enumerate(zip(stops, fracs)):
        conn.execute(
            "INSERT INTO route_stops(route_id, stop_id, ord, minutes_from_origin, frac) VALUES (?, ?, ?, ?, ?)",
            (route_id, row["id"], order, minutes, frac),
        )
    conn.execute("UPDATE routes SET path_json = ? WHERE id = ?", (json.dumps(path), route_id))


def _rebuild_path(conn, route_id: str) -> None:
    """A stop moved: redraw the line through the route's stops and recompute fractions."""
    rows = _route_stop_rows(conn, route_id)
    if len(rows) < 2:
        return
    path, fracs = _path_and_fracs([(r["lat"], r["lng"]) for r in rows])
    for r, frac in zip(rows, fracs):
        conn.execute("UPDATE route_stops SET frac = ? WHERE route_id = ? AND ord = ?", (frac, route_id, r["ord"]))
    conn.execute("UPDATE routes SET path_json = ? WHERE id = ?", (json.dumps(path), route_id))


def _check_code_free(conn, code: str, route_id: Optional[str]) -> None:
    taken = conn.execute(
        "SELECT id FROM routes WHERE UPPER(code) = ? AND archived_at IS NULL AND id != ?",
        (code, route_id or ""),
    ).fetchone()
    if taken is not None:
        raise ApiError(409, "ROUTE_CODE_TAKEN", f"Route code {code} is already in use on TransitHub. Pick another.")


def _validate_route_fields(body: RouteBody, provided: set[str], current: Optional[dict], op: dict) -> dict[str, Any]:
    """Validate the editable route fields. ``current`` is None when creating."""
    creating = current is None
    out: dict[str, Any] = {}

    def wants(field: str) -> bool:
        return creating or field in provided

    if wants("code"):
        code = require_str(body.code, "code", 1, 8).upper()
        if not ROUTE_CODE_RE.match(code):
            raise ApiError(400, "VALIDATION", "code may use letters, numbers and '-' only (e.g. PM4 or 12A).")
        out["code"] = code
    if wants("name"):
        out["name"] = require_str(body.name, "name", 3, 80)
    if wants("description"):
        out["description"] = require_str(body.description, "description", 10, 300)
    if wants("fare_credits"):
        fare = body.fare_credits
        if not is_int(fare) or fare < 1 or fare > MAX_FARE_CREDITS:
            raise ApiError(400, "VALIDATION", f"fare_credits must be a whole number from 1 to {MAX_FARE_CREDITS}.")
        out["fare_credits"] = int(fare)
    if creating or "color" in provided:
        color = body.color if body.color not in (None, "") else (current or {}).get("color") or op["color"]
        if not isinstance(color, str) or not HEX_COLOR_RE.match(color):
            raise ApiError(400, "VALIDATION", "color must be a hex colour like #0E6B4F.")
        out["color"] = color.upper()
    if creating:
        kind = body.kind if body.kind not in (None, "") else op["kind"]
        if kind not in ROUTE_KINDS:
            raise ApiError(400, "VALIDATION", "kind must be local or long_distance.")
        out["kind"] = kind
    elif "kind" in provided and body.kind != current["kind"]:
        raise ApiError(400, "VALIDATION", "A route's kind can't be changed. Create a new route instead.")

    # Timetable: frequency/headway, service days, first/last bus.
    if creating or provided & {"frequency_minutes", "headway_text"}:
        freq = body.frequency_minutes if (creating or "frequency_minutes" in provided) else current["frequency_minutes"]
        if freq is not None and (not is_int(freq) or freq < 1 or freq > 720):
            raise ApiError(400, "VALIDATION", "frequency_minutes must be 1–720, or null for set departures.")
        headway = body.headway_text if "headway_text" in provided else None
        if headway not in (None, ""):
            headway = require_str(headway, "headway_text", 2, 40)
        elif freq is not None:
            headway = _headway_text(int(freq))
        else:
            raise ApiError(
                400, "VALIDATION", "Give frequency_minutes, or headway_text such as '3 departures daily'."
            )
        out["frequency_minutes"] = int(freq) if freq is not None else None
        out["headway_text"] = headway
    if creating or provided & {"days", "first_bus", "last_bus"}:
        days_key = body.days if (creating or "days" in provided) else _days_key(current["days"])
        if days_key not in SERVICE_DAYS:
            raise ApiError(400, "VALIDATION", "days must be one of daily, weekdays, mon_sat or weekends.")
        first = body.first_bus if (creating or "first_bus" in provided) else current["first_bus"]
        last = body.last_bus if (creating or "last_bus" in provided) else current["last_bus"]
        for label, value in (("first_bus", first), ("last_bus", last)):
            if not isinstance(value, str) or not TIME_RE.match(value):
                raise ApiError(400, "VALIDATION", f"{label} must be a 24-hour time like 05:30.")
        long_text, short_text = SERVICE_DAYS[days_key]
        out.update({"days": long_text, "first_bus": first, "last_bus": last,
                    "operates": f"{short_text} · {first}–{last}"})
    return out


@router.get("/routes")
def list_routes(ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    rows = conn.execute(
        "SELECT * FROM routes WHERE operator_id = ? "
        "ORDER BY CASE WHEN archived_at IS NULL THEN 0 ELSE 1 END, sort_order, id",
        (op_id,),
    ).fetchall()
    return {"routes": [_route_payload(conn, row) for row in rows]}


@router.get("/routes/{route_id}")
def get_route(route_id: str, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    return {"route": _route_payload(conn, _get_own_route(conn, ctx["operator"]["id"], route_id))}


@router.post("/routes", status_code=201)
def create_route(
    body: RouteBody, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)
):
    op = dict(ctx["operator"])
    op_id = op["id"]
    fields = _validate_route_fields(body, body.model_fields_set, None, op)
    with write_tx(conn):
        stops = _parse_stop_list(conn, body.stops)
        _check_code_free(conn, fields["code"], None)
        base = f"{op_id}-{slugify(fields['code']) or 'route'}"
        route_id, n = base, 2
        while conn.execute("SELECT 1 FROM routes WHERE id = ?", (route_id,)).fetchone() is not None:
            route_id, n = f"{base}-{n}", n + 1
        duration = stops[-1][1]
        booking_enabled = 1 if fields["kind"] == "local" else 0
        conn.execute(
            """
            INSERT INTO routes(id, code, name, kind, operator_id, fare_credits, color,
                frequency_minutes, headway_text, operates, days, first_bus, last_bus,
                duration_minutes, sim_duration_seconds, description, booking_enabled,
                booking_note, on_time_percent, path_json, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', ?)
            """,
            (
                route_id, fields["code"], fields["name"], fields["kind"], op_id, fields["fare_credits"],
                fields["color"], fields["frequency_minutes"], fields["headway_text"], fields["operates"],
                fields["days"], fields["first_bus"], fields["last_bus"], duration, duration * 60,
                fields["description"], booking_enabled,
                None if booking_enabled else LONG_DISTANCE_BOOKING_NOTE,
                int(op.get("on_time_percent") or 90),
                _next_sort(conn, "SELECT COALESCE(MAX(sort_order), 0) AS m FROM routes WHERE operator_id = ?", (op_id,)),
            ),
        )
        _write_route_stops(conn, route_id, stops)
    return {"route": _route_payload(conn, _get_own_route(conn, op_id, route_id))}


@router.patch("/routes/{route_id}")
def update_route(
    route_id: str,
    body: RouteBody,
    ctx: dict = Depends(require_operator),
    conn: sqlite3.Connection = Depends(get_db),
):
    op = dict(ctx["operator"])
    op_id = op["id"]
    provided = body.model_fields_set
    with write_tx(conn):
        current = dict(_get_own_route(conn, op_id, route_id))
        if current["archived_at"]:
            raise ApiError(409, "ROUTE_ARCHIVED", "This route is archived. Restore it before editing.")
        fields = _validate_route_fields(body, provided, current, op)
        if "code" in fields:
            _check_code_free(conn, fields["code"], route_id)
        if fields:
            assignments = ", ".join(f"{column} = ?" for column in fields)
            conn.execute(f"UPDATE routes SET {assignments} WHERE id = ?", (*fields.values(), route_id))
        if "stops" in provided:
            if _live_pass_count(conn, "route_id", route_id):
                raise ApiError(
                    409,
                    "ROUTE_HAS_ACTIVE_PASSES",
                    "Riders hold passes on this route right now. Change its stops once those trips are done.",
                )
            stops = _parse_stop_list(conn, body.stops)
            old_ids = [r["stop_id"] for r in _route_stop_rows(conn, route_id)]
            if [row["id"] for row, _ in stops] == old_ids:
                # Same stops, new times: keep the drawn line and stop positions.
                for order, (_row, minutes) in enumerate(stops):
                    conn.execute(
                        "UPDATE route_stops SET minutes_from_origin = ? WHERE route_id = ? AND ord = ?",
                        (minutes, route_id, order),
                    )
            else:
                _write_route_stops(conn, route_id, stops)
            new_duration = stops[-1][1]
            old_duration = int(current["duration_minutes"]) or new_duration
            # Keep each route's clock speed (demo routes stay fast, real ones real-time).
            new_sim = max(60, round(int(current["sim_duration_seconds"]) * new_duration / old_duration))
            conn.execute(
                "UPDATE routes SET duration_minutes = ?, sim_duration_seconds = ? WHERE id = ?",
                (new_duration, new_sim, route_id),
            )
    return {"route": _route_payload(conn, _get_own_route(conn, op_id, route_id))}


@router.post("/routes/{route_id}/archive")
def archive_route(route_id: str, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    with write_tx(conn):
        route = _get_own_route(conn, op_id, route_id)
        if route["archived_at"]:
            raise ApiError(409, "ROUTE_ARCHIVED", "This route is already archived.")
        buses = conn.execute(
            "SELECT COUNT(*) AS n FROM trips WHERE route_id = ? AND retired_at IS NULL", (route_id,)
        ).fetchone()["n"]
        if int(buses):
            raise ApiError(
                409, "ROUTE_HAS_BUSES", "Move this route's buses to another route or retire them first."
            )
        now_iso = iso(utcnow())
        conn.execute("UPDATE routes SET archived_at = ? WHERE id = ?", (now_iso, route_id))
        conn.execute("UPDATE alerts SET active = 0 WHERE route_id = ? AND active = 1", (route_id,))
    return {"route": _route_payload(conn, _get_own_route(conn, op_id, route_id))}


@router.post("/routes/{route_id}/restore")
def restore_route(route_id: str, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    with write_tx(conn):
        route = _get_own_route(conn, op_id, route_id)
        if not route["archived_at"]:
            raise ApiError(409, "ROUTE_NOT_ARCHIVED", "This route isn't archived.")
        _check_code_free(conn, route["code"].upper(), route_id)
        conn.execute("UPDATE routes SET archived_at = NULL WHERE id = ?", (route_id,))
    return {"route": _route_payload(conn, _get_own_route(conn, op_id, route_id))}


# --------------------------------------------------------------------------- #
# Buses
# --------------------------------------------------------------------------- #
def _get_own_bus(conn, op_id: str, trip_id: str):
    row = conn.execute(
        "SELECT t.* FROM trips t JOIN routes r ON r.id = t.route_id WHERE t.trip_id = ? AND r.operator_id = ?",
        (trip_id, op_id),
    ).fetchone()
    if row is None:
        raise ApiError(404, "BUS_NOT_FOUND", "We couldn't find that bus.")
    return row


def _bus_payload(conn, row) -> dict[str, Any]:
    route = conn.execute("SELECT id, code, name, archived_at FROM routes WHERE id = ?", (row["route_id"],)).fetchone()
    driver = (
        conn.execute("SELECT id, name, status FROM drivers WHERE id = ?", (row["driver_id"],)).fetchone()
        if row["driver_id"]
        else None
    )
    return {
        "trip_id": row["trip_id"],
        "bus_id": row["bus_id"],
        "bus_label": row["bus_label"],
        "registration": row["registration"],
        "capacity": int(row["capacity"]),
        "status": row["status"],
        "route": {"id": route["id"], "code": route["code"], "name": route["name"],
                  "archived": route["archived_at"] is not None},
        "driver": {"id": driver["id"], "name": driver["name"], "status": driver["status"]} if driver else None,
        "active_passes": _live_pass_count(conn, "trip_id", row["trip_id"]),
        "retired": row["retired_at"] is not None,
        "retired_at": row["retired_at"],
        "created_at": row["created_at"],
    }


def _normalise_registration(value: Any) -> str:
    text = " ".join(require_str(value, "registration", 2, 20).upper().split())
    if not REGISTRATION_RE.match(text):
        raise ApiError(400, "VALIDATION", "registration may use letters, numbers, spaces and '-' (e.g. BF 12 AB L).")
    return text


def _check_bus_unique(conn, op_id: str, trip_id: Optional[str], label: Optional[str], registration: Optional[str]):
    if label is not None:
        clash = conn.execute(
            "SELECT 1 FROM trips t JOIN routes r ON r.id = t.route_id WHERE r.operator_id = ? "
            "AND LOWER(t.bus_label) = ? AND t.retired_at IS NULL AND t.trip_id != ?",
            (op_id, label.lower(), trip_id or ""),
        ).fetchone()
        if clash is not None:
            raise ApiError(409, "BUS_LABEL_TAKEN", f"You already have a bus called {label}.")
    if registration is not None:
        clash = conn.execute(
            "SELECT 1 FROM trips WHERE UPPER(registration) = ? AND retired_at IS NULL AND trip_id != ?",
            (registration, trip_id or ""),
        ).fetchone()
        if clash is not None:
            raise ApiError(409, "REGISTRATION_TAKEN", f"Registration {registration} is already on TransitHub.")


def _bus_route(conn, op_id: str, route_id: Any):
    if not isinstance(route_id, str) or not route_id.strip():
        raise ApiError(400, "VALIDATION", "route_id is required.")
    route = conn.execute(
        "SELECT * FROM routes WHERE id = ? AND operator_id = ?", (route_id.strip(), op_id)
    ).fetchone()
    if route is None:
        raise ApiError(400, "VALIDATION", "route_id doesn't match one of your routes.")
    if route["archived_at"]:
        raise ApiError(409, "ROUTE_ARCHIVED", "That route is archived. Restore it before adding buses.")
    return route


def _capacity(value: Any) -> int:
    if not is_int(value) or value < 1 or value > MAX_CAPACITY:
        raise ApiError(400, "VALIDATION", f"capacity must be a whole number from 1 to {MAX_CAPACITY}.")
    return int(value)


def _require_parked(conn, bus) -> None:
    if bus["status"] in ("running", "suspended"):
        raise ApiError(409, "BUS_RUNNING", "This bus is on a run. The driver needs to end the trip first.")
    if _live_pass_count(conn, "trip_id", bus["trip_id"]):
        raise ApiError(409, "BUS_HAS_ACTIVE_PASSES", "Riders hold passes for this bus right now.")


@router.get("/buses")
def list_buses(ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    rows = conn.execute(
        "SELECT t.* FROM trips t JOIN routes r ON r.id = t.route_id WHERE r.operator_id = ? "
        "ORDER BY CASE WHEN t.retired_at IS NULL THEN 0 ELSE 1 END, r.sort_order, t.sort_order, t.trip_id",
        (op_id,),
    ).fetchall()
    return {"buses": [_bus_payload(conn, row) for row in rows]}


@router.post("/buses", status_code=201)
def create_bus(body: BusBody, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    label = require_str(body.bus_label, "bus_label", 1, 30)
    registration = _normalise_registration(body.registration)
    capacity = _capacity(body.capacity)
    driver_id = _optional_text(body.driver_id)
    now_iso = iso(utcnow())
    with write_tx(conn):
        route = _bus_route(conn, op_id, body.route_id)
        if driver_id is not None:
            driver = conn.execute(
                "SELECT * FROM drivers WHERE id = ? AND operator_id = ?", (driver_id, op_id)
            ).fetchone()
            if driver is None:
                raise ApiError(400, "VALIDATION", "driver_id doesn't match one of your drivers.")
            if driver["status"] != "active":
                raise ApiError(400, "VALIDATION", "This driver is inactive. Activate them before assigning a bus.")
        _check_bus_unique(conn, op_id, None, label, registration)
        trip_id = new_id("trip")
        conn.execute(
            """
            INSERT INTO trips(trip_id, route_id, bus_id, bus_label, registration, driver_id, capacity,
                status, started_at, frozen_progress, crowding, run_id, created_at, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'scheduled', NULL, 0, 'seats', 1, ?, ?)
            """,
            (
                trip_id, route["id"], new_id("bus"), label, registration, driver_id, capacity, now_iso,
                _next_sort(
                    conn,
                    "SELECT COALESCE(MAX(t.sort_order), 0) AS m FROM trips t JOIN routes r ON r.id = t.route_id "
                    "WHERE r.operator_id = ?",
                    (op_id,),
                ),
            ),
        )
        conn.execute("INSERT INTO walkups(trip_id, boardings, alightings) VALUES (?, 0, 0)", (trip_id,))
    return {"bus": _bus_payload(conn, _get_own_bus(conn, op_id, trip_id))}


@router.patch("/buses/{trip_id}")
def update_bus(
    trip_id: str, body: BusBody, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)
):
    op_id = ctx["operator"]["id"]
    provided = body.model_fields_set
    if "driver_id" in provided:
        raise ApiError(400, "VALIDATION", "Use /api/operator/trips/{trip_id}/assign-driver to change the driver.")
    with write_tx(conn):
        bus = _get_own_bus(conn, op_id, trip_id)
        if bus["retired_at"]:
            raise ApiError(409, "BUS_RETIRED", "This bus is retired. Restore it before editing.")
        updates: dict[str, Any] = {}
        if "bus_label" in provided:
            updates["bus_label"] = require_str(body.bus_label, "bus_label", 1, 30)
        if "registration" in provided:
            updates["registration"] = _normalise_registration(body.registration)
        if "capacity" in provided:
            updates["capacity"] = _capacity(body.capacity)
        new_label = updates.get("bus_label")
        new_registration = updates.get("registration")
        _check_bus_unique(
            conn,
            op_id,
            trip_id,
            new_label if new_label and new_label.lower() != bus["bus_label"].lower() else None,
            new_registration if new_registration and new_registration != bus["registration"].upper() else None,
        )
        if "route_id" in provided:
            route = _bus_route(conn, op_id, body.route_id)
            if route["id"] != bus["route_id"]:
                _require_parked(conn, bus)
                updates["route_id"] = route["id"]
                updates["frozen_progress"] = 0
        if updates:
            assignments = ", ".join(f"{column} = ?" for column in updates)
            conn.execute(f"UPDATE trips SET {assignments} WHERE trip_id = ?", (*updates.values(), trip_id))
    return {"bus": _bus_payload(conn, _get_own_bus(conn, op_id, trip_id))}


@router.post("/buses/{trip_id}/retire")
def retire_bus(trip_id: str, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    with write_tx(conn):
        bus = _get_own_bus(conn, op_id, trip_id)
        if bus["retired_at"]:
            raise ApiError(409, "BUS_RETIRED", "This bus is already retired.")
        _require_parked(conn, bus)
        conn.execute(
            "UPDATE trips SET retired_at = ?, driver_id = NULL WHERE trip_id = ?", (iso(utcnow()), trip_id)
        )
        conn.execute("UPDATE alerts SET active = 0 WHERE trip_id = ? AND active = 1", (trip_id,))
    return {"bus": _bus_payload(conn, _get_own_bus(conn, op_id, trip_id))}


@router.post("/buses/{trip_id}/restore")
def restore_bus(trip_id: str, ctx: dict = Depends(require_operator), conn: sqlite3.Connection = Depends(get_db)):
    op_id = ctx["operator"]["id"]
    with write_tx(conn):
        bus = _get_own_bus(conn, op_id, trip_id)
        if not bus["retired_at"]:
            raise ApiError(409, "BUS_NOT_RETIRED", "This bus isn't retired.")
        _bus_route(conn, op_id, bus["route_id"])
        _check_bus_unique(conn, op_id, trip_id, bus["bus_label"], bus["registration"].upper())
        conn.execute(
            "UPDATE trips SET retired_at = NULL, status = 'scheduled', frozen_progress = 0 WHERE trip_id = ?",
            (trip_id,),
        )
    return {"bus": _bus_payload(conn, _get_own_bus(conn, op_id, trip_id))}
