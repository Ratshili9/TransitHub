"""Simulation rules (Limpopo seed): progress clock, frozen trips, looping, ETAs, ticker, expiry."""
from __future__ import annotations

import sqlite3
import time
from datetime import timedelta

from app.core import iso, parse_iso, round_half_up, utcnow
from app.sim import eta_to_stop, haversine_km, path_metrics, point_at, stop_state, trip_progress
from helpers import driver_headers, live_by_trip, operator_headers

SIMS = {"lp1": 420.0, "lp2": 360.0, "lp3": 390.0, "lc1": 900.0, "lc2": 840.0, "lc3": 780.0}


# --------------------------------------------------------------------------- #
# Pure simulator helpers (deterministic unit tests)
# --------------------------------------------------------------------------- #
def test_round_half_up_matches_js_rounding():
    assert round_half_up(2.5) == 3
    assert round_half_up(22.5) == 23
    assert round_half_up(27.5) == 28
    assert round_half_up(80.0) == 80
    assert round_half_up(0.49) == 0
    assert round_half_up(0.5) == 1


def test_trip_progress_running_and_frozen():
    now = utcnow()
    sim = 400.0
    started = iso(now - timedelta(seconds=200))
    assert abs(trip_progress({"status": "running", "started_at": started}, sim, now) - 0.5) < 1e-4
    started = iso(now - timedelta(seconds=1000))  # 2.5 laps
    assert abs(trip_progress({"status": "running", "started_at": started}, sim, now) - 0.5) < 1e-4
    started = iso(now + timedelta(seconds=50))
    assert trip_progress({"status": "running", "started_at": started}, sim, now) == 0.0
    for status in ("suspended", "scheduled", "completed"):
        assert trip_progress({"status": status, "started_at": started, "frozen_progress": 0.42}, sim, now) == 0.42


def test_stop_state_current_next_and_eta():
    stops = [
        {"stop_id": "a", "name": "A", "frac": 0.0},
        {"stop_id": "b", "name": "B", "frac": 0.25},
        {"stop_id": "c", "name": "C", "frac": 0.5},
        {"stop_id": "d", "name": "D", "frac": 1.0},
    ]
    sim = 420.0
    current, nxt = stop_state(stops, 0.0, sim)
    assert current == {"stop_id": "a", "name": "A"}
    assert nxt == {"stop_id": "b", "name": "B", "eta_minutes": 2}  # 1.75 → 2
    current, nxt = stop_state(stops, 0.1, sim)
    assert current["stop_id"] == "a"
    assert nxt["stop_id"] == "b" and nxt["eta_minutes"] == 1  # 1.05 → 1
    current, nxt = stop_state(stops, 0.25, sim)
    assert current["stop_id"] == "b"
    assert nxt["stop_id"] == "c" and nxt["eta_minutes"] == 2
    current, nxt = stop_state(stops, 0.6, sim)
    assert current["stop_id"] == "c"
    assert nxt["stop_id"] == "d" and nxt["eta_minutes"] == 3  # 2.8 → 3
    current, nxt = stop_state(stops, 0.999, sim)
    assert current["stop_id"] == "c"
    assert nxt["stop_id"] == "d" and nxt["eta_minutes"] == 1
    current, nxt = stop_state(stops, 1.0, sim)
    assert current["stop_id"] == "d" and nxt is None
    shifted = [{"stop_id": "x", "name": "X", "frac": 0.1}, {"stop_id": "y", "name": "Y", "frac": 0.6}]
    current, nxt = stop_state(shifted, 0.0, sim)
    assert current is None
    assert nxt == {"stop_id": "x", "name": "X", "eta_minutes": 1}
    current, nxt = stop_state(shifted, 0.05, sim)
    assert current is None and nxt["stop_id"] == "x" and nxt["eta_minutes"] == 1


def test_eta_to_stop_formula():
    sim = 400.0
    assert eta_to_stop([0.2, 0.6], 0.1, sim) == 3
    assert eta_to_stop([0.2, 0.6], 0.5, sim) == 2
    assert eta_to_stop([0.5], 0.5, sim) == 0
    assert eta_to_stop([0.0], 0.0, sim) == 0
    assert eta_to_stop([0.5], 0.0, sim) == 3
    assert eta_to_stop([0.25, 0.9], 0.0, sim) == 1
    assert eta_to_stop([], 0.5, sim) is None
    assert eta_to_stop([0.9999], 0.0, 400.0) == 0
    assert eta_to_stop([0.9999], 0.0, 400.0, minimum=1) == 1


