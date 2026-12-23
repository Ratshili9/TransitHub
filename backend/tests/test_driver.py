"""Driver console (v0.2 token-scoped): trips, manifest, board/alight, walk-ups, crowding,
incidents, start/end/resume and per-driver trip access control."""
from __future__ import annotations

import sqlite3
import time
from datetime import timedelta

from app.core import parse_iso, utcnow
from helpers import (
    PIN,
    admin_headers,
    buy,
    driver_headers,
    error_code,
    h,
    live_by_trip,
    login_driver,
    operator_headers,
    wallet,
)


def _manifest(client, trip_id="t-lp1-01", token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else driver_headers(client, trip_id)
    resp = client.get(f"/api/driver/trips/{trip_id}/manifest", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _driver_trip(client, trip_id, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else driver_headers(client, trip_id)
    trips = client.get("/api/driver/trips", headers=headers).json()["trips"]
    return next((t for t in trips if t["trip_id"] == trip_id), None)


# --------------------------------------------------------------------------- #
# Trips + manifest
# --------------------------------------------------------------------------- #
def test_driver_trips_are_scoped_to_assigned_trips(client):
    token = login_driver(client, "412806")  # Tebogo -> t-lp1-01 only
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.get("/api/driver/trips", headers=headers)
    assert resp.status_code == 200
    trips = resp.json()["trips"]
    assert [t["trip_id"] for t in trips] == ["t-lp1-01"]
    trip = trips[0]
    assert {"trip_id", "driver_name", "status", "expected_boardings", "expected_passengers",
            "boarded_passengers", "driver", "operator"} <= set(trip)
    assert trip["driver"]["name"] == "Tebogo Mokoena"
    assert trip["operator"]["name"] == "Polokwane Metro"
    assert trip["driver_name"] == "Tebogo Mokoena"
    assert trip["expected_boardings"] == 2       # SEED02 + SEED03
    assert trip["expected_passengers"] == 3      # 2 + 1 passengers
    assert trip["boarded_passengers"] == 3       # SEED01
    assert trip["onboard"] == 36

    # Every seeded driver sees exactly their own bus.
    expected = {
        "430917": ["t-lp1-02"], "508221": ["t-lp2-01"], "527640": ["t-lp2-02"],
        "614308": ["t-lp3-01"], "620451": ["t-lc1-01"], "738512": ["t-lc2-01"],
        "752903": ["t-lc3-01"],
    }
    for code, trip_ids in expected.items():
        hdr = {"Authorization": f"Bearer {login_driver(client, code)}"}
        got = [t["trip_id"] for t in client.get("/api/driver/trips", headers=hdr).json()["trips"]]
        assert got == trip_ids, code

    # t-lc1-01 driver sees the coach data.
    hc = client.get("/api/driver/trips", headers=driver_headers(client, "t-lc1-01")).json()["trips"][0]
    assert hc["route_code"] == "LC1"
    assert hc["driver_name"] == "Kgaugelo Mphahlele"
    assert hc["operator"]["name"] == "Limpopo Coaches"
    assert hc["expected_boardings"] == 2 and hc["expected_passengers"] == 3
    assert hc["boarded_passengers"] == 8 and hc["onboard"] == 28


def test_driver_trips_ordering_running_suspended_completed(client):
    # Give Tebogo two more trips (LP1's second bus and LP2's first bus) via the operator API.
    oh = operator_headers(client)  # Polokwane Metro
    for trip_id, driver_id in (("t-lp1-02", "drv-tebogo"), ("t-lp2-01", "drv-tebogo")):
        r = client.post(f"/api/operator/trips/{trip_id}/assign-driver", headers=oh,
                        json={"driver_id": driver_id})
        assert r.status_code == 200, r.text
    assert client.post("/api/driver/trips/t-lp1-02/end", headers=driver_headers(client, "t-lp1-01")).status_code == 200
    # Assign t-lp2-01 back? keep tebogo; suspend t-lp1-02 after restarting it.
    dh = driver_headers(client, "t-lp1-01")
    trips = client.get("/api/driver/trips", headers=dh).json()["trips"]
    statuses = [t["status"] for t in trips]
    rank = {"running": 0, "suspended": 1, "scheduled": 2, "completed": 3}
    assert [rank[s] for s in statuses] == sorted(rank[s] for s in statuses)
    assert [t["trip_id"] for t in trips] == ["t-lp1-01", "t-lp2-01", "t-lp1-02"]
    assert statuses == ["running", "running", "completed"]

    # Restart t-lp1-02, then report a breakdown on it via Tebogo's token → suspended.
    assert client.post("/api/driver/trips/t-lp1-02/start", headers=dh).status_code == 200
    assert client.post(
        "/api/driver/trips/t-lp1-02/incidents", headers=dh,
        json={"type": "breakdown", "message": "Engine warning light came on."},
    ).status_code == 201
    trips = client.get("/api/driver/trips", headers=dh).json()["trips"]
    assert [(t["trip_id"], t["status"]) for t in trips] == [
        ("t-lp1-01", "running"), ("t-lp2-01", "running"), ("t-lp1-02", "suspended"),
    ]
    # Order: running (route order) → suspended → completed.
    assert client.post("/api/driver/trips/t-lp2-01/end", headers=dh).status_code == 200
    trips = client.get("/api/driver/trips", headers=dh).json()["trips"]
    assert [(t["trip_id"], t["status"]) for t in trips] == [
        ("t-lp1-01", "running"), ("t-lp1-02", "suspended"), ("t-lp2-01", "completed"),
    ]
    # Original driver of t-lp1-02 now has no trips.
    assert client.get("/api/driver/trips", headers=driver_headers(client, "430917")).json()["trips"] == []


def test_manifest_seed_trip_and_alert(client):
    manifest = _manifest(client, "t-lp1-01")
    assert set(manifest) == {"trip", "route", "passes", "walkups", "summary", "alerts"}
    trip = manifest["trip"]
    assert trip["trip_id"] == "t-lp1-01" and trip["status"] == "running" and trip["onboard"] == 36
    assert trip["driver"]["name"] == "Tebogo Mokoena"
    assert trip["operator"]["name"] == "Polokwane Metro"

    route = manifest["route"]
    assert route["id"] == "lp1" and route["code"] == "LP1"
    assert route["name"] == "Polokwane – Seshego – Mankweng"
    assert route["kind"] == "local" and route["color"] == "#0E6B4F"
    assert route["operator_id"] == "polokwane-metro" and route["operator_name"] == "Polokwane Metro"
    assert [s["stop_id"] for s in route["stops"]] == [
        "polokwane-cbd", "flora-park", "seshego", "mankweng-hospital", "university-of-limpopo",
    ]
    assert set(route["stops"][0]) == {"stop_id", "name", "area", "lat", "lng", "order"}
    assert [s["order"] for s in route["stops"]] == list(range(5))

    # Passes ordered by boarding stop order, then created_at.
    assert [(p["reference"], p["status"], p["passengers"]) for p in manifest["passes"]] == [
        ("TH-SEED01", "boarded", 3),
        ("TH-SEED02", "active", 2),
        ("TH-SEED03", "active", 1),
    ]
    for p in manifest["passes"]:
        assert p["route_color"] == "#0E6B4F" and p["operator_name"] == "Polokwane Metro"
        assert p["route_kind"] == "local"
        assert p["boarding_code"].isdigit() and len(p["boarding_code"]) == 4

    assert manifest["walkups"] == {"boardings": 38, "alightings": 5}
    summary = manifest["summary"]
    assert summary["expected_boardings"] == 3
    assert summary["expected_alightings"] == [
        {"stop_id": "seshego", "stop_name": "Seshego Circle", "passengers": 3},
        {"stop_id": "mankweng-hospital", "stop_name": "Mankweng Hospital", "passengers": 2},
        {"stop_id": "university-of-limpopo", "stop_name": "University of Limpopo", "passengers": 1},
    ]
    assert summary["boarded_passengers"] == 3
    assert summary["walkup_boardings"] == 38 and summary["walkup_alightings"] == 5
    assert summary["onboard"] == 36 and summary["capacity"] == 45
    assert summary["occupancy_percent"] == 80 and summary["crowding"] == "standing"
    assert [a["id"] for a in manifest["alerts"]] == ["alert-001"]


def test_manifest_long_distance_and_access_control(client):
    manifest = _manifest(client, "t-lc1-01")
    assert [(p["reference"], p["status"], p["passengers"]) for p in manifest["passes"]] == [
        ("TH-SEED13", "boarded", 4),
        ("TH-SEED14", "boarded", 4),
        ("TH-SEED15", "active", 2),
        ("TH-SEED16", "active", 1),
    ]
    assert manifest["summary"]["expected_boardings"] == 3
    # Expected alightings = app passengers on board (8 boarded) + still to board (3 active) = 11.
    assert manifest["summary"]["expected_alightings"] == [
        {"stop_id": "park-station", "stop_name": "Johannesburg Park Station", "passengers": 11},
    ]
    assert manifest["summary"]["onboard"] == 28
    assert manifest["summary"]["occupancy_percent"] == 58
    assert manifest["summary"]["crowding"] == "seats"
    assert [a["id"] for a in manifest["alerts"]] == ["alert-002"]
    assert manifest["route"]["operator_name"] == "Limpopo Coaches"
    assert manifest["route"]["kind"] == "long_distance"

    # Driver of t-lp1-01 cannot touch any other driver's trip.
    dh = driver_headers(client, "t-lp1-01")
    for method, path, body in (
        ("get", "/api/driver/trips/t-lp2-01/manifest", None),
        ("post", "/api/driver/trips/t-lp2-01/start", None),
        ("post", "/api/driver/trips/t-lp2-01/end", None),
        ("post", "/api/driver/trips/t-lp2-01/resume", None),
        ("post", "/api/driver/trips/t-lp2-01/walkups", {"type": "board", "count": 1}),
        ("post", "/api/driver/trips/t-lp2-01/crowding", {"crowding": "full"}),
        ("post", "/api/driver/trips/t-lp2-01/incidents", {"type": "delay", "message": "Not mine."}),
        ("post", "/api/driver/trips/t-lp2-01/passes/pass-seed-06/board", None),
        ("post", "/api/driver/trips/t-lp2-01/passes/pass-seed-06/alight", None),
        # Unknown trips are also NOT_YOUR_TRIP (no existence leak).
        ("get", "/api/driver/trips/t-nope/manifest", None),
        ("post", "/api/driver/trips/t-nope/start", None),
    ):
        resp = getattr(client, method)(path, headers=dh, **({"json": body} if body is not None else {}))
        assert resp.status_code == 403, (method, path, resp.status_code, resp.text)
        assert error_code(resp) == "NOT_YOUR_TRIP", (method, path)
    # Nothing changed on t-lp2-01.
    assert live_by_trip(client)["t-lp2-01"]["status"] == "running"
    assert _manifest(client, "t-lp2-01")["summary"]["onboard"] == 9


# --------------------------------------------------------------------------- #
# Board / alight
# --------------------------------------------------------------------------- #
def test_board_and_alight_pass(client):
    device = "drv-board"
    wallet(client, device, set_pin=True)
    pass_ = buy(client, device, passengers=2).json()["pass"]
    dh = driver_headers(client, "t-lp1-01")

    summary = _manifest(client, "t-lp1-01")["summary"]
    assert summary["expected_boardings"] == 5
    assert summary["boarded_passengers"] == 3
    assert summary["onboard"] == 36
    assert summary["expected_alightings"][1] == {
        "stop_id": "mankweng-hospital", "stop_name": "Mankweng Hospital", "passengers": 4,
    }

    # Wrong trip → 403 NOT_YOUR_TRIP; unknown pass on own trip → 404 PASS_NOT_FOUND.
    resp = client.post(f"/api/driver/trips/t-lp1-02/passes/{pass_['id']}/board", headers=dh)
    assert resp.status_code == 403 and error_code(resp) == "NOT_YOUR_TRIP"
    resp = client.post("/api/driver/trips/t-lp1-01/passes/pass-nope/board", headers=dh)
    assert resp.status_code == 404 and error_code(resp) == "PASS_NOT_FOUND"

    resp = client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/board", headers=dh)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    boarded = body["pass"]
    assert boarded["status"] == "boarded"
    assert boarded["boarded_at"] and boarded["boarded_at"].endswith("Z")
    assert boarded["completed_at"] is None
    summary = body["manifest"]["summary"]
    assert summary["expected_boardings"] == 3
    assert summary["boarded_passengers"] == 5
    assert summary["onboard"] == 38
    assert summary["occupancy_percent"] == 84
    assert summary["expected_alightings"][1]["passengers"] == 4
    statuses = {p["id"]: p["status"] for p in body["manifest"]["passes"]}
    assert statuses[pass_["id"]] == "boarded"

    resp = client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/board", headers=dh)
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"
    resp = client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/alight", headers=dh)
    assert resp.status_code == 200
    assert resp.json()["pass"]["status"] == "completed"
    assert resp.json()["pass"]["completed_at"].endswith("Z")

    resp = client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/alight", headers=dh)
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_ONBOARD"
    resp = client.post("/api/driver/trips/t-lp1-01/passes/pass-nope/alight", headers=dh)
    assert resp.status_code == 404 and error_code(resp) == "PASS_NOT_FOUND"

    summary = _manifest(client, "t-lp1-01")["summary"]
    assert summary["expected_boardings"] == 3
    assert summary["boarded_passengers"] == 3
    assert summary["onboard"] == 36
    assert summary["occupancy_percent"] == 80
    assert summary["expected_alightings"][1]["passengers"] == 2
    resp = client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/board", headers=dh)
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"

    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 90
    assert w["passes"][0]["status"] == "completed"
    assert w["active_pass"] is None


def test_board_pass_from_other_trip_is_not_found_on_assigned_own_trip(client):
    # Assign t-lp1-02 to Tebogo so he owns both trips; a pass bought on t-lp1-02
    # cannot be boarded against t-lp1-01 (404 PASS_NOT_FOUND, not a 403).
    oh = operator_headers(client)
    assert client.post("/api/operator/trips/t-lp1-02/assign-driver", headers=oh,
                       json={"driver_id": "drv-tebogo"}).status_code == 200
    device = "drv-cross"
    wallet(client, device, set_pin=True)
    pass_ = buy(client, device, trip_id="t-lp1-02", boarding="polokwane-cbd",
                alighting="seshego", passengers=1).json()["pass"]
    dh = driver_headers(client, "t-lp1-01")
    resp = client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/board", headers=dh)
    assert resp.status_code == 404 and error_code(resp) == "PASS_NOT_FOUND"
    resp = client.post(f"/api/driver/trips/t-lp1-02/passes/{pass_['id']}/board", headers=dh)
    assert resp.status_code == 200
    assert resp.json()["pass"]["status"] == "boarded"


# --------------------------------------------------------------------------- #
# Walk-ups
# --------------------------------------------------------------------------- #
def test_walkups_board_and_alight(client):
    dh = driver_headers(client, "t-lp2-01")  # t-lp2-01: onboard 9 (2 boarded pax + 9 walk-ups - 2)
    resp = client.post("/api/driver/trips/t-lp2-01/walkups", headers=dh, json={"type": "alight", "count": 10})
    assert resp.status_code == 409, resp.text
    assert error_code(resp) == "NOT_ENOUGH_ONBOARD"
    assert _manifest(client, "t-lp2-01")["walkups"] == {"boardings": 9, "alightings": 2}

    resp = client.post("/api/driver/trips/t-lp2-01/walkups", headers=dh, json={"type": "board", "count": 2})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["walkups"] == {"boardings": 11, "alightings": 2}
    assert body["summary"]["walkup_boardings"] == 11
    assert body["summary"]["onboard"] == 11
    assert body["summary"]["occupancy_percent"] == 28  # 11/40 = 27.5 → 28
    assert body["trip"]["trip_id"] == "t-lp2-01"
    assert body["trip"]["onboard"] == 11 and body["trip"]["occupancy_percent"] == 28
    assert body["trip"]["operator"]["name"] == "Polokwane Metro"

    resp = client.post("/api/driver/trips/t-lp2-01/walkups", headers=dh, json={"type": "alight", "count": 10})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["walkups"] == {"boardings": 11, "alightings": 12}
    assert body["summary"]["onboard"] == 1  # max(0, 2 + 11 - 12)
    assert body["summary"]["occupancy_percent"] == 3  # 1/40 = 2.5 → 3
    assert body["trip"]["onboard"] == 1

    resp = client.post("/api/driver/trips/t-lp2-01/walkups", headers=dh, json={"type": "alight", "count": 2})
    assert resp.status_code == 409 and error_code(resp) == "NOT_ENOUGH_ONBOARD"

    assert _manifest(client, "t-lp2-01")["walkups"] == {"boardings": 11, "alightings": 12}
    assert live_by_trip(client)["t-lp2-01"]["onboard"] == 1


def test_walkups_validation_and_trip_state(client):
    dh = driver_headers(client, "t-lp1-02")
    for bad in (
        {"type": "board", "count": 0},
        {"type": "board", "count": 11},
        {"type": "board", "count": -1},
        {"type": "board", "count": 1.5},
        {"type": "board", "count": "2"},
        {"type": "board", "count": None},
        {"type": "walk", "count": 1},
        {"type": None, "count": 1},
        {},
    ):
        resp = client.post("/api/driver/trips/t-lp1-02/walkups", headers=dh, json=bad)
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    # Suspended trips do not accept walk-ups.
    dh2 = driver_headers(client, "t-lp2-02")
    assert client.post(
        "/api/driver/trips/t-lp2-02/incidents", headers=dh2,
        json={"type": "breakdown", "message": "Coach has a flat tyre."},
    ).status_code == 201
    resp = client.post("/api/driver/trips/t-lp2-02/walkups", headers=dh2, json={"type": "board", "count": 1})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"

    # Completed trips do not accept walk-ups either.
    assert client.post("/api/driver/trips/t-lp1-02/end", headers=dh).status_code == 200
    resp = client.post("/api/driver/trips/t-lp1-02/walkups", headers=dh, json={"type": "board", "count": 1})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"


# --------------------------------------------------------------------------- #
# Crowding
# --------------------------------------------------------------------------- #
def test_crowding_update(client):
    # Initial route crowding for LP1 = the trip nearest the origin (t-lp1-02, "seats").
    lp1 = client.get("/api/routes/lp1").json()
    assert lp1["crowding"] == "seats"

    dh = driver_headers(client, "t-lp1-02")
    resp = client.post("/api/driver/trips/t-lp1-02/crowding", headers=dh, json={"crowding": "full"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["trip"]["crowding"] == "full" and body["trip"]["trip_id"] == "t-lp1-02"
    assert body["summary"]["crowding"] == "full" and body["summary"]["onboard"] == 12

    assert live_by_trip(client)["t-lp1-02"]["crowding"] == "full"
    assert _manifest(client, "t-lp1-02")["trip"]["crowding"] == "full"
    assert client.get("/api/routes/lp1").json()["crowding"] == "full"
    assert client.get("/api/routes").json()["routes"][0]["crowding"] == "full"

    # Suspended trips can still have crowding updated (e.g. bus fills up while held).
    dh2 = driver_headers(client, "t-lp2-02")
    assert client.post(
        "/api/driver/trips/t-lp2-02/incidents", headers=dh2,
        json={"type": "accident", "message": "Minor bumper bingle at the intersection."},
    ).status_code == 201
    resp = client.post("/api/driver/trips/t-lp2-02/crowding", headers=dh2, json={"crowding": "seats"})
    assert resp.status_code == 200 and resp.json()["trip"]["crowding"] == "seats"

    dh3 = driver_headers(client, "t-lp1-01")
    for bad in ("packed", None, "", "SEATS", 1):
        resp = client.post("/api/driver/trips/t-lp1-01/crowding", headers=dh3, json={"crowding": bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    assert client.post("/api/driver/trips/t-lp1-01/end", headers=dh3).status_code == 200
    resp = client.post("/api/driver/trips/t-lp1-01/crowding", headers=dh3, json={"crowding": "seats"})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"


# --------------------------------------------------------------------------- #
# Incidents
# --------------------------------------------------------------------------- #
def test_breakdown_suspends_trip_and_creates_visible_alert(client):
    dh = driver_headers(client, "t-lp2-02")
    before = live_by_trip(client)["t-lp2-02"]
    assert before["status"] == "running"

    resp = client.post(
        "/api/driver/trips/t-lp2-02/incidents", headers=dh,
        json={"type": "breakdown", "message": "Engine warning light came on near Rosebank."},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    alert = body["alert"]
    assert alert["id"] == "alert-004"
    assert alert["operator_id"] == "polokwane-metro"
    assert alert["operator_name"] == "Polokwane Metro"
    assert alert["route_id"] == "lp2" and alert["route_code"] == "LP2"
    assert alert["trip_id"] == "t-lp2-02"
    assert alert["type"] == "breakdown" and alert["severity"] == "critical"
    assert alert["title"] == "Breakdown on LP2"  # server-generated
    assert alert["message"] == "Engine warning light came on near Rosebank."
    assert alert["source"] == "driver" and alert["active"] is True
    expires = parse_iso(alert["expires_at"])
    created = parse_iso(alert["created_at"])
    assert timedelta(hours=1, minutes=59) <= expires - created <= timedelta(hours=2, minutes=1)

    trip = body["trip"]
    assert trip["status"] == "suspended"
    assert abs(trip["progress"] - before["progress"]) < 0.002
    assert abs(trip["lat"] - before["lat"]) < 0.0005
    assert abs(trip["lng"] - before["lng"]) < 0.0005
    frozen_progress, frozen_lat, frozen_lng = trip["progress"], trip["lat"], trip["lng"]

    live = client.get("/api/live").json()
    assert [a["id"] for a in live["alerts"]][0] == "alert-004"
    frozen = next(t for t in live["trips"] if t["trip_id"] == "t-lp2-02")
    assert frozen["status"] == "suspended" and frozen["progress"] == frozen_progress
    assert [a["id"] for a in client.get("/api/alerts", params={"route_id": "lp2"}).json()["alerts"]] == ["alert-004"]
    assert "alert-004" in [a["id"] for a in _manifest(client, "t-lp2-02")["alerts"]]
    assert "alert-004" in [a["id"] for a in client.get("/api/routes/lp2").json()["alerts"]]

    # Suspended buses don't move.
    time.sleep(1.3)
    later = live_by_trip(client)
    assert later["t-lp2-02"]["status"] == "suspended"
    assert later["t-lp2-02"]["progress"] == frozen_progress
    assert later["t-lp2-02"]["lat"] == frozen_lat and later["t-lp2-02"]["lng"] == frozen_lng

    # Walk-ups are blocked while suspended; further incidents are allowed.
    resp = client.post("/api/driver/trips/t-lp2-02/walkups", headers=dh, json={"type": "board", "count": 1})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"
    resp = client.post(
        "/api/driver/trips/t-lp2-02/incidents", headers=dh,
        json={"type": "delay", "title": "Recovery bus on the way", "message": "A replacement bus is about 15 minutes away."},
    )
    assert resp.status_code == 201
    assert resp.json()["trip"]["status"] == "suspended"
    assert resp.json()["alert"]["severity"] == "warning"
    assert resp.json()["alert"]["title"] == "Recovery bus on the way"

    # Operator overview: suspended trip is not an active bus, but stays in the fleet.
    overview = client.get("/api/operator/overview", headers=operator_headers(client)).json()
    assert overview["kpis"]["active_buses"] == 4
    assert overview["kpis"]["active_alerts"] == 4  # 2 seeded PM + breakdown + delay
    fleet = {f["trip_id"]: f for f in overview["fleet"]}
    assert fleet["t-lp2-02"]["status"] == "suspended" and len(fleet) == 5

    # Resume: back to running, continuing from the frozen progress.
    resp = client.post("/api/driver/trips/t-lp2-02/resume", headers=dh)
    assert resp.status_code == 200, resp.text
    resumed = resp.json()["trip"]
    assert resumed["status"] == "running"
    assert abs(resumed["progress"] - frozen_progress) < 0.001
    time.sleep(1.2)
    assert live_by_trip(client)["t-lp2-02"]["progress"] > frozen_progress


def test_delay_keeps_trip_running_and_alert_variants(client):
    dh = driver_headers(client, "t-lp1-02")
    resp = client.post(
        "/api/driver/trips/t-lp1-02/incidents", headers=dh,
        json={"type": "delay", "message": "Held up in traffic near the Seshego turn-off."},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["alert"]["type"] == "delay" and body["alert"]["severity"] == "warning"
    assert body["alert"]["title"] == "Delay on LP1"
    assert body["trip"]["status"] == "running"

    resp = client.post(
        "/api/driver/trips/t-lp1-02/incidents", headers=dh,
        json={"type": "accident", "title": "Collision on the R71", "message": "Two vehicles involved; traffic is passing slowly."},
    )
    assert resp.status_code == 201
    assert resp.json()["alert"]["severity"] == "critical"
    assert resp.json()["alert"]["title"] == "Collision on the R71"
    assert resp.json()["trip"]["status"] == "suspended"

    assert client.post("/api/driver/trips/t-lp1-02/resume", headers=dh).status_code == 200
    resp = client.post(
        "/api/driver/trips/t-lp1-02/incidents", headers=dh,
        json={"type": "diversion", "message": "Road closed; buses are diverting via the R37."},
    )
    assert resp.status_code == 201
    assert resp.json()["alert"]["severity"] == "warning"
    assert resp.json()["alert"]["title"] == "Diversion on LP1"
    assert resp.json()["trip"]["status"] == "suspended"


def test_incident_validation(client):
    dh = driver_headers(client, "t-lp1-02")
    for bad_type in ("info", "weather", None, ""):
        resp = client.post("/api/driver/trips/t-lp1-02/incidents", headers=dh,
                           json={"type": bad_type, "message": "Something happened."})
        assert resp.status_code == 400, (bad_type, resp.text)
        assert error_code(resp) == "VALIDATION"

    for bad_message in ("", "ab", "a" * 241, "   x   ", None):
        resp = client.post("/api/driver/trips/t-lp1-02/incidents", headers=dh,
                           json={"type": "delay", "message": bad_message})
        assert resp.status_code == 400, (bad_message, resp.text)
        assert error_code(resp) == "VALIDATION"

    assert client.post("/api/driver/trips/t-lp1-02/incidents", headers=dh,
                       json={"type": "delay", "message": "abc"}).status_code == 201
    assert client.post("/api/driver/trips/t-lp1-02/incidents", headers=dh,
                       json={"type": "delay", "message": "d" * 240}).status_code == 201
    assert client.post("/api/driver/trips/t-lp1-02/incidents", headers=dh,
                       json={"type": "delay", "title": "t" * 101, "message": "Valid message."}).status_code == 400
    resp = client.post("/api/driver/trips/t-lp1-02/incidents", headers=dh,
                       json={"type": "delay", "title": "   ", "message": "Valid message."})
    assert resp.status_code == 201 and resp.json()["alert"]["title"] == "Delay on LP1"

    # Completed trips cannot report incidents.
    dh3 = driver_headers(client, "t-lp3-01")
    assert client.post("/api/driver/trips/t-lp3-01/end", headers=dh3).status_code == 200
    resp = client.post("/api/driver/trips/t-lp3-01/incidents", headers=dh3,
                       json={"type": "delay", "message": "Valid message."})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"


# --------------------------------------------------------------------------- #
# Start / end / resume lifecycle
# --------------------------------------------------------------------------- #
def test_end_trip_completes_passes_and_clears_onboard(client, db_path):
    device = "drv-end"
    wallet(client, device, set_pin=True)
    active_pass = buy(client, device, passengers=2).json()["pass"]
    second = buy(client, device, passengers=1).json()["pass"]

    dh = driver_headers(client, "t-lp1-01")
    resp = client.post("/api/driver/trips/t-lp1-01/end", headers=dh)
    assert resp.status_code == 200, resp.text
    trip = resp.json()["trip"]
    assert trip["status"] == "completed"
    assert trip["onboard"] == 0 and trip["occupancy_percent"] == 0
    assert trip["expected_boardings"] == 0 and trip["expected_passengers"] == 0
    assert trip["boarded_passengers"] == 0

    manifest = _manifest(client, "t-lp1-01")
    assert manifest["trip"]["status"] == "completed"
    assert manifest["walkups"] == {"boardings": 0, "alightings": 0}
    summary = manifest["summary"]
    assert summary["onboard"] == 0 and summary["boarded_passengers"] == 0
    assert summary["expected_boardings"] == 0 and summary["expected_alightings"] == []
    assert [(p["reference"], p["status"]) for p in manifest["passes"]] == [("TH-SEED01", "completed")]

    resp = client.post(f"/api/driver/trips/t-lp1-01/passes/{active_pass['id']}/board", headers=dh)
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"
    resp = client.post(f"/api/passes/{active_pass['id']}/cancel", headers=h(device))
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_CANCELLABLE"
    assert "t-lp1-01" not in live_by_trip(client)
    assert _driver_trip(client, "t-lp1-01")["status"] == "completed"

    resp = client.post("/api/driver/trips/t-lp1-01/end", headers=dh)
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"
    resp = client.post("/api/driver/trips/t-lp1-01/resume", headers=dh)
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_SUSPENDED"

    # Never-boarded passes are refunded in full when the run ends (rider keeps their credits).
    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 120
    refunds = {t["reference"]: t["amount_credits"] for t in w["transactions"] if t["type"] == "refund"}
    assert refunds == {active_pass["reference"]: 30, second["reference"]: 15}
    assert {p["id"]: p["status"] for p in w["passes"]} == {
        active_pass["id"]: "expired", second["id"]: "expired",
    }

    conn = sqlite3.connect(db_path)
    rows = dict(conn.execute(
        "SELECT reference, status FROM passes WHERE trip_id = 't-lp1-01' AND reference LIKE 'TH-SEED%'"
    ).fetchall())
    conn.close()
    assert rows == {"TH-SEED01": "completed", "TH-SEED02": "expired", "TH-SEED03": "expired"}


def test_start_trip_resets_run_and_scopes_manifest(client, db_path):
    dh = driver_headers(client, "t-lp1-01")
    assert client.post("/api/driver/trips/t-lp1-01/end", headers=dh).status_code == 200
    resp = client.post("/api/driver/trips/t-lp1-01/start", headers=dh)
    assert resp.status_code == 200, resp.text
    trip = resp.json()["trip"]
    assert trip["status"] == "running"
    assert 0.0 <= trip["progress"] < 0.01
    assert trip["onboard"] == 0 and trip["crowding"] == "seats"
    assert trip["expected_boardings"] == 0 and trip["boarded_passengers"] == 0

    manifest = _manifest(client, "t-lp1-01")
    assert manifest["passes"] == []
    assert manifest["walkups"] == {"boardings": 0, "alightings": 0}
    assert manifest["summary"]["onboard"] == 0
    assert manifest["summary"]["expected_boardings"] == 0
    assert manifest["summary"]["expected_alightings"] == []
    assert [a["id"] for a in manifest["alerts"]] == ["alert-001"]

    resp = client.post("/api/driver/trips/t-lp1-01/start", headers=dh)
    assert resp.status_code == 409 and error_code(resp) == "ALREADY_RUNNING"

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    run_ids = {r["reference"]: (r["status"], r["run_id"]) for r in conn.execute(
        "SELECT reference, status, run_id FROM passes WHERE trip_id = 't-lp1-01' AND reference LIKE 'TH-SEED%'"
    )}
    conn.close()
    assert {k: v[0] for k, v in run_ids.items()} == {
        "TH-SEED01": "completed", "TH-SEED02": "expired", "TH-SEED03": "expired",
    }
    assert all(v[1] == 1 for v in run_ids.values())
    for seed_pass in ("pass-seed-01", "pass-seed-02", "pass-seed-03"):
        resp = client.post(f"/api/driver/trips/t-lp1-01/passes/{seed_pass}/board", headers=dh)
        assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"

    device = "drv-newrun"
    wallet(client, device, set_pin=True)
    new_pass = buy(client, device, passengers=1).json()["pass"]
    manifest = _manifest(client, "t-lp1-01")
    assert [p["id"] for p in manifest["passes"]] == [new_pass["id"]]
    assert manifest["summary"]["expected_boardings"] == 1
    assert manifest["summary"]["onboard"] == 0
    assert client.post(f"/api/driver/trips/t-lp1-01/passes/{new_pass['id']}/board", headers=dh).status_code == 200
    shown = _manifest(client, "t-lp1-01")
    assert shown["summary"]["boarded_passengers"] == 1 and shown["summary"]["onboard"] == 1

    # Tebogo's old seed passes (SEED01 was completed) cannot be re-boarded either.
    resp = client.post("/api/driver/trips/t-lp1-01/passes/pass-seed-01/board", headers=dh)
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"


def test_start_allowed_from_suspended_and_restarts_run(client):
    dh = driver_headers(client, "t-lp2-01")
    assert client.post(
        "/api/driver/trips/t-lp2-01/incidents", headers=dh,
        json={"type": "breakdown", "message": "Bus won't start; waiting for recovery."},
    ).status_code == 201
    assert live_by_trip(client)["t-lp2-01"]["status"] == "suspended"

    resp = client.post("/api/driver/trips/t-lp2-01/start", headers=dh)
    assert resp.status_code == 200, resp.text
    trip = resp.json()["trip"]
    assert trip["status"] == "running" and 0.0 <= trip["progress"] < 0.01
    assert trip["crowding"] == "seats" and trip["onboard"] == 0
    assert trip["expected_boardings"] == 0
    assert _manifest(client, "t-lp2-01")["passes"] == []

    dh2 = driver_headers(client, "t-lp2-02")
    assert client.post(
        "/api/driver/trips/t-lp2-02/incidents", headers=dh2,
        json={"type": "accident", "message": "Minor collision; no injuries reported."},
    ).status_code == 201
    resp = client.post("/api/driver/trips/t-lp2-02/end", headers=dh2)
    assert resp.status_code == 200
    assert resp.json()["trip"]["status"] == "completed" and resp.json()["trip"]["onboard"] == 0
    assert client.post("/api/driver/trips/t-lp2-02/resume", headers=dh2).status_code == 409


def test_driver_endpoints_require_driver_token(client):
    # Missing token.
    for method, path in (
        ("get", "/api/driver/trips"),
        ("get", "/api/driver/trips/t-lp1-01/manifest"),
        ("post", "/api/driver/trips/t-lp1-01/start"),
        ("post", "/api/driver/trips/t-lp1-01/walkups"),
    ):
        resp = getattr(client, method)(path, **({"json": {"type": "board", "count": 1}} if method == "post" else {}))
        assert resp.status_code == 401, (path, resp.text)
        assert error_code(resp) == "AUTH_REQUIRED"
    # Operator or admin tokens are the wrong role for driver endpoints.
    for headers in (operator_headers(client), admin_headers(client)):
        resp = client.get("/api/driver/trips", headers=headers)
        assert resp.status_code == 403 and error_code(resp) == "FORBIDDEN"
    # Garbage bearer token.
    resp = client.get("/api/driver/trips", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401 and error_code(resp) == "INVALID_TOKEN"
