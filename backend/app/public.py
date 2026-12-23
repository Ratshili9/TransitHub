"""Public / passenger read endpoints + regions, ads, operator profiles and rider reports."""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query, Request

from . import __version__
from .ads import list_public_ads
from .catalog import (
    live_trips,
    route_detail,
    route_summary,
    serialize_operator,
    visible_operator_row,
    visible_operator_rows,
)
from .core import ApiError, iso, sast_day_bounds, utcnow
from .db import get_db, write_tx
from .reports_logic import (
    REPORT_RATE_LIMIT,
    REPORT_RATE_WINDOW_MINUTES,
    insert_report,
    recent_report_count,
    serialize_report,
    validate_category,
    validate_message,
)
from .schemas import ReportCreateBody
from .shapes import serialize_ad, serialize_driver_public, serialize_region
from .sim import get_active_alerts

router = APIRouter(prefix="/api", tags=["public"])


# --------------------------------------------------------------------------- #
# Health / regions
# --------------------------------------------------------------------------- #
@router.get("/health")
def health():
    return {
        "status": "ok",
        "service": "transithub-api",
        "version": __version__,
        "time": iso(utcnow()),
    }


@router.get("/regions")
def list_regions(conn=Depends(get_db)):
    rows = conn.execute("SELECT * FROM regions ORDER BY sort_order, id").fetchall()
    return {"regions": [serialize_region(r) for r in rows]}


# --------------------------------------------------------------------------- #
# Operators (public: active + live region only)
# --------------------------------------------------------------------------- #
@router.get("/operators")
def list_operators(conn=Depends(get_db)):
    rows = visible_operator_rows(conn)
    return {"operators": [serialize_operator(r) for r in rows]}


@router.get("/operators/{operator_id}")
def get_operator_profile(operator_id: str, conn=Depends(get_db)):
    operator = visible_operator_row(conn, operator_id)
    if operator is None:
        raise ApiError(404, "OPERATOR_NOT_FOUND", "This operator isn't on TransitHub right now.")
    now = utcnow()
    day_start, day_end = sast_day_bounds(now)
    route_rows = conn.execute(
        "SELECT * FROM routes WHERE operator_id = ? AND archived_at IS NULL ORDER BY sort_order, id",
        (operator_id,),
    ).fetchall()
    alerts = get_active_alerts(conn, now, operator_id=operator_id, visible_only=True)
    alert_counts: dict[str, int] = {}
    for alert in alerts:
        if alert["route_id"]:
            alert_counts[alert["route_id"]] = alert_counts.get(alert["route_id"], 0) + 1
    routes = [route_summary(conn, row, now, alert_count=alert_counts.get(row["id"], 0)) for row in route_rows]
    driver_rows = conn.execute(
        "SELECT * FROM drivers WHERE operator_id = ? AND status = 'active' ORDER BY sort_order, id",
        (operator_id,),
    ).fetchall()
    live_buses = int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM trips t JOIN routes r ON r.id = t.route_id "
            "WHERE r.operator_id = ? AND t.status = 'running'",
            (operator_id,),
        ).fetchone()["n"]
    )
    passengers_today = int(
        conn.execute(
            "SELECT COALESCE(SUM(passengers), 0) AS n FROM boarding_log "
            "WHERE operator_id = ? AND created_at >= ? AND created_at < ?",
            (operator_id, day_start, day_end),
        ).fetchone()["n"]
    )
    return {
        "operator": serialize_operator(operator),
        "stats": {
            "routes": len(route_rows),
            "live_buses": live_buses,
            "drivers": len(driver_rows),
            "passengers_today": passengers_today,
        },
        "routes": routes,
        "drivers": [serialize_driver_public(r) for r in driver_rows],
    }


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
_VISIBLE_ROUTES = """
    SELECT r.* FROM routes r
    JOIN operators o ON o.id = r.operator_id
    JOIN regions rg ON rg.name = o.province
    WHERE o.status = 'active' AND rg.status = 'live' AND r.archived_at IS NULL
"""


@router.get("/routes")
def list_routes(
    kind: Optional[str] = Query(default=None),
    operator_id: Optional[str] = Query(default=None),
    conn=Depends(get_db),
):
    sql = _VISIBLE_ROUTES
    params: list[Any] = []
    if kind is not None and kind != "":
        sql += " AND r.kind = ?"
        params.append(kind)
    if operator_id is not None and operator_id != "":
        sql += " AND r.operator_id = ?"
        params.append(operator_id)
    sql += " ORDER BY r.sort_order, r.id"
    rows = conn.execute(sql, params).fetchall()
    now = utcnow()
    alert_counts: dict[str, int] = {}
    for alert in get_active_alerts(conn, now, visible_only=True):
        if alert["route_id"]:
            alert_counts[alert["route_id"]] = alert_counts.get(alert["route_id"], 0) + 1
    return {
        "routes": [
            route_summary(conn, row, now, alert_count=alert_counts.get(row["id"], 0)) for row in rows
        ]
    }


@router.get("/routes/{route_id}")
def get_route(route_id: str, conn=Depends(get_db)):
    row = conn.execute(_VISIBLE_ROUTES + " AND r.id = ?", (route_id,)).fetchone()
    if row is None:
        raise ApiError(404, "ROUTE_NOT_FOUND", "We couldn't find that route.")
    return route_detail(conn, row, utcnow())


