"""Public read endpoints: health, operators, routes, live feed, alerts and error shape."""
from __future__ import annotations

from helpers import error_code


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "transithub-api"
    assert body["version"] == "0.1.0"
    assert body["time"].endswith("Z")


def test_operators(client):
    resp = client.get("/api/operators")
    assert resp.status_code == 200
    ops = resp.json()["operators"]
    assert [op["id"] for op in ops] == ["jozi-metro", "highveld-coaches"]
    jozi, highveld = ops
    assert jozi == {
        "id": "jozi-metro",
        "name": "Jozi Metro",
        "short_name": "Jozi Metro",
        "tagline": "Your everyday city bus",
        "color": "#0E6B4F",
        "kind": "local",
        "description": jozi["description"],
        "operating_area": "Johannesburg",
    }
    assert highveld["name"] == "Highveld Coaches"
    assert highveld["tagline"] == "Comfortable intercity travel"
    assert highveld["color"] == "#4B3FC2"
    assert highveld["kind"] == "long_distance"
    assert highveld["operating_area"]
    assert jozi["description"] and highveld["description"]


def test_routes_list_and_seed_fields(client):
    resp = client.get("/api/routes")
    assert resp.status_code == 200
    routes = {r["id"]: r for r in resp.json()["routes"]}
    assert list(routes) == ["jm1", "jm2", "jm3", "hc1", "hc2"]

    jm1 = routes["jm1"]
    assert jm1["code"] == "JM1"
    assert jm1["name"] == "Soweto – CBD"  # en dash preserved (UTF-8 clean)
    assert jm1["kind"] == "local"
    assert jm1["operator_id"] == "jozi-metro"
    assert jm1["operator_name"] == "Jozi Metro"
    assert jm1["operator_color"] == "#0E6B4F"
    assert jm1["origin"] == "Thokoza Park"
    assert jm1["destination"] == "Ellis Park"
    assert jm1["via"] == ["Maponya Mall", "Orlando Stadium", "Joburg Theatre", "Park Station"]
    assert jm1["fare_credits"] == 15
    assert jm1["color"] == "#0E6B4F"
    assert jm1["frequency_minutes"] == 12
    assert jm1["headway_text"] == "Every 12 min"
    assert jm1["operates"] == "Mon–Sun · 05:15–22:30"
    assert jm1["duration_minutes"] == 54
    assert jm1["live_buses"] == 2
    assert isinstance(jm1["next_departure_minutes"], int) and jm1["next_departure_minutes"] >= 0
    assert jm1["crowding"] in ("seats", "standing", "full")
    assert jm1["alert_count"] == 1
    assert jm1["booking_enabled"] is True
    assert jm1["booking_note"] is None

    hc1 = routes["hc1"]
    assert hc1["kind"] == "long_distance"
    assert hc1["frequency_minutes"] is None
    assert hc1["headway_text"] == "3 departures daily"
    assert hc1["fare_credits"] == 450
    assert hc1["booking_enabled"] is False
    assert hc1["booking_note"] == "Seat reservations open in Phase 2 — buy at the counter for now."
    assert hc1["crowding"] in ("seats", "standing", "full")

    assert routes["jm2"]["headway_text"] == "Every 15 min"
    assert routes["jm2"]["fare_credits"] == 13
    # Route colour darkened from #D97828 for WCAG AA white-on-orange badge contrast.
    assert routes["jm2"]["color"] == "#B45309"
    assert routes["jm3"]["frequency_minutes"] == 20
    assert routes["jm3"]["fare_credits"] == 12
    assert routes["hc2"]["fare_credits"] == 320
    assert routes["hc2"]["color"] == "#B0463C"
    assert routes["hc2"]["booking_enabled"] is False


def test_routes_filters(client):
    local = client.get("/api/routes", params={"kind": "local"}).json()["routes"]
    assert [r["id"] for r in local] == ["jm1", "jm2", "jm3"]
    long_distance = client.get("/api/routes", params={"kind": "long_distance"}).json()["routes"]
    assert [r["id"] for r in long_distance] == ["hc1", "hc2"]
    highveld = client.get("/api/routes", params={"operator_id": "highveld-coaches"}).json()["routes"]
    assert [r["id"] for r in highveld] == ["hc1", "hc2"]
    combined = client.get(
        "/api/routes", params={"kind": "local", "operator_id": "jozi-metro"}
    ).json()["routes"]
    assert [r["id"] for r in combined] == ["jm1", "jm2", "jm3"]
    none = client.get("/api/routes", params={"operator_id": "jozi-metro", "kind": "long_distance"}).json()
    assert none == {"routes": []}


