"""Operator network management: stops, routes (fares + timetable) and buses."""
from __future__ import annotations

import sqlite3

from helpers import (
    LC_CODE,
    PIN,
    admin_headers,
    bearer,
    error_code,
    h,
    live_by_trip,
    login_driver,
    operator_headers,
    wallet,
)

TZANEEN = {"name": "Tzaneen Taxi Rank", "area": "Tzaneen", "lat": -23.8332, "lng": 30.1635}
NKOWANKOWA = {"name": "Nkowankowa Plaza", "area": "Nkowankowa", "lat": -23.8869, "lng": 30.2836}
LETSITELE = {"name": "Letsitele Station", "area": "Letsitele", "lat": -23.8829, "lng": 30.3893}


def _new_operator(client, name="Mopani Link") -> tuple[str, dict]:
    """Onboard a from-scratch Limpopo operator; returns (operator_id, operator headers)."""
    resp = client.post(
        "/api/admin/operators",
        headers=admin_headers(client),
        json={
            "name": name, "tagline": "Across the Mopani district", "kind": "local",
            "province": "Limpopo", "operating_area": "Tzaneen & Mopani", "color": "#2F6FA8",
            "description": "A fictional operator entering its own network for the tests.",
            "starter_network": None,
        },
    )
    assert resp.status_code == 201, resp.text
    op = resp.json()["operator"]
    assert op["routes_count"] == 0 and op["buses_count"] == 0
    return op["id"], operator_headers(client, op["access_code"])


def _stops(client, oh) -> list[str]:
    ids = []
    for stop in (TZANEEN, NKOWANKOWA, LETSITELE):
        resp = client.post("/api/operator/stops", headers=oh, json=stop)
        assert resp.status_code == 201, resp.text
        ids.append(resp.json()["stop"]["id"])
    return ids


def _route_body(stop_ids, **overrides):
    body = {
        "code": "ML1", "name": "Tzaneen – Nkowankowa – Letsitele", "fare_credits": 18,
        "frequency_minutes": 20, "days": "weekdays", "first_bus": "05:45", "last_bus": "19:30",
        "description": "Commuter service from Tzaneen through Nkowankowa to Letsitele.",
        "stops": [
            {"stop_id": stop_ids[0], "minutes_from_origin": 0},
            {"stop_id": stop_ids[1], "minutes_from_origin": 22},
            {"stop_id": stop_ids[2], "minutes_from_origin": 40},
        ],
    }
    body.update(overrides)
    return body


def _network(client):
    """Operator + 3 stops + route ML1 + one bus with a new driver. Returns a dict."""
    op_id, oh = _new_operator(client)
    stop_ids = _stops(client, oh)
    route = client.post("/api/operator/routes", headers=oh, json=_route_body(stop_ids))
    assert route.status_code == 201, route.text
    driver = client.post("/api/operator/drivers", headers=oh, json={"name": "Test Driver Rhulani", "experience_years": 6})
    assert driver.status_code == 201, driver.text
    driver = driver.json()["driver"]
    bus = client.post(
        "/api/operator/buses",
        headers=oh,
        json={"route_id": route.json()["route"]["id"], "bus_label": "Bus 7", "registration": "fx 12 ml l",
              "capacity": 60, "driver_id": driver["id"]},
    )
    assert bus.status_code == 201, bus.text
    return {"op_id": op_id, "oh": oh, "stops": stop_ids, "route": route.json()["route"],
            "bus": bus.json()["bus"], "driver": driver}


# --------------------------------------------------------------------------- #
# End to end: an operator enters its own network and riders use it
# --------------------------------------------------------------------------- #
def test_operator_builds_network_and_riders_use_it(client, db_path):
    net = operator_builds_network_flow(client)
    # Real-time clock for operator-entered routes: one lap = the 40-minute journey.
    conn = sqlite3.connect(db_path)
    sim = conn.execute("SELECT sim_duration_seconds FROM routes WHERE id = ?", (net["route"]["id"],)).fetchone()[0]
    conn.close()
    assert sim == 40 * 60


