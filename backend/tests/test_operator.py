"""Operator dashboard (v0.2 token-scoped): overview, alerts, drivers, trip assignment, reports."""
from __future__ import annotations

import sqlite3
import time
from datetime import timedelta

from app.core import parse_iso, utcnow
from helpers import (
    LC_CODE,
    PM_CODE,
    admin_headers,
    buy,
    driver_headers,
    error_code,
    h,
    live_by_trip,
    login_driver,
    login_operator,
    operator_headers,
    wallet,
)


def _overview(client, code=PM_CODE):
    resp = client.get("/api/operator/overview", headers=operator_headers(client, code))
    assert resp.status_code == 200, resp.text
    return resp.json()


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
def test_polokwane_metro_overview_structure_and_kpis(client):
    body = _overview(client)
    assert set(body) == {
        "operator", "generated_at", "kpis", "routes", "fleet", "hourly_boardings",
        "alerts", "recent_activity",
    }
    assert body["operator"]["id"] == "polokwane-metro"
    assert body["operator"]["name"] == "Polokwane Metro"
    assert body["operator"]["province"] == "Limpopo"
    assert "access_code" not in body["operator"]
    assert body["generated_at"].endswith("Z")

    kpis = body["kpis"]
    assert set(kpis) == {
        "active_buses", "total_buses", "passengers_today", "passes_sold_today",
        "credits_redeemed_today", "topups_today_credits", "active_alerts", "on_time_percent",
    }
    assert kpis["active_buses"] == 5 and kpis["total_buses"] == 5
    assert 180 <= kpis["passengers_today"] <= 320
    assert kpis["passes_sold_today"] == 12
    assert kpis["credits_redeemed_today"] == 319
    assert kpis["topups_today_credits"] == 270
    assert kpis["active_alerts"] == 2
    assert kpis["on_time_percent"] == 92
    assert all(isinstance(v, int) for v in kpis.values())

    routes = {r["route_id"]: r for r in body["routes"]}
    assert list(routes) == ["lp1", "lp2", "lp3"]
    for r in body["routes"]:
        assert set(r) == {
            "route_id", "route_code", "route_name", "color", "kind", "live_buses",
            "passengers_today", "credits_today", "on_time_percent",
        }
        assert r["kind"] == "local" and r["passengers_today"] > 0 and r["credits_today"] > 0
    assert routes["lp1"]["route_code"] == "LP1" and routes["lp1"]["color"] == "#0E6B4F"
    assert routes["lp1"]["live_buses"] == 2 and routes["lp1"]["on_time_percent"] == 89
    assert routes["lp1"]["credits_today"] == 135
    assert routes["lp2"]["live_buses"] == 2 and routes["lp2"]["on_time_percent"] == 93
    assert routes["lp2"]["credits_today"] == 120
    assert routes["lp3"]["live_buses"] == 1 and routes["lp3"]["on_time_percent"] == 94
    assert routes["lp3"]["credits_today"] == 64
    assert sum(r["passengers_today"] for r in body["routes"]) == kpis["passengers_today"]
    assert sum(r["credits_today"] for r in body["routes"]) == kpis["credits_redeemed_today"]

    fleet = body["fleet"]
    assert len(fleet) == 5
    assert {f["trip_id"] for f in fleet} == {
        "t-lp1-01", "t-lp1-02", "t-lp2-01", "t-lp2-02", "t-lp3-01",
    }
    fleet_fields = {
        "trip_id", "bus_id", "bus_label", "registration", "driver_name", "route_id",
        "route_code", "route_name", "route_color", "status", "crowding", "onboard",
        "capacity", "occupancy_percent", "next_stop_name", "next_stop_eta_minutes",
        "progress", "lat", "lng",
    }
    for f in fleet:
        assert set(f) == fleet_fields
        assert f["status"] == "running" and 0 <= f["progress"] < 1
        assert f["next_stop_name"] and isinstance(f["next_stop_eta_minutes"], int)
        assert f["next_stop_eta_minutes"] >= 1
    by_trip = {f["trip_id"]: f for f in fleet}
    assert by_trip["t-lp1-01"]["bus_label"] == "Bus 101"
    assert by_trip["t-lp1-01"]["driver_name"] == "Tebogo Mokoena"
    assert by_trip["t-lp1-01"]["onboard"] == 36 and by_trip["t-lp1-01"]["occupancy_percent"] == 80
    assert by_trip["t-lp1-01"]["next_stop_name"] == "Flora Park"
    assert by_trip["t-lp3-01"]["crowding"] == "full"
    assert by_trip["t-lp2-01"]["driver_name"] == "Thoriso Baloyi"

    hourly = body["hourly_boardings"]
    assert [x["hour"] for x in hourly] == [f"{n:02d}" for n in range(5, 23)]
    assert all(isinstance(x["boardings"], int) and x["boardings"] >= 0 for x in hourly)
    counts = {x["hour"]: x["boardings"] for x in hourly}
    assert sum(counts.values()) > 0
    assert counts["07"] > counts["10"]
    assert counts["17"] > counts["13"]
    assert sum(counts.values()) <= kpis["passengers_today"] <= sum(counts.values()) + 30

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
    assert {"pass", "topup"} <= {item["kind"] for item in activity}


