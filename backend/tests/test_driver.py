"""Driver console: trips, manifest, boarding, walk-ups, crowding, incidents, lifecycle."""
from __future__ import annotations

import sqlite3
import time
from datetime import timedelta

from app.core import parse_iso, utcnow
from helpers import PIN, buy, error_code, h, live_by_trip, wallet


def _manifest(client, trip_id="t-jm1-01"):
    resp = client.get(f"/api/driver/trips/{trip_id}/manifest")
    assert resp.status_code == 200, resp.text
    return resp.json()


def _driver_trip(client, trip_id):
    trips = client.get("/api/driver/trips").json()["trips"]
    return next(t for t in trips if t["trip_id"] == trip_id)


# --------------------------------------------------------------------------- #
# Trips + manifest
# --------------------------------------------------------------------------- #
def test_driver_trips_shape_and_counts(client):
    resp = client.get("/api/driver/trips")
    assert resp.status_code == 200
    trips = resp.json()["trips"]
    assert len(trips) == 7
    by_id = {t["trip_id"]: t for t in trips}
    count_fields = {"expected_boardings", "expected_passengers", "boarded_passengers"}
    for trip in trips:
        assert {"trip_id", "driver_name", "status", "expected_boardings",
                "expected_passengers", "boarded_passengers"} <= set(trip)
        assert count_fields <= set(trip)

    # active passes are counted by pass count and by passengers separately.
    t1 = by_id["t-jm1-01"]
    assert t1["driver_name"] == "Sipho Dlamini"
    assert t1["expected_boardings"] == 2       # SEED01 + SEED02
    assert t1["expected_passengers"] == 3      # 1 + 2 passengers
    assert t1["boarded_passengers"] == 3       # SEED03
    assert t1["onboard"] == 36

    t2 = by_id["t-hc1-01"]
    assert t2["expected_boardings"] == 1
    assert t2["expected_passengers"] == 2
    assert t2["boarded_passengers"] == 8
    assert t2["onboard"] == 28


def test_driver_trips_ordering_running_suspended_scheduled_completed(client):
    # Initial order: all running, by route then trip id.
    trips = client.get("/api/driver/trips").json()["trips"]
    assert [t["trip_id"] for t in trips] == [
        "t-jm1-01", "t-jm1-02", "t-jm2-01", "t-jm2-02", "t-jm3-01", "t-hc1-01", "t-hc2-01",
    ]

    assert client.post(
        "/api/driver/trips/t-jm2-01/incidents",
        json={"type": "breakdown", "message": "Engine warning light came on."},
    ).status_code == 201
    assert client.post("/api/driver/trips/t-hc2-01/end").status_code == 200

    trips = client.get("/api/driver/trips").json()["trips"]
    statuses = [t["status"] for t in trips]
    rank = {"running": 0, "suspended": 1, "scheduled": 2, "completed": 3}
    assert [rank[s] for s in statuses] == sorted(rank[s] for s in statuses)
    assert statuses.count("running") == 5
    assert statuses[-2:] == ["suspended", "completed"]
    assert trips[-2]["trip_id"] == "t-jm2-01"
    assert trips[-1]["trip_id"] == "t-hc2-01"


