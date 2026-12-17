"""Pydantic request-body models.

Fields are intentionally permissive (``Any``) and validated by hand in the
routers so every bad input returns the documented ``400 VALIDATION`` error
shape instead of FastAPI's default 422 payload.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class Body(BaseModel):
    model_config = ConfigDict(extra="ignore")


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
    operator_id: Any = None
    route_id: Any = None
    type: Any = None
    title: Any = None
    message: Any = None
    expires_in_minutes: Any = None
