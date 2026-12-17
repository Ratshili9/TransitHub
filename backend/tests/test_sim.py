"""Simulation rules: progress clock, frozen trips, looping, ETAs, ticker and expiry."""
from __future__ import annotations

import sqlite3
import time
from datetime import timedelta

from app.core import iso, parse_iso, round_half_up, utcnow
from app.sim import eta_to_stop, haversine_km, path_metrics, point_at, stop_state, trip_progress
from helpers import error_code, live_by_trip


# --------------------------------------------------------------------------- #
# Pure simulator helpers (deterministic unit tests)
# --------------------------------------------------------------------------- #
def test_round_half_up_matches_js_rounding():
    assert round_half_up(2.5) == 3
    assert round_half_up(22.5) == 23  # 9/40 = 22.5% → 23%
    assert round_half_up(27.5) == 28
    assert round_half_up(80.0) == 80
    assert round_half_up(0.49) == 0
    assert round_half_up(0.5) == 1


def test_trip_progress_running_and_frozen():
    now = utcnow()
    sim = 400.0
    started = iso(now - timedelta(seconds=200))
    # iso() keeps milliseconds, so allow a tiny rounding tolerance.
    assert abs(trip_progress({"status": "running", "started_at": started}, sim, now) - 0.5) < 1e-4
    # Loops every lap.
    started = iso(now - timedelta(seconds=1000))  # 2.5 laps
    assert abs(trip_progress({"status": "running", "started_at": started}, sim, now) - 0.5) < 1e-4
    # Clock skew into the future clamps to the start of the lap.
    started = iso(now + timedelta(seconds=50))
    assert trip_progress({"status": "running", "started_at": started}, sim, now) == 0.0
    # Suspended / scheduled / completed use the frozen value and ignore the clock.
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
    # At the origin the first stop is current and the second is next.
    current, nxt = stop_state(stops, 0.0, sim)
    assert current == {"stop_id": "a", "name": "A"}
    assert nxt == {"stop_id": "b", "name": "B", "eta_minutes": 2}  # 0.25*420/60 = 1.75 → 2
    # Just after the origin.
    current, nxt = stop_state(stops, 0.1, sim)
    assert current["stop_id"] == "a"
    assert nxt["stop_id"] == "b" and nxt["eta_minutes"] == 1  # 0.15*420/60 = 1.05 → 1
    # Exactly at a stop: it becomes "current"; next is the following stop.
    current, nxt = stop_state(stops, 0.25, sim)
    assert current["stop_id"] == "b"
    assert nxt["stop_id"] == "c" and nxt["eta_minutes"] == 2  # 0.25*420/60 = 1.75 → 2
    # Between stops.
    current, nxt = stop_state(stops, 0.6, sim)
    assert current["stop_id"] == "c"
    assert nxt["stop_id"] == "d" and nxt["eta_minutes"] == 3  # 0.4*420/60 = 2.8 → 3
    # Near the end of the lap the destination is next; ETA never drops below 1 minute.
    current, nxt = stop_state(stops, 0.999, sim)
    assert current["stop_id"] == "c"
    assert nxt["stop_id"] == "d" and nxt["eta_minutes"] == 1
    # At/after the final stop there is no next stop.
    current, nxt = stop_state(stops, 1.0, sim)
    assert current["stop_id"] == "d" and nxt is None
    # Before the first stop (only possible when the origin frac > 0): current is null.
    shifted = [{"stop_id": "x", "name": "X", "frac": 0.1}, {"stop_id": "y", "name": "Y", "frac": 0.6}]
    current, nxt = stop_state(shifted, 0.0, sim)
    assert current is None
    assert nxt == {"stop_id": "x", "name": "X", "eta_minutes": 1}  # max(1, round(0.7)) = 1
    current, nxt = stop_state(shifted, 0.05, sim)
    assert current is None and nxt["stop_id"] == "x" and nxt["eta_minutes"] == 1


