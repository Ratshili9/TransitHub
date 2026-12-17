"""Shared helpers: UTC/SAST time handling, error type, IDs and small validators.

All timestamps exposed by the API are ISO-8601 UTC strings ending in ``Z``.
"Today" for analytics is the South African calendar day (SAST = UTC+2, no DST).
"""
from __future__ import annotations

import math
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

UTC = timezone.utc
SAST = timezone(timedelta(hours=2))

# Unambiguous alphabet for pass references (no 0/O, 1/I/L).
REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
DEVICE_HEADER = "X-Device-Id"
PIN_RE = re.compile(r"^\d{4}$")


class ApiError(Exception):
    """An error that is serialised as ``{"error": {"code", "message"}}``."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def utcnow() -> datetime:
    return datetime.now(UTC)


def iso(dt: datetime) -> str:
    """Format a datetime as ISO-8601 UTC with millisecond precision and a Z suffix."""
    dt = dt.astimezone(UTC)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def round_half_up(value: float) -> int:
    """Round to nearest integer, halves away from zero (matches JS Math.round)."""
    return int(math.floor(value + 0.5))


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def is_int(value: Any) -> bool:
    """True for real integers only (bools are not accepted as counts/amounts)."""
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def new_id(prefix: str, length: int = 12) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:length]}"


def new_reference() -> str:
    return "TH-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(6))


def new_boarding_code() -> str:
    """Random 4-digit code (1000-9999); uniqueness is enforced by the caller."""
    return str(secrets.randbelow(9000) + 1000)


def sast_day_bounds(now: datetime) -> tuple[str, str]:
    """ISO strings for [start, end) of the current SAST calendar day, in UTC."""
    local = now.astimezone(SAST)
    start_local = local.replace(hour=0, minute=0, second=0, microsecond=0)
    end_local = start_local + timedelta(days=1)
    return iso(start_local.astimezone(UTC)), iso(end_local.astimezone(UTC))


def sast_hour(ts: str) -> int:
    return parse_iso(ts).astimezone(SAST).hour


def today_floor(now: datetime) -> datetime:
    """Start of the current SAST day as a UTC datetime, nudged 5s forward."""
    local = now.astimezone(SAST)
    start_local = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return start_local.astimezone(UTC) + timedelta(seconds=5)


def safe_today_ts(now: datetime, offset_minutes: float) -> datetime:
    """A timestamp ``offset_minutes`` ago, clamped so it always falls "today".

    Keeps seeded "today" analytics non-zero even just after midnight.
    """
    ts = now - timedelta(minutes=offset_minutes)
    floor = today_floor(now)
    if ts < floor:
        ts = floor
    if ts > now:
        ts = now
    return ts


def require_str(value: Any, field: str, min_len: int = 1, max_len: int = 500) -> str:
    """Validate a trimmed string field, raising 400 VALIDATION on failure."""
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION", f"{field} must be text.")
    text = value.strip()
    if len(text) < min_len or len(text) > max_len:
        raise ApiError(
            400,
            "VALIDATION",
            f"{field} must be between {min_len} and {max_len} characters.",
        )
    return text
