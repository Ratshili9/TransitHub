"""Pass quotes, purchases, validation, idempotency, cancellation and detail."""
from __future__ import annotations

from datetime import timedelta

from app.core import parse_iso
from helpers import REFERENCE_RE, PIN, buy, error_code, h, wallet


QUOTE_BODY = {
    "trip_id": "t-jm1-01",
    "boarding_stop_id": "orlando-stadium",
    "alighting_stop_id": "park-station",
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
        "trip_id": "t-jm1-01",
        "route_id": "jm1",
        "route_code": "JM1",
        "route_name": "Soweto – CBD",
        "route_kind": "local",
        "boarding_stop_id": "orlando-stadium",
        "boarding_stop_name": "Orlando Stadium",
        "alighting_stop_id": "park-station",
        "alighting_stop_name": "Park Station",
        "passengers": 2,
        "unit_fare_credits": 15,
        "total_credits": 30,
        "balance_credits": 120,
        "sufficient": True,
        "booking_enabled": True,
        "message": None,
    }
    # The quote endpoint auto-creates the wallet on first contact.
    assert client.get("/api/wallet", headers=h("dev-quote")).json()["credits"] == 120


def test_quote_other_route_and_insufficient(client):
    q = _quote(client, "dev-quote-2", trip_id="t-jm2-01", boarding_stop_id="sandton-city",
               alighting_stop_id="park-station", passengers=6).json()
    assert q["route_code"] == "JM2"
    assert q["unit_fare_credits"] == 13
    assert q["total_credits"] == 78
    assert q["sufficient"] is True

    # Spend most of the balance, then quote something unaffordable.
    wallet(client, "dev-quote-3", set_pin=True)
    assert buy(client, "dev-quote-3", passengers=6).status_code == 201  # 90 credits → 30 left
    q = _quote(client, "dev-quote-3", passengers=6)
    assert q.status_code == 200
    body = q.json()
    assert body["balance_credits"] == 30
    assert body["total_credits"] == 90
    assert body["sufficient"] is False


def test_quote_validation_errors(client):
    # Long-distance route: booking disabled → 409 ROUTE_NOT_BOOKABLE with the note.
    resp = _quote(client, trip_id="t-hc1-01", boarding_stop_id="park-station",
                  alighting_stop_id="durban-beachfront", passengers=1)
    assert resp.status_code == 409
    assert error_code(resp) == "ROUTE_NOT_BOOKABLE"
    assert "Phase 2" in resp.json()["error"]["message"]
    resp = _quote(client, trip_id="t-hc2-01", boarding_stop_id="park-station",
                  alighting_stop_id="polokwane", passengers=1)
    assert resp.status_code == 409 and error_code(resp) == "ROUTE_NOT_BOOKABLE"

    # Unknown / missing trip.
    resp = _quote(client, trip_id="t-nope")
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"
    resp = _quote(client, trip_id="")
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"

    # Stops not on the route.
    resp = _quote(client, boarding_stop_id="sandton-city")
    assert resp.status_code == 404 and error_code(resp) == "STOP_NOT_FOUND"
    resp = _quote(client, alighting_stop_id="sandton-city")
    assert resp.status_code == 404 and error_code(resp) == "STOP_NOT_FOUND"

    # Stop order: alighting at or before boarding.
    resp = _quote(client, boarding_stop_id="ellis-park", alighting_stop_id="park-station")
    assert resp.status_code == 409 and error_code(resp) == "STOP_ORDER"
    resp = _quote(client, boarding_stop_id="orlando-stadium", alighting_stop_id="orlando-stadium")
    assert resp.status_code == 409 and error_code(resp) == "STOP_ORDER"

    # Passenger counts.
    for bad in (0, 7, -1, 2.5, "2", None, True):
        resp = _quote(client, passengers=bad)
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    # No pass or balance change happened from any of the above.
    wallet_resp = client.get("/api/wallet", headers=h("dev-quote")).json()
    assert wallet_resp["credits"] == 120
    assert wallet_resp["passes"] == []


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
    assert pass_["trip_id"] == "t-jm1-01"
    assert pass_["route_id"] == "jm1"
    assert pass_["route_code"] == "JM1"
    assert pass_["route_name"] == "Soweto – CBD"
    assert pass_["route_kind"] == "local"
    assert pass_["operator_name"] == "Jozi Metro"
    assert pass_["route_color"] == "#0E6B4F"
    assert pass_["boarding_stop_id"] == "orlando-stadium"
    assert pass_["boarding_stop_name"] == "Orlando Stadium"
    assert pass_["alighting_stop_id"] == "park-station"
    assert pass_["alighting_stop_name"] == "Park Station"
    assert pass_["passengers"] == 2
    assert pass_["unit_fare_credits"] == 15
    assert pass_["total_credits"] == 30
    assert pass_["status"] == "active"
    assert len(pass_["boarding_code"]) == 4 and pass_["boarding_code"].isdigit()
    assert pass_["boarded_at"] is None and pass_["completed_at"] is None
    assert pass_["created_at"].endswith("Z")
    assert pass_["valid_until"].endswith("Z")
    assert parse_iso(pass_["valid_until"]) - parse_iso(pass_["created_at"]) == timedelta(minutes=60)

    wallet_body = body["wallet"]
    assert wallet_body["credits"] == 90
    assert wallet_body["active_pass"]["id"] == pass_["id"]
    assert wallet_body["passes"][0]["id"] == pass_["id"]
    txn = wallet_body["transactions"][0]
    assert txn["type"] == "fare"
    assert txn["amount_credits"] == -30
    assert txn["reference"] == pass_["reference"]
    assert txn["description"] == f"Pass {pass_['reference']} · JM1 · 2 passengers"

    # Persisted wallet view agrees.
    persisted = client.get("/api/wallet", headers=h(device)).json()
    assert persisted["credits"] == 90
    assert persisted["active_pass"]["id"] == pass_["id"]

    # Driver manifest now includes the group and its destination.
    manifest = client.get("/api/driver/trips/t-jm1-01/manifest").json()
    listed = {p["id"]: p for p in manifest["passes"]}
    assert pass_["id"] in listed
    assert listed[pass_["id"]]["passengers"] == 2
    assert listed[pass_["id"]]["alighting_stop_name"] == "Park Station"
    summary = manifest["summary"]
    # Seeded active passengers: 1 + 2 = 3; plus our 2 = 5.
    assert summary["expected_boardings"] == 5
    # Active + boarded alighting at Park Station: seed 1 (active) + seed 3 (boarded) + ours 2 = 6.
    park = next(a for a in summary["expected_alightings"] if a["stop_id"] == "park-station")
    assert park["passengers"] == 6

    driver_trip = next(
        t for t in client.get("/api/driver/trips").json()["trips"] if t["trip_id"] == "t-jm1-01"
    )
    assert driver_trip["expected_boardings"] == 3  # active passes count: 2 seed + 1 new
    assert driver_trip["expected_passengers"] == 5  # active passengers
    assert driver_trip["boarded_passengers"] == 3


