"""Public read endpoints (v0.2 Limpopo seed): health, operators, routes, live, alerts, errors."""
from __future__ import annotations

from helpers import error_code


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "transithub-api"
    assert body["version"] == "0.2.0"
    assert body["time"].endswith("Z")


def test_operators_limpopo_extended_shape(client):
    resp = client.get("/api/operators")
    assert resp.status_code == 200
    ops = resp.json()["operators"]
    assert [op["id"] for op in ops] == ["polokwane-metro", "limpopo-coaches"]
    pm, lc = ops
    expected_pm = {
        "id": "polokwane-metro",
        "name": "Polokwane Metro",
        "short_name": "Polokwane Metro",
        "tagline": "Your everyday Polokwane city bus",
        "color": "#0E6B4F",
        "kind": "local",
        "description": "Polokwane's community bus company, running reliable local routes across the city and surrounding communities since 2018.",
        "operating_area": "Polokwane & Capricorn",
        "province": "Limpopo",
        "since": 2018,
        "rating": 4.8,
        "status": "active",
    }
    assert pm == expected_pm
    assert "access_code" not in pm
    assert lc["name"] == "Limpopo Coaches"
    assert lc["tagline"] == "Connecting Limpopo to Gauteng and beyond"
    assert lc["color"] == "#4B3FC2"
    assert lc["kind"] == "long_distance"
    assert lc["province"] == "Limpopo"
    assert lc["since"] == 2014 and lc["rating"] == 4.7 and lc["status"] == "active"
    assert "access_code" not in lc
    # Old v0.1 operators are gone.
    assert {op["id"] for op in ops}.isdisjoint({"jozi-metro", "highveld-coaches"})


def test_routes_list_and_seed_fields(client):
    resp = client.get("/api/routes")
    assert resp.status_code == 200
    routes = {r["id"]: r for r in resp.json()["routes"]}
    assert list(routes) == ["lp1", "lp2", "lp3", "lc1", "lc2", "lc3"]

    lp1 = routes["lp1"]
    assert lp1["code"] == "LP1"
    assert lp1["name"] == "Polokwane – Seshego – Mankweng"  # en dash preserved
    assert lp1["kind"] == "local"
    assert lp1["operator_id"] == "polokwane-metro"
    assert lp1["operator_name"] == "Polokwane Metro"
    assert lp1["operator_color"] == "#0E6B4F"
    assert lp1["origin"] == "Polokwane CBD"
    assert lp1["destination"] == "University of Limpopo"
    assert lp1["via"] == ["Flora Park", "Seshego Circle", "Mankweng Hospital"]
    assert lp1["fare_credits"] == 15
    assert lp1["color"] == "#0E6B4F"
    assert lp1["frequency_minutes"] == 15
    assert lp1["headway_text"] == "Every 15 min"
    assert lp1["operates"] == "Mon–Sun · 05:30–21:30"
    assert lp1["duration_minutes"] == 55
    assert lp1["live_buses"] == 2
    assert isinstance(lp1["next_departure_minutes"], int) and lp1["next_departure_minutes"] >= 0
    assert lp1["crowding"] in ("seats", "standing", "full")
    assert lp1["alert_count"] == 1
    assert lp1["booking_enabled"] is True
    assert lp1["booking_note"] is None

    lp2, lp3 = routes["lp2"], routes["lp3"]
    assert lp2["name"] == "Polokwane – Bendor – Mall of the North"
    assert lp2["fare_credits"] == 12 and lp2["frequency_minutes"] == 12
    assert lp2["headway_text"] == "Every 12 min" and lp2["color"] == "#B45309"
    assert lp2["operates"] == "Mon–Sun · 05:45–21:00"
    assert lp2["duration_minutes"] == 34 and lp2["alert_count"] == 0
    assert lp3["name"] == "Polokwane – Chuniespoort – Lebowakgomo"
    assert lp3["fare_credits"] == 16 and lp3["frequency_minutes"] == 25
    assert lp3["headway_text"] == "Every 25 min" and lp3["color"] == "#2F6FA8"
    assert lp3["operates"] == "Mon–Fri · 05:45–19:30"
    assert lp3["duration_minutes"] == 48 and lp3["alert_count"] == 1

    lc1 = routes["lc1"]
    assert lc1["code"] == "LC1"
    assert lc1["name"] == "Polokwane – Pretoria – Johannesburg"
    assert lc1["kind"] == "long_distance"
    assert lc1["operator_id"] == "limpopo-coaches"
    assert lc1["fare_credits"] == 380
    assert lc1["frequency_minutes"] is None
    assert lc1["headway_text"] == "3 departures daily"
    assert lc1["operates"] == "Daily · 06:00, 09:00, 14:00"
    assert lc1["duration_minutes"] == 330
    assert lc1["color"] == "#4B3FC2"
    assert lc1["booking_enabled"] is False
    assert lc1["booking_note"] == "Seat reservations open in Phase 2 — buy at the counter for now."
    assert lc1["alert_count"] == 1
    assert "Jozi" not in str(routes) and "JM1" not in str(routes) and "HC1" not in str(routes)

    lc2, lc3 = routes["lc2"], routes["lc3"]
    assert lc2["fare_credits"] == 220 and lc2["duration_minutes"] == 210 and lc2["color"] == "#B0463C"
    assert lc2["operates"] == "Daily · 06:30, 10:00, 15:30"
    assert lc3["fare_credits"] == 260 and lc3["duration_minutes"] == 180 and lc3["color"] == "#0F766E"
    assert lc3["operates"] == "Daily · 06:15, 10:30, 15:00"
    assert lc3["headway_text"] == "3 departures daily"