def test_point_at_interpolates_and_bears():
    path = [[-23.9, 29.4], [-23.9, 29.5], [-24.0, 29.5]]
    cum, total = path_metrics(path)
    assert abs(total - (haversine_km(tuple(path[0]), tuple(path[1])) + haversine_km(tuple(path[1]), tuple(path[2])))) < 1e-9
    frac_first = cum[1] / total
    lat, lng, bearing = point_at(path, cum, total, frac_first / 2)
    assert abs(lat - (-23.9)) < 1e-6 and abs(lng - 29.45) < 1e-3
    assert abs(bearing - 90.0) < 0.5
    lat, lng, bearing = point_at(path, cum, total, 0.0)
    assert (lat, lng) == (-23.9, 29.4) and abs(bearing - 90.0) < 0.5
    lat, lng, bearing = point_at(path, cum, total, frac_first + 1e-6)
    assert abs(lat - (-23.9)) < 1e-5 and abs(lng - 29.5) < 1e-4
    assert abs(bearing - 180.0) < 1.0
    lat, lng, bearing = point_at(path, cum, total, 1.0)
    assert abs(lat - (-24.0)) < 1e-6 and abs(lng - 29.5) < 1e-6
    assert abs(bearing - 180.0) < 1.0


# --------------------------------------------------------------------------- #
# Integration with the seeded DB
# --------------------------------------------------------------------------- #
def _stop_fracs_from_path(path, stops):
    vertex_index = {(round(p[0], 6), round(p[1], 6)): i for i, p in enumerate(path)}
    cum, total = path_metrics(path)
    fracs = {}
    for stop in stops:
        idx = vertex_index[(round(stop["lat"], 6), round(stop["lng"], 6))]
        fracs[stop["stop_id"]] = cum[idx] / total
    return fracs


def test_running_buses_move_each_poll(client):
    first = live_by_trip(client)
    time.sleep(1.3)
    second = live_by_trip(client)
    for trip_id in ("t-lp1-01", "t-lc1-01", "t-lp3-01", "t-lc3-01"):
        a, b = first[trip_id], second[trip_id]
        assert b["status"] == "running" and b["progress"] > a["progress"], trip_id
        delta = b["progress"] - a["progress"]
        assert 0.0005 <= delta <= 0.02, (trip_id, delta)
        assert (b["lat"], b["lng"]) != (a["lat"], a["lng"])
        assert b["updated_at"] > a["updated_at"]


def test_suspended_trip_frozen_while_others_move(client):
    before = live_by_trip(client)
    dh = driver_headers(client, "t-lp2-02")
    resp = client.post(
        "/api/driver/trips/t-lp2-02/incidents", headers=dh,
        json={"type": "breakdown", "message": "Bus has stopped; waiting for engineering."},
    )
    assert resp.status_code == 201
    frozen = live_by_trip(client)["t-lp2-02"]
    assert frozen["status"] == "suspended"
    time.sleep(1.3)
    after = live_by_trip(client)
    assert after["t-lp2-02"]["status"] == "suspended"
    assert after["t-lp2-02"]["progress"] == frozen["progress"]
    assert after["t-lp2-02"]["lat"] == frozen["lat"] and after["t-lp2-02"]["lng"] == frozen["lng"]
    assert after["t-lp2-02"]["bearing"] == frozen["bearing"]
    assert after["t-lp2-02"]["onboard"] == 26
    assert after["t-lp1-01"]["progress"] > before["t-lp1-01"]["progress"]
    assert after["t-lp2-01"]["progress"] > before["t-lp2-01"]["progress"]


