"""Platform-owner (admin) console endpoints: overview, operators onboarding/suspension,
starter-network cloning, ads CRUD, regions rollout and reports.

All endpoints require an admin bearer token (see auth.py); login is in auth.py.
"""
from __future__ import annotations

import sqlite3
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query

from .ads import (
    ad_is_live,
    next_ad_id,
    validate_ad_create,
    validate_ad_patch,
)
from .auth import require_admin
from .core import (
    HEX_COLOR_RE,
    SAST,
    ApiError,
    is_int,
    is_number,
    iso,
    new_operator_access_code,
    require_str,
    sast_day_bounds,
    slugify,
    utcnow,
)
from .db import get_db, write_tx
from .operator import unique_driver_code
from .reports_logic import (
    resolve_report_row,
    serialize_report,
    validate_resolution_note,
    validate_status_filter,
)
from .schemas import (
    AdCreateBody,
    AdPatchBody,
    OperatorCreateBody,
    RegionPatchBody,
    ResolveReportBody,
)
from .shapes import serialize_ad, serialize_operator, serialize_operator_with_code, serialize_region
from .sim import get_active_alerts, next_alert_id

router = APIRouter(prefix="/api/admin", tags=["admin"])

KINDS = ("local", "long_distance")
REGION_STATUSES = ("live", "coming_soon")
DEFAULT_COLOR = "#0E6B4F"
DEFAULT_RATING = 4.8
DEFAULT_ON_TIME = 90


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _get_operator(conn, operator_id: str):
    row = conn.execute("SELECT * FROM operators WHERE id = ?", (operator_id,)).fetchone()
    if row is None:
        raise ApiError(404, "OPERATOR_NOT_FOUND", "We couldn't find that operator.")
    return row


def _unique_slug(conn, name: str) -> str:
    base = slugify(name)
    candidate = base
    suffix = 2
    while conn.execute("SELECT 1 FROM operators WHERE id = ?", (candidate,)).fetchone() is not None:
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def _unique_operator_code(conn, name: str) -> str:
    for _ in range(200):
        code = new_operator_access_code(name)
        if conn.execute("SELECT 1 FROM operators WHERE access_code = ?", (code,)).fetchone() is None:
            return code
    raise RuntimeError("Could not generate a unique operator access code")


def _unique_route_code(conn, prefix: str, start: int = 1) -> str:
    number = start
    while True:
        code = f"{prefix}{number}"
        if conn.execute("SELECT 1 FROM routes WHERE code = ?", (code,)).fetchone() is None:
            return code
        number += 1


def _operator_summary(conn, op_row, now, day_start: str, day_end: str) -> dict[str, Any]:
    """``AdminOperatorSummary``: extended Operator + access code + counts + live flag."""
    op = dict(op_row)
    op_id = op["id"]
    routes_count = int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM routes WHERE operator_id = ? AND archived_at IS NULL", (op_id,)
        ).fetchone()["n"]
    )
    buses_count = int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM trips t JOIN routes r ON r.id = t.route_id "
            "WHERE r.operator_id = ? AND t.retired_at IS NULL",
            (op_id,),
        ).fetchone()["n"]
    )
    drivers_count = int(
        conn.execute("SELECT COUNT(*) AS n FROM drivers WHERE operator_id = ?", (op_id,)).fetchone()["n"]
    )
    passengers_today = int(
        conn.execute(
            "SELECT COALESCE(SUM(passengers), 0) AS n FROM boarding_log "
            "WHERE operator_id = ? AND created_at >= ? AND created_at < ?",
            (op_id, day_start, day_end),
        ).fetchone()["n"]
    )
    sold = conn.execute(
        """
        SELECT COUNT(*) AS sold, COALESCE(SUM(p.total_credits), 0) AS credits
        FROM passes p JOIN routes r ON r.id = p.route_id
        WHERE r.operator_id = ? AND p.status NOT IN ('cancelled', 'expired')
          AND p.created_at >= ? AND p.created_at < ?
        """,
        (op_id, day_start, day_end),
    ).fetchone()
    open_reports = int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM reports WHERE operator_id = ? AND status = 'open'", (op_id,)
        ).fetchone()["n"]
    )
    active_alerts = len(get_active_alerts(conn, now, operator_id=op_id))
    region = conn.execute("SELECT status FROM regions WHERE name = ?", (op["province"],)).fetchone()
    live = bool(op["status"] == "active" and region is not None and region["status"] == "live")
    payload = serialize_operator_with_code(op)
    payload.update({
        "routes_count": routes_count,
        "buses_count": buses_count,
        "drivers_count": drivers_count,
        "passengers_today": passengers_today,
        "passes_sold_today": int(sold["sold"]),
        "credits_redeemed_today": int(sold["credits"]),
        "open_reports": open_reports,
        "active_alerts": active_alerts,
        "live": live,
    })
    return payload