def test_purchase_requires_pin(client):
    # No PIN set → 401 PIN_NOT_SET, no deduction.
    resp = buy(client, "dev-nopin")
    assert resp.status_code == 401
    assert error_code(resp) == "PIN_NOT_SET"
    w = client.get("/api/wallet", headers=h("dev-nopin")).json()
    assert w["credits"] == 120 and w["passes"] == []

    # PIN set, wrong PIN → 401 INVALID_PIN, no deduction.
    wallet(client, "dev-wrongpin", set_pin=True)
    for bad_pin in ("0000", "1234", "", None, 4821):
        resp = buy(client, "dev-wrongpin", pin=bad_pin)
        assert resp.status_code == 401, (bad_pin, resp.text)
        assert error_code(resp) == "INVALID_PIN"
    w = client.get("/api/wallet", headers=h("dev-wrongpin")).json()
    assert w["credits"] == 120 and w["passes"] == []

    # Correct PIN works.
    resp = buy(client, "dev-wrongpin", pin=PIN, passengers=1)
    assert resp.status_code == 201
    assert resp.json()["pass"]["total_credits"] == 15


def test_purchase_insufficient_credits(client):
    device = "dev-broke"
    wallet(client, device, set_pin=True)
    first = buy(client, device, passengers=6)  # 6 × 15 = 90
    assert first.status_code == 201
    assert first.json()["wallet"]["credits"] == 30

    resp = buy(client, device, passengers=6, boarding="maponya-mall", alighting="ellis-park")
    assert resp.status_code == 402, resp.text
    assert error_code(resp) == "INSUFFICIENT_CREDITS"

    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 30
    assert len(w["passes"]) == 1
    assert [t["type"] for t in w["transactions"]] == ["fare", "welcome"]

    # A 2-passenger pass (30 credits) is exactly affordable.
    ok = buy(client, device, passengers=2)
    assert ok.status_code == 201
    assert ok.json()["wallet"]["credits"] == 0
    # With a zero balance, any further purchase is refused.
    resp = buy(client, device, passengers=1)
    assert resp.status_code == 402 and error_code(resp) == "INSUFFICIENT_CREDITS"


