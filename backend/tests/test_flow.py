"""End-to-end v0.2 acceptance flows across passenger, driver, operator and admin roles."""
from __future__ import annotations

from helpers import (
    ADMIN_CODE,
    LC_CODE,
    PIN,
    PM_CODE,
    REPORT_REFERENCE_RE,
    admin_headers,
    bearer,
    buy,
    driver_headers,
    error_code,
    h,
    live_by_trip,
    login_admin,
    login_driver,
    login_operator,
    operator_headers,
    wallet,
)


def _overview(client, token):
    resp = client.get("/api/operator/overview", headers=bearer(token))
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_full_demo_loop_end_to_end(client):
    """Passenger buys + boards → driver actions → incident → operator overview → report → admin."""
    # 1. Public browse: Limpopo launch data.
    assert client.get("/api/health").json()["status"] == "ok"
    regions = client.get("/api/regions").json()["regions"]
    assert regions[0]["id"] == "limpopo" and regions[0]["status"] == "live"
    ops = client.get("/api/operators").json()["operators"]
    assert [o["id"] for o in ops] == ["polokwane-metro", "limpopo-coaches"]
    routes = {r["id"]: r for r in client.get("/api/routes").json()["routes"]}
    assert [r["id"] for r in routes.values()] == ["lp1", "lp2", "lp3", "lc1", "lc2", "lc3"]
    ads = client.get("/api/ads", params={"placement": "home_banner"}).json()["ads"]
    assert [a["id"] for a in ads] == ["ad-001", "ad-002"]
    live = live_by_trip(client)
    assert len(live) == 8
    assert live["t-lp1-01"]["driver"]["name"] == "Tebogo Mokoena"
    assert live["t-lp1-01"]["operator"]["name"] == "Polokwane Metro"

    # 2. Staff sign in.
    admin_token = login_admin(client, ADMIN_CODE)
    admin = bearer(admin_token)
    pm_token = login_operator(client, PM_CODE)
    lc_token = login_operator(client, LC_CODE)
    tebogo = driver_headers(client, "t-lp1-01")
    thoriso = driver_headers(client, "t-lp1-02")
    rendani = driver_headers(client, "t-lp2-02")
    assert client.get("/api/operator/session", headers=bearer(pm_token)).json()["operator"]["id"] == "polokwane-metro"
    assert client.get("/api/driver/session", headers=tebogo).json()["driver"]["name"] == "Tebogo Mokoena"
    assert client.get("/api/admin/session", headers=admin).json()["role"] == "admin"

    baseline = _overview(client, pm_token)
    base_k = baseline["kpis"]
    assert base_k["passes_sold_today"] == 12 and base_k["credits_redeemed_today"] == 319
    assert base_k["active_alerts"] == 2 and base_k["active_buses"] == 5
    base_lp1_passengers = baseline["routes"][0]["passengers_today"]
    base_lp1_credits = baseline["routes"][0]["credits_today"]
    admin_before = client.get("/api/admin/overview", headers=admin).json()["kpis"]
    assert admin_before["operators_total"] == 2 and admin_before["open_reports"] == 2

    # 3. Passenger wallet → PIN → quote → buy (idempotent retry).
    device = "e2e-device"
    headers = h(device)
    w = wallet(client, device)
    assert w["credits"] == 120 and w["pin_set"] is False
    assert client.post("/api/wallet/pin", headers=headers, json={"pin": PIN}).json() == {"pin_set": True}
    quote = client.post("/api/passes/quote", headers=headers, json={
        "trip_id": "t-lp1-01", "boarding_stop_id": "flora-park",
        "alighting_stop_id": "mankweng-hospital", "passengers": 2,
    }).json()
    assert quote["total_credits"] == 30 and quote["sufficient"] is True and quote["balance_credits"] == 120

    buy_headers = {"Idempotency-Key": "e2e-buy-1"}
    created = buy(client, device, passengers=2, extra_headers=buy_headers)
    assert created.status_code == 201, created.text
    pass_ = created.json()["pass"]
    assert pass_["status"] == "active" and pass_["total_credits"] == 30
    assert created.json()["wallet"]["credits"] == 90
    retry = buy(client, device, passengers=2, extra_headers=buy_headers)
    assert retry.status_code == 201 and retry.json()["pass"]["id"] == pass_["id"]
    assert retry.json()["wallet"]["credits"] == 90

    # 4. Driver console (Tebogo) sees the group, destination and boarding code.
    manifest = client.get("/api/driver/trips/t-lp1-01/manifest", headers=tebogo).json()
    entry = next(p for p in manifest["passes"] if p["id"] == pass_["id"])
    assert entry["passengers"] == 2 and entry["alighting_stop_name"] == "Mankweng Hospital"
    assert entry["boarding_code"] == pass_["boarding_code"]
    assert entry["route_color"] == "#0E6B4F" and entry["operator_name"] == "Polokwane Metro"
    assert manifest["summary"]["expected_boardings"] == 5
    assert live_by_trip(client)["t-lp1-01"]["onboard"] == 36

    # 5. Board the group at Flora Park; add two walk-ups; mark the bus full.
    boarded = client.post(f"/api/driver/trips/t-lp1-01/passes/{pass_['id']}/board", headers=tebogo)
    assert boarded.status_code == 200
    assert boarded.json()["pass"]["status"] == "boarded"
    assert boarded.json()["manifest"]["summary"]["onboard"] == 38
    walk = client.post("/api/driver/trips/t-lp1-01/walkups", headers=tebogo, json={"type": "board", "count": 2})
    assert walk.status_code == 200
    assert walk.json()["walkups"] == {"boardings": 40, "alightings": 5}
    assert walk.json()["summary"]["onboard"] == 40 and walk.json()["trip"]["occupancy_percent"] == 89
    crowd = client.post("/api/driver/trips/t-lp1-01/crowding", headers=tebogo, json={"crowding": "full"})
    assert crowd.status_code == 200 and crowd.json()["trip"]["crowding"] == "full"
    assert live_by_trip(client)["t-lp1-01"]["crowding"] == "full"

    # 6. Delay on LP1's second bus (keeps running); breakdown on t-lp2-02 (suspends).
    delay = client.post("/api/driver/trips/t-lp1-02/incidents", headers=thoriso, json={
        "type": "delay", "message": "Heavy traffic near the Seshego turn-off; running about 8 minutes late.",
    })
    assert delay.status_code == 201
    assert delay.json()["alert"]["id"] == "alert-004"
    assert delay.json()["alert"]["severity"] == "warning" and delay.json()["alert"]["source"] == "driver"
    assert delay.json()["trip"]["status"] == "running"
    assert "alert-004" in [a["id"] for a in client.get("/api/live").json()["alerts"]]

    breakdown = client.post("/api/driver/trips/t-lp2-02/incidents", headers=rendani, json={
        "type": "breakdown", "message": "Engine warning light came on near Bendor.",
    })
    assert breakdown.status_code == 201
    assert breakdown.json()["alert"]["id"] == "alert-005" and breakdown.json()["alert"]["severity"] == "critical"
    assert breakdown.json()["trip"]["status"] == "suspended"
    live = live_by_trip(client)
    assert live["t-lp2-02"]["status"] == "suspended"
    assert "alert-005" in [a["id"] for a in client.get("/api/live").json()["alerts"]]

    # 7. Operator overview (Polokwane Metro) reflects sale, boardings, crowding and alerts.
    overview = _overview(client, pm_token)
    k = overview["kpis"]
    assert k["active_buses"] == base_k["active_buses"] - 1
    assert k["total_buses"] == 5
    assert k["passes_sold_today"] == base_k["passes_sold_today"] + 1
    assert k["credits_redeemed_today"] == base_k["credits_redeemed_today"] + 30
    assert k["active_alerts"] == base_k["active_alerts"] + 2
    assert k["passengers_today"] == base_k["passengers_today"] + 4  # +2 boarded pax + 2 walk-ups
    fleet = {f["trip_id"]: f for f in overview["fleet"]}
    assert fleet["t-lp1-01"]["crowding"] == "full" and fleet["t-lp1-01"]["onboard"] == 40
    assert fleet["t-lp2-02"]["status"] == "suspended"
    assert fleet["t-lp1-02"]["driver_name"] == "Masingita Mabasa"
    lp1_perf = next(r for r in overview["routes"] if r["route_id"] == "lp1")
    assert lp1_perf["passengers_today"] == base_lp1_passengers + 4
    assert lp1_perf["credits_today"] == base_lp1_credits + 30
    assert overview["alerts"][0]["id"] == "alert-005"
    # Limpopo Coaches dashboard is unaffected by Polokwane Metro's activity.
    lc_dash = _overview(client, lc_token)
    assert lc_dash["kpis"]["active_buses"] == 3 and lc_dash["kpis"]["active_alerts"] == 1
    assert [a["id"] for a in lc_dash["alerts"]] == ["alert-002"]

    # 8. Operator resolves the breakdown alert (own alert only); it leaves the live feed.
    assert client.post("/api/operator/alerts/alert-005/resolve", headers=bearer(lc_token)).status_code == 404
    resolved = client.post("/api/operator/alerts/alert-005/resolve", headers=bearer(pm_token))
    assert resolved.status_code == 200 and resolved.json()["alert"]["active"] is False
    assert "alert-005" not in [a["id"] for a in client.get("/api/live").json()["alerts"]]
    assert _overview(client, pm_token)["kpis"]["active_alerts"] == base_k["active_alerts"] + 1

    # 9. Rider report from the map (trip_id) → operator + admin; resolved with a note.
    report_resp = client.post("/api/reports", headers=h("e2e-reporter"), json={
        "category": "reckless_driving",
        "message": "The bus pulled away from Flora Park before I could sit down and braked hard.",
        "trip_id": "t-lp1-01",
        "pass_reference": pass_["reference"],
    })
    assert report_resp.status_code == 201, report_resp.text
    report = report_resp.json()["report"]
    assert REPORT_REFERENCE_RE.match(report["reference"])
    assert report["operator_id"] == "polokwane-metro" and report["driver_id"] == "drv-tebogo"
    assert report["trip_id"] == "t-lp1-01" and report["bus_label"] == "Bus 101"
    assert "e2e-reporter" not in report_resp.text
    pm_reports = client.get("/api/operator/reports", params={"status": "open"}, headers=bearer(pm_token)).json()["reports"]
    assert pm_reports[0]["reference"] == report["reference"]
    admin_overview = client.get("/api/admin/overview", headers=admin).json()
    assert admin_overview["kpis"]["open_reports"] == admin_before["open_reports"] + 1
    assert admin_overview["recent_reports"][0]["reference"] == report["reference"]
    resolved_report = client.post(f"/api/operator/reports/{report['id']}/resolve", headers=bearer(pm_token),
                                  json={"note": "Spoke to Tebogo; thanks for flagging this."})
    assert resolved_report.status_code == 200
    assert resolved_report.json()["report"]["status"] == "resolved"
    assert resolved_report.json()["report"]["resolution_note"] == "Spoke to Tebogo; thanks for flagging this."
    assert client.post(f"/api/operator/reports/{report['id']}/resolve", headers=bearer(pm_token),
                       json={"note": "again"}).status_code == 409

    # 10. Sponsored ad click is counted.
    assert client.post("/api/ads/ad-001/click").json() == {"ok": True}
    assert client.get("/api/ads").json()["ads"][0]["click_count"] == 1

    # 11. Driver ends the trip: passes complete, onboard zero; pass detail trip null.
    ended = client.post("/api/driver/trips/t-lp1-01/end", headers=tebogo)
    assert ended.status_code == 200
    assert ended.json()["trip"]["status"] == "completed" and ended.json()["trip"]["onboard"] == 0
    detail = client.get(f"/api/passes/{pass_['id']}", headers=headers).json()
    assert detail["trip"] is None and detail["pass"]["status"] == "completed"
    resp = client.post(f"/api/passes/{pass_['id']}/cancel", headers=headers)
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_CANCELLABLE"
    assert "t-lp1-01" not in live_by_trip(client)

    # 12. Admin overview consolidates everything; admin resolves a seeded Limpopo Coaches report.
    admin_after = client.get("/api/admin/overview", headers=admin).json()
    assert admin_after["kpis"]["operators_total"] == 2
    # +1 pass sold (30 credits); ending t-lp1-01 refunds the 2 never-boarded seed passes
    # (TH-SEED02: 2 pax, TH-SEED03: 1 pax at 15 credits), which no longer count as sales.
    assert admin_after["kpis"]["passes_sold_today"] == admin_before["passes_sold_today"] + 1 - 2
    assert admin_after["kpis"]["credits_redeemed_today"] == admin_before["credits_redeemed_today"] + 30 - 45
    assert admin_after["kpis"]["passengers_today"] == admin_before["passengers_today"] + 4
    assert admin_after["kpis"]["open_reports"] == admin_before["open_reports"]  # +1 new, -1 resolved
    resolved_lc = client.post("/api/admin/reports/report-seed-03/resolve", headers=admin,
                              json={"note": "Limpopo Coaches reminded to stop for waiting passengers."})
    assert resolved_lc.status_code == 200 and resolved_lc.json()["report"]["operator_id"] == "limpopo-coaches"
    assert client.get("/api/admin/overview", headers=admin).json()["kpis"]["open_reports"] == admin_before["open_reports"] - 1

    # 13. Logout invalidates the operator session.
    assert client.post("/api/auth/logout", headers=bearer(pm_token)).json() == {"ok": True}
    assert client.get("/api/operator/overview", headers=bearer(pm_token)).status_code == 401


