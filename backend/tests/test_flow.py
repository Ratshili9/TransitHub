"""End-to-end acceptance flow: the real demo loop, wired together through the API."""
from __future__ import annotations

from helpers import PIN, buy, error_code, h, live_by_trip, wallet


def _overview(client, op="jozi-metro"):
    return client.get("/api/operator/overview", params={"operator_id": op}).json()


def test_full_demo_loop_end_to_end(client):
    """wallet → PIN → quote → buy → manifest → board → walk-ups/crowding → incident → operator."""
    # 1. Health + passenger browsable data.
    assert client.get("/api/health").json()["status"] == "ok"
    routes = {r["id"]: r for r in client.get("/api/routes").json()["routes"]}
    live = live_by_trip(client)
    assert len(routes) == 5 and len(live) == 7
    assert routes["jm1"]["live_buses"] == 2
    baseline = _overview(client)
    base_k = baseline["kpis"]
    base_jm1_credits = next(r["credits_today"] for r in baseline["routes"] if r["route_id"] == "jm1")
    assert base_k["passes_sold_today"] == 11 and base_k["credits_redeemed_today"] == 313
    assert base_k["active_alerts"] == 2 and base_k["active_buses"] == 5

    # 2. First contact auto-creates a wallet with 120 welcome credits.
    device = "e2e-device"
    headers = h(device)
    w = wallet(client, device)
    assert w["credits"] == 120 and w["pin_set"] is False
    assert w["transactions"][0]["type"] == "welcome"

    # 3. Set the 4-digit PIN.
    assert client.post("/api/wallet/pin", headers=headers, json={"pin": PIN}).json() == {"pin_set": True}

    # 4. Quote a group trip on the next JM1 bus.
    quote = client.post("/api/passes/quote", headers=headers, json={
        "trip_id": "t-jm1-01",
        "boarding_stop_id": "orlando-stadium",
        "alighting_stop_id": "park-station",
        "passengers": 2,
    }).json()
    assert quote["total_credits"] == 30 and quote["sufficient"] is True
    assert quote["balance_credits"] == 120

    # 5. Buy the pass (idempotent retry included).
    buy_headers = {"Idempotency-Key": "e2e-buy-1"}
    created = buy(client, device, passengers=2, extra_headers=buy_headers)
    assert created.status_code == 201, created.text
    pass_ = created.json()["pass"]
    assert pass_["status"] == "active" and pass_["total_credits"] == 30
    assert created.json()["wallet"]["credits"] == 90
    retry = buy(client, device, passengers=2, extra_headers=buy_headers)
    assert retry.status_code == 201 and retry.json()["pass"]["id"] == pass_["id"]
    assert retry.json()["wallet"]["credits"] == 90

    # 6. The driver console sees the group, its destination and the boarding code.
    manifest = client.get("/api/driver/trips/t-jm1-01/manifest").json()
    entry = next(p for p in manifest["passes"] if p["id"] == pass_["id"])
    assert entry["passengers"] == 2
    assert entry["boarding_stop_name"] == "Orlando Stadium"
    assert entry["alighting_stop_name"] == "Park Station"
    assert entry["boarding_code"] == pass_["boarding_code"]
    assert manifest["summary"]["expected_boardings"] == 5  # 3 seeded + 2 ours
    live = live_by_trip(client)
    assert live["t-jm1-01"]["onboard"] == 36  # active passes don't count until boarded
    assert live["t-jm1-01"]["occupancy_percent"] == 80

    # 7. Driver boards the group at Orlando Stadium.
    boarded = client.post(f"/api/driver/trips/t-jm1-01/passes/{pass_['id']}/board")
    assert boarded.status_code == 200
    assert boarded.json()["pass"]["status"] == "boarded"
    assert boarded.json()["manifest"]["summary"]["onboard"] == 38
    assert live_by_trip(client)["t-jm1-01"]["onboard"] == 38
    # The passenger's active pass is now the boarded pass; wallet still shows it.
    w = client.get("/api/wallet", headers=headers).json()
    assert w["active_pass"]["id"] == pass_["id"] and w["active_pass"]["status"] == "boarded"

    # 8. A couple of walk-ups board, crowding is updated to "full".
    walk = client.post("/api/driver/trips/t-jm1-01/walkups", json={"type": "board", "count": 2})
    assert walk.status_code == 200
    assert walk.json()["walkups"] == {"boardings": 40, "alightings": 5}
    assert walk.json()["summary"]["onboard"] == 40
    assert walk.json()["trip"]["occupancy_percent"] == 89  # 40/45 = 88.9% → 89
    crowd = client.post("/api/driver/trips/t-jm1-01/crowding", json={"crowding": "full"})
    assert crowd.status_code == 200
    assert crowd.json()["trip"]["crowding"] == "full"
    assert live_by_trip(client)["t-jm1-01"]["crowding"] == "full"

    # 9. A delay incident on the other JM1 bus: alert visible, trip keeps moving.
    before_delay = live_by_trip(client)["t-jm1-02"]
    incident = client.post("/api/driver/trips/t-jm1-02/incidents", json={
        "type": "delay",
        "message": "Heavy traffic on Empire Road; running about 8 minutes late.",
    })
    assert incident.status_code == 201
    assert incident.json()["alert"]["source"] == "driver"
    assert incident.json()["alert"]["severity"] == "warning"
    assert incident.json()["trip"]["status"] == "running"
    assert "alert-004" in [a["id"] for a in client.get("/api/live").json()["alerts"]]
    assert "alert-004" in [a["id"] for a in client.get("/api/alerts", params={"route_id": "jm1"}).json()["alerts"]]

    # 10. A breakdown on t-jm2-02 suspends it and reaches passengers via /api/live.
    breakdown = client.post("/api/driver/trips/t-jm2-02/incidents", json={
        "type": "breakdown",
        "message": "Engine warning light came on near Rosebank.",
    })
    assert breakdown.status_code == 201
    assert breakdown.json()["alert"]["severity"] == "critical"
    assert breakdown.json()["trip"]["status"] == "suspended"
    live = live_by_trip(client)
    assert live["t-jm2-02"]["status"] == "suspended"
    assert "alert-005" in [a["id"] for a in client.get("/api/live").json()["alerts"]]

    # 11. Operator dashboard reflects the sale, the boardings and the alerts.
    overview = _overview(client)
    k = overview["kpis"]
    assert k["active_buses"] == base_k["active_buses"] - 1  # t-jm2-02 is suspended
    assert k["total_buses"] == 5
    assert k["passes_sold_today"] == base_k["passes_sold_today"] + 1
    assert k["credits_redeemed_today"] == base_k["credits_redeemed_today"] + 30
    assert k["active_alerts"] == base_k["active_alerts"] + 2  # delay + breakdown
    fleet = {f["trip_id"]: f for f in overview["fleet"]}
    assert fleet["t-jm1-01"]["crowding"] == "full"
    assert fleet["t-jm2-02"]["status"] == "suspended"
    assert k["passengers_today"] == base_k["passengers_today"] + 4  # +2 boarded pax + 2 walk-ups
    jm1_perf = next(r for r in overview["routes"] if r["route_id"] == "jm1")
    assert jm1_perf["credits_today"] == base_jm1_credits + 30
    assert overview["alerts"][0]["id"] == "alert-005"

    # 12. Operator resolves the breakdown alert; it disappears from the live feed.
    resolved = client.post("/api/operator/alerts/alert-005/resolve")
    assert resolved.status_code == 200 and resolved.json()["alert"]["active"] is False
    assert "alert-005" not in [a["id"] for a in client.get("/api/live").json()["alerts"]]
    assert "alert-005" not in [a["id"] for a in client.get("/api/alerts").json()["alerts"]]
    assert _overview(client)["kpis"]["active_alerts"] == base_k["active_alerts"] + 1

    # 13. Driver ends the run: passes complete, onboard drops to zero.
    ended = client.post("/api/driver/trips/t-jm1-01/end")
    assert ended.status_code == 200
    assert ended.json()["trip"]["status"] == "completed"
    assert ended.json()["trip"]["onboard"] == 0
    detail = client.get(f"/api/passes/{pass_['id']}", headers=headers).json()
    assert detail["trip"] is None
    assert detail["pass"]["status"] == "completed"
    # A completed pass can't be cancelled (refund) any more.
    resp = client.post(f"/api/passes/{pass_['id']}/cancel", headers=headers)
    assert resp.status_code == 409 and error_code(resp) == "PASS_NOT_CANCELLABLE"
    assert "t-jm1-01" not in live_by_trip(client)