def operator_builds_network_flow(client) -> dict:
    """Shared with test_postgres: build a network from scratch and ride it."""
    net = _network(client)
    route, bus, driver = net["route"], net["bus"], net["driver"]

    assert route["id"] == f"{net['op_id']}-ml1" and route["code"] == "ML1"
    assert route["kind"] == "local" and route["booking_enabled"] is True
    assert route["headway_text"] == "Every 20 min" and route["days"] == "weekdays"
    assert route["days_text"] == "Monday – Friday" and route["operates"] == "Mon–Fri · 05:45–19:30"
    assert route["duration_minutes"] == 40 and route["color"] == "#2F6FA8"  # operator colour by default
    assert [s["minutes_from_origin"] for s in route["stops"]] == [0, 22, 40]
    assert route["buses"] == 0 and route["archived"] is False  # snapshot from before the bus was added
    fresh = client.get(f"/api/operator/routes/{route['id']}", headers=net["oh"]).json()["route"]
    assert fresh["buses"] == 1 and fresh["running_buses"] == 0 and fresh["active_passes"] == 0

    assert bus["status"] == "scheduled" and bus["registration"] == "FX 12 ML L"
    assert bus["driver"]["name"] == "Test Driver Rhulani" and bus["retired"] is False

    # Riders see the route straight away (Limpopo is live), with the entered timetable.
    public = client.get(f"/api/routes/{route['id']}")
    assert public.status_code == 200
    detail = public.json()
    assert detail["origin"] == "Tzaneen Taxi Rank" and detail["destination"] == "Letsitele Station"
    assert detail["via"] == ["Nkowankowa Plaza"] and detail["fare_credits"] == 18
    assert detail["first_bus"] == "05:45" and detail["days"] == "Monday – Friday"
    assert detail["path"] == [[TZANEEN["lat"], TZANEEN["lng"]], [NKOWANKOWA["lat"], NKOWANKOWA["lng"]],
                              [LETSITELE["lat"], LETSITELE["lng"]]]
    assert detail["live_buses"] == 0 and bus["trip_id"] not in live_by_trip(client)
    assert any(r["id"] == route["id"] for r in client.get("/api/routes").json()["routes"])
    profile = client.get(f"/api/operators/{net['op_id']}").json()
    assert profile["stats"]["routes"] == 1

    # The new driver sees only the new bus and starts it: it appears on the live map.
    dh = bearer(login_driver(client, driver["access_code"]))
    trips = client.get("/api/driver/trips", headers=dh).json()["trips"]
    assert [t["trip_id"] for t in trips] == [bus["trip_id"]] and trips[0]["status"] == "scheduled"
    assert client.post(f"/api/driver/trips/{bus['trip_id']}/start", headers=dh).status_code == 200
    live = live_by_trip(client)[bus["trip_id"]]
    assert live["route_code"] == "ML1" and live["capacity"] == 60
    assert abs(live["lat"] - TZANEEN["lat"]) < 0.01 and abs(live["lng"] - TZANEEN["lng"]) < 0.01

    # A rider buys a pass at the operator's fare; the driver's manifest shows it.
    device = "dev-mopani"
    wallet(client, device, set_pin=True)
    bought = client.post("/api/passes", headers=h(device), json={
        "trip_id": bus["trip_id"], "boarding_stop_id": net["stops"][0],
        "alighting_stop_id": net["stops"][2], "passengers": 2, "pin": PIN,
    })
    assert bought.status_code == 201, bought.text
    assert bought.json()["pass"]["total_credits"] == 36
    manifest = client.get(f"/api/driver/trips/{bus['trip_id']}/manifest", headers=dh).json()
    assert [p["reference"] for p in manifest["passes"]] == [bought.json()["pass"]["reference"]]

    # The operator dashboard and the owner console count the new network.
    overview = client.get("/api/operator/overview", headers=net["oh"]).json()
    assert [b["trip_id"] for b in overview["fleet"]] == [bus["trip_id"]]
    ops = client.get("/api/admin/operators", headers=admin_headers(client)).json()["operators"]
    summary = next(o for o in ops if o["id"] == net["op_id"])
    assert summary["routes_count"] == 1 and summary["buses_count"] == 1
    return net