def test_admin_onboarding_to_first_trip_flow(client):
    """Admin onboards a company with a starter network; its operator + driver can work immediately."""
    admin = admin_headers(client)
    overview_before = client.get("/api/admin/overview", headers=admin).json()

    created = client.post("/api/admin/operators", headers=admin, json={
        "name": "Kalahari Coaches", "tagline": "Comfort on every road", "kind": "long_distance",
        "province": "Limpopo", "operating_area": "Limpopo & North West", "color": "#7C3AED",
        "description": "A fictional demo operator joining through the Admin console.",
        "since": 2024, "rating": 4.6, "starter_network": "limpopo-coaches",
    })
    assert created.status_code == 201, created.text
    op = created.json()["operator"]
    slug = op["id"]
    assert slug == "kalahari-coaches" and op["live"] is True
    assert op["routes_count"] == 3 and op["buses_count"] == 3 and op["drivers_count"] == 3
    code = op["access_code"]

    # New operator signs in: 3 routes, 3 coaches, 3 cloned drivers, zero analytics.
    op_login = client.post("/api/operator/login", json={"code": code})
    assert op_login.status_code == 200
    oh = bearer(op_login.json()["token"])
    dash = client.get("/api/operator/overview", headers=oh).json()
    assert dash["operator"]["name"] == "Kalahari Coaches"
    assert dash["kpis"]["active_buses"] == 3 and dash["kpis"]["passengers_today"] == 0
    assert [r["route_code"] for r in dash["routes"]] == ["KA1", "KA2", "KA3"]
    assert [r["color"] for r in dash["routes"]] == ["#7C3AED", "#B0463C", "#0F766E"]

    drivers = client.get("/api/operator/drivers", headers=oh).json()["drivers"]
    assert [d["name"] for d in drivers] == ["Kgaugelo Mphahlele", "Mpho Ramovha", "Tshilidzi Mudau"]
    assert [d["trip"]["trip_id"] for d in drivers] == [f"{slug}-t1", f"{slug}-t2", f"{slug}-t3"]
    # First driver signs in and sees their cloned coach.
    drv_login = client.post("/api/driver/login", json={"code": drivers[0]["access_code"]})
    assert drv_login.status_code == 200
    dh = bearer(drv_login.json()["token"])
    trips = client.get("/api/driver/trips", headers=dh).json()["trips"]
    assert [t["trip_id"] for t in trips] == [f"{slug}-t1"]
    manifest = client.get(f"/api/driver/trips/{slug}-t1/manifest", headers=dh).json()
    assert manifest["passes"] == [] and manifest["summary"]["onboard"] == 0
    assert manifest["trip"]["driver"]["name"] == "Kgaugelo Mphahlele"

    # New routes/buses are visible to passengers in live Limpopo.
    live = live_by_trip(client)
    assert len(live) == 11
    new_trip = live[f"{slug}-t1"]
    assert new_trip["operator"]["name"] == "Kalahari Coaches" and new_trip["operator"]["color"] == "#7C3AED"
    assert new_trip["route_code"] == "KA1" and new_trip["bus_label"] == "Bus 201"
    profile = client.get(f"/api/operators/{slug}").json()
    assert profile["stats"] == {"routes": 3, "live_buses": 3, "drivers": 3, "passengers_today": 0}

    # The new company is local-only for passes: long-distance clone routes stay unbookable.
    q = client.post("/api/passes/quote", headers=h("kalahari-rider"), json={
        "trip_id": f"{slug}-t1", "boarding_stop_id": "polokwane-cbd",
        "alighting_stop_id": "park-station", "passengers": 1,
    })
    assert q.status_code == 409 and error_code(q) == "ROUTE_NOT_BOOKABLE"

    # Admin overview now includes the new operator and its buses/trips.
    overview = client.get("/api/admin/overview", headers=admin).json()
    assert overview["kpis"]["operators_total"] == overview_before["kpis"]["operators_total"] + 1
    assert overview["kpis"]["routes"] == overview_before["kpis"]["routes"] + 3
    assert overview["kpis"]["buses"] == overview_before["kpis"]["buses"] + 3
    assert overview["kpis"]["active_trips"] == overview_before["kpis"]["active_trips"] + 3
    summary = next(o for o in overview["operators"] if o["id"] == slug)
    assert summary["status"] == "active" and summary["live"] is True and summary["drivers_count"] == 3

    # Admin suspends the new company → vanishes from the passenger app + staff locked out.
    susp = client.post(f"/api/admin/operators/{slug}/suspend", headers=admin)
    assert susp.status_code == 200 and susp.json()["operator"]["status"] == "suspended"
    assert slug not in [o["id"] for o in client.get("/api/operators").json()["operators"]]
    assert f"{slug}-t1" not in live_by_trip(client)
    assert client.get(f"/api/routes/{slug}-r1").status_code == 404
    assert client.get(f"/api/operators/{slug}").status_code == 404
    assert client.get("/api/operator/overview", headers=oh).status_code == 401
    assert client.get("/api/driver/trips", headers=dh).status_code == 401
    assert client.post("/api/operator/login", json={"code": code}).status_code == 403
    assert client.post("/api/driver/login", json={"code": drivers[0]["access_code"]}).status_code == 403
    # Reactivate → back, but old sessions are dead.
    assert client.post(f"/api/admin/operators/{slug}/activate", headers=admin).status_code == 200
    assert slug in [o["id"] for o in client.get("/api/operators").json()["operators"]]
    assert client.post("/api/operator/login", json={"code": code}).status_code == 200
    assert client.get("/api/operator/overview", headers=oh).status_code == 401
    # Old code can be rotated by the owner; the new code works.
    rotated = client.post(f"/api/admin/operators/{slug}/rotate-code", headers=admin).json()["operator"]
    assert rotated["access_code"] != code
    assert client.post("/api/operator/login", json={"code": code}).status_code == 401
    assert client.post("/api/operator/login", json={"code": rotated["access_code"]}).status_code == 200
