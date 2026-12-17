"""Operator dashboard: overview KPIs/charts/fleet, alert create + resolve."""
from __future__ import annotations

import sqlite3
from datetime import timedelta

from app.core import parse_iso, utcnow
from helpers import PIN, buy, error_code, h, live_by_trip, wallet


def _overview(client, operator_id="jozi-metro"):
    resp = client.get("/api/operator/overview", params={"operator_id": operator_id})
    assert resp.status_code == 200, resp.text
    return resp.json()


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
def test_jozi_overview_structure_and_kpis(client):
    body = _overview(client)
    assert set(body) == {
        "operator", "generated_at", "kpis", "routes", "fleet", "hourly_boardings",
        "alerts", "recent_activity",
    }
    assert body["operator"]["id"] == "jozi-metro"
    assert body["operator"]["name"] == "Jozi Metro"
    assert body["generated_at"].endswith("Z")

    kpis = body["kpis"]
    assert set(kpis) == {
        "active_buses", "total_buses", "passengers_today", "passes_sold_today",
        "credits_redeemed_today", "topups_today_credits", "active_alerts", "on_time_percent",
    }
    assert kpis["active_buses"] == 5
    assert kpis["total_buses"] == 5
    assert 180 <= kpis["passengers_today"] <= 320  # plausible commuter-day figure, never zero
    assert kpis["passes_sold_today"] == 11
    assert kpis["credits_redeemed_today"] == 313
    assert kpis["topups_today_credits"] == 270
    assert kpis["active_alerts"] == 2
    assert kpis["on_time_percent"] == 92
    assert all(isinstance(v, int) for v in kpis.values())

    # Route performance table.
    routes = {r["route_id"]: r for r in body["routes"]}
    assert list(routes) == ["jm1", "jm2", "jm3"]
    for r in body["routes"]:
        assert set(r) == {
            "route_id", "route_code", "route_name", "color", "kind", "live_buses",
            "passengers_today", "credits_today", "on_time_percent",
        }
        assert r["kind"] == "local"
        assert r["passengers_today"] > 0
        assert r["credits_today"] > 0
    assert routes["jm1"]["route_code"] == "JM1"
    assert routes["jm1"]["color"] == "#0E6B4F"
    assert routes["jm1"]["live_buses"] == 2
    assert routes["jm1"]["on_time_percent"] == 89
    assert routes["jm2"]["live_buses"] == 2 and routes["jm2"]["on_time_percent"] == 93
    assert routes["jm3"]["live_buses"] == 1 and routes["jm3"]["on_time_percent"] == 94
    assert routes["jm1"]["credits_today"] == 135
    assert routes["jm2"]["credits_today"] == 130
    assert routes["jm3"]["credits_today"] == 48
    assert sum(r["passengers_today"] for r in body["routes"]) == kpis["passengers_today"]
    assert sum(r["credits_today"] for r in body["routes"]) == kpis["credits_redeemed_today"]

    # Fleet snapshot: all five Jozi buses, with live positions and next stops.
    fleet = body["fleet"]
    assert len(fleet) == 5
    assert {f["trip_id"] for f in fleet} == {
        "t-jm1-01", "t-jm1-02", "t-jm2-01", "t-jm2-02", "t-jm3-01",
    }
    fleet_fields = {
        "trip_id", "bus_id", "bus_label", "registration", "driver_name", "route_id",
        "route_code", "route_name", "route_color", "status", "crowding", "onboard",
        "capacity", "occupancy_percent", "next_stop_name", "next_stop_eta_minutes",
        "progress", "lat", "lng",
    }
    for f in fleet:
        assert set(f) == fleet_fields
        assert f["status"] == "running"
        assert 0 <= f["progress"] < 1
        assert f["next_stop_name"] and isinstance(f["next_stop_eta_minutes"], int)
        assert f["next_stop_eta_minutes"] >= 1
    by_trip = {f["trip_id"]: f for f in fleet}
    assert by_trip["t-jm1-01"]["bus_label"] == "Bus 412"
    assert by_trip["t-jm1-01"]["onboard"] == 36
    assert by_trip["t-jm1-01"]["occupancy_percent"] == 80
    assert by_trip["t-jm1-01"]["next_stop_name"] == "Maponya Mall"
    assert by_trip["t-jm3-01"]["crowding"] == "full"

    # Hourly boardings: 05..22, zero-filled, plausible commuter curve.
    hourly = body["hourly_boardings"]
    assert [h_["hour"] for h_ in hourly] == [f"{n:02d}" for n in range(5, 23)]
    assert all(isinstance(h_["boardings"], int) and h_["boardings"] >= 0 for h_ in hourly)
    counts = {h_["hour"]: h_["boardings"] for h_ in hourly}
    assert sum(counts.values()) > 0
    assert counts["07"] > counts["10"]  # morning peak
    assert counts["17"] > counts["13"]  # evening rise
    assert counts["06"] >= counts["05"]
    assert sum(counts.values()) <= kpis["passengers_today"] <= sum(counts.values()) + 30

    # Alerts and recent activity.
    assert [a["id"] for a in body["alerts"]] == ["alert-001", "alert-003"]
    assert all(a["active"] for a in body["alerts"])
    activity = body["recent_activity"]
    assert 1 <= len(activity) <= 8
    for item in activity:
        assert set(item) == {"id", "kind", "text", "at"}
        assert item["kind"] in ("pass", "topup", "alert", "board")
        assert item["text"] and item["at"].endswith("Z")
    timestamps = [item["at"] for item in activity]
    assert timestamps == sorted(timestamps, reverse=True)
    kinds = {item["kind"] for item in activity}
    assert "pass" in kinds and "topup" in kinds