# --------------------------------------------------------------------------- #
# Stops
# --------------------------------------------------------------------------- #
def test_stop_validation_duplicates_and_ownership(client):
    _op, oh = _new_operator(client)
    bad = [
        {**TZANEEN, "lat": 23.8332},             # missing minus sign -> not South Africa
        {**TZANEEN, "lng": "30.16"},
        {**TZANEEN, "name": "X"},
        {"name": "No area", "lat": -23.9, "lng": 30.1},
    ]
    for body in bad:
        resp = client.post("/api/operator/stops", headers=oh, json=body)
        assert resp.status_code == 400 and error_code(resp) == "VALIDATION", body
    created = client.post("/api/operator/stops", headers=oh, json=TZANEEN).json()["stop"]
    assert created["owned"] is True and created["editable"] is True and created["platform"] is False

    # Another stop within ~25 m is a duplicate (10 m away here).
    near = client.post("/api/operator/stops", headers=oh, json={**TZANEEN, "name": "Rank 2", "lat": -23.83329})
    assert near.status_code == 409 and error_code(near) == "STOP_EXISTS"
    assert "Tzaneen Taxi Rank" in near.json()["error"]["message"]

    # Platform (seed) stops are listed and usable, but only their owner may edit them.
    stops = {s["id"]: s for s in client.get("/api/operator/stops", headers=oh).json()["stops"]}
    assert stops["polokwane-cbd"]["platform"] is True and stops["polokwane-cbd"]["editable"] is False
    resp = client.patch("/api/operator/stops/polokwane-cbd", headers=oh, json={"name": "Mine now"})
    assert resp.status_code == 403 and error_code(resp) == "STOP_NOT_YOURS"
    lc = operator_headers(client, LC_CODE)
    resp = client.patch(f"/api/operator/stops/{created['id']}", headers=lc, json={"name": "Hijack"})
    assert resp.status_code == 403 and error_code(resp) == "STOP_NOT_YOURS"
    resp = client.delete(f"/api/operator/stops/{created['id']}", headers=lc)
    assert resp.status_code == 403

    renamed = client.patch(f"/api/operator/stops/{created['id']}", headers=oh, json={"name": "Tzaneen CBD"})
    assert renamed.status_code == 200 and renamed.json()["stop"]["name"] == "Tzaneen CBD"
    assert client.delete(f"/api/operator/stops/{created['id']}", headers=oh).json() == {"ok": True}
    assert client.delete(f"/api/operator/stops/{created['id']}", headers=oh).status_code == 404