def test_cancel_refund_and_long_distance_rejection_flow(client):
    """A second passenger buys, cancels before boarding, and is fully refunded."""
    device = "flow-refund"
    headers = h(device)
    wallet(client, device, set_pin=True)
    before = _overview(client)["kpis"]

    bought = buy(client, device, trip_id="t-jm2-01", boarding="sandton-city",
                 alighting="park-station", passengers=2)
    assert bought.status_code == 201
    pass_ = bought.json()["pass"]
    assert pass_["route_code"] == "JM2" and pass_["total_credits"] == 26
    assert bought.json()["wallet"]["credits"] == 94
    assert _overview(client)["kpis"]["passes_sold_today"] == before["passes_sold_today"] + 1
    assert _overview(client)["kpis"]["credits_redeemed_today"] == before["credits_redeemed_today"] + 26

    # Pass detail is live while the trip runs.
    detail = client.get(f"/api/passes/{pass_['id']}", headers=headers).json()
    assert detail["trip"]["trip_id"] == "t-jm2-01" and detail["trip"]["status"] == "running"
    assert detail["route"]["id"] == "jm2"

    # Cancel before boarding: full refund, fare + refund transactions, cancelled pass.
    cancelled = client.post(f"/api/passes/{pass_['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["pass"]["status"] == "cancelled"
    assert cancelled.json()["wallet"]["credits"] == 120
    txns = cancelled.json()["wallet"]["transactions"]
    assert [t["type"] for t in txns[:2]] == ["refund", "fare"]
    assert txns[0]["amount_credits"] == 26 and txns[1]["amount_credits"] == -26
    assert txns[0]["reference"] == pass_["reference"]
    # Cancelled passes are excluded from "sold today" and the active pass.
    after = _overview(client)["kpis"]
    assert after["passes_sold_today"] == before["passes_sold_today"]
    assert after["credits_redeemed_today"] == before["credits_redeemed_today"]
    assert client.get("/api/wallet", headers=headers).json()["active_pass"] is None

    # Long-distance booking is rejected at quote, create and (indirectly) route level.
    for trip_id, boarding, alighting, fare in (
        ("t-hc1-01", "park-station", "durban-beachfront", 450),
        ("t-hc2-01", "park-station", "polokwane", 320),
    ):
        q = client.post("/api/passes/quote", headers=headers, json={
            "trip_id": trip_id, "boarding_stop_id": boarding,
            "alighting_stop_id": alighting, "passengers": 1,
        })
        assert q.status_code == 409 and error_code(q) == "ROUTE_NOT_BOOKABLE"
        c = client.post("/api/passes", headers=headers, json={
            "trip_id": trip_id, "boarding_stop_id": boarding,
            "alighting_stop_id": alighting, "passengers": 1, "pin": PIN,
        })
        assert c.status_code == 409 and error_code(c) == "ROUTE_NOT_BOOKABLE"
        assert "Phase 2" in c.json()["error"]["message"]
    # The Highveld routes advertise themselves as not bookable.
    hc1 = client.get("/api/routes/hc1").json()
    assert hc1["booking_enabled"] is False and hc1["booking_note"].startswith("Seat reservations open in Phase 2")
    assert client.get("/api/wallet", headers=headers).json()["credits"] == 120

    # Highveld overview still works for the operator switching demo.
    hv = _overview(client, "highveld-coaches")
    assert hv["operator"]["name"] == "Highveld Coaches"
    assert len(hv["fleet"]) == 2 and len(hv["routes"]) == 2
    assert hv["kpis"]["passengers_today"] > 0 and hv["kpis"]["credits_redeemed_today"] > 0
