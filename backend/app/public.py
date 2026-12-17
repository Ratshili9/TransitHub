"""Public read endpoints: health, operators, routes, live feed and alerts."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from fastapi import Query

from . import __version__
from .catalog import live_trips, route_detail, route_summary, serialize_operator
from .core import ApiError, iso, utcnow
from .db import get_db
from .sim import get_active_alerts

router = APIRouter(prefix="/api", tags=["public"])


@router.get("/health")
def health():
    return {
        "status": "ok",
        "service": "transithub-api",
        "version": __version__,
        "time": iso(utcnow()),
    }


@router.get("/operators")
def list_operators(conn=Depends(get_db)):
    rows = conn.execute("SELECT * FROM operators ORDER BY rowid").fetchall()
    return {"operators": [serialize_operator(r) for r in rows]}


@router.get("/routes")
def list_routes(
    kind: Optional[str] = Query(default=None),
    operator_id: Optional[str] = Query(default=None),
    conn=Depends(get_db),
):
    clauses = []
    params: list = []
    if kind is not None and kind != "":
        clauses.append("kind = ?")
        params.append(kind)
    if operator_id is not None and operator_id != "":
        clauses.append("operator_id = ?")
        params.append(operator_id)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = conn.execute("SELECT * FROM routes" + where + " ORDER BY rowid", params).fetchall()
    now = utcnow()
    alert_rows = get_active_alerts(conn, now)
    alert_counts: dict[str, int] = {}
    for alert in alert_rows:
        if alert["route_id"]:
            alert_counts[alert["route_id"]] = alert_counts.get(alert["route_id"], 0) + 1
    return {
        "routes": [
            route_summary(conn, row, now, alert_count=alert_counts.get(row["id"], 0))
            for row in rows
        ]
    }


@router.get("/routes/{route_id}")
def get_route(route_id: str, conn=Depends(get_db)):
    row = conn.execute("SELECT * FROM routes WHERE id = ?", (route_id,)).fetchone()
    if row is None:
        raise ApiError(404, "ROUTE_NOT_FOUND", "We couldn't find that route.")
    return route_detail(conn, row, utcnow())


@router.get("/live")
def get_live(conn=Depends(get_db)):
    now = utcnow()
    return {
        "server_time": iso(now),
        "trips": live_trips(conn, now),
        "alerts": get_active_alerts(conn, now),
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
    )
    return {"alerts": alerts}