def test_highveld_overview_works(client):
    body = _overview(client, "highveld-coaches")
    assert body["operator"]["name"] == "Highveld Coaches"
    kpis = body["kpis"]
    assert kpis == {
        "active_buses": 2,
        "total_buses": 2,
        "passengers_today": 68,
        "passes_sold_today": 4,
        "credits_redeemed_today": 8340,
        "topups_today_credits": 7890,
        "active_alerts": 1,
        "on_time_percent": 88,
    }
    routes = {r["route_id"]: r for r in body["routes"]}
    assert list(routes) == ["hc1", "hc2"]
    assert routes["hc1"]["kind"] == "long_distance"
    assert routes["hc1"]["passengers_today"] == 28
    assert routes["hc1"]["credits_today"] == 4500
    assert routes["hc1"]["on_time_percent"] == 90
    assert routes["hc2"]["passengers_today"] == 40
    assert routes["hc2"]["credits_today"] == 3840
    assert routes["hc2"]["on_time_percent"] == 86
    assert len(body["fleet"]) == 2
    assert {f["route_code"] for f in body["fleet"]} == {"HC1", "HC2"}
    assert [a["id"] for a in body["alerts"]] == ["alert-002"]
    assert len(body["hourly_boardings"]) == 18
    assert sum(h_["boardings"] for h_ in body["hourly_boardings"]) > 0
    assert 1 <= len(body["recent_activity"]) <= 8
    assert "topup" in {item["kind"] for item in body["recent_activity"]}


def test_overview_unknown_or_missing_operator(client):
    for params in ({"operator_id": "nope"}, {}, {"operator_id": ""}):
        resp = client.get("/api/operator/overview", params=params)
        assert resp.status_code == 404, (params, resp.text)
        assert error_code(resp) == "OPERATOR_NOT_FOUND"


def test_overview_reflects_sales_topups_boardings_and_cancellations(client):
    before = _overview(client)
    k = before["kpis"]

    device = "op-flow"
    wallet(client, device, set_pin=True)
    # Top-ups count for the operator's KPI (and network-wide top-ups for both).
    tp = client.post("/api/wallet/topup", headers=h(device), json={"amount_credits": 50})
    assert tp.status_code == 200
    after_topup = _overview(client)
    assert after_topup["kpis"]["topups_today_credits"] == k["topups_today_credits"] + 50
    assert _overview(client, "highveld-coaches")["kpis"]["topups_today_credits"] == 7890 + 50

    # Buying a pass raises passes_sold + credits_redeemed, but not passengers_today yet.
    pass_ = buy(client, device, passengers=2).json()["pass"]
    after_buy = _overview(client)
    assert after_buy["kpis"]["passes_sold_today"] == k["passes_sold_today"] + 1
    assert after_buy["kpis"]["credits_redeemed_today"] == k["credits_redeemed_today"] + 30
    assert after_buy["kpis"]["passengers_today"] == k["passengers_today"]
    assert after_buy["routes"][0]["credits_today"] == 135 + 30

    # Boarding the group adds them to passengers_today for the route/operator.
    assert client.post(f"/api/driver/trips/t-jm1-01/passes/{pass_['id']}/board").status_code == 200
    after_board = _overview(client)
    assert after_board["kpis"]["passengers_today"] == k["passengers_today"] + 2
    assert after_board["routes"][0]["passengers_today"] == before["routes"][0]["passengers_today"] + 2

    # A walk-up booking counts too.
    assert client.post("/api/driver/trips/t-jm1-01/walkups", json={"type": "board", "count": 3}).status_code == 200
    after_walkup = _overview(client)
    assert after_walkup["kpis"]["passengers_today"] == k["passengers_today"] + 5

    # Cancelling removes the pass from today's sold/redeemed totals.
    second = buy(client, device, passengers=1).json()["pass"]
    assert client.post(f"/api/passes/{second['id']}/cancel", headers=h(device)).status_code == 200
    after_cancel = _overview(client)
    assert after_cancel["kpis"]["passes_sold_today"] == k["passes_sold_today"] + 1
    assert after_cancel["kpis"]["credits_redeemed_today"] == k["credits_redeemed_today"] + 30

    # A driver incident shows up in the overview alerts and fleet status.
    assert client.post(
        "/api/driver/trips/t-jm2-02/incidents",
        json={"type": "diversion", "message": "Buses are diverting around roadworks."},
    ).status_code == 201
    after_incident = _overview(client)
    assert after_incident["kpis"]["active_buses"] == 4
    assert after_incident["kpis"]["active_alerts"] == 3
    alerted = [a for a in after_incident["alerts"] if a["source"] == "driver"]
    assert len(alerted) == 1 and alerted[0]["route_id"] == "jm2"
    fleet = {f["trip_id"]: f for f in after_incident["fleet"]}
    assert fleet["t-jm2-02"]["status"] == "suspended"