def test_eta_to_stop_formula():
    sim = 400.0
    # Waits: 0.9 and 0.5 → nearest bus in 0.5 lap = 0.5*400/60 = 3.33 → 3 minutes.
    assert eta_to_stop([0.2, 0.6], 0.1, sim) == 3
    # Waits: 0.3 and 0.9 → 2.0 minutes exactly.
    assert eta_to_stop([0.2, 0.6], 0.5, sim) == 2
    # A bus exactly at the stop → 0 minutes.
    assert eta_to_stop([0.5], 0.5, sim) == 0
    assert eta_to_stop([0.0], 0.0, sim) == 0
    # Origin waits: (0 - p) mod 1.
    assert eta_to_stop([0.5], 0.0, sim) == 3  # 0.5*400/60 = 3.33 → 3
    assert eta_to_stop([0.25, 0.9], 0.0, sim) == 1  # 0.1*400/60 = 0.67 → 1; 0.75 → 5
    # No running trips → null.
    assert eta_to_stop([], 0.5, sim) is None
    # Minimum is configurable (0 for route/stop ETAs, 1 for next-stop ETA).
    assert eta_to_stop([0.9999], 0.0, 400.0) == 0
    assert eta_to_stop([0.9999], 0.0, 400.0, minimum=1) == 1


def test_point_at_interpolates_and_bears():
    path = [[-26.0, 28.0], [-26.0, 28.1], [-26.1, 28.1]]
    cum, total = path_metrics(path)
    assert abs(total - (haversine_km(tuple(path[0]), tuple(path[1])) + haversine_km(tuple(path[1]), tuple(path[2])))) < 1e-9
    # Halfway along the first (eastbound) segment.
    frac_first = cum[1] / total
    lat, lng, bearing = point_at(path, cum, total, frac_first / 2)
    assert abs(lat - (-26.0)) < 1e-6
    assert abs(lng - 28.05) < 1e-3
    assert abs(bearing - 90.0) < 0.5
    # Start, end-of-first-vertex, and the southbound second leg.
    lat, lng, bearing = point_at(path, cum, total, 0.0)
    assert (lat, lng) == (-26.0, 28.0) and abs(bearing - 90.0) < 0.5
    lat, lng, bearing = point_at(path, cum, total, frac_first + 1e-6)
    assert abs(lat - (-26.0)) < 1e-5 and abs(lng - 28.1) < 1e-4
    assert abs(bearing - 180.0) < 1.0
    lat, lng, bearing = point_at(path, cum, total, 1.0)
    assert abs(lat - (-26.1)) < 1e-6 and abs(lng - 28.1) < 1e-6
    assert abs(bearing - 180.0) < 1.0


# --------------------------------------------------------------------------- #
# Integration with the seeded DB
# --------------------------------------------------------------------------- #
def _stop_fracs_from_path(path, stops):
    """Recompute stop fractions from the public path + stop coordinates."""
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
    for trip_id in ("t-jm1-01", "t-hc1-01", "t-jm3-01"):
        a, b = first[trip_id], second[trip_id]
        assert b["status"] == "running"
        assert b["progress"] > a["progress"], trip_id
        delta = b["progress"] - a["progress"]
        assert 0.0005 <= delta <= 0.02, (trip_id, delta)
        assert (b["lat"], b["lng"]) != (a["lat"], a["lng"])
        assert b["updated_at"] > a["updated_at"]


def test_suspended_trip_frozen_while_others_move(client):
    before = live_by_trip(client)
    resp = client.post(
        "/api/driver/trips/t-jm2-02/incidents",
        json={"type": "breakdown", "message": "Bus has stopped; waiting for engineering."},
    )
    assert resp.status_code == 201
    frozen = live_by_trip(client)["t-jm2-02"]
    assert frozen["status"] == "suspended"
    time.sleep(1.3)
    after = live_by_trip(client)
    assert after["t-jm2-02"]["status"] == "suspended"
    assert after["t-jm2-02"]["progress"] == frozen["progress"]
    assert after["t-jm2-02"]["lat"] == frozen["lat"]
    assert after["t-jm2-02"]["lng"] == frozen["lng"]
    assert after["t-jm2-02"]["bearing"] == frozen["bearing"]
    assert after["t-jm2-02"]["onboard"] == 26
    # Other buses kept moving in the same window.
    assert after["t-jm1-01"]["progress"] > before["t-jm1-01"]["progress"]
    assert after["t-jm2-01"]["progress"] > before["t-jm2-01"]["progress"]


