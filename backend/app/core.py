"""Shared helpers: UTC/SAST time handling, error type, IDs and small validators.

All timestamps exposed by the API are ISO-8601 UTC strings ending in ``Z``.
"Today" for analytics is the South African calendar day (SAST = UTC+2, no DST).
"""
from __future__ import annotations

import math
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

UTC = timezone.utc
SAST = timezone(timedelta(hours=2))

# Unambiguous alphabet for references / access codes (no 0/O, 1/I/L).
REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
DEVICE_HEADER = "X-Device-Id"
PIN_RE = re.compile(r"^\d{4}$")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
EMAIL_LIKE_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ApiError(Exception):
    """An error that is serialised as ``{"error": {"code", "message"}}``."""

    def __init__(self, status: int, code: str, message: str, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers


def utcnow() -> datetime:
    return datetime.now(UTC)


def iso(dt: datetime) -> str:
    """Format a datetime as ISO-8601 UTC with millisecond precision and a Z suffix."""
    dt = dt.astimezone(UTC)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def parse_user_iso(value: Any, field: str) -> str:
    """Validate a client-supplied ISO timestamp; naive values are treated as UTC."""
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "VALIDATION", f"{field} must be an ISO-8601 date-time.")
    raw = value.strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        raise ApiError(400, "VALIDATION", f"{field} must be an ISO-8601 date-time.")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return iso(dt)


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


_seq_lock = threading.Lock()
_last_seq_ns = 0


def new_sortable_id(prefix: str) -> str:
    """An id that sorts in creation order (within this process), e.g. for transactions.

    ``created_at`` has millisecond precision, so rows written in the same millisecond
    tie; ordering by ``created_at DESC, id DESC`` then needs ids that grow over time.
    Fixed-width hex of a strictly increasing nanosecond clock + a random suffix.
    """
    global _last_seq_ns
    with _seq_lock:
        stamp = max(time.time_ns(), _last_seq_ns + 1)
        _last_seq_ns = stamp
    return f"{prefix}-{stamp:016x}{secrets.token_hex(3)}"


def new_reference() -> str:
    return "TH-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(6))


def new_report_reference() -> str:
    return "RPT-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(6))


def new_boarding_code() -> str:
    """Random 4-digit code (1000-9999); uniqueness is enforced by the caller."""
    return str(secrets.randbelow(9000) + 1000)


def new_driver_code() -> str:
    """Random 6-digit driver access code (100000-999999); uniqueness enforced by caller."""
    return str(secrets.randbelow(900000) + 100000)


def operator_code_prefix(name: str) -> str:
    """Two-letter prefix for generated access codes ("Kalahari Coaches" -> "KC")."""
    words = [w for w in re.split(r"[^A-Za-z0-9]+", name or "") if w]
    letters = [w[0].upper() for w in words if w[0].isalpha()]
    if len(letters) >= 2:
        return letters[0] + letters[1]
    alpha = "".join(ch for ch in (name or "").upper() if ch.isalpha())
    if len(alpha) >= 2:
        return alpha[:2]
    return "OP"


def new_operator_access_code(name: str) -> str:
    """Generated operator access code, e.g. ``KC-8F3Q2Z`` (6 unambiguous alnum)."""
    suffix = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(6))
    return f"{operator_code_prefix(name)}-{suffix}"


def slugify(name: str) -> str:
    """Lowercase hyphenated slug from a name (ASCII letters/digits; fallback "operator")."""
    slug = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:48].strip("-") or "operator"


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


def require_optional_str(value: Any, field: str, max_len: int = 500) -> str | None:
    """Optional trimmed string: None/blank -> None, otherwise length-checked."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION", f"{field} must be text.")
    text = value.strip()
    if not text:
        return None
    if len(text) > max_len:
        raise ApiError(400, "VALIDATION", f"{field} must be at most {max_len} characters.")
    return text


def unique_from(pool: Iterable[str], generator, is_taken, attempts: int = 100) -> str:
    """Try ``generator()`` until ``is_taken(candidate)`` is false (or pool exhausted)."""
    for _ in range(attempts):
        candidate = generator()
        if not is_taken(candidate):
            return candidate
    raise RuntimeError("Could not generate a unique value")
