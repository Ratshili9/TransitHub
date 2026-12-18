"""Rider reports: shared helpers for creation, resolution and serialisation.

Reporter device ids are stored only internally (``reporter_device_id``) for
rate limiting and are never returned by any endpoint.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from .core import ApiError, iso, new_id, new_report_reference
from .shapes import serialize_report

REPORT_CATEGORIES = ("reckless_driving", "rude_behaviour", "unsafe_vehicle", "missed_stop", "other")
REPORT_STATUSES = ("open", "resolved")
REPORT_FILTERS = ("open", "resolved", "all")
REPORT_RATE_LIMIT = 5
REPORT_RATE_WINDOW_MINUTES = 60

__all__ = [
    "REPORT_CATEGORIES", "REPORT_STATUSES", "REPORT_FILTERS", "REPORT_RATE_LIMIT",
    "serialize_report", "validate_category", "validate_message", "validate_status_filter",
    "validate_resolution_note", "next_report_reference", "new_report_id",
    "recent_report_count", "insert_report", "resolve_report_row",
]


def validate_category(value: Any) -> str:
    if value not in REPORT_CATEGORIES:
        raise ApiError(
            400, "VALIDATION",
            "category must be one of reckless_driving, rude_behaviour, unsafe_vehicle, missed_stop or other.",
        )
    return value


def validate_message(value: Any) -> str:
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION", "message must be text between 10 and 500 characters.")
    text = value.strip()
    if len(text) < 10 or len(text) > 500:
        raise ApiError(400, "VALIDATION", "message must be between 10 and 500 characters.")
    return text


def validate_status_filter(value: Optional[str]) -> str:
    status = value if value not in (None, "") else "all"
    if status not in REPORT_FILTERS:
        raise ApiError(400, "VALIDATION", "status must be one of open, resolved or all.")
    return status


def validate_resolution_note(value: Any) -> Optional[str]:
    """Optional note (0-300 chars); blank -> None."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION", "note must be text between 0 and 300 characters.")
    text = value.strip()
    if len(text) > 300:
        raise ApiError(400, "VALIDATION", "note must be at most 300 characters.")
    return text or None


def next_report_reference(conn) -> str:
    for _ in range(200):
        reference = new_report_reference()
        if conn.execute("SELECT 1 FROM reports WHERE reference = ?", (reference,)).fetchone() is None:
            return reference
    raise RuntimeError("Could not generate a unique report reference")


def new_report_id() -> str:
    return new_id("report", 12)


def recent_report_count(conn, device_id: str, since_iso: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM reports WHERE reporter_device_id = ? AND created_at >= ?",
        (device_id, since_iso),
    ).fetchone()
    return int(row["n"])


def insert_report(
    conn,
    *,
    category: str,
    message: str,
    operator_row,
    driver_row=None,
    trip_row=None,
    route_row=None,
    reporter_device_id: Optional[str],
    now: datetime,
):
    """Insert a report with operator/driver/trip/route snapshots; returns the row."""
    report_id = new_report_id()
    reference = next_report_reference(conn)
    now_iso = iso(now)
    conn.execute(
        """
        INSERT INTO reports(id, reference, category, message, status, created_at,
            resolved_at, resolution_note, operator_id, operator_name, driver_id,
            driver_name, trip_id, bus_label, route_id, route_code, route_name,
            reporter_device_id)
        VALUES (?, ?, ?, ?, 'open', ?, NULL, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_id, reference, category, message, now_iso,
            operator_row["id"], operator_row["name"],
            driver_row["id"] if driver_row is not None else None,
            driver_row["name"] if driver_row is not None else None,
            trip_row["trip_id"] if trip_row is not None else None,
            trip_row["bus_label"] if trip_row is not None else None,
            route_row["id"] if route_row is not None else None,
            route_row["code"] if route_row is not None else None,
            route_row["name"] if route_row is not None else None,
            reporter_device_id,
        ),
    )
    return conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()


def resolve_report_row(conn, report_row, note: Optional[str], now: datetime):
    """Mark an open report resolved (caller checks status + wraps the transaction)."""
    conn.execute(
        "UPDATE reports SET status = 'resolved', resolved_at = ?, resolution_note = ? WHERE id = ?",
        (iso(now), note, report_row["id"]),
    )
    return conn.execute("SELECT * FROM reports WHERE id = ?", (report_row["id"],)).fetchone()
