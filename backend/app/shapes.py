"""Pure row -> public JSON serialisers shared across routers (no DB access)."""
from __future__ import annotations

import json
from typing import Any


def serialize_operator(row) -> dict[str, Any]:
    """Public ``Operator`` (v0.2): never includes ``access_code``."""
    return {
        "id": row["id"],
        "name": row["name"],
        "short_name": row["short_name"],
        "tagline": row["tagline"],
        "color": row["color"],
        "kind": row["kind"],
        "description": row["description"],
        "operating_area": row["operating_area"],
        "province": row["province"],
        "since": int(row["since"]),
        "rating": float(row["rating"]),
        "status": row["status"],
    }


def serialize_operator_with_code(row) -> dict[str, Any]:
    """Operator shape for operator-login / admin responses (explicitly includes the code)."""
    data = serialize_operator(row)
    data["access_code"] = row["access_code"]
    return data


def serialize_driver_public(row) -> dict[str, Any]:
    """Public ``DriverPublic`` profile — no access code, status or operator id."""
    try:
        languages = json.loads(row["languages_json"] or "[]")
    except (TypeError, ValueError):
        languages = []
    if not isinstance(languages, list):
        languages = []
    return {
        "id": row["id"],
        "name": row["name"],
        "experience_years": int(row["experience_years"]),
        "rating": float(row["rating"]),
        "bio": row["bio"] or "",
        "languages": [str(item) for item in languages],
    }


UNASSIGNED_DRIVER: dict[str, Any] = {
    "id": "",
    "name": "Unassigned",
    "experience_years": 0,
    "rating": 0,
    "bio": "",
    "languages": [],
}


def unassigned_driver() -> dict[str, Any]:
    """Placeholder used when a live trip has no assigned driver (non-null DriverPublic)."""
    return dict(UNASSIGNED_DRIVER)


def serialize_region(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "status": row["status"],
        "sort_order": int(row["sort_order"]),
    }


def serialize_ad(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "advertiser": row["advertiser"],
        "title": row["title"],
        "body": row["body"],
        "cta_label": row["cta_label"],
        "cta_url": row["cta_url"],
        "placement": row["placement"],
        "status": row["status"],
        "starts_at": row["starts_at"],
        "ends_at": row["ends_at"],
        "click_count": int(row["click_count"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def serialize_report(row) -> dict[str, Any]:
    """``Report`` — deliberately excludes ``reporter_device_id``."""
    return {
        "id": row["id"],
        "reference": row["reference"],
        "category": row["category"],
        "message": row["message"],
        "status": row["status"],
        "created_at": row["created_at"],
        "resolved_at": row["resolved_at"],
        "resolution_note": row["resolution_note"],
        "operator_id": row["operator_id"],
        "operator_name": row["operator_name"],
        "driver_id": row["driver_id"],
        "driver_name": row["driver_name"],
        "trip_id": row["trip_id"],
        "bus_label": row["bus_label"],
        "route_id": row["route_id"],
        "route_code": row["route_code"],
        "route_name": row["route_name"],
    }