# --------------------------------------------------------------------------- #
# Create alert
# --------------------------------------------------------------------------- #
def test_create_route_alert_is_visible_everywhere(client):
    now = utcnow()
    resp = client.post(
        "/api/operator/alerts",
        json={
            "operator_id": "jozi-metro",
            "route_id": "jm2",
            "type": "delay",
            "title": "Delays on JM2",
            "message": "Heavy traffic in Sandton is adding about 10 minutes.",
        },
    )
    assert resp.status_code == 201, resp.text
    alert = resp.json()["alert"]
    assert alert["id"] == "alert-004"
    assert alert["operator_id"] == "jozi-metro"
    assert alert["operator_name"] == "Jozi Metro"
    assert alert["route_id"] == "jm2"
    assert alert["route_code"] == "JM2"
    assert alert["trip_id"] is None
    assert alert["type"] == "delay"
    assert alert["severity"] == "warning"
    assert alert["title"] == "Delays on JM2"
    assert alert["message"] == "Heavy traffic in Sandton is adding about 10 minutes."
    assert alert["source"] == "operator"
    assert alert["active"] is True
    created = parse_iso(alert["created_at"])
    expires = parse_iso(alert["expires_at"])
    assert abs((created - now).total_seconds()) < 30
    assert timedelta(minutes=59, seconds=30) <= expires - created <= timedelta(minutes=60, seconds=30)

    # Visible in live + alerts + route + manifest + overview (newest first).
    live = client.get("/api/live").json()["alerts"]
    assert live[0]["id"] == "alert-004"
    assert "alert-004" in [a["id"] for a in client.get("/api/alerts").json()["alerts"]]
    assert "alert-004" in [a["id"] for a in client.get("/api/alerts", params={"operator_id": "jozi-metro"}).json()["alerts"]]
    jm2 = client.get("/api/routes/jm2").json()
    assert [a["id"] for a in jm2["alerts"]] == ["alert-004"]
    assert jm2["alert_count"] == 1
    routes = {r["id"]: r for r in client.get("/api/routes").json()["routes"]}
    assert routes["jm2"]["alert_count"] == 1
    assert routes["jm1"]["alert_count"] == 1  # unchanged
    assert "alert-004" in [a["id"] for a in client.get("/api/driver/trips/t-jm2-02/manifest").json()["alerts"]]
    overview = _overview(client)
    assert overview["kpis"]["active_alerts"] == 3
    assert overview["alerts"][0]["id"] == "alert-004"