# --------------------------------------------------------------------------- #
# Live feed + alerts (visible operators only)
# --------------------------------------------------------------------------- #
@router.get("/live")
def get_live(conn=Depends(get_db)):
    now = utcnow()
    return {
        "server_time": iso(now),
        "trips": live_trips(conn, now),
        "alerts": get_active_alerts(conn, now, visible_only=True),
    }


@router.get("/alerts")
def list_alerts(
    operator_id: Optional[str] = Query(default=None),
    route_id: Optional[str] = Query(default=None),
    conn=Depends(get_db),
):
    now = utcnow()
    alerts = get_active_alerts(
        conn,
        now,
        operator_id=(operator_id or None),
        route_id=(route_id or None),
        visible_only=True,
    )
    return {"alerts": alerts}


# --------------------------------------------------------------------------- #
# Sponsored ads
# --------------------------------------------------------------------------- #
@router.get("/ads")
def get_ads(placement: Optional[str] = Query(default=None), conn=Depends(get_db)):
    return {"ads": list_public_ads(conn, utcnow(), placement=placement)}


@router.post("/ads/{ad_id}/click")
def click_ad(ad_id: str, conn=Depends(get_db)):
    row = conn.execute("SELECT id FROM ads WHERE id = ?", (ad_id,)).fetchone()
    if row is None:
        raise ApiError(404, "AD_NOT_FOUND", "We couldn't find that ad.")
    with write_tx(conn):
        conn.execute("UPDATE ads SET click_count = click_count + 1 WHERE id = ?", (ad_id,))
    return {"ok": True}


# --------------------------------------------------------------------------- #
# Rider reports (public; optional X-Device-Id for rate limiting only)
# --------------------------------------------------------------------------- #
@router.post("/reports", status_code=201)
def create_report(body: ReportCreateBody, request: Request, conn=Depends(get_db)):
    raw_device = request.headers.get("x-device-id")
    device_id = raw_device.strip() if raw_device and raw_device.strip() else None
    if device_id is not None and len(device_id) > 128:
        raise ApiError(400, "VALIDATION", "X-Device-Id must be at most 128 characters.")

    category = validate_category(body.category)
    message = validate_message(body.message)

    def _id_field(value: Any, field: str) -> Optional[str]:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ApiError(400, "VALIDATION", f"{field} must be text.")
        return value.strip() or None

    trip_id = _id_field(body.trip_id, "trip_id")
    driver_id = _id_field(body.driver_id, "driver_id")
    operator_id = _id_field(body.operator_id, "operator_id")
    if not (trip_id or driver_id or operator_id):
        raise ApiError(400, "VALIDATION", "Provide a trip_id, driver_id or operator_id with the report.")

    pass_reference: Optional[str] = None
    if body.pass_reference is not None:
        if not isinstance(body.pass_reference, str):
            raise ApiError(400, "VALIDATION", "pass_reference must be text.")
        pass_reference = body.pass_reference.strip() or None

    now = utcnow()
    with write_tx(conn):
        # Rolling-hour rate limit per device id (missing header = no per-device limit).
        if device_id is not None:
            since = iso(now - timedelta(minutes=REPORT_RATE_WINDOW_MINUTES))
            if recent_report_count(conn, device_id, since) >= REPORT_RATE_LIMIT:
                raise ApiError(
                    429,
                    "TOO_MANY_REPORTS",
                    "You've already sent 5 reports in the last hour. Please try again later.",
                )
        if pass_reference is not None:
            known = conn.execute(
                "SELECT 1 FROM passes WHERE reference = ?", (pass_reference,)
            ).fetchone()
            if known is None:
                raise ApiError(400, "VALIDATION", "pass_reference doesn't match a pass.")

        operator_row = driver_row = trip_row = route_row = None
        if trip_id is not None:
            # trip_id wins: derive driver/operator/trip/route/bus from the trip.
            trip_row = conn.execute("SELECT * FROM trips WHERE trip_id = ?", (trip_id,)).fetchone()
            if trip_row is None:
                raise ApiError(404, "TARGET_NOT_FOUND", "We couldn't find that trip.")
            route_row = conn.execute(
                "SELECT * FROM routes WHERE id = ?", (trip_row["route_id"],)
            ).fetchone()
            operator_row = conn.execute(
                "SELECT * FROM operators WHERE id = ?", (route_row["operator_id"],)
            ).fetchone()
            if trip_row["driver_id"]:
                driver_row = conn.execute(
                    "SELECT * FROM drivers WHERE id = ?", (trip_row["driver_id"],)
                ).fetchone()
        elif driver_id is not None:
            driver_row = conn.execute("SELECT * FROM drivers WHERE id = ?", (driver_id,)).fetchone()
            if driver_row is None:
                raise ApiError(404, "TARGET_NOT_FOUND", "We couldn't find that driver.")
            operator_row = conn.execute(
                "SELECT * FROM operators WHERE id = ?", (driver_row["operator_id"],)
            ).fetchone()
        else:
            operator_row = conn.execute(
                "SELECT * FROM operators WHERE id = ?", (operator_id,)
            ).fetchone()
        if operator_row is None:
            raise ApiError(404, "TARGET_NOT_FOUND", "We couldn't find that operator.")

        row = insert_report(
            conn,
            category=category,
            message=message,
            operator_row=operator_row,
            driver_row=driver_row,
            trip_row=trip_row,
            route_row=route_row,
            reporter_device_id=device_id,
            now=now,
        )
    return {"report": serialize_report(row)}