def test_routes_filters(client):
    local = client.get("/api/routes", params={"kind": "local"}).json()["routes"]
    assert [r["id"] for r in local] == ["lp1", "lp2", "lp3"]
    long_distance = client.get("/api/routes", params={"kind": "long_distance"}).json()["routes"]
    assert [r["id"] for r in long_distance] == ["lc1", "lc2", "lc3"]
    coaches = client.get("/api/routes", params={"operator_id": "limpopo-coaches"}).json()["routes"]
    assert [r["id"] for r in coaches] == ["lc1", "lc2", "lc3"]
    pm = client.get("/api/routes", params={"operator_id": "polokwane-metro"}).json()["routes"]
    assert [r["id"] for r in pm] == ["lp1", "lp2", "lp3"]
    none = client.get(
        "/api/routes", params={"operator_id": "polokwane-metro", "kind": "long_distance"}
    ).json()
    assert none == {"routes": []}
    # Old IDs are gone.
    assert client.get("/api/routes", params={"operator_id": "jozi-metro"}).json() == {"routes": []}


def test_route_detail_lp1(client):
    resp = client.get("/api/routes/lp1")
    assert resp.status_code == 200
    route = resp.json()
    for key in (
        "id", "code", "name", "kind", "operator_id", "operator_name", "operator_color",
        "origin", "destination", "via", "fare_credits", "color", "frequency_minutes",
        "headway_text", "operates", "duration_minutes", "live_buses",
        "next_departure_minutes", "crowding", "alert_count", "booking_enabled", "booking_note",
        "description", "first_bus", "last_bus", "days", "stops", "path", "live_trips", "alerts",
    ):
        assert key in route, key
    assert route["description"].startswith("A busy cross-town link from Polokwane CBD")
    assert route["first_bus"] == "05:30" and route["last_bus"] == "21:30"
    assert route["days"] == "Monday – Sunday"
    assert route["alert_count"] == 1

    stops = route["stops"]
    assert [s["stop_id"] for s in stops] == [
        "polokwane-cbd", "flora-park", "seshego", "mankweng-hospital", "university-of-limpopo",
    ]
    assert [s["order"] for s in stops] == list(range(5))
    assert stops[0]["minutes_from_origin"] == 0
    assert stops[-1]["minutes_from_origin"] == 55
    offsets = [s["minutes_from_origin"] for s in stops]
    assert offsets == sorted(offsets)
    for stop in stops:
        assert {"stop_id", "name", "area", "lat", "lng", "order", "minutes_from_origin", "eta_minutes"} <= set(stop)
        if stop["eta_minutes"] is not None:
            assert isinstance(stop["eta_minutes"], int) and stop["eta_minutes"] >= 0

    path = route["path"]
    assert path[0] == [-23.9045, 29.4689]
    assert path[-1] == [-23.887, 29.738]
    assert [-23.8995, 29.455] in path and [-23.884, 29.71] in path
    assert len(path) == 14
    assert all(isinstance(p, list) and len(p) == 2 for p in path)
    for stop in stops:
        assert [stop["lat"], stop["lng"]] in path

    assert [t["trip_id"] for t in route["live_trips"]] == ["t-lp1-01", "t-lp1-02"]
    assert all(t["status"] in ("running", "suspended") for t in route["live_trips"])
    assert route["live_trips"][0]["driver"]["name"] == "Tebogo Mokoena"
    assert route["live_trips"][0]["operator"]["id"] == "polokwane-metro"
    assert [a["id"] for a in route["alerts"]] == ["alert-001"]
    assert route["alerts"][0]["title"] == "N1 northbound delays"


