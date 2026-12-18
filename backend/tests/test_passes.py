"""Pass quotes, purchases, validation, idempotency, cancellation, detail and operator availability."""
from __future__ import annotations

from datetime import timedelta

from app.core import parse_iso
from helpers import (
    REFERENCE_RE,
    PIN,
    admin_headers,
    buy,
    driver_headers,
    error_code,
    h,
    operator_headers,
    wallet,
)


QUOTE_BODY = {
    "trip_id": "t-lp1-01",
    "boarding_stop_id": "flora-park",
    "alighting_stop_id": "mankweng-hospital",
    "passengers": 2,
}


def _quote(client, device_id="dev-quote", **overrides):
    body = {**QUOTE_BODY, **overrides}
    return client.post("/api/passes/quote", headers=h(device_id), json=body)


def _wallet_with_pin(client, device_id="dev-buy"):
    return wallet(client, device_id, set_pin=True)


# --------------------------------------------------------------------------- #
# Quote
# --------------------------------------------------------------------------- #
def test_quote_success(client):
    resp = _quote(client, "dev-quote")
    assert resp.status_code == 200, resp.text
    q = resp.json()
    assert q == {
        "trip_id": "t-lp1-01",
        "route_id": "lp1",
        "route_code": "LP1",
        "route_name": "Polokwane – Seshego – Mankweng",
        "route_kind": "local",
        "boarding_stop_id": "flora-park",
        "boarding_stop_name": "Flora Park",
        "alighting_stop_id": "mankweng-hospital",
        "alighting_stop_name": "Mankweng Hospital",
        "passengers": 2,
        "unit_fare_credits": 15,
        "total_credits": 30,
        "balance_credits": 120,
        "sufficient": True,
        "booking_enabled": True,
        "message": None,
    }
    assert client.get("/api/wallet", headers=h("dev-quote")).json()["credits"] == 120


def test_quote_other_route_and_insufficient(client):
    q = _quote(client, "dev-quote-2", trip_id="t-lp2-01", boarding_stop_id="bendor-park",
               alighting_stop_id="mall-of-the-north", passengers=6).json()
    assert q["route_code"] == "LP2"
    assert q["unit_fare_credits"] == 12
    assert q["total_credits"] == 72
    assert q["sufficient"] is True

    wallet(client, "dev-quote-3", set_pin=True)
    assert buy(client, "dev-quote-3", passengers=6).status_code == 201  # 90 credits → 30 left
    q = _quote(client, "dev-quote-3", passengers=6)
    assert q.status_code == 200
    body = q.json()
    assert body["balance_credits"] == 30
    assert body["total_credits"] == 90
    assert body["sufficient"] is False


def test_quote_validation_errors(client):
    # Long-distance routes: booking disabled → 409 ROUTE_NOT_BOOKABLE with the note.
    for trip_id, boarding, alighting in (
        ("t-lc1-01", "polokwane-cbd", "park-station"),
        ("t-lc2-01", "polokwane-cbd", "giyani"),
        ("t-lc3-01", "polokwane-cbd", "musina"),
    ):
        resp = _quote(client, trip_id=trip_id, boarding_stop_id=boarding,
                      alighting_stop_id=alighting, passengers=1)
        assert resp.status_code == 409, (trip_id, resp.text)
        assert error_code(resp) == "ROUTE_NOT_BOOKABLE"
        assert "Phase 2" in resp.json()["error"]["message"]

    resp = _quote(client, trip_id="t-nope")
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"
    resp = _quote(client, trip_id="")
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"

    resp = _quote(client, boarding_stop_id="bendor-park")  # not on LP1
    assert resp.status_code == 404 and error_code(resp) == "STOP_NOT_FOUND"
    resp = _quote(client, alighting_stop_id="bendor-park")
    assert resp.status_code == 404 and error_code(resp) == "STOP_NOT_FOUND"

    resp = _quote(client, boarding_stop_id="university-of-limpopo", alighting_stop_id="seshego")
    assert resp.status_code == 409 and error_code(resp) == "STOP_ORDER"
    resp = _quote(client, boarding_stop_id="flora-park", alighting_stop_id="flora-park")
    assert resp.status_code == 409 and error_code(resp) == "STOP_ORDER"

    for bad in (0, 7, -1, 2.5, "2", None, True):
        resp = _quote(client, passengers=bad)
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    wallet_resp = client.get("/api/wallet", headers=h("dev-quote")).json()
    assert wallet_resp["credits"] == 120 and wallet_resp["passes"] == []