def test_manifest_seed_trip_and_alert(client):
    manifest = _manifest(client, "t-jm1-01")
    assert set(manifest) == {"trip", "route", "passes", "walkups", "summary", "alerts"}
    trip = manifest["trip"]
    assert trip["trip_id"] == "t-jm1-01"
    assert trip["status"] == "running"
    assert trip["onboard"] == 36

    route = manifest["route"]
    assert route["id"] == "jm1"
    assert route["code"] == "JM1"
    assert route["name"] == "Soweto – CBD"
    assert route["kind"] == "local"
    assert route["color"] == "#0E6B4F"
    assert route["operator_id"] == "jozi-metro"
    assert route["operator_name"] == "Jozi Metro"
    assert [s["stop_id"] for s in route["stops"]] == [
        "thokoza-park", "maponya-mall", "orlando-stadium", "joburg-theatre", "park-station", "ellis-park",
    ]
    assert set(route["stops"][0]) == {"stop_id", "name", "area", "lat", "lng", "order"}
    assert [s["order"] for s in route["stops"]] == list(range(6))

    # Passes ordered by boarding stop order, then created_at.
    assert [(p["reference"], p["status"], p["passengers"]) for p in manifest["passes"]] == [
        ("TH-SEED03", "boarded", 3),
        ("TH-SEED02", "active", 2),
        ("TH-SEED01", "active", 1),
    ]
    for p in manifest["passes"]:
        assert p["route_color"] == "#0E6B4F" and p["operator_name"] == "Jozi Metro"
        assert p["route_kind"] == "local"
        assert p["boarding_code"].isdigit() and len(p["boarding_code"]) == 4

    assert manifest["walkups"] == {"boardings": 38, "alightings": 5}
    summary = manifest["summary"]
    assert summary["expected_boardings"] == 3  # passengers of active passes
    assert summary["expected_alightings"] == [
        {"stop_id": "park-station", "stop_name": "Park Station", "passengers": 4},
        {"stop_id": "ellis-park", "stop_name": "Ellis Park", "passengers": 2},
    ]
    assert summary["boarded_passengers"] == 3
    assert summary["walkup_boardings"] == 38
    assert summary["walkup_alightings"] == 5
    assert summary["onboard"] == 36
    assert summary["capacity"] == 45
    assert summary["occupancy_percent"] == 80
    assert summary["crowding"] == "standing"
    assert [a["id"] for a in manifest["alerts"]] == ["alert-001"]


def test_manifest_long_distance_and_unknown_trip(client):
    manifest = _manifest(client, "t-hc1-01")
    assert [(p["reference"], p["status"], p["passengers"]) for p in manifest["passes"]] == [
        ("TH-SEED13", "boarded", 8),
        ("TH-SEED12", "active", 2),
    ]
    assert manifest["summary"]["onboard"] == 28
    assert manifest["summary"]["expected_alightings"] == [
        {"stop_id": "pietermaritzburg", "stop_name": "Pietermaritzburg", "passengers": 8},
        {"stop_id": "durban-beachfront", "stop_name": "Durban Beachfront", "passengers": 2},
    ]
    assert [a["id"] for a in manifest["alerts"]] == ["alert-002"]
    assert manifest["route"]["operator_name"] == "Highveld Coaches"
    assert manifest["route"]["kind"] == "long_distance"

    resp = client.get("/api/driver/trips/t-nope/manifest")
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Board / alight
# --------------------------------------------------------------------------- #
def test_board_and_alight_pass(client):
    device = "drv-board"
    wallet(client, device, set_pin=True)
    pass_ = buy(client, device, passengers=2).json()["pass"]

    # Before boarding: expected includes our active group.
    summary = _manifest(client)["summary"]
    assert summary["expected_boardings"] == 5
    assert summary["boarded_passengers"] == 3
    assert summary["onboard"] == 36
    assert summary["expected_alightings"][0] == {
        "stop_id": "park-station", "stop_name": "Park Station", "passengers": 6,
    }

    # Wrong trip → 404; unknown pass → 404.
    resp = client.post(f"/api/driver/trips/t-jm1-02/passes/{pass_['id']}/board")
    assert resp.status_code == 404 and error_code(resp) == "PASS_NOT_FOUND"
    resp = client.post("/api/driver/trips/t-jm1-01/passes/pass-nope/board")
    assert resp.status_code == 404 and error_code(resp) == "PASS_NOT_FOUND"

    resp = client.post(f"/api/driver/trips/t-jm1-01/passes/{pass_['id']}/board")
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
    assert summary["expected_alightings"][0]["passengers"] == 6
    # The pass is now "on board" in the manifest, before the active ones for its stop group.
    statuses = {p["id"]: p["status"] for p in body["manifest"]["passes"]}
    assert statuses[pass_["id"]] == "boarded"

    # Boarding twice / alighting an active pass are rejected.
    resp = client.post(f"/api/driver/trips/t-jm1-01/passes/{pass_['id']}/board")
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"
    resp = client.post(f"/api/driver/trips/t-jm1-01/passes/{pass_['id']}/alight")
    assert resp.status_code == 200  # boarded → completed
    assert resp.json()["pass"]["status"] == "completed"
    assert resp.json()["pass"]["completed_at"].endswith("Z")

    # Alighting again / unknown pass.
    resp = client.post(f"/api/driver/trips/t-jm1-01/passes/{pass_['id']}/alight")
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_ONBOARD"
    resp = client.post("/api/driver/trips/t-jm1-01/passes/pass-nope/alight")
    assert resp.status_code == 404 and error_code(resp) == "PASS_NOT_FOUND"
    resp = client.post(f"/api/driver/trips/t-jm1-02/passes/{pass_['id']}/alight")
    assert resp.status_code == 404 and error_code(resp) == "PASS_NOT_FOUND"

    # A completed pass cannot be boarded or alighted again; summary is back to seed values.
    summary = _manifest(client)["summary"]
    assert summary["expected_boardings"] == 3
    assert summary["boarded_passengers"] == 3
    assert summary["onboard"] == 36
    assert summary["occupancy_percent"] == 80
    assert summary["expected_alightings"][0]["passengers"] == 4
    resp = client.post(f"/api/driver/trips/t-jm1-01/passes/{pass_['id']}/board")
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"

    # Wallet keeps the pass history entry as completed; active_pass falls back to null.
    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 90
    assert w["passes"][0]["status"] == "completed"
    assert w["active_pass"] is None