def test_route_detail_long_distance_lc1(client):
    resp = client.get("/api/routes/lc1")
    assert resp.status_code == 200
    route = resp.json()
    assert [s["stop_id"] for s in route["stops"]] == [
        "polokwane-cbd", "mokopane", "bela-bela", "pretoria-station", "park-station",
    ]
    assert route["stops"][-1]["minutes_from_origin"] == 330
    assert route["operator_name"] == "Limpopo Coaches"
    assert route["operator_color"] == "#4B3FC2"
    assert [t["trip_id"] for t in route["live_trips"]] == ["t-lc1-01"]
    assert route["booking_enabled"] is False
    assert "Phase 2" in route["booking_note"]
    assert [a["id"] for a in route["alerts"]] == ["alert-002"]

    lc2 = client.get("/api/routes/lc2").json()
    assert [s["stop_id"] for s in lc2["stops"]] == ["polokwane-cbd", "haenertsburg", "tzaneen", "giyani"]
    assert lc2["stops"][-1]["minutes_from_origin"] == 210
    lc3 = client.get("/api/routes/lc3").json()
    assert [s["stop_id"] for s in lc3["stops"]] == ["polokwane-cbd", "makhado", "musina"]
    assert lc3["stops"][-1]["minutes_from_origin"] == 180
    assert lc3["operator_name"] == "Limpopo Coaches"


def test_route_not_found(client):
    for route_id in ("nope", "jm1", "hc1"):
        resp = client.get(f"/api/routes/{route_id}")
        assert resp.status_code == 404
        assert error_code(resp) == "ROUTE_NOT_FOUND"