def test_limpopo_coaches_overview(client):
    body = _overview(client, LC_CODE)
    assert body["operator"]["id"] == "limpopo-coaches"
    assert body["operator"]["name"] == "Limpopo Coaches"
    assert body["operator"]["kind"] == "long_distance"
    kpis = body["kpis"]
    assert kpis == {
        "active_buses": 3,
        "total_buses": 3,
        "passengers_today": 87,
        "passes_sold_today": 10,
        "credits_redeemed_today": 8600,
        "topups_today_credits": 7890,
        "active_alerts": 1,
        "on_time_percent": 88,
    }
    routes = {r["route_id"]: r for r in body["routes"]}
    assert list(routes) == ["lc1", "lc2", "lc3"]
    assert routes["lc1"]["kind"] == "long_distance"
    assert routes["lc1"]["passengers_today"] == 28
    assert routes["lc1"]["credits_today"] == 4180
    assert routes["lc1"]["on_time_percent"] == 88
    assert routes["lc2"]["passengers_today"] == 40
    assert routes["lc2"]["credits_today"] == 2860
    assert routes["lc2"]["on_time_percent"] == 86
    assert routes["lc3"]["passengers_today"] == 19
    assert routes["lc3"]["credits_today"] == 1560
    assert routes["lc3"]["on_time_percent"] == 87
    assert sum(r["passengers_today"] for r in body["routes"]) == 87
    assert sum(r["credits_today"] for r in body["routes"]) == 8600
    assert len(body["fleet"]) == 3
    assert {f["route_code"] for f in body["fleet"]} == {"LC1", "LC2", "LC3"}
    assert {f["trip_id"] for f in body["fleet"]} == {"t-lc1-01", "t-lc2-01", "t-lc3-01"}
    assert [a["id"] for a in body["alerts"]] == ["alert-002"]
    assert len(body["hourly_boardings"]) == 18
    assert sum(x["boardings"] for x in body["hourly_boardings"]) > 0
    assert "topup" in {item["kind"] for item in body["recent_activity"]}


def test_operator_overview_reflects_sales_topups_boardings_and_cancellations(client):
    before = _overview(client)
    k = before["kpis"]
    device = "op-flow"
    wallet(client, device, set_pin=True)

    assert client.post("/api/wallet/topup", headers=h(device), json={"amount_credits": 50}).status_code == 200
    after_topup = _overview(client)
    assert after_topup["kpis"]["topups_today_credits"] == k["topups_today_credits"] + 50
    assert _overview(client, LC_CODE)["kpis"]["topups_today_credits"] == 7890 + 50

    pass_ = buy(client, device, passengers=2).json()["pass"]
    after_buy = _overview(client)
    assert after_buy["kpis"]["passes_sold_today"] == k["passes_sold_today"] + 1
    assert after_buy["kpis"]["credits_redeemed_today"] == k["credits_redeemed_today"] + 30
    assert after_buy["kpis"]["passengers_today"] == k["passengers_today"]
    assert after_buy["routes"][0]["credits_today"] == 135 + 30

    dh = driver_headers(client, "t-lp1-01")
    assert client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/board", headers=dh).status_code == 200
    after_board = _overview(client)
    assert after_board["kpis"]["passengers_today"] == k["passengers_today"] + 2
    assert after_board["routes"][0]["passengers_today"] == before["routes"][0]["passengers_today"] + 2

    assert client.post("/api/driver/trips/t-lp1-01/walkups", headers=dh, json={"type": "board", "count": 3}).status_code == 200
    assert _overview(client)["kpis"]["passengers_today"] == k["passengers_today"] + 5

    second = buy(client, device, passengers=1).json()["pass"]
    assert client.post(f"/api/passes/{second['id']}/cancel", headers=h(device)).status_code == 200
    after_cancel = _overview(client)
    assert after_cancel["kpis"]["passes_sold_today"] == k["passes_sold_today"] + 1
    assert after_cancel["kpis"]["credits_redeemed_today"] == k["credits_redeemed_today"] + 30

    # A driver incident shows up in the overview alerts and fleet status.
    dh2 = driver_headers(client, "t-lp2-02")
    assert client.post(
        "/api/driver/trips/t-lp2-02/incidents", headers=dh2,
        json={"type": "diversion", "message": "Buses are diverting around roadworks."},
    ).status_code == 201
    after_incident = _overview(client)
    assert after_incident["kpis"]["active_buses"] == 4
    assert after_incident["kpis"]["active_alerts"] == 3
    alerted = [a for a in after_incident["alerts"] if a["source"] == "driver"]
    assert len(alerted) == 1 and alerted[0]["route_id"] == "lp2"
    fleet = {f["trip_id"]: f for f in after_incident["fleet"]}
    assert fleet["t-lp2-02"]["status"] == "suspended"