def _all_operator_summaries(conn, now, day_start: str, day_end: str) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM operators").fetchall()
    summaries = [_operator_summary(conn, r, now, day_start, day_end) for r in rows]
    # Active first, then by name (explicit contract ordering).
    summaries.sort(key=lambda s: (0 if s["status"] == "active" else 1, s["name"].lower()))
    return summaries


def _summary_for(conn, operator_id: str, now=None) -> dict[str, Any]:
    now = now or utcnow()
    day_start, day_end = sast_day_bounds(now)
    row = _get_operator(conn, operator_id)
    return _operator_summary(conn, row, now, day_start, day_end)


def _regions(conn) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM regions ORDER BY sort_order, id").fetchall()
    return [serialize_region(r) for r in rows]


def _ads_newest_first(conn) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM ads ORDER BY created_at DESC, id DESC").fetchall()
    return [serialize_ad(r) for r in rows]


# --------------------------------------------------------------------------- #
# Starter-network cloning
# --------------------------------------------------------------------------- #
def _clone_starter_network(conn, new_op, template, now_iso: str) -> None:
    """Clone a template operator's routes, trips and drivers for a new operator.

    New route ids ``<slug>-r1..``, new codes from a 2-letter prefix + number,
    new trip ids ``<slug>-t1..``, bus labels ``Bus 201..``, registrations
    ``DEMO 0x L``, one fresh driver per trip (fresh access code). Never copies
    passes, wallets, alerts, reports or analytics. Trips start running at
    progress 0 with crowding 'seats' and no walk-ups.
    """
    slug = new_op["id"]
    letters = "".join(ch for ch in slug.upper() if ch.isalpha())[:2]
    prefix = letters if len(letters) == 2 else (letters + "X")[:2]

    template_routes = conn.execute(
        "SELECT * FROM routes WHERE operator_id = ? AND archived_at IS NULL ORDER BY sort_order, id",
        (template["id"],),
    ).fetchall()
    route_map: dict[str, str] = {}
    next_code_number = 1
    for index, tr in enumerate(template_routes, start=1):
        new_route_id = f"{slug}-r{index}"
        route_code = _unique_route_code(conn, prefix, next_code_number)
        next_code_number += 1
        if tr["color"].lower() == template["color"].lower():
            color = new_op["color"]
        else:
            color = tr["color"]
        conn.execute(
            """
            INSERT INTO routes(id, code, name, kind, operator_id, fare_credits, color,
                frequency_minutes, headway_text, operates, days, first_bus, last_bus,
                duration_minutes, sim_duration_seconds, description, booking_enabled,
                booking_note, on_time_percent, path_json, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_route_id, route_code, tr["name"], tr["kind"], new_op["id"], tr["fare_credits"],
                color, tr["frequency_minutes"], tr["headway_text"], tr["operates"], tr["days"],
                tr["first_bus"], tr["last_bus"], tr["duration_minutes"], tr["sim_duration_seconds"],
                tr["description"], tr["booking_enabled"], tr["booking_note"], tr["on_time_percent"],
                tr["path_json"], index,
            ),
        )
        for stop in conn.execute(
            "SELECT * FROM route_stops WHERE route_id = ? ORDER BY ord", (tr["id"],)
        ).fetchall():
            conn.execute(
                "INSERT INTO route_stops(route_id, stop_id, ord, minutes_from_origin, frac) "
                "VALUES (?, ?, ?, ?, ?)",
                (new_route_id, stop["stop_id"], stop["ord"], stop["minutes_from_origin"], stop["frac"]),
            )
        route_map[tr["id"]] = new_route_id

    template_trips = conn.execute(
        """
        SELECT t.* FROM trips t JOIN routes r ON r.id = t.route_id
        WHERE r.operator_id = ? AND r.archived_at IS NULL AND t.retired_at IS NULL
        ORDER BY r.sort_order, t.sort_order, t.trip_id
        """,
        (template["id"],),
    ).fetchall()
    for index, tt in enumerate(template_trips, start=1):
        new_trip_id = f"{slug}-t{index}"
        new_route_id = route_map[tt["route_id"]]
        new_driver_id: Optional[str] = None
        if tt["driver_id"]:
            template_driver = conn.execute(
                "SELECT * FROM drivers WHERE id = ?", (tt["driver_id"],)
            ).fetchone()
            if template_driver is not None:
                new_driver_id = f"{slug}-drv{index}"
                conn.execute(
                    """
                    INSERT INTO drivers(id, operator_id, name, experience_years, rating, bio,
                        languages_json, access_code, status, created_at, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
                    """,
                    (
                        new_driver_id, new_op["id"], template_driver["name"],
                        template_driver["experience_years"], template_driver["rating"],
                        template_driver["bio"], template_driver["languages_json"],
                        unique_driver_code(conn), now_iso, index,
                    ),
                )
        conn.execute(
            """
            INSERT INTO trips(trip_id, route_id, bus_id, bus_label, registration, driver_id,
                capacity, status, started_at, frozen_progress, crowding, run_id, created_at,
                sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'running', ?, 0, 'seats', 1, ?, ?)
            """,
            (
                new_trip_id, new_route_id, f"bus-{slug}-{index:02d}", f"Bus {200 + index}",
                f"DEMO {index:02d} L", new_driver_id, tt["capacity"], now_iso, now_iso, index,
            ),
        )
        conn.execute(
            "INSERT INTO walkups(trip_id, boardings, alightings) VALUES (?, 0, 0)", (new_trip_id,)
        )


# --------------------------------------------------------------------------- #
# Overview + operators
# --------------------------------------------------------------------------- #
@router.get("/overview")
def get_overview(ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)):
    now = utcnow()
    now_iso = iso(now)
    day_start, day_end = sast_day_bounds(now)
    summaries = _all_operator_summaries(conn, now, day_start, day_end)
    regions = _regions(conn)
    ads_rows = conn.execute("SELECT * FROM ads ORDER BY created_at DESC, id DESC").fetchall()
    ads = [serialize_ad(r) for r in ads_rows]
    report_rows = conn.execute(
        "SELECT * FROM reports ORDER BY created_at DESC, id DESC LIMIT 8"
    ).fetchall()
    open_reports = int(
        conn.execute("SELECT COUNT(*) AS n FROM reports WHERE status = 'open'").fetchone()["n"]
    )
    active_trips = int(
        conn.execute("SELECT COUNT(*) AS n FROM trips WHERE status = 'running'").fetchone()["n"]
    )
    return {
        "generated_at": now_iso,
        "kpis": {
            "operators_total": len(summaries),
            "operators_active": sum(1 for s in summaries if s["status"] == "active"),
            "routes": sum(s["routes_count"] for s in summaries),
            "buses": sum(s["buses_count"] for s in summaries),
            "active_trips": active_trips,
            "passengers_today": sum(s["passengers_today"] for s in summaries),
            "passes_sold_today": sum(s["passes_sold_today"] for s in summaries),
            "credits_redeemed_today": sum(s["credits_redeemed_today"] for s in summaries),
            "open_reports": open_reports,
            "active_alerts": len(get_active_alerts(conn, now, active_operators_only=True)),
            "active_ads": sum(1 for r in ads_rows if ad_is_live(r, now_iso)),
            "live_regions": sum(1 for r in regions if r["status"] == "live"),
        },
        "operators": summaries,
        "regions": regions,
        "ads": ads,
        "recent_reports": [serialize_report(r) for r in report_rows],
        "active_alerts": get_active_alerts(conn, now, active_operators_only=True, limit=10),
    }


@router.get("/operators")
def list_operators(ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)):
    now = utcnow()
    day_start, day_end = sast_day_bounds(now)
    return {"operators": _all_operator_summaries(conn, now, day_start, day_end)}


@router.post("/operators", status_code=201)
def create_operator(
    body: OperatorCreateBody,
    ctx: dict = Depends(require_admin),
    conn: sqlite3.Connection = Depends(get_db),
):
    now = utcnow()
    now_iso = iso(now)
    current_year = now.astimezone(SAST).year

    name = require_str(body.name, "name", 2, 60)
    tagline = require_str(body.tagline, "tagline", 2, 80)
    kind = body.kind
    if kind not in KINDS:
        raise ApiError(400, "VALIDATION", "kind must be 'local' or 'long_distance'.")
    if not isinstance(body.province, str) or not body.province.strip():
        raise ApiError(400, "VALIDATION", "province must match a region name.")
    regions = conn.execute("SELECT * FROM regions ORDER BY sort_order, id").fetchall()
    region = next(
        (r for r in regions if r["name"].lower() == body.province.strip().lower()), None
    )
    if region is None:
        raise ApiError(400, "VALIDATION", "province must match a region name.")
    operating_area = require_str(body.operating_area, "operating_area", 2, 60)
    color = DEFAULT_COLOR if body.color is None else body.color
    if not isinstance(color, str) or not HEX_COLOR_RE.fullmatch(color.strip()):
        raise ApiError(400, "VALIDATION", "color must be a hex colour like #0E6B4F.")
    color = color.strip().upper()
    description = require_str(body.description, "description", 10, 300)

    since = current_year if body.since is None else body.since
    if not is_int(since) or since < 1990 or since > current_year:
        raise ApiError(400, "VALIDATION", f"since must be a whole year between 1990 and {current_year}.")
    rating = DEFAULT_RATING if body.rating is None else body.rating
    if not is_number(rating) or rating < 0 or rating > 5:
        raise ApiError(400, "VALIDATION", "rating must be a number between 0 and 5.")
    rating = float(rating)

    starter_network = body.starter_network
    if isinstance(starter_network, str) and not starter_network.strip():
        starter_network = None
    if starter_network is not None and not isinstance(starter_network, str):
        raise ApiError(400, "VALIDATION", "starter_network must be polokwane-metro, limpopo-coaches or null.")
    template = None
    if starter_network is not None:
        template = conn.execute(
            "SELECT * FROM operators WHERE id = ?", (starter_network.strip(),)
        ).fetchone()
        if template is None:
            raise ApiError(400, "VALIDATION", "starter_network template doesn't exist.")

    with write_tx(conn):
        operator_id = _unique_slug(conn, name)
        access_code = _unique_operator_code(conn, name)
        max_sort = conn.execute("SELECT COALESCE(MAX(sort_order), 0) AS m FROM operators").fetchone()["m"]
        on_time = int(template["on_time_percent"]) if template is not None else DEFAULT_ON_TIME
        conn.execute(
            """
            INSERT INTO operators(id, name, short_name, tagline, color, kind, description,
                operating_area, province, since, rating, status, access_code,
                on_time_percent, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)
            """,
            (
                operator_id, name, name, tagline, color, kind, description, operating_area,
                region["name"], since, rating, access_code, on_time, int(max_sort) + 1,
            ),
        )
        new_op = conn.execute("SELECT * FROM operators WHERE id = ?", (operator_id,)).fetchone()
        if template is not None:
            _clone_starter_network(conn, new_op, template, now_iso)
    return {"operator": _summary_for(conn, operator_id, now)}


@router.post("/operators/{operator_id}/suspend")
def suspend_operator(
    operator_id: str, ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)
):
    _get_operator(conn, operator_id)
    with write_tx(conn):
        conn.execute("UPDATE operators SET status = 'suspended' WHERE id = ?", (operator_id,))
        # Kill operator + driver sessions immediately.
        conn.execute("DELETE FROM sessions WHERE operator_id = ?", (operator_id,))
    return {"operator": _summary_for(conn, operator_id)}


@router.post("/operators/{operator_id}/activate")
def activate_operator(
    operator_id: str, ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)
):
    _get_operator(conn, operator_id)
    with write_tx(conn):
        conn.execute("UPDATE operators SET status = 'active' WHERE id = ?", (operator_id,))
    return {"operator": _summary_for(conn, operator_id)}


@router.post("/operators/{operator_id}/rotate-code")
def rotate_operator_code(
    operator_id: str, ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)
):
    operator = _get_operator(conn, operator_id)
    with write_tx(conn):
        new_code = _unique_operator_code(conn, operator["name"])
        conn.execute("UPDATE operators SET access_code = ? WHERE id = ?", (new_code, operator_id))
        # The old company code stops working immediately (operator sessions removed).
        conn.execute(
            "DELETE FROM sessions WHERE role = 'operator' AND subject_id = ?", (operator_id,)
        )
    return {"operator": _summary_for(conn, operator_id)}


# --------------------------------------------------------------------------- #
# Ads
# --------------------------------------------------------------------------- #
@router.get("/ads")
def admin_list_ads(ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)):
    return {"ads": _ads_newest_first(conn)}


@router.post("/ads", status_code=201)
def admin_create_ad(
    body: AdCreateBody, ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)
):
    data = validate_ad_create(body)
    now = utcnow()
    now_iso = iso(now)
    with write_tx(conn):
        ad_id = next_ad_id(conn)
        conn.execute(
            """
            INSERT INTO ads(id, advertiser, title, body, cta_label, cta_url, placement,
                status, starts_at, ends_at, click_count, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                ad_id, data["advertiser"], data["title"], data["body"], data["cta_label"],
                data["cta_url"], data["placement"], data["status"], data["starts_at"],
                data["ends_at"], now_iso, now_iso,
            ),
        )
    row = conn.execute("SELECT * FROM ads WHERE id = ?", (ad_id,)).fetchone()
    return {"ad": serialize_ad(row)}


@router.patch("/ads/{ad_id}")
def admin_update_ad(
    ad_id: str,
    body: AdPatchBody,
    ctx: dict = Depends(require_admin),
    conn: sqlite3.Connection = Depends(get_db),
):
    row = conn.execute("SELECT * FROM ads WHERE id = ?", (ad_id,)).fetchone()
    if row is None:
        raise ApiError(404, "AD_NOT_FOUND", "We couldn't find that ad.")
    updates = validate_ad_patch(row, body)
    with write_tx(conn):
        if updates:
            updates["updated_at"] = iso(utcnow())
            columns = ", ".join(f"{column} = ?" for column in updates)
            conn.execute(f"UPDATE ads SET {columns} WHERE id = ?", [*updates.values(), ad_id])
    fresh = conn.execute("SELECT * FROM ads WHERE id = ?", (ad_id,)).fetchone()
    return {"ad": serialize_ad(fresh)}


@router.delete("/ads/{ad_id}")
def admin_delete_ad(
    ad_id: str, ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)
):
    row = conn.execute("SELECT id FROM ads WHERE id = ?", (ad_id,)).fetchone()
    if row is None:
        raise ApiError(404, "AD_NOT_FOUND", "We couldn't find that ad.")
    with write_tx(conn):
        conn.execute("DELETE FROM ads WHERE id = ?", (ad_id,))
    return {"ok": True}