def test_moving_a_stop_redraws_routes_and_shared_stops_are_locked(client):
    net = _network(client)
    oh, route = net["oh"], net["route"]
    moved = client.patch(f"/api/operator/stops/{net['stops'][1]}", headers=oh,
                         json={"lat": -23.8900, "lng": 30.2900})
    assert moved.status_code == 200
    detail = client.get(f"/api/routes/{route['id']}").json()
    assert detail["path"][1] == [-23.89, 30.29]
    # In use on a route -> can't delete.
    resp = client.delete(f"/api/operator/stops/{net['stops'][1]}", headers=oh)
    assert resp.status_code == 409 and error_code(resp) == "STOP_IN_USE"

    # Limpopo Coaches uses one of Mopani Link's stops -> Mopani Link can no longer edit it.
    lc = operator_headers(client, LC_CODE)
    lc_route = client.post("/api/operator/routes", headers=lc, json=_route_body(
        net["stops"], code="LCX", stops=[
            {"stop_id": "polokwane-cbd", "minutes_from_origin": 0},
            {"stop_id": net["stops"][0], "minutes_from_origin": 75},
        ]))
    assert lc_route.status_code == 201, lc_route.text
    assert lc_route.json()["route"]["kind"] == "long_distance"  # operator's kind by default
    assert lc_route.json()["route"]["booking_enabled"] is False
    resp = client.patch(f"/api/operator/stops/{net['stops'][0]}", headers=oh, json={"name": "Renamed"})
    assert resp.status_code == 409 and error_code(resp) == "STOP_SHARED"
    listed = {s["id"]: s for s in client.get("/api/operator/stops", headers=oh).json()["stops"]}
    assert listed[net["stops"][0]]["editable"] is False and listed[net["stops"][0]]["routes_using"] == 2


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
def test_route_validation(client):
    _op, oh = _new_operator(client)
    ids = _stops(client, oh)
    s = lambda *pairs: [{"stop_id": sid, "minutes_from_origin": m} for sid, m in pairs]  # noqa: E731
    cases = [
        ({"code": "ML 1"}, "VALIDATION"),
        ({"code": ""}, "VALIDATION"),
        ({"fare_credits": 0}, "VALIDATION"),
        ({"fare_credits": "18"}, "VALIDATION"),
        ({"color": "blue"}, "VALIDATION"),
        ({"kind": "train"}, "VALIDATION"),
        ({"days": "sundays"}, "VALIDATION"),
        ({"first_bus": "5:45"}, "VALIDATION"),
        ({"last_bus": "24:00"}, "VALIDATION"),
        ({"frequency_minutes": None}, "VALIDATION"),  # no frequency and no headway text
        ({"description": "short"}, "VALIDATION"),
        ({"stops": s((ids[0], 0))}, "VALIDATION"),                          # one stop
        ({"stops": s((ids[0], 5), (ids[1], 20))}, "VALIDATION"),            # first not 0
        ({"stops": s((ids[0], 0), (ids[1], 20), (ids[2], 20))}, "VALIDATION"),  # not increasing
        ({"stops": s((ids[0], 0), (ids[1], 20), (ids[0], 30))}, "VALIDATION"),  # repeated stop
        ({"stops": s((ids[0], 0), ("nope", 20))}, "VALIDATION"),
        ({"stops": "ids"}, "VALIDATION"),
        ({"code": "lp1"}, "ROUTE_CODE_TAKEN"),  # Polokwane Metro's LP1, case-insensitive
    ]
    for override, code in cases:
        resp = client.post("/api/operator/routes", headers=oh, json=_route_body(ids, **override))
        assert resp.status_code in (400, 409) and error_code(resp) == code, (override, resp.text)
    assert client.get("/api/operator/routes", headers=oh).json()["routes"] == []

    # Set departures instead of a frequency (long-distance style).
    resp = client.post("/api/operator/routes", headers=oh, json=_route_body(
        ids, frequency_minutes=None, headway_text="3 departures daily", days="daily"))
    assert resp.status_code == 201, resp.text
    assert resp.json()["route"]["headway_text"] == "3 departures daily"
    assert resp.json()["route"]["frequency_minutes"] is None
    # Unauthenticated / other roles can't manage networks.
    assert client.get("/api/operator/routes").status_code == 401
    assert client.post("/api/operator/routes", headers=admin_headers(client), json={}).status_code in (401, 403)


def test_route_edits_fares_and_stop_changes(client):
    net = _network(client)
    oh, route_id, bus = net["oh"], net["route"]["id"], net["bus"]

    edited = client.patch(f"/api/operator/routes/{route_id}", headers=oh, json={
        "fare_credits": 21, "frequency_minutes": 90, "last_bus": "20:15", "name": "Tzaneen – Letsitele"})
    assert edited.status_code == 200, edited.text
    r = edited.json()["route"]
    assert r["fare_credits"] == 21 and r["headway_text"] == "Every 1 h 30 min"
    assert r["operates"] == "Mon–Fri · 05:45–20:15" and r["name"] == "Tzaneen – Letsitele"
    resp = client.patch(f"/api/operator/routes/{route_id}", headers=oh, json={"kind": "long_distance"})
    assert resp.status_code == 400

    # Same stops with new times keeps the drawn line; journey time + clock scale with it.
    times = [{"stop_id": sid, "minutes_from_origin": m} for sid, m in zip(net["stops"], (0, 30, 60))]
    retimed = client.patch(f"/api/operator/routes/{route_id}", headers=oh, json={"stops": times}).json()["route"]
    assert retimed["duration_minutes"] == 60 and [s["minutes_from_origin"] for s in retimed["stops"]] == [0, 30, 60]

    # With a live pass on the route, its stops can't change (fares and names still can).
    dh = bearer(login_driver(client, net["driver"]["access_code"]))
    client.post(f"/api/driver/trips/{bus['trip_id']}/start", headers=dh)
    wallet(client, "dev-edit", set_pin=True)
    quote = client.post("/api/passes/quote", headers=h("dev-edit"), json={
        "trip_id": bus["trip_id"], "boarding_stop_id": net["stops"][0],
        "alighting_stop_id": net["stops"][1], "passengers": 1})
    assert quote.json()["unit_fare_credits"] == 21
    client.post("/api/passes", headers=h("dev-edit"), json={
        "trip_id": bus["trip_id"], "boarding_stop_id": net["stops"][0],
        "alighting_stop_id": net["stops"][1], "passengers": 1, "pin": PIN})
    two_stops = times[:2]
    resp = client.patch(f"/api/operator/routes/{route_id}", headers=oh, json={"stops": two_stops})
    assert resp.status_code == 409 and error_code(resp) == "ROUTE_HAS_ACTIVE_PASSES"
    assert client.patch(f"/api/operator/routes/{route_id}", headers=oh,
                        json={"fare_credits": 19}).status_code == 200

    # Ending the run refunds the unboarded pass; then the stops can change.
    client.post(f"/api/driver/trips/{bus['trip_id']}/end", headers=dh)
    shorter = client.patch(f"/api/operator/routes/{route_id}", headers=oh, json={"stops": two_stops})
    assert shorter.status_code == 200 and len(shorter.json()["route"]["stops"]) == 2
    assert client.get(f"/api/routes/{route_id}").json()["destination"] == "Nkowankowa Plaza"


