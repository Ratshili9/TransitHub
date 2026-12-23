"""Pydantic request-body models (v0.2).

Fields are intentionally permissive (``Any``) and validated by hand in the
routers so every bad input returns the documented ``400 VALIDATION`` error
shape instead of FastAPI's default 422 payload. Patch bodies use
``model_fields_set`` to distinguish "omitted" from "explicitly null".
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class Body(BaseModel):
    model_config = ConfigDict(extra="ignore")


# ---- v0.1 bodies ---------------------------------------------------------- #
class PinBody(Body):
    pin: Any = None
    current_pin: Any = None


class WalletPatchBody(Body):
    display_name: Any = None


class TopupBody(Body):
    amount_credits: Any = None


class QuoteBody(Body):
    trip_id: Any = None
    boarding_stop_id: Any = None
    alighting_stop_id: Any = None
    passengers: Any = None


class PassCreateBody(QuoteBody):
    pin: Any = None


class WalkupBody(Body):
    type: Any = None
    count: Any = None


class CrowdingBody(Body):
    crowding: Any = None


class IncidentBody(Body):
    type: Any = None
    title: Any = None
    message: Any = None


class OperatorAlertBody(Body):
    """v0.2: the operator is derived from the bearer token (``operator_id`` ignored)."""

    route_id: Any = None
    type: Any = None
    title: Any = None
    message: Any = None
    expires_in_minutes: Any = None


# ---- v0.2 auth bodies ----------------------------------------------------- #
class LoginBody(Body):
    code: Any = None


# ---- v0.2 operator bodies ------------------------------------------------- #
class DriverCreateBody(Body):
    name: Any = None
    experience_years: Any = None
    bio: Any = None
    languages: Any = None
    trip_id: Any = None


class DriverPatchBody(Body):
    name: Any = None
    experience_years: Any = None
    bio: Any = None
    languages: Any = None
    status: Any = None


class AssignDriverBody(Body):
    driver_id: Any = None


class ResolveReportBody(Body):
    note: Any = None


# ---- v0.2 admin bodies ---------------------------------------------------- #
class OperatorCreateBody(Body):
    name: Any = None
    tagline: Any = None
    kind: Any = None
    province: Any = None
    operating_area: Any = None
    color: Any = None
    description: Any = None
    since: Any = None
    rating: Any = None
    starter_network: Any = None


class AdCreateBody(Body):
    advertiser: Any = None
    title: Any = None
    body: Any = None
    cta_label: Any = None
    cta_url: Any = None
    starts_at: Any = None
    ends_at: Any = None


class AdPatchBody(Body):
    advertiser: Any = None
    title: Any = None
    body: Any = None
    cta_label: Any = None
    cta_url: Any = None
    status: Any = None
    starts_at: Any = None
    ends_at: Any = None


class RegionPatchBody(Body):
    status: Any = None


# ---- v0.2 public bodies --------------------------------------------------- #
class ReportCreateBody(Body):
    category: Any = None
    message: Any = None
    trip_id: Any = None
    driver_id: Any = None
    operator_id: Any = None
    pass_reference: Any = None


# ---- Operator network management (stops / routes / buses) ------------------ #
class StopBody(Body):
    name: Any = None
    area: Any = None
    lat: Any = None
    lng: Any = None


class RouteBody(Body):
    code: Any = None
    name: Any = None
    kind: Any = None
    fare_credits: Any = None
    color: Any = None
    frequency_minutes: Any = None
    headway_text: Any = None
    days: Any = None
    first_bus: Any = None
    last_bus: Any = None
    description: Any = None
    stops: Any = None


class BusBody(Body):
    route_id: Any = None
    bus_label: Any = None
    registration: Any = None
    capacity: Any = None
    driver_id: Any = None