# --------------------------------------------------------------------------- #
# Purchase
# --------------------------------------------------------------------------- #
def test_purchase_deducts_credits_and_updates_manifest(client):
    device = "dev-buy"
    _wallet_with_pin(client, device)
    resp = buy(client, device, passengers=2)
    assert resp.status_code == 201, resp.text
    body = resp.json()

    pass_ = body["pass"]
    assert pass_["id"].startswith("pass-")
    assert REFERENCE_RE.match(pass_["reference"]), pass_["reference"]
    assert pass_["wallet_id"].startswith("wal-")
    assert pass_["trip_id"] == "t-lp1-01"
    assert pass_["route_id"] == "lp1"
    assert pass_["route_code"] == "LP1"
    assert pass_["route_name"] == "Polokwane – Seshego – Mankweng"
    assert pass_["route_kind"] == "local"
    assert pass_["operator_name"] == "Polokwane Metro"
    assert pass_["route_color"] == "#0E6B4F"
    assert pass_["boarding_stop_id"] == "flora-park"
    assert pass_["boarding_stop_name"] == "Flora Park"
    assert pass_["alighting_stop_id"] == "mankweng-hospital"
    assert pass_["alighting_stop_name"] == "Mankweng Hospital"
    assert pass_["passengers"] == 2
    assert pass_["unit_fare_credits"] == 15
    assert pass_["total_credits"] == 30
    assert pass_["status"] == "active"
    assert len(pass_["boarding_code"]) == 4 and pass_["boarding_code"].isdigit()
    assert pass_["boarded_at"] is None and pass_["completed_at"] is None
    assert pass_["created_at"].endswith("Z") and pass_["valid_until"].endswith("Z")
    assert parse_iso(pass_["valid_until"]) - parse_iso(pass_["created_at"]) == timedelta(minutes=60)

    wallet_body = body["wallet"]
    assert wallet_body["credits"] == 90
    assert wallet_body["active_pass"]["id"] == pass_["id"]
    assert wallet_body["passes"][0]["id"] == pass_["id"]
    txn = wallet_body["transactions"][0]
    assert txn["type"] == "fare"
    assert txn["amount_credits"] == -30
    assert txn["reference"] == pass_["reference"]
    assert txn["description"] == f"Pass {pass_['reference']} · LP1 · 2 passengers"

    persisted = client.get("/api/wallet", headers=h(device)).json()
    assert persisted["credits"] == 90
    assert persisted["active_pass"]["id"] == pass_["id"]

    # Driver manifest now includes the group and its destination.
    manifest = client.get("/api/driver/trips/t-lp1-01/manifest", headers=driver_headers(client, "t-lp1-01")).json()
    listed = {p["id"]: p for p in manifest["passes"]}
    assert pass_["id"] in listed
    assert listed[pass_["id"]]["passengers"] == 2
    assert listed[pass_["id"]]["alighting_stop_name"] == "Mankweng Hospital"
    summary = manifest["summary"]
    assert summary["expected_boardings"] == 5  # 3 seeded + 2 ours
    # Active + boarded alighting at Mankweng Hospital: seed 2 + ours 2 = 4.
    mk = next(a for a in summary["expected_alightings"] if a["stop_id"] == "mankweng-hospital")
    assert mk["passengers"] == 4

    driver_trip = next(
        t for t in client.get("/api/driver/trips", headers=driver_headers(client, "t-lp1-01")).json()["trips"]
        if t["trip_id"] == "t-lp1-01"
    )
    assert driver_trip["expected_boardings"] == 3  # active passes count: 2 seed + 1 new
    assert driver_trip["expected_passengers"] == 5  # active passengers
    assert driver_trip["boarded_passengers"] == 3