def test_resume_continues_from_frozen_progress(client):
    client.post(
        "/api/driver/trips/t-jm1-02/incidents",
        json={"type": "accident", "message": "Minor collision; waiting for traffic officers."},
    )
    frozen = live_by_trip(client)["t-jm1-02"]
    assert frozen["status"] == "suspended"
    time.sleep(1.2)
    assert live_by_trip(client)["t-jm1-02"]["progress"] == frozen["progress"]

    resp = client.post("/api/driver/trips/t-jm1-02/resume")
    assert resp.status_code == 200
    resumed = resp.json()["trip"]
    assert resumed["status"] == "running"
    assert resumed["trip_id"] == "t-jm1-02"
    assert abs(resumed["progress"] - frozen["progress"]) < 1e-3
    assert abs(resumed["lat"] - frozen["lat"]) < 1e-4
    time.sleep(1.2)
    later = live_by_trip(client)["t-jm1-02"]
    assert later["status"] == "running"
    assert later["progress"] > resumed["progress"]


def test_buses_loop_after_a_full_lap(client, db_path):
    # Rewind t-jm1-01's start so it has completed 2 full laps plus 5% of a third.
    sim = 420.0
    now = utcnow()
    started = iso(now - timedelta(seconds=2 * sim + 0.05 * sim))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE trips SET started_at = ? WHERE trip_id = 't-jm1-01'", (started,))
    conn.commit()
    conn.close()

    trip = live_by_trip(client)["t-jm1-01"]
    assert abs(trip["progress"] - 0.05) < 0.01
    assert trip["current_stop"]["stop_id"] == "thokoza-park"  # looped back to the origin leg
    assert abs(trip["lat"] - (-26.2468)) < 0.01 and abs(trip["lng"] - 27.8908) < 0.02

    # Now place it 1 second after a lap boundary: it must be near the origin again, not at 1.0+.
    started2 = iso(utcnow() - timedelta(seconds=sim + 1))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE trips SET started_at = ? WHERE trip_id = 't-jm1-01'", (started2,))
    conn.commit()
    conn.close()
    trip = live_by_trip(client)["t-jm1-01"]
    assert 0.0 <= trip["progress"] < 0.01
    assert trip["current_stop"]["stop_id"] == "thokoza-park"
    assert abs(trip["lat"] - (-26.2485)) < 0.003 and abs(trip["lng"] - 27.878) < 0.003
    assert 0 <= trip["bearing"] < 360


def test_all_live_positions_are_sane(client):
    live = client.get("/api/live").json()
    for t in live["trips"]:
        assert 0.0 <= t["progress"] < 1.0
        assert 0.0 <= t["bearing"] < 360.0
        assert -35.0 <= t["lat"] <= -22.0 and 16.0 <= t["lng"] <= 33.0
        assert 0 <= t["onboard"] <= t["capacity"] * 2
        assert 0 <= t["occupancy_percent"] <= 100
        assert t["crowding"] in ("seats", "standing", "full")
        if t["next_stop"] is not None:
            assert t["next_stop"]["eta_minutes"] >= 1
        if t["current_stop"] is not None:
            assert t["current_stop"]["stop_id"]


def test_live_trip_next_stop_and_eta_match_formula(client):
    live = live_by_trip(client)
    routes = {r["id"]: r for r in client.get("/api/routes").json()["routes"]}
    detail_cache: dict[str, dict] = {}
    for trip_id, trip in live.items():
        route_id = trip["route_id"]
        if route_id not in detail_cache:
            detail_cache[route_id] = client.get(f"/api/routes/{route_id}").json()
        detail = detail_cache[route_id]
        sim = routes[route_id]["duration_minutes"]  # only for a sanity bound
        sim_seconds = None
        # derive the sim duration from a nearby stop's ETA? Use the known seeded values instead.
        sim_seconds = {"jm1": 420.0, "jm2": 390.0, "jm3": 360.0, "hc1": 900.0, "hc2": 900.0}[route_id]
        stops = detail["stops"]
        fracs = _stop_fracs_from_path(detail["path"], stops)
        progress = trip["progress"]
        current = None
        nxt = None
        for stop in stops:
            if fracs[stop["stop_id"]] <= progress + 1e-9:
                current = stop
            else:
                if nxt is None:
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
            # Snapshot values may drift by a second between live and route calls: allow ±1 minute.
            assert abs(trip["next_stop"]["eta_minutes"] - expected_eta) <= 1
        assert sim > 0


