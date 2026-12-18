"""Sponsored home-banner ads: validation + public in-window filtering helpers."""
from __future__ import annotations

from typing import Any, Optional
from urllib.parse import urlparse

from .core import ApiError, iso, parse_user_iso, require_str, utcnow
from .shapes import serialize_ad

AD_PLACEMENTS = ("home_banner",)
AD_STATUSES = ("active", "paused")


def validate_cta_url(value: Any) -> str:
    """External http(s) URL or in-app path starting with "/" (max 200 chars)."""
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION", "cta_url must be an http(s) URL or a path starting with '/'.")
    url = value.strip()
    if not url or len(url) > 200:
        raise ApiError(400, "VALIDATION", "cta_url must be between 1 and 200 characters.")
    if url.startswith("/"):
        if url.startswith("//"):
            raise ApiError(400, "VALIDATION", "cta_url must be an in-app path starting with a single '/' or an http(s) URL.")
        return url
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return url
    raise ApiError(400, "VALIDATION", "cta_url must be an http(s) URL or a path starting with '/'.")


def parse_optional_dt(value: Any, field: str) -> Optional[str]:
    """Optional ISO timestamp: None/blank -> None, else normalised UTC ISO string."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return parse_user_iso(value, field)


def ad_is_live(row, now_iso: str) -> bool:
    """Status active AND inside the schedule window [starts_at, ends_at]."""
    if row["status"] != "active":
        return False
    starts_at = row["starts_at"]
    ends_at = row["ends_at"]
    if starts_at is not None and starts_at > now_iso:
        return False
    if ends_at is not None and ends_at < now_iso:
        return False
    return True


def next_ad_id(conn) -> str:
    highest = 0
    for row in conn.execute("SELECT id FROM ads").fetchall():
        value = row["id"]
        if value.startswith("ad-"):
            try:
                highest = max(highest, int(value.split("-", 1)[1]))
            except ValueError:
                continue
    return f"ad-{highest + 1:03d}"


def list_public_ads(conn, now, placement: Optional[str] = None) -> list[dict[str, Any]]:
    """Active, in-window ads ordered by created_at (oldest first)."""
    now_iso = iso(now)
    sql = (
        "SELECT * FROM ads WHERE status = 'active' "
        "AND (starts_at IS NULL OR starts_at <= ?) AND (ends_at IS NULL OR ends_at >= ?)"
    )
    params: list[Any] = [now_iso, now_iso]
    if placement is not None and placement != "":
        sql += " AND placement = ?"
        params.append(placement)
    sql += " ORDER BY created_at, id"
    rows = conn.execute(sql, params).fetchall()
    return [serialize_ad(r) for r in rows]


def validate_ad_create(body) -> dict[str, Any]:
    advertiser = require_str(body.advertiser, "advertiser", 2, 50)
    title = require_str(body.title, "title", 2, 60)
    ad_body = require_str(body.body, "body", 5, 160)
    cta_label = require_str(body.cta_label, "cta_label", 1, 24)
    cta_url = validate_cta_url(body.cta_url)
    starts_at = parse_optional_dt(body.starts_at, "starts_at")
    ends_at = parse_optional_dt(body.ends_at, "ends_at")
    if starts_at and ends_at and ends_at <= starts_at:
        raise ApiError(400, "VALIDATION", "ends_at must be after starts_at.")
    return {
        "advertiser": advertiser,
        "title": title,
        "body": ad_body,
        "cta_label": cta_label,
        "cta_url": cta_url,
        "placement": "home_banner",
        "status": "active",
        "starts_at": starts_at,
        "ends_at": ends_at,
    }


def validate_ad_patch(row, body) -> dict[str, Any]:
    """Validate a partial ad update; returns only the fields to update."""
    provided = body.model_fields_set
    updates: dict[str, Any] = {}
    for field, min_len, max_len in (
        ("advertiser", 2, 50), ("title", 2, 60), ("body", 5, 160), ("cta_label", 1, 24),
    ):
        if field in provided:
            updates[field] = require_str(getattr(body, field), field, min_len, max_len)
    if "cta_url" in provided:
        updates["cta_url"] = validate_cta_url(body.cta_url)
    if "status" in provided:
        status = body.status
        if status not in AD_STATUSES:
            raise ApiError(400, "VALIDATION", "status must be 'active' or 'paused'.")
        updates["status"] = status
    starts_at = row["starts_at"]
    ends_at = row["ends_at"]
    if "starts_at" in provided:
        starts_at = parse_optional_dt(body.starts_at, "starts_at")
        updates["starts_at"] = starts_at
    if "ends_at" in provided:
        ends_at = parse_optional_dt(body.ends_at, "ends_at")
        updates["ends_at"] = ends_at
    if starts_at and ends_at and ends_at <= starts_at:
        raise ApiError(400, "VALIDATION", "ends_at must be after starts_at.")
    return updates


# ``utcnow`` is imported for callers that want a single clock helper alongside ads.
__all__ = [
    "AD_PLACEMENTS", "AD_STATUSES", "serialize_ad", "validate_cta_url", "parse_optional_dt",
    "ad_is_live", "next_ad_id", "list_public_ads", "validate_ad_create", "validate_ad_patch",
    "utcnow",
]