def test_route_detail_contract_and_seed(client):
    resp = client.get("/api/routes/jm1")
    assert resp.status_code == 200
    route = resp.json()
    # RouteSummary fields are all present on the detail.
    for key in (
        "id", "code", "name", "kind", "operator_id", "operator_name", "operator_color",
        "origin", "destination", "via", "fare_credits", "color", "frequency_minutes",
        "headway_text", "operates", "duration_minutes", "live_buses",
        "next_departure_minutes", "crowding", "alert_count", "booking_enabled", "booking_note",
    ):
        assert key in route, key
    assert route["description"] and isinstance(route["description"], str)
    assert route["first_bus"] == "05:15"
    assert route["last_bus"] == "22:30"
    assert route["days"] == "Monday – Sunday"

    stops = route["stops"]
    assert [s["stop_id"] for s in stops] == [
        "thokoza-park", "maponya-mall", "orlando-stadium", "joburg-theatre", "park-station", "ellis-park",
    ]
    assert [s["order"] for s in stops] == list(range(6))
    assert stops[0]["minutes_from_origin"] == 0
    assert stops[-1]["minutes_from_origin"] == 54
    offsets = [s["minutes_from_origin"] for s in stops]
    assert offsets == sorted(offsets)
    for stop in stops:
        assert {"stop_id", "name", "area", "lat", "lng", "order", "minutes_from_origin", "eta_minutes"} <= set(stop)
        if stop["eta_minutes"] is not None:
            assert isinstance(stop["eta_minutes"], int) and stop["eta_minutes"] >= 0

    # Path: starts at the origin stop, ends at the destination, all stops are vertices.
    path = route["path"]
    assert path[0] == [-26.2485, 27.878]
    assert path[-1] == [-26.1975, 28.0605]
    assert [-26.1935, 28.0405] in path  # joburg-theatre
    assert [-26.197, 28.0415] in path  # park-station
    assert all(isinstance(p, list) and len(p) == 2 for p in path)
    for stop in stops:
        assert [stop["lat"], stop["lng"]] in path

    # Live trips = running + suspended on this route (2 seeded buses).
    assert [t["trip_id"] for t in route["live_trips"]] == ["t-jm1-01", "t-jm1-02"]
    assert all(t["status"] in ("running", "suspended") for t in route["live_trips"])
    assert [a["id"] for a in route["alerts"]] == ["alert-001"]
    assert route["alerts"][0]["title"] == "M1 northbound delays"
    assert route["alert_count"] == 1


def test_route_detail_long_distance(client):
    resp = client.get("/api/routes/hc1")
    assert resp.status_code == 200
    route = resp.json()
    assert [s["stop_id"] for s in route["stops"]] == [
        "park-station", "heidelberg", "harrismith", "pietermaritzburg", "durban-beachfront",
    ]
    assert route["stops"][-1]["minutes_from_origin"] == 375
    assert route["live_trips"][0]["trip_id"] == "t-hc1-01"
    assert route["booking_enabled"] is False
    assert "Phase 2" in route["booking_note"]
    assert [a["id"] for a in route["alerts"]] == ["alert-002"]


def test_route_not_found(client):
    resp = client.get("/api/routes/nope")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "ROUTE_NOT_FOUND"