def test_create_network_wide_alert_scoping(client):
    resp = client.post(
        "/api/operator/alerts",
        json={
            "operator_id": "jozi-metro",
            "route_id": None,
            "type": "info",
            "title": "Timetable change this weekend",
            "message": "Sunday buses run to the public-holiday timetable.",
            "expires_in_minutes": 180,
        },
    )
    assert resp.status_code == 201, resp.text
    alert = resp.json()["alert"]
    assert alert["id"] == "alert-004"
    assert alert["route_id"] is None and alert["route_code"] is None
    assert alert["type"] == "info" and alert["severity"] == "info"
    assert alert["source"] == "operator"
    created = parse_iso(alert["created_at"])
    expires = parse_iso(alert["expires_at"])
    assert timedelta(minutes=179) <= expires - created <= timedelta(minutes=181)

    # Network-wide: visible in live/alerts/overview, not attached to a route/manifest.
    live = client.get("/api/live").json()
    assert "alert-004" in [a["id"] for a in live["alerts"]]
    assert "alert-004" in [a["id"] for a in client.get("/api/alerts", params={"operator_id": "jozi-metro"}).json()["alerts"]]
    assert _overview(client)["kpis"]["active_alerts"] == 3
    for route_id in ("jm1", "jm2", "jm3"):
        detail = client.get(f"/api/routes/{route_id}").json()
        assert "alert-004" not in [a["id"] for a in detail["alerts"]]
        assert detail["alert_count"] == sum(1 for a in detail["alerts"] if a["route_id"] == route_id)
    manifest = client.get("/api/driver/trips/t-jm1-01/manifest").json()
    assert [a["id"] for a in manifest["alerts"]] == ["alert-001"]
    # Highveld routes/manifests don't see Jozi's network-wide alert either.
    assert _overview(client, "highveld-coaches")["kpis"]["active_alerts"] == 1


def test_create_alert_types_and_severities(client):
    cases = [
        ("breakdown", "critical", "jm1"),
        ("accident", "critical", "jm1"),
        ("diversion", "warning", "jm3"),
        ("info", "info", None),
    ]
    expected_id = 4
    for alert_type, severity, route_id in cases:
        resp = client.post(
            "/api/operator/alerts",
            json={
                "operator_id": "jozi-metro",
                "route_id": route_id,
                "type": alert_type,
                "title": f"Test {alert_type}",
                "message": f"Operator test message for {alert_type}.",
                "expires_in_minutes": 15,
            },
        )
        assert resp.status_code == 201, (alert_type, resp.text)
        alert = resp.json()["alert"]
        assert alert["id"] == f"alert-{expected_id:03d}"
        expected_id += 1
        assert alert["type"] == alert_type
        assert alert["severity"] == severity
        assert alert["active"] is True
        assert alert["source"] == "operator"
        assert alert["route_id"] == route_id
        assert timedelta(minutes=14, seconds=30) <= parse_iso(alert["expires_at"]) - parse_iso(alert["created_at"]) <= timedelta(minutes=15, seconds=30)


