"""Small helpers shared by the v0.2 API tests."""
from __future__ import annotations

import re

PIN = "4821"
ADMIN_CODE = "test-admin-code"
PM_CODE = "PM-7K4Q2X"
LC_CODE = "LC-9T2M8V"
REFERENCE_RE = re.compile(r"^TH-[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}$")
REPORT_REFERENCE_RE = re.compile(r"^RPT-[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}$")

# trip_id -> seeded driver sign-in code (docs/API-V0.2.md section 7.5/7.6)
TRIP_DRIVER_CODES = {
    "t-lp1-01": "412806",  # Tebogo Mokoena
    "t-lp1-02": "430917",  # Masingita Mabasa
    "t-lp2-01": "508221",  # Thoriso Baloyi
    "t-lp2-02": "527640",  # Rendani Munyai
    "t-lp3-01": "614308",  # Ntsako Chauke
    "t-lc1-01": "620451",  # Kgaugelo Mphahlele
    "t-lc2-01": "738512",  # Mpho Ramovha
    "t-lc3-01": "752903",  # Tshilidzi Mudau
}


def h(device_id: str = "device-test-001") -> dict[str, str]:
    """Headers for a wallet-bound passenger request."""
    return {"X-Device-Id": device_id}


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login_admin(client, code: str = ADMIN_CODE) -> str:
    resp = client.post("/api/admin/login", json={"code": code})
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


def admin_headers(client, code: str = ADMIN_CODE) -> dict[str, str]:
    return bearer(login_admin(client, code))


def login_operator(client, code: str = PM_CODE) -> str:
    resp = client.post("/api/operator/login", json={"code": code})
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


def operator_headers(client, code: str = PM_CODE) -> dict[str, str]:
    return bearer(login_operator(client, code))


def login_driver(client, code: str = "412806") -> str:
    resp = client.post("/api/driver/login", json={"code": code})
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


def driver_headers(client, trip_id_or_code: str = "t-lp1-01") -> dict[str, str]:
    code = TRIP_DRIVER_CODES.get(trip_id_or_code, trip_id_or_code)
    return bearer(login_driver(client, code))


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
    trip_id: str = "t-lp1-01",
    boarding: str = "flora-park",
    alighting: str = "mankweng-hospital",
    passengers: int = 2,
    pin: str = PIN,
    extra_headers: dict[str, str] | None = None,
):
    """POST /api/passes with sensible defaults (LP1, 15 credits each); returns the response."""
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