def test_purchase_requires_pin(client):
    resp = buy(client, "dev-nopin")
    assert resp.status_code == 401
    assert error_code(resp) == "PIN_NOT_SET"
    w = client.get("/api/wallet", headers=h("dev-nopin")).json()
    assert w["credits"] == 120 and w["passes"] == []

    wallet(client, "dev-wrongpin", set_pin=True)
    for bad_pin in ("0000", "1234", "", None, 4821):
        resp = buy(client, "dev-wrongpin", pin=bad_pin)
        assert resp.status_code == 401, (bad_pin, resp.text)
        assert error_code(resp) == "INVALID_PIN"
    w = client.get("/api/wallet", headers=h("dev-wrongpin")).json()
    assert w["credits"] == 120 and w["passes"] == []

    resp = buy(client, "dev-wrongpin", pin=PIN, passengers=1)
    assert resp.status_code == 201
    assert resp.json()["pass"]["total_credits"] == 15


def test_purchase_insufficient_credits(client):
    device = "dev-broke"
    wallet(client, device, set_pin=True)
    first = buy(client, device, passengers=6)  # 6 × 15 = 90
    assert first.status_code == 201
    assert first.json()["wallet"]["credits"] == 30

    resp = buy(client, device, passengers=6, boarding="seshego", alighting="university-of-limpopo")
    assert resp.status_code == 402, resp.text
    assert error_code(resp) == "INSUFFICIENT_CREDITS"

    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 30
    assert len(w["passes"]) == 1
    assert [t["type"] for t in w["transactions"]] == ["fare", "welcome"]

    ok = buy(client, device, passengers=2)
    assert ok.status_code == 201
    assert ok.json()["wallet"]["credits"] == 0
    resp = buy(client, device, passengers=1)
    assert resp.status_code == 402 and error_code(resp) == "INSUFFICIENT_CREDITS"


def test_purchase_booking_validation_errors(client):
    device = "dev-book-errors"
    wallet(client, device, set_pin=True)

    resp = buy(client, device, trip_id="t-lc1-01", boarding="polokwane-cbd",
               alighting="park-station", passengers=1)
    assert resp.status_code == 409
    assert error_code(resp) == "ROUTE_NOT_BOOKABLE"
    assert "Phase 2" in resp.json()["error"]["message"]

    resp = buy(client, device, trip_id="t-nope")
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"
    resp = buy(client, device, boarding="bendor-park")
    assert resp.status_code == 404 and error_code(resp) == "STOP_NOT_FOUND"
    resp = buy(client, device, alighting="bendor-park")
    assert resp.status_code == 404 and error_code(resp) == "STOP_NOT_FOUND"
    resp = buy(client, device, boarding="university-of-limpopo", alighting="seshego")
    assert resp.status_code == 409 and error_code(resp) == "STOP_ORDER"
    for bad in (0, 7, 1.5, "2"):
        resp = buy(client, device, passengers=bad)
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 120 and w["passes"] == []


def test_purchase_rejected_when_trip_not_running(client):
    device = "dev-ended"
    wallet(client, device, set_pin=True)
    dh = driver_headers(client, "t-lp1-01")
    end = client.post("/api/driver/trips/t-lp1-01/end", headers=dh)
    assert end.status_code == 200
    assert end.json()["trip"]["status"] == "completed"

    resp = buy(client, device, passengers=2)
    assert resp.status_code == 409, resp.text
    assert error_code(resp) == "TRIP_NOT_BOOKABLE"
    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 120 and w["passes"] == []

    assert client.post("/api/driver/trips/t-lp1-01/start", headers=dh).status_code == 200
    resp = buy(client, device, passengers=2)
    assert resp.status_code == 201
    assert resp.json()["pass"]["status"] == "active"