def test_create_alert_validation(client):
    good = {
        "operator_id": "jozi-metro",
        "route_id": "jm1",
        "type": "delay",
        "title": "Valid title",
        "message": "Valid message body.",
    }

    # route_id must belong to the operator (or be null/omitted).
    for bad_route in ("hc1", "hc2", "nope", 123):
        resp = client.post("/api/operator/alerts", json={**good, "route_id": bad_route})
        assert resp.status_code == 400, (bad_route, resp.text)
        assert error_code(resp) == "VALIDATION"

    # Missing / unknown operator.
    resp = client.post("/api/operator/alerts", json={**good, "operator_id": None})
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"
    resp = client.post("/api/operator/alerts", json={**good, "operator_id": "nope"})
    assert resp.status_code == 404 and error_code(resp) == "OPERATOR_NOT_FOUND"

    # Bad type, title, message, expiry.
    for bad in (
        {"type": "info", "title": "Short", "message": ""},  # message too short
        {"type": "info", "title": "Short", "message": "ab"},
        {"type": "info", "title": "Short", "message": "x" * 501},
        {"title": "Valid", "message": "Valid message.", "type": None},  # type missing
        {"type": "weather", "title": "Valid", "message": "Valid message."},
    ):
        resp = client.post("/api/operator/alerts", json={**good, **bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    # A missing message key entirely.
    resp = client.post("/api/operator/alerts", json={
        "operator_id": "jozi-metro", "route_id": "jm1", "type": "info", "title": "Valid title",
    })
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"
    for bad_title in ("", "   ", "T" * 101, None, 5):
        resp = client.post("/api/operator/alerts", json={**good, "title": bad_title})
        assert resp.status_code == 400, (bad_title, resp.text)
        assert error_code(resp) == "VALIDATION"
    for bad_expiry in (4, 481, 0, -10, 1.5, "60", True):
        resp = client.post("/api/operator/alerts", json={**good, "expires_in_minutes": bad_expiry})
        assert resp.status_code == 400, (bad_expiry, resp.text)
        assert error_code(resp) == "VALIDATION"

    # Valid boundaries: 5 and 480 minutes; title 1 and 100 chars; empty route string = network-wide.
    for expires_in in (5, 480):
        resp = client.post("/api/operator/alerts", json={**good, "expires_in_minutes": expires_in})
        assert resp.status_code == 201, resp.text
        alert = resp.json()["alert"]
        delta = parse_iso(alert["expires_at"]) - parse_iso(alert["created_at"])
        assert timedelta(minutes=expires_in - 1) <= delta <= timedelta(minutes=expires_in + 1)
    assert client.post("/api/operator/alerts", json={**good, "title": "A", "route_id": ""}).status_code == 201

    # Nothing invalid was persisted: only the 3 valid alerts above exist beyond the seed.
    ids = [a["id"] for a in client.get("/api/alerts", params={"operator_id": "jozi-metro"}).json()["alerts"]]
    assert ids == ["alert-006", "alert-005", "alert-004", "alert-001", "alert-003"]


# --------------------------------------------------------------------------- #
# Resolve alert
# --------------------------------------------------------------------------- #
def test_resolve_alert(client):
    created = client.post(
        "/api/operator/alerts",
        json={
            "operator_id": "jozi-metro",
            "route_id": "jm2",
            "type": "accident",
            "title": "Accident on JM2",
            "message": "Two buses involved near Sandton; expect delays.",
        },
    )
    assert created.status_code == 201
    alert_id = created.json()["alert"]["id"]
    assert alert_id == "alert-004"

    resp = client.post(f"/api/operator/alerts/{alert_id}/resolve")
    assert resp.status_code == 200, resp.text
    resolved = resp.json()["alert"]
    assert resolved["id"] == alert_id
    assert resolved["active"] is False
    assert resolved["expires_at"] is not None and resolved["expires_at"].endswith("Z")

    # No longer visible anywhere as an active alert.
    assert alert_id not in [a["id"] for a in client.get("/api/live").json()["alerts"]]
    assert alert_id not in [a["id"] for a in client.get("/api/alerts").json()["alerts"]]
    assert alert_id not in [a["id"] for a in client.get("/api/alerts", params={"operator_id": "jozi-metro"}).json()["alerts"]]
    assert client.get("/api/routes/jm2").json()["alerts"] == []
    assert client.get("/api/routes/jm2").json()["alert_count"] == 0
    assert client.get("/api/driver/trips/t-jm2-02/manifest").json()["alerts"] == []
    assert _overview(client)["kpis"]["active_alerts"] == 2

    # Resolving again is idempotent; unknown ids are 404.
    again = client.post(f"/api/operator/alerts/{alert_id}/resolve")
    assert again.status_code == 200 and again.json()["alert"]["active"] is False
    resp = client.post("/api/operator/alerts/alert-999/resolve")
    assert resp.status_code == 404 and error_code(resp) == "ALERT_NOT_FOUND"


def test_resolve_seeded_and_driver_alerts(client, db_path):
    # Resolve a seeded route alert.
    resp = client.post("/api/operator/alerts/alert-001/resolve")
    assert resp.status_code == 200
    assert resp.json()["alert"]["active"] is False
    jm1 = client.get("/api/routes/jm1").json()
    assert jm1["alert_count"] == 0 and jm1["alerts"] == []
    assert [a["id"] for a in client.get("/api/driver/trips/t-jm1-01/manifest").json()["alerts"]] == []
    # Other alerts are untouched; the resolved row stays in the DB but inactive.
    assert [a["id"] for a in client.get("/api/alerts").json()["alerts"]] == ["alert-002", "alert-003"]
    conn = sqlite3.connect(db_path)
    row = conn.execute("SELECT active FROM alerts WHERE id = 'alert-001'").fetchone()
    conn.close()
    assert row[0] == 0

    # Operator can resolve a driver-reported alert as well.
    incident = client.post(
        "/api/driver/trips/t-hc1-01/incidents",
        json={"type": "delay", "message": "Coach is delayed by roadworks outside Heidelberg."},
    )
    assert incident.status_code == 201
    incident_id = incident.json()["alert"]["id"]
    overview = _overview(client, "highveld-coaches")
    assert incident_id in [a["id"] for a in overview["alerts"]]
    assert overview["kpis"]["active_alerts"] == 2
    resp = client.post(f"/api/operator/alerts/{incident_id}/resolve")
    assert resp.status_code == 200
    assert _overview(client, "highveld-coaches")["kpis"]["active_alerts"] == 1
    assert _overview(client, "highveld-coaches")["alerts"][0]["id"] == "alert-002"