def test_route_summary_etas_and_crowding_match_formula(client):
    live = live_by_trip(client)
    routes = {r["id"]: r for r in client.get("/api/routes").json()["routes"]}
    sims = {"jm1": 420.0, "jm2": 390.0, "jm3": 360.0, "hc1": 900.0, "hc2": 900.0}
    for route_id, summary in routes.items():
        sim = sims[route_id]
        running = [t for t in live.values() if t["route_id"] == route_id and t["status"] == "running"]
        assert summary["live_buses"] == len(running)
        progresses = [t["progress"] for t in running]

        # next_departure_minutes = min over running trips of (origin_frac - progress) mod 1.
        expected_next = eta_to_stop(progresses, 0.0, sim, minimum=0)
        if expected_next is None:
            assert summary["next_departure_minutes"] is None
            assert summary["crowding"] is None
        else:
            # One minute is 6-15 seconds of wall clock, so allow ±1 minute of drift.
            assert abs(summary["next_departure_minutes"] - expected_next) <= 1, route_id
            nearest = min(running, key=lambda t: (0.0 - t["progress"]) % 1.0)
            assert summary["crowding"] == nearest["crowding"], route_id

        # Per-stop ETAs in RouteDetail: min over running trips of (stop_frac - progress) mod 1.
        detail = client.get(f"/api/routes/{route_id}").json()
        fracs = _stop_fracs_from_path(detail["path"], detail["stops"])
        for stop in detail["stops"]:
            expected = eta_to_stop(progresses, fracs[stop["stop_id"]], sim, minimum=0)
            if expected is None:
                assert stop["eta_minutes"] is None, (route_id, stop["stop_id"])
            else:
                assert abs(stop["eta_minutes"] - expected) <= 1, (route_id, stop["stop_id"], stop["eta_minutes"], expected)
        # live_trips on the detail = running + suspended on that route.
        expected_ids = sorted(t["trip_id"] for t in live.values() if t["route_id"] == route_id)
        assert sorted(t["trip_id"] for t in detail["live_trips"]) == expected_ids


def test_ticker_persists_progress(client, db_path):
    def frozen(trip_id):
        conn = sqlite3.connect(db_path)
        row = conn.execute("SELECT frozen_progress FROM trips WHERE trip_id = ?", (trip_id,)).fetchone()
        conn.close()
        return row[0]

    before = frozen("t-jm1-01")
    assert abs(before - 0.05) < 0.05
    time.sleep(1.5)
    after = frozen("t-jm1-01")
    assert after > before
    assert abs(after - 0.05) < 0.05


def test_alert_expiry_is_enforced_by_reads_and_ticker(client, db_path):
    # Force alert-003's expiry into the past without touching `active`.
    past = iso(utcnow() - timedelta(seconds=5))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE alerts SET expires_at = ? WHERE id = 'alert-003'", (past,))
    conn.commit()
    conn.close()

    # Reads already treat it as expired, even before the ticker runs.
    assert [a["id"] for a in client.get("/api/alerts").json()["alerts"]] == ["alert-001", "alert-002"]
    assert "alert-003" not in [a["id"] for a in client.get("/api/live").json()["alerts"]]
    jm3 = client.get("/api/routes/jm3").json()
    assert jm3["alerts"] == [] and jm3["alert_count"] == 0

    # The ticker flips the stored flag within ~1 second.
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
    # jm3 has one running bus. Suspend it: ETAs become null, live_buses 0, crowding null.
    assert client.post(
        "/api/driver/trips/t-jm3-01/incidents",
        json={"type": "breakdown", "message": "Bus is overheating; stopped for checks."},
    ).status_code == 201
    summary = next(r for r in client.get("/api/routes").json()["routes"] if r["id"] == "jm3")
    assert summary["live_buses"] == 0
    assert summary["next_departure_minutes"] is None
    assert summary["crowding"] is None
    detail = client.get("/api/routes/jm3").json()
    assert detail["live_buses"] == 0
    assert all(s["eta_minutes"] is None for s in detail["stops"])
    assert [t["trip_id"] for t in detail["live_trips"]] == ["t-jm3-01"]
    assert detail["live_trips"][0]["status"] == "suspended"

    # Resume restores the ETAs.
    assert client.post("/api/driver/trips/t-jm3-01/resume").status_code == 200
    summary = next(r for r in client.get("/api/routes").json()["routes"] if r["id"] == "jm3")
    assert summary["live_buses"] == 1
    assert summary["next_departure_minutes"] is not None
    assert summary["crowding"] == "full"