def test_operator_endpoints_require_operator_token(client):
    for method, path, body in (
        ("get", "/api/operator/overview", None),
        ("get", "/api/operator/drivers", None),
        ("get", "/api/operator/reports", None),
        ("post", "/api/operator/alerts", {"type": "info", "title": "x", "message": "Valid message."}),
        ("post", "/api/operator/drivers", {"name": "Test Driver", "experience_years": 1}),
    ):
        kwargs = {"json": body} if body is not None else {}
        resp = getattr(client, method)(path, **kwargs)
        assert resp.status_code == 401, (path, resp.text)
        assert error_code(resp) == "AUTH_REQUIRED"
        # Admin / driver tokens are the wrong role for operator endpoints.
        for headers in (admin_headers(client), driver_headers(client, "t-lp1-01")):
            resp = getattr(client, method)(path, headers=headers, **kwargs)
            assert resp.status_code == 403 and error_code(resp) == "FORBIDDEN", path
        resp = getattr(client, method)(path, headers={"Authorization": "Bearer nope"}, **kwargs)
        assert resp.status_code == 401 and error_code(resp) == "INVALID_TOKEN", path
    # Old v0.1 style operator_id query parameter is ignored (no operator_id accepted).
    resp = client.get("/api/operator/overview", params={"operator_id": "limpopo-coaches"},
                      headers=operator_headers(client, PM_CODE))
    assert resp.status_code == 200 and resp.json()["operator"]["id"] == "polokwane-metro"


# --------------------------------------------------------------------------- #
# Alerts (own operator only)
# --------------------------------------------------------------------------- #
def test_operator_creates_and_resolves_own_route_alert(client):
    oh = operator_headers(client, PM_CODE)
    now = utcnow()
    resp = client.post(
        "/api/operator/alerts", headers=oh,
        json={
            "route_id": "lp2", "type": "delay", "title": "Delays on LP2",
            "message": "Heavy traffic in Bendor is adding about 10 minutes.",
        },
    )
    assert resp.status_code == 201, resp.text
    alert = resp.json()["alert"]
    assert alert["id"] == "alert-004"
    assert alert["operator_id"] == "polokwane-metro" and alert["operator_name"] == "Polokwane Metro"
    assert alert["route_id"] == "lp2" and alert["route_code"] == "LP2"
    assert alert["trip_id"] is None
    assert alert["type"] == "delay" and alert["severity"] == "warning"
    assert alert["source"] == "operator" and alert["active"] is True
    created = parse_iso(alert["created_at"])
    expires = parse_iso(alert["expires_at"])
    assert abs((created - now).total_seconds()) < 30
    assert timedelta(minutes=59, seconds=30) <= expires - created <= timedelta(minutes=60, seconds=30)

    live = client.get("/api/live").json()["alerts"]
    assert live[0]["id"] == "alert-004"
    jm = client.get("/api/routes/lp2").json()
    assert [a["id"] for a in jm["alerts"]] == ["alert-004"] and jm["alert_count"] == 1
    routes = {r["id"]: r for r in client.get("/api/routes").json()["routes"]}
    assert routes["lp1"]["alert_count"] == 1 and routes["lp2"]["alert_count"] == 1
    assert "alert-004" in [a["id"] for a in client.get("/api/driver/trips/t-lp2-01/manifest",
                                                        headers=driver_headers(client, "t-lp2-01")).json()["alerts"]]
    assert _overview(client)["kpis"]["active_alerts"] == 3
    assert _overview(client)["alerts"][0]["id"] == "alert-004"

    # Operator can only resolve its own alert (LC gets 404 for a PM alert).
    lc_headers = operator_headers(client, LC_CODE)
    resp = client.post("/api/operator/alerts/alert-004/resolve", headers=lc_headers)
    assert resp.status_code == 404 and error_code(resp) == "ALERT_NOT_FOUND"
    resp = client.post("/api/operator/alerts/alert-004/resolve", headers=oh)
    assert resp.status_code == 200 and resp.json()["alert"]["active"] is False
    assert "alert-004" not in [a["id"] for a in client.get("/api/live").json()["alerts"]]
    assert client.get("/api/routes/lp2").json()["alerts"] == []
    assert client.post("/api/operator/alerts/alert-999/resolve", headers=oh).status_code == 404
    # Seeded LC alert cannot be resolved by PM.
    assert client.post("/api/operator/alerts/alert-002/resolve", headers=oh).status_code == 404
    assert client.post("/api/operator/alerts/alert-002/resolve", headers=lc_headers).status_code == 200