def test_seeded_route_fare_can_be_edited_by_its_operator_only(client):
    pm = operator_headers(client)
    lc = operator_headers(client, LC_CODE)
    assert client.patch("/api/operator/routes/lp1", headers=lc, json={"fare_credits": 1}).status_code == 404
    resp = client.patch("/api/operator/routes/lp1", headers=pm, json={"fare_credits": 17})
    assert resp.status_code == 200 and resp.json()["route"]["fare_credits"] == 17
    assert client.get("/api/routes/lp1").json()["fare_credits"] == 17
    listed = client.get("/api/operator/routes", headers=pm).json()["routes"]
    assert [r["code"] for r in listed] == ["LP1", "LP2", "LP3"]


# --------------------------------------------------------------------------- #
# Buses, retiring and archiving
# --------------------------------------------------------------------------- #
def test_bus_validation_and_scoping(client):
    net = _network(client)
    oh, route_id = net["oh"], net["route"]["id"]
    base = {"route_id": route_id, "bus_label": "Bus 8", "registration": "FX 99 ML L", "capacity": 60}
    cases = [
        ({"capacity": 0}, 400, "VALIDATION"),
        ({"capacity": 151}, 400, "VALIDATION"),
        ({"registration": "!!"}, 400, "VALIDATION"),
        ({"route_id": "lp1"}, 400, "VALIDATION"),           # another operator's route
        ({"driver_id": "drv-tebogo"}, 400, "VALIDATION"),    # another operator's driver
        ({"bus_label": "bus 7"}, 409, "BUS_LABEL_TAKEN"),
        ({"registration": "BF 12 AB L"}, 409, "REGISTRATION_TAKEN"),  # Polokwane Metro's Bus 101
    ]
    for override, status, code in cases:
        resp = client.post("/api/operator/buses", headers=oh, json={**base, **override})
        assert resp.status_code == status and error_code(resp) == code, (override, resp.text)
    created = client.post("/api/operator/buses", headers=oh, json=base)
    assert created.status_code == 201 and created.json()["bus"]["driver"] is None

    pm = operator_headers(client)
    assert client.patch(f"/api/operator/buses/{net['bus']['trip_id']}", headers=pm,
                        json={"capacity": 10}).status_code == 404
    assert client.post(f"/api/operator/buses/{net['bus']['trip_id']}/retire", headers=pm).status_code == 404
    assert [b["bus_label"] for b in client.get("/api/operator/buses", headers=oh).json()["buses"]] == ["Bus 7", "Bus 8"]
    resp = client.patch(f"/api/operator/buses/{net['bus']['trip_id']}", headers=oh, json={"driver_id": None})
    assert resp.status_code == 400  # driver changes go through assign-driver
    edited = client.patch(f"/api/operator/buses/{net['bus']['trip_id']}", headers=oh,
                          json={"capacity": 65, "bus_label": "Bus 7A", "registration": "FX 12 ML L"})
    assert edited.status_code == 200, edited.text
    assert edited.json()["bus"]["capacity"] == 65 and edited.json()["bus"]["bus_label"] == "Bus 7A"