# --------------------------------------------------------------------------- #
# Regions
# --------------------------------------------------------------------------- #
@router.get("/regions")
def admin_list_regions(ctx: dict = Depends(require_admin), conn: sqlite3.Connection = Depends(get_db)):
    return {"regions": _regions(conn)}


@router.patch("/regions/{region_id}")
def admin_update_region(
    region_id: str,
    body: RegionPatchBody,
    ctx: dict = Depends(require_admin),
    conn: sqlite3.Connection = Depends(get_db),
):
    status = body.status
    if status not in REGION_STATUSES:
        raise ApiError(400, "VALIDATION", "status must be 'live' or 'coming_soon'.")
    row = conn.execute("SELECT * FROM regions WHERE id = ?", (region_id,)).fetchone()
    if row is None:
        raise ApiError(404, "REGION_NOT_FOUND", "We couldn't find that region.")
    with write_tx(conn):
        conn.execute("UPDATE regions SET status = ? WHERE id = ?", (status, region_id))
    fresh = conn.execute("SELECT * FROM regions WHERE id = ?", (region_id,)).fetchone()
    return {"region": serialize_region(fresh)}


# --------------------------------------------------------------------------- #
# Reports (all operators)
# --------------------------------------------------------------------------- #
@router.get("/reports")
def admin_list_reports(
    status: Optional[str] = Query(default=None),
    ctx: dict = Depends(require_admin),
    conn: sqlite3.Connection = Depends(get_db),
):
    status_filter = validate_status_filter(status)
    sql = "SELECT * FROM reports"
    params: list[Any] = []
    if status_filter != "all":
        sql += " WHERE status = ?"
        params.append(status_filter)
    sql += " ORDER BY created_at DESC, id DESC"
    rows = conn.execute(sql, params).fetchall()
    return {"reports": [serialize_report(r) for r in rows]}


@router.post("/reports/{report_id}/resolve")
def admin_resolve_report(
    report_id: str,
    body: ResolveReportBody,
    ctx: dict = Depends(require_admin),
    conn: sqlite3.Connection = Depends(get_db),
):
    note = validate_resolution_note(body.note)
    now = utcnow()
    with write_tx(conn):
        report = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if report is None:
            raise ApiError(404, "REPORT_NOT_FOUND", "We couldn't find that report.")
        if report["status"] == "resolved":
            raise ApiError(409, "ALREADY_RESOLVED", "This report has already been resolved.")
        updated = resolve_report_row(conn, report, note, now)
    return {"report": serialize_report(updated)}