def test_resume_continues_from_frozen_progress(client):
    dh = driver_headers(client, "t-lp1-02")
    client.post(
        "/api/driver/trips/t-lp1-02/incidents", headers=dh,
        json={"type": "accident", "message": "Minor collision; waiting for traffic officers."},
    )
    frozen = live_by_trip(client)["t-lp1-02"]
    assert frozen["status"] == "suspended"
    time.sleep(1.2)
    assert live_by_trip(client)["t-lp1-02"]["progress"] == frozen["progress"]

    resp = client.post("/api/driver/trips/t-lp1-02/resume", headers=dh)
    assert resp.status_code == 200
    resumed = resp.json()["trip"]
    assert resumed["status"] == "running" and resumed["trip_id"] == "t-lp1-02"
    assert abs(resumed["progress"] - frozen["progress"]) < 1e-3
    assert abs(resumed["lat"] - frozen["lat"]) < 1e-4
    time.sleep(1.2)
    later = live_by_trip(client)["t-lp1-02"]
    assert later["status"] == "running" and later["progress"] > resumed["progress"]


def test_buses_loop_after_a_full_lap(client, db_path):
    sim = SIMS["lp1"]
    now = utcnow()
    started = iso(now - timedelta(seconds=2 * sim + 0.05 * sim))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE trips SET started_at = ? WHERE trip_id = 't-lp1-01'", (started,))
    conn.commit()
    conn.close()
    trip = live_by_trip(client)["t-lp1-01"]
    assert abs(trip["progress"] - 0.05) < 0.01
    assert trip["current_stop"]["stop_id"] == "polokwane-cbd"
    # 5% along the LP1 path (polokwane-cbd -> flora-park), just past the first waypoint.
    assert abs(trip["lat"] - (-23.8963)) < 0.01 and abs(trip["lng"] - 29.4480) < 0.01

    started2 = iso(utcnow() - timedelta(seconds=sim + 1))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE trips SET started_at = ? WHERE trip_id = 't-lp1-01'", (started2,))
    conn.commit()
    conn.close()
    trip = live_by_trip(client)["t-lp1-01"]
    assert 0.0 <= trip["progress"] < 0.01
    assert trip["current_stop"]["stop_id"] == "polokwane-cbd"
    assert abs(trip["lat"] - (-23.9045)) < 0.003 and abs(trip["lng"] - 29.4689) < 0.003
    assert 0 <= trip["bearing"] < 360


def test_all_live_positions_are_sane(client):
    live = client.get("/api/live").json()
    assert len(live["trips"]) == 8
    for t in live["trips"]:
        assert 0.0 <= t["progress"] < 1.0 and 0.0 <= t["bearing"] < 360.0
        assert -35.0 <= t["lat"] <= -22.0 and 16.0 <= t["lng"] <= 33.0
        assert 0 <= t["onboard"] <= t["capacity"] * 2
        assert 0 <= t["occupancy_percent"] <= 100
        assert t["crowding"] in ("seats", "standing", "full")
        if t["next_stop"] is not None:
            assert t["next_stop"]["eta_minutes"] >= 1
        if t["current_stop"] is not None:
            assert t["current_stop"]["stop_id"]
        assert t["driver"]["id"] and t["driver"]["name"]
        assert t["operator"]["status"] == "active" and t["operator"]["id"] == t["operator_id"]


def test_live_trip_next_stop_and_eta_match_formula(client):
    live = live_by_trip(client)
    detail_cache: dict[str, dict] = {}
    for trip_id, trip in live.items():
        route_id = trip["route_id"]
        if route_id not in detail_cache:
            detail_cache[route_id] = client.get(f"/api/routes/{route_id}").json()
        detail = detail_cache[route_id]
        sim_seconds = SIMS[route_id]
        stops = detail["stops"]
        fracs = _stop_fracs_from_path(detail["path"], stops)
        progress = trip["progress"]
        current = None
        nxt = None
        for stop in stops:
            if fracs[stop["stop_id"]] <= progress + 1e-9:
                current = stop
            elif nxt is None:
                nxt = stop
        if current is None:
            assert trip["current_stop"] is None
        else:
            assert trip["current_stop"] == {"stop_id": current["stop_id"], "name": current["name"]}
        if nxt is None:
            assert trip["next_stop"] is None
        else:
            expected_eta = max(1, round_half_up((fracs[nxt["stop_id"]] - progress) * sim_seconds / 60.0))
            assert trip["next_stop"]["stop_id"] == nxt["stop_id"]
            assert trip["next_stop"]["name"] == nxt["name"]
            assert abs(trip["next_stop"]["eta_minutes"] - expected_eta) <= 1