def test_retire_bus_and_archive_route_lifecycle(client):
    net = _network(client)
    oh, route_id, bus, driver = net["oh"], net["route"]["id"], net["bus"], net["driver"]
    dh = bearer(login_driver(client, driver["access_code"]))
    client.post(f"/api/driver/trips/{bus['trip_id']}/start", headers=dh)

    resp = client.post(f"/api/operator/routes/{route_id}/archive", headers=oh)
    assert resp.status_code == 409 and error_code(resp) == "ROUTE_HAS_BUSES"
    resp = client.post(f"/api/operator/buses/{bus['trip_id']}/retire", headers=oh)
    assert resp.status_code == 409 and error_code(resp) == "BUS_RUNNING"
    other_route = client.post("/api/operator/routes", headers=oh, json=_route_body(
        net["stops"], code="ML2", stops=[{"stop_id": net["stops"][2], "minutes_from_origin": 0},
                                         {"stop_id": net["stops"][0], "minutes_from_origin": 35}]))
    resp = client.patch(f"/api/operator/buses/{bus['trip_id']}", headers=oh,
                        json={"route_id": other_route.json()["route"]["id"]})
    assert resp.status_code == 409 and error_code(resp) == "BUS_RUNNING"

    client.post(f"/api/driver/trips/{bus['trip_id']}/end", headers=dh)
    retired = client.post(f"/api/operator/buses/{bus['trip_id']}/retire", headers=oh)
    assert retired.status_code == 200 and retired.json()["bus"]["retired"] is True
    assert retired.json()["bus"]["driver"] is None
    # Gone from the driver console, the fleet and the counts; can't be assigned.
    assert client.get("/api/driver/trips", headers=dh).json()["trips"] == []
    assert client.get("/api/operator/overview", headers=oh).json()["fleet"] == []
    resp = client.post(f"/api/operator/trips/{bus['trip_id']}/assign-driver", headers=oh,
                       json={"driver_id": driver["id"]})
    assert resp.status_code == 409 and error_code(resp) == "BUS_RETIRED"
    assert client.patch(f"/api/operator/buses/{bus['trip_id']}", headers=oh,
                        json={"capacity": 5}).status_code == 409

    archived = client.post(f"/api/operator/routes/{route_id}/archive", headers=oh)
    assert archived.status_code == 200 and archived.json()["route"]["archived"] is True
    assert client.get(f"/api/routes/{route_id}").status_code == 404
    assert all(r["id"] != route_id for r in client.get("/api/routes").json()["routes"])
    assert client.get(f"/api/operators/{net['op_id']}").json()["stats"]["routes"] == 1  # only ML2
    resp = client.patch(f"/api/operator/routes/{route_id}", headers=oh, json={"fare_credits": 5})
    assert resp.status_code == 409 and error_code(resp) == "ROUTE_ARCHIVED"
    resp = client.post(f"/api/operator/buses/{bus['trip_id']}/restore", headers=oh)
    assert resp.status_code == 409 and error_code(resp) == "ROUTE_ARCHIVED"
    # The code is free again while archived; restoring then needs it back.
    clash = client.post("/api/operator/routes", headers=oh, json=_route_body(net["stops"], code="ml1"))
    assert clash.status_code == 201
    resp = client.post(f"/api/operator/routes/{route_id}/restore", headers=oh)
    assert resp.status_code == 409 and error_code(resp) == "ROUTE_CODE_TAKEN"
    client.patch(f"/api/operator/routes/{clash.json()['route']['id']}", headers=oh, json={"code": "ML9"})
    assert client.post(f"/api/operator/routes/{route_id}/restore", headers=oh).status_code == 200
    restored = client.post(f"/api/operator/buses/{bus['trip_id']}/restore", headers=oh)
    assert restored.status_code == 200 and restored.json()["bus"]["status"] == "scheduled"
    assert client.get(f"/api/routes/{route_id}").status_code == 200