def test_purchase_booking_validation_errors(client):
    device = "dev-book-errors"
    wallet(client, device, set_pin=True)

    # Long-distance route is rejected for purchase too.
    resp = buy(client, device, trip_id="t-hc1-01", boarding="park-station",
               alighting="durban-beachfront", passengers=1)
    assert resp.status_code == 409
    assert error_code(resp) == "ROUTE_NOT_BOOKABLE"
    assert "Phase 2" in resp.json()["error"]["message"]

    # Unknown trip / stops / invalid order / passengers.
    resp = buy(client, device, trip_id="t-nope")
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"
    resp = buy(client, device, boarding="sandton-city")
    assert resp.status_code == 404 and error_code(resp) == "STOP_NOT_FOUND"
    resp = buy(client, device, alighting="sandton-city")
    assert resp.status_code == 404 and error_code(resp) == "STOP_NOT_FOUND"
    resp = buy(client, device, boarding="ellis-park", alighting="park-station")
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
    end = client.post("/api/driver/trips/t-jm1-01/end")
    assert end.status_code == 200
    assert end.json()["trip"]["status"] == "completed"

    resp = buy(client, device, passengers=2)
    assert resp.status_code == 409, resp.text
    assert error_code(resp) == "TRIP_NOT_BOOKABLE"
    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 120 and w["passes"] == []

    # Starting a new run makes the trip bookable again.
    assert client.post("/api/driver/trips/t-jm1-01/start").status_code == 200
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

    # A new key buys a new pass.
    third = buy(client, device, passengers=1, extra_headers={"Idempotency-Key": "retry-key-2"})
    assert third.status_code == 201
    assert third.json()["pass"]["id"] != pass_id
    assert third.json()["wallet"]["credits"] == 75

    # Keys are scoped per wallet: another device using the same key gets its own pass.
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
    # New references never reuse the seeded references.
    assert not (refs & {f"TH-SEED{i:02d}" for i in range(1, 16)})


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

    # Cancelled passes stay in history but are no longer the active pass.
    after = client.get("/api/wallet", headers=h(device)).json()
    assert after["credits"] == 120
    assert [p["status"] for p in after["passes"]] == ["cancelled"]

    # Cannot cancel twice.
    resp = client.post(f"/api/passes/{pass_['id']}/cancel", headers=h(device))
    assert resp.status_code == 409
    assert error_code(resp) == "PASS_NOT_CANCELLABLE"
    assert client.get("/api/wallet", headers=h(device)).json()["credits"] == 120


def test_cancel_other_device_or_unknown_pass(client):
    wallet(client, "dev-owner", set_pin=True)
    pass_ = buy(client, "dev-owner", passengers=1).json()["pass"]
    # Seed passes belong to seed wallets and are not cancellable by a real device.
    for pass_id in (pass_["id"], "pass-seed-01", "pass-nope"):
        resp = client.post(f"/api/passes/{pass_id}/cancel", headers=h("dev-intruder"))
        assert resp.status_code == 404, resp.text
        assert error_code(resp) == "PASS_NOT_FOUND"
    # The owner can still cancel.
    assert client.post(f"/api/passes/{pass_['id']}/cancel", headers=h("dev-owner")).status_code == 200


def test_cancel_rejected_after_boarding(client):
    device = "dev-cancel-boarded"
    wallet(client, device, set_pin=True)
    pass_ = buy(client, device, passengers=1).json()["pass"]
    assert client.post(f"/api/driver/trips/t-jm1-01/passes/{pass_['id']}/board").status_code == 200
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
    assert body["trip"]["trip_id"] == "t-jm1-01"
    assert body["trip"]["status"] == "running"
    assert body["trip"]["bus_label"] == "Bus 412"
    assert body["trip"]["next_stop"] is not None
    route = body["route"]
    assert route["id"] == "jm1"
    assert route["code"] == "JM1"
    assert route["name"] == "Soweto – CBD"
    assert route["color"] == "#0E6B4F"
    assert route["kind"] == "local"
    assert route["operator_name"] == "Jozi Metro"
    assert [s["stop_id"] for s in route["stops"]] == [
        "thokoza-park", "maponya-mall", "orlando-stadium", "joburg-theatre", "park-station", "ellis-park",
    ]
    assert set(route["stops"][0]) == {"stop_id", "name", "area", "order"}
    assert [s["order"] for s in route["stops"]] == list(range(6))

    # Not owned by another device / unknown id.
    for pass_id in (pass_["id"], "pass-nope", "pass-seed-01"):
        resp = client.get(f"/api/passes/{pass_id}", headers=h("dev-other"))
        assert resp.status_code == 404
        assert error_code(resp) == "PASS_NOT_FOUND"

    # Once the trip is completed, the pass detail returns trip = null.
    assert client.post("/api/driver/trips/t-jm1-01/end").status_code == 200
    body = client.get(f"/api/passes/{pass_['id']}", headers=h(device)).json()
    assert body["trip"] is None
    assert body["pass"]["status"] == "expired"
    assert body["route"]["id"] == "jm1"