def test_operator_network_wide_alert_and_type_validation(client):
    oh = operator_headers(client, PM_CODE)
    resp = client.post(
        "/api/operator/alerts", headers=oh,
        json={
            "operator_id": "limpopo-coaches",  # ignored: operator comes from the token
            "route_id": None, "type": "info", "title": "Timetable change this weekend",
            "message": "Sunday buses run to the public-holiday timetable.", "expires_in_minutes": 180,
        },
    )
    assert resp.status_code == 201, resp.text
    alert = resp.json()["alert"]
    assert alert["operator_id"] == "polokwane-metro"  # token wins
    assert alert["route_id"] is None and alert["route_code"] is None
    assert alert["type"] == "info" and alert["severity"] == "info"
    assert timedelta(minutes=179) <= parse_iso(alert["expires_at"]) - parse_iso(alert["created_at"]) <= timedelta(minutes=181)
    live = client.get("/api/live").json()
    assert "alert-004" in [a["id"] for a in live["alerts"]]
    for route_id in ("lp1", "lp2", "lp3"):
        detail = client.get(f"/api/routes/{route_id}").json()
        assert "alert-004" not in [a["id"] for a in detail["alerts"]]
    # Network-wide PM alert is not attached to a specific route's manifest.
    assert "alert-004" not in [a["id"] for a in client.get(
        "/api/driver/trips/t-lp1-01/manifest", headers=driver_headers(client, "t-lp1-01")).json()["alerts"]]
    assert _overview(client, LC_CODE)["kpis"]["active_alerts"] == 1

    # Severity mapping.
    expected_id = 5
    for alert_type, severity in (
        ("breakdown", "critical"), ("accident", "critical"), ("diversion", "warning"), ("info", "info"),
    ):
        r = client.post("/api/operator/alerts", headers=oh, json={
            "route_id": "lp1", "type": alert_type, "title": f"Test {alert_type}",
            "message": f"Operator test message for {alert_type}.", "expires_in_minutes": 15,
        })
        assert r.status_code == 201, (alert_type, r.text)
        a = r.json()["alert"]
        assert a["id"] == f"alert-{expected_id:03d}" and a["severity"] == severity and a["source"] == "operator"
        expected_id += 1

    good = {"type": "delay", "title": "Valid title", "message": "Valid message body."}
    for bad in (
        {"route_id": "lc1"},  # other operator's route
        {"route_id": "nope"},
        {"route_id": 123},
        {"type": "weather"},
        {"title": ""}, {"title": "   "}, {"title": "T" * 101}, {"title": None},
        {"message": "ab"}, {"message": "x" * 501}, {"message": None},
        {"expires_in_minutes": 4}, {"expires_in_minutes": 481}, {"expires_in_minutes": 1.5},
        {"expires_in_minutes": "60"}, {"expires_in_minutes": True},
    ):
        resp = client.post("/api/operator/alerts", headers=oh, json={**good, **bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    resp = client.post("/api/operator/alerts", headers=oh, json={"route_id": "lp1", "title": "Valid title", "message": "Valid message."})
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"
    # Valid boundaries.
    for expiry in (5, 480):
        r = client.post("/api/operator/alerts", headers=oh, json={**good, "route_id": "lp1", "expires_in_minutes": expiry})
        assert r.status_code == 201
        a = r.json()["alert"]
        d = parse_iso(a["expires_at"]) - parse_iso(a["created_at"])
        assert timedelta(minutes=expiry - 1) <= d <= timedelta(minutes=expiry + 1)


# --------------------------------------------------------------------------- #
# Drivers
# --------------------------------------------------------------------------- #
def test_list_drivers_shape_and_scope(client):
    pm = client.get("/api/operator/drivers", headers=operator_headers(client, PM_CODE)).json()["drivers"]
    assert [d["id"] for d in pm] == ["drv-tebogo", "drv-masingita", "drv-thoriso", "drv-rendani", "drv-ntsako"]
    d = pm[0]
    assert {
        "id", "name", "experience_years", "rating", "bio", "languages", "operator_id",
        "access_code", "status", "trip", "trips", "created_at",
    } <= set(d)
    assert d["name"] == "Tebogo Mokoena" and d["experience_years"] == 9 and d["rating"] == 4.8
    assert d["languages"] == ["Sepedi", "English"] and d["operator_id"] == "polokwane-metro"
    assert d["access_code"] == "412806" and d["status"] == "active"
    assert d["trip"] == {
        "trip_id": "t-lp1-01", "bus_label": "Bus 101", "route_id": "lp1",
        "route_code": "LP1", "route_name": "Polokwane – Seshego – Mankweng",
    }
    assert d["trips"] == [d["trip"]]
    assert d["created_at"].endswith("Z")
    assert d["bio"].startswith("Born in Seshego")

    lc = client.get("/api/operator/drivers", headers=operator_headers(client, LC_CODE)).json()["drivers"]
    assert [d["id"] for d in lc] == ["drv-kgaugelo", "drv-mpho", "drv-tshilidzi"]
    assert all(d["operator_id"] == "limpopo-coaches" for d in lc)
    assert lc[0]["trip"]["trip_id"] == "t-lc1-01"


def test_create_driver_with_and_without_trip(client):
    oh = operator_headers(client, PM_CODE)
    resp = client.post("/api/operator/drivers", headers=oh, json={
        "name": "Kabelo Ndlovu", "experience_years": 5,
        "bio": "Friendly driver who knows every street in Bendor.",
        "languages": ["Sepedi", "English"], "trip_id": "t-lp2-01",
    })
    assert resp.status_code == 201, resp.text
    driver = resp.json()["driver"]
    assert driver["id"].startswith("drv-") and driver["name"] == "Kabelo Ndlovu"
    assert driver["experience_years"] == 5 and driver["rating"] == 4.8
    assert driver["bio"] == "Friendly driver who knows every street in Bendor."
    assert driver["languages"] == ["Sepedi", "English"]
    assert driver["operator_id"] == "polokwane-metro" and driver["status"] == "active"
    assert len(driver["access_code"]) == 6 and driver["access_code"].isdigit()
    assert driver["trip"]["trip_id"] == "t-lp2-01"
    assert [t["trip_id"] for t in driver["trips"]] == ["t-lp2-01"]
    assert driver["access_code"] not in {"508221", "412806", "430917", "527640", "614308", "620451", "738512", "752903"}
    code = driver["access_code"]

    # New driver can sign in and sees the assigned trip; the replaced driver is still active but unassigned.
    login = client.post("/api/driver/login", json={"code": code})
    assert login.status_code == 200
    assert login.json()["driver"]["id"] == driver["id"]
    new_driver_headers = {"Authorization": f"Bearer {login.json()['token']}"}
    assert [t["trip_id"] for t in client.get("/api/driver/trips", headers=new_driver_headers).json()["trips"]] == ["t-lp2-01"]
    old = login_driver(client, "508221")
    assert client.get("/api/driver/trips", headers={"Authorization": f"Bearer {old}"}).json()["trips"] == []

    # Old driver row: active, no trips, trip None.
    all_drivers = {d["id"]: d for d in client.get("/api/operator/drivers", headers=oh).json()["drivers"]}
    assert all_drivers["drv-thoriso"]["status"] == "active"
    assert all_drivers["drv-thoriso"]["trip"] is None and all_drivers["drv-thoriso"]["trips"] == []
    assert all_drivers[driver["id"]]["trip"]["trip_id"] == "t-lp2-01"
    # Manifest for t-lp2-01 now shows the new driver.
    assert client.get("/api/driver/trips/t-lp2-01/manifest", headers=new_driver_headers).json()["trip"]["driver"]["name"] == "Kabelo Ndlovu"

    # Minimal create: bio/languages/trip optional (defaults: "", ["English"], unassigned).
    resp = client.post("/api/operator/drivers", headers=oh, json={"name": "Minimal Driver", "experience_years": 0})
    assert resp.status_code == 201, resp.text
    minimal = resp.json()["driver"]
    assert minimal["bio"] == "" and minimal["languages"] == ["English"]
    assert minimal["trip"] is None and minimal["trips"] == [] and minimal["status"] == "active"
    assert minimal["access_code"].isdigit() and len(minimal["access_code"]) == 6

    # Driver list appends new drivers.
    ids = [d["id"] for d in client.get("/api/operator/drivers", headers=oh).json()["drivers"]]
    assert ids[:5] == ["drv-tebogo", "drv-masingita", "drv-thoriso", "drv-rendani", "drv-ntsako"]
    assert driver["id"] in ids and minimal["id"] in ids

    # LC operator cannot see or touch PM drivers.
    lch = operator_headers(client, LC_CODE)
    assert driver["id"] not in [d["id"] for d in client.get("/api/operator/drivers", headers=lch).json()["drivers"]]
    assert client.patch(f"/api/operator/drivers/{driver['id']}", headers=lch, json={"name": "Hacked"}).status_code == 404
    assert client.post(f"/api/operator/drivers/{driver['id']}/rotate-code", headers=lch).status_code == 404


def test_create_driver_validation(client):
    oh = operator_headers(client, PM_CODE)
    good = {"name": "Valid Driver", "experience_years": 3}
    for bad in (
        {"name": "A"}, {"name": "x" * 61}, {"name": 5}, {"name": None},
        {"experience_years": -1}, {"experience_years": 51}, {"experience_years": 2.5},
        {"experience_years": "3"}, {"experience_years": None},
        {"bio": 5}, {"bio": "b" * 161},
        {"languages": []}, {"languages": ["A"]}, {"languages": ["x" * 21]},
        {"languages": ["English"] * 6}, {"languages": "English"}, {"languages": [123]},
    ):
        resp = client.post("/api/operator/drivers", headers=oh, json={**good, **bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    # Trip must belong to the operator.
    resp = client.post("/api/operator/drivers", headers=oh, json={**good, "trip_id": "t-lc1-01"})
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"
    resp = client.post("/api/operator/drivers", headers=oh, json={**good, "trip_id": "t-nope"})
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"
    resp = client.post("/api/operator/drivers", headers=oh, json={**good, "trip_id": 5})
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"
    # Nothing was created by the invalid attempts.
    assert len(client.get("/api/operator/drivers", headers=oh).json()["drivers"]) == 5


def test_patch_driver_and_deactivation(client):
    oh = operator_headers(client, PM_CODE)
    token = login_driver(client, "412806")
    dh = {"Authorization": f"Bearer {token}"}
    assert len(client.get("/api/driver/trips", headers=dh).json()["trips"]) == 1

    # Partial update: only sent fields change.
    resp = client.patch("/api/operator/drivers/drv-tebogo", headers=oh, json={
        "name": "Tebogo M. Mokoena", "experience_years": 10,
        "bio": "Ten years on the Seshego road.", "languages": ["Sepedi", "English", "Afrikaans"],
    })
    assert resp.status_code == 200, resp.text
    d = resp.json()["driver"]
    assert d["name"] == "Tebogo M. Mokoena" and d["experience_years"] == 10
    assert d["bio"] == "Ten years on the Seshego road."
    assert d["languages"] == ["Sepedi", "English", "Afrikaans"]
    assert d["access_code"] == "412806" and d["trip"]["trip_id"] == "t-lp1-01"
    # Rename is reflected on live trips + manifest.
    assert live_by_trip(client)["t-lp1-01"]["driver_name"] == "Tebogo M. Mokoena"
    assert live_by_trip(client)["t-lp1-01"]["driver"]["name"] == "Tebogo M. Mokoena"

    for bad in (
        {"name": "A"}, {"experience_years": 51}, {"bio": "b" * 161},
        {"languages": []}, {"status": "sleeping"}, {"status": None},
    ):
        resp = client.patch("/api/operator/drivers/drv-tebogo", headers=oh, json=bad)
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    # Deactivate: trip unassigned, name becomes "Unassigned", sessions deleted.
    resp = client.patch("/api/operator/drivers/drv-tebogo", headers=oh, json={"status": "inactive"})
    assert resp.status_code == 200, resp.text
    d = resp.json()["driver"]
    assert d["status"] == "inactive" and d["trip"] is None and d["trips"] == []
    live_trip = live_by_trip(client)["t-lp1-01"]
    assert live_trip["driver_name"] == "Unassigned"
    assert live_trip["driver"] == {"id": "", "name": "Unassigned", "experience_years": 0, "rating": 0, "bio": "", "languages": []}
    assert live_trip["operator"]["id"] == "polokwane-metro"
    # Old driver session is dead; login is blocked; no trips.
    assert client.get("/api/driver/trips", headers=dh).status_code == 401
    assert client.get("/api/driver/trips", headers=dh).json()["error"]["code"] == "INVALID_TOKEN"
    login = client.post("/api/driver/login", json={"code": "412806"})
    assert login.status_code == 403 and error_code(login) == "DRIVER_INACTIVE"
    # Operator tokens cannot use driver endpoints.
    assert client.get("/api/driver/trips/t-lp1-01/manifest", headers=oh).status_code == 403

    # Reactivate: driver can sign in again, but the trip stays unassigned until reassigned.
    resp = client.patch("/api/operator/drivers/drv-tebogo", headers=oh, json={"status": "active"})
    assert resp.status_code == 200 and resp.json()["driver"]["status"] == "active"
    new_token = login_driver(client, "412806")
    assert client.get("/api/driver/trips", headers={"Authorization": f"Bearer {new_token}"}).json()["trips"] == []
    resp = client.post("/api/operator/trips/t-lp1-01/assign-driver", headers=oh, json={"driver_id": "drv-tebogo"})
    assert resp.status_code == 200
    assert resp.json()["trip"]["driver_name"] == "Tebogo M. Mokoena"
    assert resp.json()["driver"]["trip"]["trip_id"] == "t-lp1-01"
    assert [t["trip_id"] for t in client.get("/api/driver/trips", headers={"Authorization": f"Bearer {new_token}"}).json()["trips"]] == ["t-lp1-01"]

    # Unknown / other-operator drivers are 404.
    for bad_id in ("drv-nope", "drv-kgaugelo"):
        assert client.patch(f"/api/operator/drivers/{bad_id}", headers=oh, json={"name": "Nope"}).status_code == 404
        assert client.post(f"/api/operator/drivers/{bad_id}/rotate-code", headers=oh).status_code == 404


def test_rotate_driver_code_invalidates_old_code_and_sessions(client):
    oh = operator_headers(client, PM_CODE)
    token = login_driver(client, "430917")  # Masingita -> t-lp1-02
    dh = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/driver/trips", headers=dh).status_code == 200

    resp = client.post("/api/operator/drivers/drv-masingita/rotate-code", headers=oh)
    assert resp.status_code == 200, resp.text
    driver = resp.json()["driver"]
    new_code = driver["access_code"]
    assert new_code.isdigit() and len(new_code) == 6 and new_code != "430917"
    assert driver["id"] == "drv-masingita" and driver["trip"]["trip_id"] == "t-lp1-02"

    # Old session and old code are dead; new code works and keeps the same trip.
    assert client.get("/api/driver/trips", headers=dh).status_code == 401
    assert client.post("/api/driver/login", json={"code": "430917"}).status_code == 401
    assert client.post("/api/driver/login", json={"code": "430917"}).json()["error"]["code"] == "INVALID_DRIVER_CODE"
    assert client.post("/api/driver/login", json={"code": new_code}).status_code == 200
    # Old session of another driver is unaffected.
    assert client.get("/api/driver/trips", headers=driver_headers(client, "t-lp1-01")).status_code == 200


def test_assign_driver_replaces_and_unassigns(client):
    oh = operator_headers(client, PM_CODE)
    # t-lp2-01 currently belongs to drv-thoriso; assign it to drv-ntsako (who also has t-lp3-01).
    resp = client.post("/api/operator/trips/t-lp2-01/assign-driver", headers=oh, json={"driver_id": "drv-ntsako"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["trip"]["trip_id"] == "t-lp2-01"
    assert body["trip"]["driver_name"] == "Ntsako Chauke"
    assert body["trip"]["driver"]["name"] == "Ntsako Chauke"
    assert body["trip"]["operator"]["name"] == "Polokwane Metro"
    assert body["driver"]["id"] == "drv-ntsako"
    assert [t["trip_id"] for t in body["driver"]["trips"]] == ["t-lp2-01", "t-lp3-01"]
    assert body["driver"]["trip"]["trip_id"] == "t-lp2-01"

    drivers = {d["id"]: d for d in client.get("/api/operator/drivers", headers=oh).json()["drivers"]}
    assert drivers["drv-thoriso"]["trip"] is None and drivers["drv-thoriso"]["trips"] == []
    assert drivers["drv-ntsako"]["trip"]["trip_id"] == "t-lp2-01"
    # Ntsako now sees two trips; Thoriso sees none.
    # Use explicit codes to avoid ambiguity (driver_headers maps trip -> original driver code).
    ntsako_token = {"Authorization": f"Bearer {login_driver(client, '614308')}"}
    thoriso_token = {"Authorization": f"Bearer {login_driver(client, '508221')}"}
    assert [t["trip_id"] for t in client.get("/api/driver/trips", headers=ntsako_token).json()["trips"]] == ["t-lp2-01", "t-lp3-01"]
    assert client.get("/api/driver/trips", headers=thoriso_token).json()["trips"] == []

    # Unassign → "Unassigned" placeholder, driver null in response.
    resp = client.post("/api/operator/trips/t-lp2-01/assign-driver", headers=oh, json={"driver_id": None})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["driver"] is None
    assert body["trip"]["driver_name"] == "Unassigned"
    assert body["trip"]["driver"]["id"] == "" and body["trip"]["driver"]["name"] == "Unassigned"
    drivers = {d["id"]: d for d in client.get("/api/operator/drivers", headers=oh).json()["drivers"]}
    assert [t["trip_id"] for t in drivers["drv-ntsako"]["trips"]] == ["t-lp3-01"]

    # Missing driver_id also unassigns.
    resp = client.post("/api/operator/trips/t-lp3-01/assign-driver", headers=oh, json={})
    assert resp.status_code == 200 and resp.json()["trip"]["driver_name"] == "Unassigned"

    # Inactive drivers cannot be assigned.
    assert client.patch("/api/operator/drivers/drv-rendani", headers=oh, json={"status": "inactive"}).status_code == 200
    resp = client.post("/api/operator/trips/t-lp2-02/assign-driver", headers=oh, json={"driver_id": "drv-rendani"})
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"

    # Scoping: other operator's trip or driver → 404; bad types → 400.
    resp = client.post("/api/operator/trips/t-lc1-01/assign-driver", headers=oh, json={"driver_id": "drv-tebogo"})
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"
    resp = client.post("/api/operator/trips/t-nope/assign-driver", headers=oh, json={"driver_id": "drv-tebogo"})
    assert resp.status_code == 404 and error_code(resp) == "TRIP_NOT_FOUND"
    resp = client.post("/api/operator/trips/t-lp1-01/assign-driver", headers=oh, json={"driver_id": "drv-kgaugelo"})
    assert resp.status_code == 404 and error_code(resp) == "DRIVER_NOT_FOUND"
    resp = client.post("/api/operator/trips/t-lp1-01/assign-driver", headers=oh, json={"driver_id": 42})
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"
    # An operator token is not a driver token: driver-only endpoints reject it.
    assert client.get("/api/driver/trips/t-lp1-01/manifest", headers=oh).status_code in (401, 403)


# --------------------------------------------------------------------------- #
# Reports (own operator only)
# --------------------------------------------------------------------------- #
def test_operator_reports_list_filter_and_resolve(client):
    oh = operator_headers(client, PM_CODE)
    reports = client.get("/api/operator/reports", headers=oh).json()["reports"]
    assert [r["reference"] for r in reports] == ["RPT-SEED01", "RPT-SEED02"]
    assert [r["status"] for r in reports] == ["open", "resolved"]

    r1 = reports[0]
    assert set(r1) == {
        "id", "reference", "category", "message", "status", "created_at", "resolved_at",
        "resolution_note", "operator_id", "operator_name", "driver_id", "driver_name",
        "trip_id", "bus_label", "route_id", "route_code", "route_name",
    }
    assert r1["category"] == "reckless_driving"
    assert r1["message"].startswith("The bus pulled out of Seshego Circle")
    assert r1["operator_id"] == "polokwane-metro" and r1["operator_name"] == "Polokwane Metro"
    assert r1["driver_id"] == "drv-tebogo" and r1["driver_name"] == "Tebogo Mokoena"
    assert r1["trip_id"] == "t-lp1-01" and r1["bus_label"] == "Bus 101"
    assert r1["route_id"] == "lp1" and r1["route_code"] == "LP1"
    assert r1["route_name"] == "Polokwane – Seshego – Mankweng"
    assert r1["resolved_at"] is None and r1["resolution_note"] is None
    assert "reporter_device_id" not in r1 and "device_id" not in r1

    r2 = reports[1]
    assert r2["category"] == "rude_behaviour" and r2["driver_name"] == "Thoriso Baloyi"
    assert r2["trip_id"] == "t-lp2-01" and r2["route_code"] == "LP2"
    assert r2["resolved_at"].endswith("Z")
    assert r2["resolution_note"] == "Spoke to the driver and reminded the team about customer-care standards."

    open_only = client.get("/api/operator/reports", params={"status": "open"}, headers=oh).json()["reports"]
    assert [r["reference"] for r in open_only] == ["RPT-SEED01"]
    resolved_only = client.get("/api/operator/reports", params={"status": "resolved"}, headers=oh).json()["reports"]
    assert [r["reference"] for r in resolved_only] == ["RPT-SEED02"]
    assert len(client.get("/api/operator/reports", params={"status": "all"}, headers=oh).json()["reports"]) == 2
    for bad in ("pending", "OPEN"):
        resp = client.get("/api/operator/reports", params={"status": bad}, headers=oh)
        assert resp.status_code == 400 and error_code(resp) == "VALIDATION"

    # Resolve own open report with a note.
    resp = client.post("/api/operator/reports/report-seed-01/resolve", headers=oh,
                       json={"note": "  Thank you, we have spoken to the driver.  "})
    assert resp.status_code == 200, resp.text
    report = resp.json()["report"]
    assert report["status"] == "resolved"
    assert report["resolution_note"] == "Thank you, we have spoken to the driver."
    assert report["resolved_at"] and report["resolved_at"].endswith("Z")
    assert timedelta(seconds=0) <= utcnow() - parse_iso(report["resolved_at"]) < timedelta(minutes=1)
    # Resolving again → 409 ALREADY_RESOLVED.
    resp = client.post("/api/operator/reports/report-seed-01/resolve", headers=oh, json={"note": "again"})
    assert resp.status_code == 409 and error_code(resp) == "ALREADY_RESOLVED"
    # Note validation.
    for bad_note in ({"note": "n" * 301}, {"note": 42}):
        r = client.post("/api/operator/reports/report-seed-03/resolve", headers=oh, json=bad_note)
        assert r.status_code in (400, 404), (bad_note, r.text)

    # Scoping: PM cannot see/resolve LC's report; LC cannot see/resolve PM's.
    lch = operator_headers(client, LC_CODE)
    lc_reports = client.get("/api/operator/reports", headers=lch).json()["reports"]
    assert [r["reference"] for r in lc_reports] == ["RPT-SEED03"]
    assert lc_reports[0]["operator_id"] == "limpopo-coaches"
    assert lc_reports[0]["driver_name"] == "Kgaugelo Mphahlele"
    assert lc_reports[0]["route_code"] == "LC1"
    assert client.post("/api/operator/reports/report-seed-03/resolve", headers=oh, json={"note": "not mine"}).status_code == 404
    assert client.post("/api/operator/reports/report-seed-02/resolve", headers=lch, json={"note": "not mine"}).status_code == 404
    assert client.post("/api/operator/reports/report-nope/resolve", headers=oh, json={}).status_code == 404
    # LC resolves its own report without a note → resolution_note null.
    resp = client.post("/api/operator/reports/report-seed-03/resolve", headers=lch, json={})
    assert resp.status_code == 200
    assert resp.json()["report"]["status"] == "resolved"
    assert resp.json()["report"]["resolution_note"] is None
    assert resp.json()["report"]["resolved_at"].endswith("Z")