# --------------------------------------------------------------------------- #
# Walk-ups
# --------------------------------------------------------------------------- #
def test_walkups_board_and_alight(client):
    # t-jm2-01: onboard 9 (2 boarded pass pax + 9 walk-ups - 2 walk-up alightings).
    resp = client.post("/api/driver/trips/t-jm2-01/walkups", json={"type": "alight", "count": 10})
    assert resp.status_code == 409, resp.text
    assert error_code(resp) == "NOT_ENOUGH_ONBOARD"
    assert _manifest(client, "t-jm2-01")["walkups"] == {"boardings": 9, "alightings": 2}

    resp = client.post("/api/driver/trips/t-jm2-01/walkups", json={"type": "board", "count": 2})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["walkups"] == {"boardings": 11, "alightings": 2}
    assert body["summary"]["walkup_boardings"] == 11
    assert body["summary"]["onboard"] == 11
    assert body["summary"]["occupancy_percent"] == 28  # 11/40 = 27.5 → 28
    assert body["trip"]["trip_id"] == "t-jm2-01"
    assert body["trip"]["onboard"] == 11
    assert body["trip"]["occupancy_percent"] == 28

    resp = client.post("/api/driver/trips/t-jm2-01/walkups", json={"type": "alight", "count": 10})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["walkups"] == {"boardings": 11, "alightings": 12}
    assert body["summary"]["onboard"] == 1  # max(0, 2 + 11 - 12)
    assert body["summary"]["occupancy_percent"] == 3  # 1/40 = 2.5 → 3
    assert body["trip"]["onboard"] == 1

    # Only 1 estimated onboard now.
    resp = client.post("/api/driver/trips/t-jm2-01/walkups", json={"type": "alight", "count": 2})
    assert resp.status_code == 409 and error_code(resp) == "NOT_ENOUGH_ONBOARD"

    # Manifest and live feed agree.
    assert _manifest(client, "t-jm2-01")["walkups"] == {"boardings": 11, "alightings": 12}
    assert live_by_trip(client)["t-jm2-01"]["onboard"] == 1