def test_live_seed_state(client):
    resp = client.get("/api/live")
    assert resp.status_code == 200
    body = resp.json()
    assert body["server_time"].endswith("Z")
    trips = {t["trip_id"]: t for t in body["trips"]}
    assert list(trips) == [
        "t-jm1-01", "t-jm1-02", "t-jm2-01", "t-jm2-02", "t-jm3-01", "t-hc1-01", "t-hc2-01",
    ]
    assert all(t["status"] == "running" for t in trips.values())

    # Seeded onboard targets / crowding / occupancy from docs/API.md section 7.
    expected = {
        "t-jm1-01": (36, 45, 80, "standing", 0.05),
        "t-jm1-02": (12, 45, 27, "seats", 0.55),
        "t-jm2-01": (9, 40, 23, "seats", 0.20),
        "t-jm2-02": (26, 40, 65, "standing", 0.70),
        "t-jm3-01": (45, 45, 100, "full", 0.40),
        "t-hc1-01": (28, 48, 58, "seats", 0.30),
        "t-hc2-01": (40, 48, 83, "standing", 0.65),
    }
    for trip_id, (onboard, capacity, occ, crowding, initial) in expected.items():
        trip = trips[trip_id]
        assert trip["onboard"] == onboard, trip_id
        assert trip["capacity"] == capacity, trip_id
        assert trip["occupancy_percent"] == occ, trip_id
        assert trip["crowding"] == crowding, trip_id
        # Seeded started_at matches the initial progress (allow for a little clock drift).
        assert abs(trip["progress"] - initial) < 0.01, (trip_id, trip["progress"])

    trip = trips["t-jm1-01"]
    assert trip["route_id"] == "jm1"
    assert trip["route_code"] == "JM1"
    assert trip["route_name"] == "Soweto – CBD"
    assert trip["route_kind"] == "local"
    assert trip["route_color"] == "#0E6B4F"
    assert trip["operator_id"] == "jozi-metro"
    assert trip["operator_name"] == "Jozi Metro"
    assert trip["bus_id"] == "bus-jm-01"
    assert trip["bus_label"] == "Bus 412"
    assert trip["registration"] == "GP 12 AB GP"
    assert trip["driver_name"] == "Sipho Dlamini"
    assert trip["current_stop"] == {"stop_id": "thokoza-park", "name": "Thokoza Park"}
    assert trip["next_stop"]["stop_id"] == "maponya-mall"
    assert trip["next_stop"]["eta_minutes"] >= 1
    assert -90 <= trip["lat"] <= -22 and 16 <= trip["lng"] <= 33
    assert 0 <= trip["bearing"] < 360
    assert 0 <= trip["progress"] < 1
    assert trip["updated_at"].endswith("Z")

    alerts = body["alerts"]
    assert [a["id"] for a in alerts] == ["alert-001", "alert-002", "alert-003"]  # newest first
    first = alerts[0]
    assert first["operator_name"] == "Jozi Metro"
    assert first["route_code"] == "JM1"
    assert first["type"] == "delay"
    assert first["severity"] == "warning"
    assert first["source"] == "operator"
    assert first["active"] is True
    assert first["expires_at"].endswith("Z")
    assert alerts[1]["title"] == "Durban coach departs from Bay 4"
    assert alerts[1]["severity"] == "info"
    assert alerts[2]["type"] == "diversion"
    assert alerts[2]["route_id"] == "jm3"


def test_alerts_filters(client):
    all_alerts = client.get("/api/alerts").json()["alerts"]
    assert [a["id"] for a in all_alerts] == ["alert-001", "alert-002", "alert-003"]

    jozi = client.get("/api/alerts", params={"operator_id": "jozi-metro"}).json()["alerts"]
    assert [a["id"] for a in jozi] == ["alert-001", "alert-003"]

    highveld = client.get("/api/alerts", params={"operator_id": "highveld-coaches"}).json()["alerts"]
    assert [a["id"] for a in highveld] == ["alert-002"]

    jm1 = client.get("/api/alerts", params={"route_id": "jm1"}).json()["alerts"]
    assert [a["id"] for a in jm1] == ["alert-001"]

    both = client.get(
        "/api/alerts", params={"operator_id": "jozi-metro", "route_id": "jm3"}
    ).json()["alerts"]
    assert [a["id"] for a in both] == ["alert-003"]

    assert client.get("/api/alerts", params={"route_id": "hc2"}).json() == {"alerts": []}


def test_error_shape_for_unknown_api_and_bad_body(client):
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"
    assert isinstance(resp.json()["error"]["message"], str)

    # Malformed body → 400 VALIDATION (not FastAPI's 422).
    resp = client.post("/api/wallet/topup", headers={"X-Device-Id": "dev-bad-body"}, json={"amount_credits": "abc"})
    assert resp.status_code == 400
    assert error_code(resp) == "VALIDATION"

    resp = client.post(
        "/api/passes/quote",
        headers={"X-Device-Id": "dev-bad-body", "Content-Type": "application/json"},
        content="{not json",
    )
    assert resp.status_code == 400
    assert error_code(resp) == "VALIDATION"


def test_cors_headers_present(client):
    resp = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "*"