def test_route_summary_etas_and_crowding_match_formula(client):
    live = live_by_trip(client)
    routes = {r["id"]: r for r in client.get("/api/routes").json()["routes"]}
    for route_id, summary in routes.items():
        sim = SIMS[route_id]
        running = [t for t in live.values() if t["route_id"] == route_id and t["status"] == "running"]
        assert summary["live_buses"] == len(running)
        progresses = [t["progress"] for t in running]

        expected_next = eta_to_stop(progresses, 0.0, sim, minimum=0)
        if expected_next is None:
            assert summary["next_departure_minutes"] is None
            assert summary["crowding"] is None
        else:
            assert abs(summary["next_departure_minutes"] - expected_next) <= 1, route_id
            nearest = min(running, key=lambda t: (0.0 - t["progress"]) % 1.0)
            assert summary["crowding"] == nearest["crowding"], route_id

        detail = client.get(f"/api/routes/{route_id}").json()
        fracs = _stop_fracs_from_path(detail["path"], detail["stops"])
        for stop in detail["stops"]:
            expected = eta_to_stop(progresses, fracs[stop["stop_id"]], sim, minimum=0)
            if expected is None:
                assert stop["eta_minutes"] is None, (route_id, stop["stop_id"])
            else:
                assert abs(stop["eta_minutes"] - expected) <= 1, (route_id, stop["stop_id"], stop["eta_minutes"], expected)
        expected_ids = sorted(t["trip_id"] for t in live.values() if t["route_id"] == route_id)
        assert sorted(t["trip_id"] for t in detail["live_trips"]) == expected_ids


def test_ticker_persists_progress(client, db_path):
    def frozen(trip_id):
        conn = sqlite3.connect(db_path)
        row = conn.execute("SELECT frozen_progress FROM trips WHERE trip_id = ?", (trip_id,)).fetchone()
        conn.close()
        return row[0]

    before = frozen("t-lp1-01")
    assert abs(before - 0.05) < 0.05
    time.sleep(1.5)
    after = frozen("t-lp1-01")
    assert after > before and abs(after - 0.05) < 0.05


def test_alert_expiry_is_enforced_by_reads_and_ticker(client, db_path):
    past = iso(utcnow() - timedelta(seconds=5))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE alerts SET expires_at = ? WHERE id = 'alert-003'", (past,))
    conn.commit()
    conn.close()

    assert [a["id"] for a in client.get("/api/alerts").json()["alerts"]] == ["alert-001", "alert-002"]
    assert "alert-003" not in [a["id"] for a in client.get("/api/live").json()["alerts"]]
    lp3 = client.get("/api/routes/lp3").json()
    assert lp3["alerts"] == [] and lp3["alert_count"] == 0
    pm = client.get("/api/operator/overview", headers=operator_headers(client)).json()
    assert pm["kpis"]["active_alerts"] == 1

    deadline = time.time() + 3.0
    stored = 1
    while time.time() < deadline:
        time.sleep(0.25)
        conn = sqlite3.connect(db_path)
        stored = conn.execute("SELECT active FROM alerts WHERE id = 'alert-003'").fetchone()[0]
        conn.close()
        if stored == 0:
            break
    assert stored == 0

def test_suspended_trip_excluded_from_route_eta_calculation(client):
    # LP3 has one running bus. Suspend it: ETAs become null, live_buses 0, crowding null.
    dh = driver_headers(client, "t-lp3-01")
    assert client.post(
        "/api/driver/trips/t-lp3-01/incidents", headers=dh,
        json={"type": "breakdown", "message": "Bus is overheating; stopped for checks."},
    ).status_code == 201
    summary = next(r for r in client.get("/api/routes").json()["routes"] if r["id"] == "lp3")
    assert summary["live_buses"] == 0
    assert summary["next_departure_minutes"] is None
    assert summary["crowding"] is None
    detail = client.get("/api/routes/lp3").json()
    assert detail["live_buses"] == 0
    assert all(s["eta_minutes"] is None for s in detail["stops"])
    assert [t["trip_id"] for t in detail["live_trips"]] == ["t-lp3-01"]
    assert detail["live_trips"][0]["status"] == "suspended"

    assert client.post("/api/driver/trips/t-lp3-01/resume", headers=dh).status_code == 200
    summary = next(r for r in client.get("/api/routes").json()["routes"] if r["id"] == "lp3")
    assert summary["live_buses"] == 1
    assert summary["next_departure_minutes"] is not None
    assert summary["crowding"] == "full"