def test_walkups_validation_and_trip_state(client):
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
        resp = client.post("/api/driver/trips/t-jm1-02/walkups", json=bad)
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    # Suspended trips do not accept walk-ups.
    assert client.post(
        "/api/driver/trips/t-jm2-02/incidents",
        json={"type": "breakdown", "message": "Coach has a flat tyre."},
    ).status_code == 201
    resp = client.post("/api/driver/trips/t-jm2-02/walkups", json={"type": "board", "count": 1})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"

    # Completed trips do not accept walk-ups either.
    assert client.post("/api/driver/trips/t-jm1-02/end").status_code == 200
    resp = client.post("/api/driver/trips/t-jm1-02/walkups", json={"type": "board", "count": 1})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"

    resp = client.post("/api/driver/trips/t-nope/walkups", json={"type": "board", "count": 1})
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Crowding
# --------------------------------------------------------------------------- #
def test_crowding_update(client):
    # Initial route crowding for jm1 = the trip nearest the origin (t-jm1-02, "seats").
    jm1 = client.get("/api/routes/jm1").json()
    assert jm1["crowding"] == "seats"

    resp = client.post("/api/driver/trips/t-jm1-02/crowding", json={"crowding": "full"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["trip"]["crowding"] == "full"
    assert body["trip"]["trip_id"] == "t-jm1-02"
    assert body["summary"]["crowding"] == "full"
    assert body["summary"]["onboard"] == 12

    assert live_by_trip(client)["t-jm1-02"]["crowding"] == "full"
    assert _manifest(client, "t-jm1-02")["trip"]["crowding"] == "full"
    assert client.get("/api/routes/jm1").json()["crowding"] == "full"
    assert client.get("/api/routes").json()["routes"][0]["crowding"] == "full"

    # Suspended trips can still have crowding updated (e.g. bus fills up while held).
    assert client.post(
        "/api/driver/trips/t-jm2-02/incidents",
        json={"type": "accident", "message": "Minor bumper bingle at the intersection."},
    ).status_code == 201
    resp = client.post("/api/driver/trips/t-jm2-02/crowding", json={"crowding": "seats"})
    assert resp.status_code == 200 and resp.json()["trip"]["crowding"] == "seats"

    # Invalid values.
    for bad in ("packed", None, "", "SEATS", 1):
        resp = client.post("/api/driver/trips/t-jm1-01/crowding", json={"crowding": bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    # Completed trips cannot be updated.
    assert client.post("/api/driver/trips/t-jm1-01/end").status_code == 200
    resp = client.post("/api/driver/trips/t-jm1-01/crowding", json={"crowding": "seats"})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"

    resp = client.post("/api/driver/trips/t-nope/crowding", json={"crowding": "seats"})
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Incidents
# --------------------------------------------------------------------------- #
def test_breakdown_suspends_trip_and_creates_visible_alert(client):
    before = live_by_trip(client)["t-jm2-02"]
    assert before["status"] == "running"

    resp = client.post(
        "/api/driver/trips/t-jm2-02/incidents",
        json={"type": "breakdown", "message": "Engine warning light came on near Rosebank."},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    alert = body["alert"]
    assert alert["id"] == "alert-004"
    assert alert["operator_id"] == "jozi-metro"
    assert alert["operator_name"] == "Jozi Metro"
    assert alert["route_id"] == "jm2"
    assert alert["route_code"] == "JM2"
    assert alert["trip_id"] == "t-jm2-02"
    assert alert["type"] == "breakdown"
    assert alert["severity"] == "critical"
    assert alert["title"] == "Breakdown on JM2"  # server-generated
    assert alert["message"] == "Engine warning light came on near Rosebank."
    assert alert["source"] == "driver"
    assert alert["active"] is True
    expires = parse_iso(alert["expires_at"])
    created = parse_iso(alert["created_at"])
    assert timedelta(hours=1, minutes=59) <= expires - created <= timedelta(hours=2, minutes=1)

    trip = body["trip"]
    assert trip["status"] == "suspended"
    # The bus freezes at its position at the moment the incident is accepted.
    assert abs(trip["progress"] - before["progress"]) < 0.002
    assert abs(trip["lat"] - before["lat"]) < 0.0005
    assert abs(trip["lng"] - before["lng"]) < 0.0005
    frozen_progress, frozen_lat, frozen_lng = trip["progress"], trip["lat"], trip["lng"]

    # The alert is visible to passengers and the trip stays on the map, frozen.
    live = client.get("/api/live").json()
    assert [a["id"] for a in live["alerts"]][0] == "alert-004"
    frozen = next(t for t in live["trips"] if t["trip_id"] == "t-jm2-02")
    assert frozen["status"] == "suspended"
    assert frozen["progress"] == frozen_progress
    assert [a["id"] for a in client.get("/api/alerts", params={"route_id": "jm2"}).json()["alerts"]] == ["alert-004"]
    assert "alert-004" in [a["id"] for a in _manifest(client, "t-jm2-02")["alerts"]]
    assert "alert-004" in [a["id"] for a in client.get("/api/routes/jm2").json()["alerts"]]

    # Suspended buses don't move.
    time.sleep(1.3)
    later = live_by_trip(client)
    assert later["t-jm2-02"]["status"] == "suspended"
    assert later["t-jm2-02"]["progress"] == frozen_progress
    assert later["t-jm2-02"]["lat"] == frozen_lat
    assert later["t-jm2-02"]["lng"] == frozen_lng
    # (Running trips keep moving; checked precisely in test_sim.)

    # Walk-ups are blocked while suspended; further incidents are allowed.
    resp = client.post("/api/driver/trips/t-jm2-02/walkups", json={"type": "board", "count": 1})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"
    resp = client.post(
        "/api/driver/trips/t-jm2-02/incidents",
        json={"type": "delay", "title": "Recovery bus on the way", "message": "A replacement bus is about 15 minutes away."},
    )
    assert resp.status_code == 201
    assert resp.json()["trip"]["status"] == "suspended"  # a delay does not un-suspend
    assert resp.json()["alert"]["severity"] == "warning"
    assert resp.json()["alert"]["title"] == "Recovery bus on the way"

    # Operator overview: suspended trip is not an active bus, but stays in the fleet.
    overview = client.get("/api/operator/overview", params={"operator_id": "jozi-metro"}).json()
    assert overview["kpis"]["active_buses"] == 4
    assert overview["kpis"]["active_alerts"] == 4  # 2 seeded Jozi alerts + breakdown + delay
    fleet = {f["trip_id"]: f for f in overview["fleet"]}
    assert fleet["t-jm2-02"]["status"] == "suspended"
    assert len(fleet) == 5

    # Resume: back to running, continuing from the frozen progress.
    resp = client.post("/api/driver/trips/t-jm2-02/resume")
    assert resp.status_code == 200, resp.text
    resumed = resp.json()["trip"]
    assert resumed["status"] == "running"
    assert abs(resumed["progress"] - frozen_progress) < 0.001
    time.sleep(1.2)
    assert live_by_trip(client)["t-jm2-02"]["progress"] > frozen_progress


def test_delay_keeps_trip_running_and_alert_variants(client):
    resp = client.post(
        "/api/driver/trips/t-jm1-02/incidents",
        json={"type": "delay", "message": "Held up in traffic near Empire Road."},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["alert"]["type"] == "delay"
    assert body["alert"]["severity"] == "warning"
    assert body["alert"]["title"] == "Delay on JM1"
    assert body["trip"]["status"] == "running"
    assert body["trip"]["trip_id"] == "t-jm1-02"

    # Accident / diversion severity + suspension, with a custom title.
    resp = client.post(
        "/api/driver/trips/t-jm1-02/incidents",
        json={"type": "accident", "title": "Collision at Jan Smuts Avenue", "message": "Two vehicles involved; traffic is passing slowly."},
    )
    assert resp.status_code == 201
    assert resp.json()["alert"]["severity"] == "critical"
    assert resp.json()["alert"]["title"] == "Collision at Jan Smuts Avenue"
    assert resp.json()["trip"]["status"] == "suspended"

    assert client.post("/api/driver/trips/t-jm1-02/resume").status_code == 200
    resp = client.post(
        "/api/driver/trips/t-jm1-02/incidents",
        json={"type": "diversion", "message": "Road closed; buses are diverting via Empire Road."},
    )
    assert resp.status_code == 201
    assert resp.json()["alert"]["severity"] == "warning"
    assert resp.json()["alert"]["title"] == "Diversion on JM1"
    assert resp.json()["trip"]["status"] == "suspended"


def test_incident_validation(client):
    for bad_type in ("info", "weather", None, ""):
        resp = client.post("/api/driver/trips/t-jm1-02/incidents",
                           json={"type": bad_type, "message": "Something happened."})
        assert resp.status_code == 400, (bad_type, resp.text)
        assert error_code(resp) == "VALIDATION"

    for bad_message in ("", "ab", "a" * 241, "   x   ", None):
        resp = client.post("/api/driver/trips/t-jm1-02/incidents",
                           json={"type": "delay", "message": bad_message})
        assert resp.status_code == 400, (bad_message, resp.text)
        assert error_code(resp) == "VALIDATION"

    # 3 and 240 characters are accepted.
    assert client.post("/api/driver/trips/t-jm1-02/incidents",
                       json={"type": "delay", "message": "abc"}).status_code == 201
    assert client.post("/api/driver/trips/t-jm1-02/incidents",
                       json={"type": "delay", "message": "d" * 240}).status_code == 201
    # Custom titles are length-limited; whitespace-only titles fall back to generated.
    assert client.post("/api/driver/trips/t-jm1-02/incidents",
                       json={"type": "delay", "title": "t" * 101, "message": "Valid message."}).status_code == 400
    resp = client.post("/api/driver/trips/t-jm1-02/incidents",
                       json={"type": "delay", "title": "   ", "message": "Valid message."})
    assert resp.status_code == 201 and resp.json()["alert"]["title"] == "Delay on JM1"

    resp = client.post("/api/driver/trips/t-nope/incidents",
                       json={"type": "delay", "message": "Valid message."})
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"

    # Completed trips cannot report incidents; suspended trips can.
    assert client.post("/api/driver/trips/t-jm3-01/end").status_code == 200
    resp = client.post("/api/driver/trips/t-jm3-01/incidents",
                       json={"type": "delay", "message": "Valid message."})
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"


# --------------------------------------------------------------------------- #
# Start / end / resume lifecycle
# --------------------------------------------------------------------------- #
def test_end_trip_completes_passes_and_clears_onboard(client, db_path):
    # Create a live pass and a boarded pass first so both transitions are exercised.
    device = "drv-end"
    wallet(client, device, set_pin=True)
    active_pass = buy(client, device, passengers=2).json()["pass"]
    second = buy(client, device, passengers=1).json()["pass"]

    resp = client.post("/api/driver/trips/t-jm1-01/end")
    assert resp.status_code == 200, resp.text
    trip = resp.json()["trip"]
    assert trip["status"] == "completed"
    assert trip["onboard"] == 0
    assert trip["occupancy_percent"] == 0
    assert trip["expected_boardings"] == 0
    assert trip["expected_passengers"] == 0
    assert trip["boarded_passengers"] == 0

    # Seed active passes → expired; seed + new boarded passes → completed.
    manifest = _manifest(client, "t-jm1-01")
    assert manifest["trip"]["status"] == "completed"
    assert manifest["walkups"] == {"boardings": 0, "alightings": 0}
    summary = manifest["summary"]
    assert summary["onboard"] == 0
    assert summary["boarded_passengers"] == 0
    assert summary["expected_boardings"] == 0
    assert summary["expected_alightings"] == []
    # Only completed passes stay in the run manifest; expired ones drop out.
    assert [(p["reference"], p["status"]) for p in manifest["passes"]] == [("TH-SEED03", "completed")]

    # Active pass was expired, so it can no longer be boarded or cancelled.
    resp = client.post(f"/api/driver/trips/t-jm1-01/passes/{active_pass['id']}/board")
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"
    resp = client.post(f"/api/passes/{active_pass['id']}/cancel", headers=h(device))
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_CANCELLABLE"
    # Trip is gone from /api/live but remains in the driver list (completed last).
    assert "t-jm1-01" not in live_by_trip(client)
    driver_trips = client.get("/api/driver/trips").json()["trips"]
    assert driver_trips[-1]["trip_id"] == "t-jm1-01"
    assert driver_trips[-1]["status"] == "completed"

    # Ending again is rejected.
    resp = client.post("/api/driver/trips/t-jm1-01/end")
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_RUNNING"
    resp = client.post("/api/driver/trips/t-jm1-01/resume")
    assert resp.status_code == 409 and error_code(resp) == "TRIP_NOT_SUSPENDED"

    # Cancelled/fare wallet state is intact: active pass was expired (not refunded).
    w = client.get("/api/wallet", headers=h(device)).json()
    assert w["credits"] == 120 - 30 - 15
    assert {p["id"]: p["status"] for p in w["passes"]} == {
        active_pass["id"]: "expired", second["id"]: "expired",
    }

    # Sanity check on the stored rows.
    conn = sqlite3.connect(db_path)
    rows = dict(conn.execute(
        "SELECT reference, status FROM passes WHERE trip_id = 't-jm1-01' AND reference LIKE 'TH-SEED%'"
    ).fetchall())
    conn.close()
    assert rows == {"TH-SEED01": "expired", "TH-SEED02": "expired", "TH-SEED03": "completed"}


def test_start_trip_resets_run_and_scopes_manifest(client, db_path):
    assert client.post("/api/driver/trips/t-jm1-01/end").status_code == 200
    resp = client.post("/api/driver/trips/t-jm1-01/start")
    assert resp.status_code == 200, resp.text
    trip = resp.json()["trip"]
    assert trip["status"] == "running"
    assert 0.0 <= trip["progress"] < 0.01
    assert trip["onboard"] == 0
    assert trip["crowding"] == "seats"
    assert trip["expected_boardings"] == 0
    assert trip["boarded_passengers"] == 0

    # Old-run passes are not part of the new run's manifest.
    manifest = _manifest(client, "t-jm1-01")
    assert manifest["passes"] == []
    assert manifest["walkups"] == {"boardings": 0, "alightings": 0}
    assert manifest["summary"]["onboard"] == 0
    assert manifest["summary"]["expected_boardings"] == 0
    assert manifest["summary"]["expected_alightings"] == []
    # Route alert for jm1 is still active.
    assert [a["id"] for a in manifest["alerts"]] == ["alert-001"]

    # Starting an already-running trip is rejected.
    resp = client.post("/api/driver/trips/t-jm1-01/start")
    assert resp.status_code == 409 and error_code(resp) == "ALREADY_RUNNING"

    # Old passes cannot be boarded after the restart.
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    run_ids = {r["reference"]: (r["status"], r["run_id"]) for r in conn.execute(
        "SELECT reference, status, run_id FROM passes WHERE trip_id = 't-jm1-01' AND reference LIKE 'TH-SEED%'"
    )}
    conn.close()
    assert {k: v[0] for k, v in run_ids.items()} == {
        "TH-SEED01": "expired", "TH-SEED02": "expired", "TH-SEED03": "completed",
    }
    assert all(v[1] == 1 for v in run_ids.values())
    resp = client.post("/api/driver/trips/t-jm1-01/passes/pass-seed-01/board")
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"
    resp = client.post("/api/driver/trips/t-jm1-01/passes/pass-seed-03/board")
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_BOARDABLE"

    # A fresh purchase joins the new run (run_id = 2) and is listed alone.
    device = "drv-newrun"
    wallet(client, device, set_pin=True)
    new_pass = buy(client, device, passengers=1).json()["pass"]
    manifest = _manifest(client, "t-jm1-01")
    assert [p["id"] for p in manifest["passes"]] == [new_pass["id"]]
    assert manifest["summary"]["expected_boardings"] == 1
    assert manifest["summary"]["onboard"] == 0  # not boarded yet
    assert client.post(f"/api/driver/trips/t-jm1-01/passes/{new_pass['id']}/board").status_code == 200
    shown = _manifest(client, "t-jm1-01")
    assert shown["summary"]["boarded_passengers"] == 1
    assert shown["summary"]["onboard"] == 1


def test_start_allowed_from_suspended_and_restarts_run(client):
    assert client.post(
        "/api/driver/trips/t-jm2-01/incidents",
        json={"type": "breakdown", "message": "Bus won't start; waiting for recovery."},
    ).status_code == 201
    assert live_by_trip(client)["t-jm2-01"]["status"] == "suspended"

    resp = client.post("/api/driver/trips/t-jm2-01/start")
    assert resp.status_code == 200, resp.text
    trip = resp.json()["trip"]
    assert trip["status"] == "running"
    assert 0.0 <= trip["progress"] < 0.01
    assert trip["crowding"] == "seats"
    assert trip["onboard"] == 0
    # The seeded passes from run 1 are no longer expected on the new run.
    assert trip["expected_boardings"] == 0
    assert _manifest(client, "t-jm2-01")["passes"] == []

    # Ending a suspended trip works too.
    assert client.post(
        "/api/driver/trips/t-jm2-02/incidents",
        json={"type": "accident", "message": "Minor collision; no injuries reported."},
    ).status_code == 201
    resp = client.post("/api/driver/trips/t-jm2-02/end")
    assert resp.status_code == 200
    assert resp.json()["trip"]["status"] == "completed"
    assert resp.json()["trip"]["onboard"] == 0
    assert client.post("/api/driver/trips/t-jm2-02/resume").status_code == 409