def test_live_seed_state(client):
    resp = client.get("/api/live")
    assert resp.status_code == 200
    body = resp.json()
    assert body["server_time"].endswith("Z")
    trips = {t["trip_id"]: t for t in body["trips"]}
    assert list(trips) == [
        "t-lp1-01", "t-lp1-02", "t-lp2-01", "t-lp2-02", "t-lp3-01", "t-lc1-01", "t-lc2-01", "t-lc3-01",
    ]
    assert all(t["status"] == "running" for t in trips.values())

    # Seeded onboard targets / crowding / occupancy from docs/API-V0.2.md section 7.6.
    expected = {
        "t-lp1-01": (36, 45, 80, "standing", 0.05),
        "t-lp1-02": (12, 45, 27, "seats", 0.55),
        "t-lp2-01": (9, 40, 23, "seats", 0.20),
        "t-lp2-02": (26, 40, 65, "standing", 0.70),
        "t-lp3-01": (45, 45, 100, "full", 0.40),
        "t-lc1-01": (28, 48, 58, "seats", 0.30),
        "t-lc2-01": (40, 48, 83, "standing", 0.65),
        "t-lc3-01": (17, 48, 35, "seats", 0.45),
    }
    for trip_id, (onboard, capacity, occ, crowding, initial) in expected.items():
        trip = trips[trip_id]
        assert trip["onboard"] == onboard, trip_id
        assert trip["capacity"] == capacity, trip_id
        assert trip["occupancy_percent"] == occ, trip_id
        assert trip["crowding"] == crowding, trip_id
        assert abs(trip["progress"] - initial) < 0.01, (trip_id, trip["progress"])

    trip = trips["t-lp1-01"]
    assert trip["route_id"] == "lp1" and trip["route_code"] == "LP1"
    assert trip["route_name"] == "Polokwane – Seshego – Mankweng"
    assert trip["route_kind"] == "local" and trip["route_color"] == "#0E6B4F"
    assert trip["operator_id"] == "polokwane-metro" and trip["operator_name"] == "Polokwane Metro"
    assert trip["bus_id"] == "bus-lp-01" and trip["bus_label"] == "Bus 101"
    assert trip["registration"] == "BF 12 AB L"
    assert trip["driver_name"] == "Tebogo Mokoena"
    assert trip["current_stop"] == {"stop_id": "polokwane-cbd", "name": "Polokwane CBD"}
    assert trip["next_stop"]["stop_id"] == "flora-park"
    assert trip["next_stop"]["eta_minutes"] >= 1
    assert -35 <= trip["lat"] <= -22 and 16 <= trip["lng"] <= 33
    assert 0 <= trip["bearing"] < 360
    assert 0 <= trip["progress"] < 1
    assert trip["updated_at"].endswith("Z")

    # v0.2: nested public driver + operator objects.
    driver = trip["driver"]
    assert set(driver) == {"id", "name", "experience_years", "rating", "bio", "languages"}
    assert driver["id"] == "drv-tebogo"
    assert driver["name"] == "Tebogo Mokoena"
    assert driver["experience_years"] == 9 and driver["rating"] == 4.8
    assert driver["languages"] == ["Sepedi", "English"]
    assert driver["bio"].startswith("Born in Seshego")
    assert "access_code" not in driver and "status" not in driver
    operator = trip["operator"]
    assert operator["id"] == "polokwane-metro" and operator["name"] == "Polokwane Metro"
    assert operator["province"] == "Limpopo" and operator["since"] == 2018
    assert operator["rating"] == 4.8 and operator["status"] == "active"
    assert "access_code" not in operator

    lc3 = trips["t-lc3-01"]
    assert lc3["driver"]["name"] == "Tshilidzi Mudau"
    assert lc3["driver"]["experience_years"] == 12
    assert lc3["operator"]["name"] == "Limpopo Coaches"
    assert lc3["bus_label"] == "Coach 515" and lc3["registration"] == "BN 65 QR L"
    assert lc3["route_code"] == "LC3" and lc3["route_color"] == "#0F766E"

    alerts = body["alerts"]
    assert [a["id"] for a in alerts] == ["alert-001", "alert-002", "alert-003"]
    first = alerts[0]
    assert first["operator_name"] == "Polokwane Metro"
    assert first["route_code"] == "LP1"
    assert first["type"] == "delay" and first["severity"] == "warning"
    assert first["source"] == "operator" and first["active"] is True
    assert first["title"] == "N1 northbound delays"
    assert first["expires_at"].endswith("Z")
    assert alerts[1]["title"] == "Johannesburg coach departs from Bay 3"
    assert alerts[1]["operator_id"] == "limpopo-coaches"
    assert alerts[1]["severity"] == "info"
    assert alerts[2]["type"] == "diversion" and alerts[2]["route_id"] == "lp3"
    assert alerts[2]["title"] == "Roadworks near Chuniespoort"


def test_alerts_filters(client):
    all_alerts = client.get("/api/alerts").json()["alerts"]
    assert [a["id"] for a in all_alerts] == ["alert-001", "alert-002", "alert-003"]
    pm = client.get("/api/alerts", params={"operator_id": "polokwane-metro"}).json()["alerts"]
    assert [a["id"] for a in pm] == ["alert-001", "alert-003"]
    lc = client.get("/api/alerts", params={"operator_id": "limpopo-coaches"}).json()["alerts"]
    assert [a["id"] for a in lc] == ["alert-002"]
    lp1 = client.get("/api/alerts", params={"route_id": "lp1"}).json()["alerts"]
    assert [a["id"] for a in lp1] == ["alert-001"]
    both = client.get("/api/alerts", params={"operator_id": "polokwane-metro", "route_id": "lp3"}).json()["alerts"]
    assert [a["id"] for a in both] == ["alert-003"]
    assert client.get("/api/alerts", params={"route_id": "lc2"}).json() == {"alerts": []}
    # Old / hidden IDs simply yield no alerts.
    assert client.get("/api/alerts", params={"operator_id": "jozi-metro"}).json() == {"alerts": []}


def test_error_shape_for_unknown_api_and_bad_body(client):
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"
    assert isinstance(resp.json()["error"]["message"], str)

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
