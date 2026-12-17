"""Small helpers shared by the API tests."""
from __future__ import annotations

import re

PIN = "4821"
REFERENCE_RE = re.compile(r"^TH-[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}$")


def h(device_id: str = "device-test-001") -> dict[str, str]:
    """Headers for a wallet-bound request."""
    return {"X-Device-Id": device_id}


def wallet(client, device_id: str = "device-test-001", *, set_pin: bool = False, pin: str = PIN):
    """Fetch (auto-creating) a wallet, optionally setting its PIN. Returns WalletResponse."""
    headers = h(device_id)
    resp = client.get("/api/wallet", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    if set_pin and not data["pin_set"]:
        set_resp = client.post("/api/wallet/pin", headers=headers, json={"pin": pin})
        assert set_resp.status_code == 200, set_resp.text
        resp = client.get("/api/wallet", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
    return data


def buy(
    client,
    device_id: str = "device-test-001",
    *,
    trip_id: str = "t-jm1-01",
    boarding: str = "orlando-stadium",
    alighting: str = "park-station",
    passengers: int = 2,
    pin: str = PIN,
    extra_headers: dict[str, str] | None = None,
):
    """POST /api/passes with sensible defaults; returns the raw response."""
    headers = h(device_id)
    if extra_headers:
        headers.update(extra_headers)
    return client.post(
        "/api/passes",
        headers=headers,
        json={
            "trip_id": trip_id,
            "boarding_stop_id": boarding,
            "alighting_stop_id": alighting,
            "passengers": passengers,
            "pin": pin,
        },
    )


def error_code(resp) -> str:
    body = resp.json()
    assert "error" in body, body
    return body["error"]["code"]


def live_by_trip(client) -> dict[str, dict]:
    resp = client.get("/api/live")
    assert resp.status_code == 200
    return {trip["trip_id"]: trip for trip in resp.json()["trips"]}