def test_idempotency_key_returns_same_pass(client):
    device = "dev-idem"
    wallet(client, device, set_pin=True)
    headers = {"Idempotency-Key": "retry-key-1"}

    first = buy(client, device, passengers=2, extra_headers=headers)
    assert first.status_code == 201
    pass_id = first.json()["pass"]["id"]

    second = buy(client, device, passengers=2, extra_headers=headers)
    assert second.status_code == 201
    assert second.json()["pass"]["id"] == pass_id
    assert second.json()["wallet"]["credits"] == 90

    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 90
    assert len(w["passes"]) == 1
    assert [t["type"] for t in w["transactions"]] == ["fare", "welcome"]

    third = buy(client, device, passengers=1, extra_headers={"Idempotency-Key": "retry-key-2"})
    assert third.status_code == 201
    assert third.json()["pass"]["id"] != pass_id
    assert third.json()["wallet"]["credits"] == 75

    wallet(client, "dev-idem-other", set_pin=True)
    other = buy(client, "dev-idem-other", passengers=2, extra_headers=headers)
    assert other.status_code == 201
    assert other.json()["pass"]["id"] != pass_id
    assert other.json()["pass"]["wallet_id"] != first.json()["pass"]["wallet_id"]
    assert other.json()["wallet"]["credits"] == 90


def test_boarding_codes_and_references_are_unique(client):
    device = "dev-unique"
    wallet(client, device, set_pin=True)
    codes, refs, ids = set(), set(), set()
    for _ in range(8):
        resp = buy(client, device, passengers=1)
        assert resp.status_code == 201
        p = resp.json()["pass"]
        codes.add(p["boarding_code"])
        refs.add(p["reference"])
        ids.add(p["id"])
        assert REFERENCE_RE.match(p["reference"])
        assert len(p["boarding_code"]) == 4 and p["boarding_code"].isdigit()
    assert len(codes) == 8 and len(refs) == 8 and len(ids) == 8
    assert not (refs & {f"TH-SEED{i:02d}" for i in range(1, 23)})


# --------------------------------------------------------------------------- #
# Cancel + refund
# --------------------------------------------------------------------------- #
def test_cancel_refunds_full_amount(client):
    device = "dev-cancel"
    wallet(client, device, set_pin=True)
    created = buy(client, device, passengers=2).json()
    pass_ = created["pass"]
    assert created["wallet"]["credits"] == 90

    resp = client.post(f"/api/passes/{pass_['id']}/cancel", headers=h(device))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["pass"]["status"] == "cancelled"
    assert body["pass"]["id"] == pass_["id"]
    assert body["pass"]["boarded_at"] is None
    assert body["wallet"]["credits"] == 120
    assert body["wallet"]["active_pass"] is None
    refund = body["wallet"]["transactions"][0]
    assert refund["type"] == "refund"
    assert refund["amount_credits"] == 30
    assert refund["description"] == f"Refund · Pass {pass_['reference']}"
    assert refund["reference"] == pass_["reference"]

    after = client.get("/api/wallet", headers=h(device)).json()
    assert after["credits"] == 120
    assert [p["status"] for p in after["passes"]] == ["cancelled"]

    resp = client.post(f"/api/passes/{pass_['id']}/cancel", headers=h(device))
    assert resp.status_code == 409
    assert error_code(resp) == "PASS_NOT_CANCELLABLE"
    assert client.get("/api/wallet", headers=h(device)).json()["credits"] == 120


def test_cancel_other_device_or_unknown_pass(client):
    wallet(client, "dev-owner", set_pin=True)
    pass_ = buy(client, "dev-owner", passengers=1).json()["pass"]
    for pass_id in (pass_["id"], "pass-seed-01", "pass-nope"):
        resp = client.post(f"/api/passes/{pass_id}/cancel", headers=h("dev-intruder"))
        assert resp.status_code == 404, resp.text
        assert error_code(resp) == "PASS_NOT_FOUND"
    assert client.post(f"/api/passes/{pass_['id']}/cancel", headers=h("dev-owner")).status_code == 200


def test_cancel_rejected_after_boarding(client):
    device = "dev-cancel-boarded"
    wallet(client, device, set_pin=True)
    pass_ = buy(client, device, passengers=1).json()["pass"]
    dh = driver_headers(client, "t-lp1-01")
    assert client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/board", headers=dh).status_code == 200
    resp = client.post(f"/api/passes/{pass_['id']}/cancel", headers=h(device))
    assert resp.status_code == 409
    assert error_code(resp) == "PASS_NOT_CANCELLABLE"
    assert client.get("/api/wallet", headers=h(device)).json()["credits"] == 105


# --------------------------------------------------------------------------- #
# Pass detail
# --------------------------------------------------------------------------- #
def test_pass_detail_includes_live_trip_and_route(client):
    device = "dev-detail"
    wallet(client, device, set_pin=True)
    pass_ = buy(client, device, passengers=2).json()["pass"]

    resp = client.get(f"/api/passes/{pass_['id']}", headers=h(device))
    assert resp.status_code == 200
    body = resp.json()
    assert body["pass"]["id"] == pass_["id"]
    assert body["pass"]["route_color"] == "#0E6B4F"
    assert body["trip"]["trip_id"] == "t-lp1-01"
    assert body["trip"]["status"] == "running"
    assert body["trip"]["bus_label"] == "Bus 101"
    assert body["trip"]["driver"]["name"] == "Tebogo Mokoena"
    assert body["trip"]["operator"]["name"] == "Polokwane Metro"
    assert body["trip"]["next_stop"] is not None
    route = body["route"]
    assert route["id"] == "lp1" and route["code"] == "LP1"
    assert route["name"] == "Polokwane – Seshego – Mankweng"
    assert route["color"] == "#0E6B4F" and route["kind"] == "local"
    assert route["operator_name"] == "Polokwane Metro"
    assert [s["stop_id"] for s in route["stops"]] == [
        "polokwane-cbd", "flora-park", "seshego", "mankweng-hospital", "university-of-limpopo",
    ]
    assert set(route["stops"][0]) == {"stop_id", "name", "area", "order"}
    assert [s["order"] for s in route["stops"]] == list(range(5))

    for pass_id in (pass_["id"], "pass-nope", "pass-seed-01"):
        resp = client.get(f"/api/passes/{pass_id}", headers=h("dev-other"))
        assert resp.status_code == 404
        assert error_code(resp) == "PASS_NOT_FOUND"

    dh = driver_headers(client, "t-lp1-01")
    assert client.post("/api/driver/trips/t-lp1-01/end", headers=dh).status_code == 200
    body = client.get(f"/api/passes/{pass_['id']}", headers=h(device)).json()
    assert body["trip"] is None
    assert body["pass"]["status"] == "expired"
    assert body["route"]["id"] == "lp1"


def test_suspended_operator_blocks_new_passes_but_existing_pass_refundable(client):
    device = "dev-suspend"
    wallet(client, device, set_pin=True)
    pass_ = buy(client, device, passengers=2).json()["pass"]
    assert client.get(f"/api/passes/{pass_['id']}", headers=h(device)).json()["trip"] is not None

    # Admin suspends Polokwane Metro.
    ah = admin_headers(client)
    assert client.post("/api/admin/operators/polokwane-metro/suspend", headers=ah).status_code == 200

    q = _quote(client, device)
    assert q.status_code == 409 and error_code(q) == "OPERATOR_UNAVAILABLE"
    assert q.json()["error"]["message"] == "This operator is temporarily unavailable on TransitHub."
    c = buy(client, device, passengers=1)
    assert c.status_code == 409 and error_code(c) == "OPERATOR_UNAVAILABLE"
    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 90 and len(w["passes"]) == 1

    # Existing pass: readable (trip hidden) and still cancellable for a full refund.
    detail = client.get(f"/api/passes/{pass_['id']}", headers=h(device)).json()
    assert detail["pass"]["id"] == pass_["id"]
    assert detail["trip"] is None
    assert detail["route"]["id"] == "lp1"
    cancel = client.post(f"/api/passes/{pass_['id']}/cancel", headers=h(device))
    assert cancel.status_code == 200
    assert cancel.json()["pass"]["status"] == "cancelled"
    assert cancel.json()["wallet"]["credits"] == 120

    # Reactivating restores booking.
    assert client.post("/api/admin/operators/polokwane-metro/activate", headers=ah).status_code == 200
    assert _quote(client, device).status_code == 200
