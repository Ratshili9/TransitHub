"""Public v0.2 additions: regions, ads + clicks, operator profiles, rider reports and visibility."""
from __future__ import annotations

import re
import sqlite3
from datetime import timedelta

from app.core import iso, parse_iso, utcnow
from helpers import (
    REPORT_REFERENCE_RE,
    admin_headers,
    driver_headers,
    error_code,
    h,
    live_by_trip,
    operator_headers,
)


def _report(client, device="rep-device-1", **overrides):
    body = {
        "category": "reckless_driving",
        "message": "The bus ran a red light near Seshego Circle and sped off.",
        "trip_id": "t-lp1-01",
        "pass_reference": None,
    }
    body.update(overrides)
    headers = h(device) if device else {}
    return client.post("/api/reports", headers=headers, json=body)


# --------------------------------------------------------------------------- #
# Regions
# --------------------------------------------------------------------------- #
def test_regions_public_order_and_status(client):
    resp = client.get("/api/regions")
    assert resp.status_code == 200
    regions = resp.json()["regions"]
    assert [r["id"] for r in regions] == [
        "limpopo", "gauteng", "western-cape", "kwazulu-natal", "eastern-cape",
        "free-state", "mpumalanga", "north-west", "northern-cape",
    ]
    assert [r["name"] for r in regions] == [
        "Limpopo", "Gauteng", "Western Cape", "KwaZulu-Natal", "Eastern Cape",
        "Free State", "Mpumalanga", "North West", "Northern Cape",
    ]
    assert [r["sort_order"] for r in regions] == list(range(1, 10))
    assert [r["status"] for r in regions] == ["live"] + ["coming_soon"] * 8
    for r in regions:
        assert set(r) == {"id", "name", "status", "sort_order"}


# --------------------------------------------------------------------------- #
# Ads
# --------------------------------------------------------------------------- #
def test_public_ads_seed_and_click_counter(client):
    resp = client.get("/api/ads", params={"placement": "home_banner"})
    assert resp.status_code == 200
    ads = resp.json()["ads"]
    assert [a["id"] for a in ads] == ["ad-001", "ad-002"]  # ordered by created_at
    ad = ads[0]
    assert set(ad) == {
        "id", "advertiser", "title", "body", "cta_label", "cta_url", "placement", "status",
        "starts_at", "ends_at", "click_count", "created_at", "updated_at",
    }
    assert ad["advertiser"] == "Baobab Mobile"
    assert ad["title"] == "Data that goes the distance"
    assert ad["body"] == "Grab a 5GB data bundle for the ride — from R49. Demo sponsor."
    assert ad["cta_label"] == "See bundles"
    assert ad["cta_url"] == "https://example.com/baobab-mobile"
    assert ad["placement"] == "home_banner" and ad["status"] == "active"
    assert ad["click_count"] == 0
    assert parse_iso(ad["starts_at"]) < utcnow() < parse_iso(ad["ends_at"])
    second = ads[1]
    assert second["advertiser"] == "Sunrise Bakery Polokwane"
    assert second["title"] == "Fresh from 05:00"
    assert second["cta_url"] == "https://example.com/sunrise-bakery"
    assert "Demo sponsor" in second["body"]

    # Click counter (no auth).
    assert client.post("/api/ads/ad-001/click").json() == {"ok": True}
    assert client.post("/api/ads/ad-001/click").json() == {"ok": True}
    assert client.get("/api/ads").json()["ads"][0]["click_count"] == 2
    assert client.get("/api/ads").json()["ads"][1]["click_count"] == 0
    resp = client.post("/api/ads/ad-999/click")
    assert resp.status_code == 404 and error_code(resp) == "AD_NOT_FOUND"
    # Admin sees the click count too.
    admin_ads = client.get("/api/admin/ads", headers=admin_headers(client)).json()["ads"]
    assert {a["id"]: a["click_count"] for a in admin_ads} == {"ad-001": 2, "ad-002": 0}
    # Placement filter that matches nothing → empty list.
    assert client.get("/api/ads", params={"placement": "elsewhere"}).json() == {"ads": []}


def test_public_ads_only_active_and_in_window(client):
    ah = admin_headers(client)
    # Pause ad-002 → hidden from public, still listed for admin.
    assert client.patch("/api/admin/ads/ad-002", headers=ah, json={"status": "paused"}).status_code == 200
    assert [a["id"] for a in client.get("/api/ads").json()["ads"]] == ["ad-001"]
    assert {a["id"] for a in client.get("/api/admin/ads", headers=ah).json()["ads"]} == {"ad-001", "ad-002"}

    # Re-activate but end it in the past → hidden.
    past_start = iso(utcnow() - timedelta(minutes=15))
    past = iso(utcnow() - timedelta(minutes=5))
    future = iso(utcnow() + timedelta(days=2))
    r = client.patch("/api/admin/ads/ad-002", headers=ah, json={"status": "active", "starts_at": past_start, "ends_at": past})
    assert r.status_code == 200, r.text
    assert [a["id"] for a in client.get("/api/ads").json()["ads"]] == ["ad-001"]

    # Start in the future → hidden.
    r = client.patch("/api/admin/ads/ad-002", headers=ah, json={"starts_at": future, "ends_at": iso(utcnow() + timedelta(days=5))})
    assert r.status_code == 200
    assert [a["id"] for a in client.get("/api/ads").json()["ads"]] == ["ad-001"]

    # Back in window → visible again.
    r = client.patch("/api/admin/ads/ad-002", headers=ah, json={"starts_at": past, "ends_at": future})
    assert r.status_code == 200
    assert [a["id"] for a in client.get("/api/ads").json()["ads"]] == ["ad-001", "ad-002"]
    # Ad click on a paused/in-window ad still increments (404 only if the id doesn't exist).
    client.patch("/api/admin/ads/ad-002", headers=ah, json={"status": "paused"})
    assert client.post("/api/ads/ad-002/click").status_code == 200
    assert next(a for a in client.get("/api/admin/ads", headers=ah).json()["ads"] if a["id"] == "ad-002")["click_count"] == 1


# --------------------------------------------------------------------------- #
# Public operator profile
# --------------------------------------------------------------------------- #
def test_operator_profile_polokwane_metro(client):
    resp = client.get("/api/operators/polokwane-metro")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"operator", "stats", "routes", "drivers"}
    op = body["operator"]
    assert op["id"] == "polokwane-metro" and op["name"] == "Polokwane Metro"
    assert op["province"] == "Limpopo" and op["since"] == 2018 and op["rating"] == 4.8
    assert op["status"] == "active" and "access_code" not in op
    stats = body["stats"]
    assert set(stats) == {"routes", "live_buses", "drivers", "passengers_today"}
    assert stats["routes"] == 3
    assert stats["live_buses"] == 5
    assert stats["drivers"] == 5
    assert 180 <= stats["passengers_today"] <= 320

    routes = body["routes"]
    assert [r["id"] for r in routes] == ["lp1", "lp2", "lp3"]
    assert all(r["operator_id"] == "polokwane-metro" for r in routes)
    assert routes[0]["code"] == "LP1" and routes[0]["name"] == "Polokwane – Seshego – Mankweng"
    assert {"origin", "destination", "via", "fare_credits", "live_buses", "next_departure_minutes",
            "crowding", "alert_count", "booking_enabled"} <= set(routes[0])

    drivers = body["drivers"]
    assert [d["id"] for d in drivers] == ["drv-tebogo", "drv-masingita", "drv-thoriso", "drv-rendani", "drv-ntsako"]
    for d in drivers:
        assert set(d) == {"id", "name", "experience_years", "rating", "bio", "languages"}
        assert "access_code" not in d and "status" not in d
        assert 1 <= len(d["languages"]) <= 3 and d["bio"]
    assert drivers[0]["name"] == "Tebogo Mokoena" and drivers[0]["languages"] == ["Sepedi", "English"]


def test_operator_profile_limpopo_coaches_and_unknown(client):
    body = client.get("/api/operators/limpopo-coaches").json()
    assert body["operator"]["kind"] == "long_distance"
    stats = body["stats"]
    assert stats == {"routes": 3, "live_buses": 3, "drivers": 3, "passengers_today": 87}
    assert [r["id"] for r in body["routes"]] == ["lc1", "lc2", "lc3"]
    assert all(r["booking_enabled"] is False for r in body["routes"])
    assert [d["id"] for d in body["drivers"]] == ["drv-kgaugelo", "drv-mpho", "drv-tshilidzi"]
    assert body["drivers"][0]["languages"] == ["Sepedi", "English", "Afrikaans"]

    for bad in ("nope", "jozi-metro", "highveld-coaches"):
        resp = client.get(f"/api/operators/{bad}")
        assert resp.status_code == 404, bad
        assert error_code(resp) == "OPERATOR_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Rider reports (public create)
# --------------------------------------------------------------------------- #
def test_create_report_from_trip_snapshot(client):
    resp = _report(client, device="rep-trip", trip_id="t-lp1-01")
    assert resp.status_code == 201, resp.text
    report = resp.json()["report"]
    assert set(report) == {
        "id", "reference", "category", "message", "status", "created_at", "resolved_at",
        "resolution_note", "operator_id", "operator_name", "driver_id", "driver_name",
        "trip_id", "bus_label", "route_id", "route_code", "route_name",
    }
    assert report["id"].startswith("report-")
    assert REPORT_REFERENCE_RE.match(report["reference"])
    assert report["category"] == "reckless_driving"
    assert report["message"] == "The bus ran a red light near Seshego Circle and sped off."
    assert report["status"] == "open"
    assert report["created_at"].endswith("Z")
    assert report["resolved_at"] is None and report["resolution_note"] is None
    assert report["operator_id"] == "polokwane-metro" and report["operator_name"] == "Polokwane Metro"
    assert report["driver_id"] == "drv-tebogo" and report["driver_name"] == "Tebogo Mokoena"
    assert report["trip_id"] == "t-lp1-01" and report["bus_label"] == "Bus 101"
    assert report["route_id"] == "lp1" and report["route_code"] == "LP1"
    assert report["route_name"] == "Polokwane – Seshego – Mankweng"
    assert "rep-trip" not in resp.text and "reporter" not in resp.text and "device" not in resp.text

    # Visible to the operator (and admin) with no device id leaked.
    oh = operator_headers(client)
    op_reports = client.get("/api/operator/reports", headers=oh).json()["reports"]
    assert op_reports[0]["reference"] == report["reference"]
    assert "reporter_device_id" not in op_reports[0] and "rep-trip" not in str(op_reports)
    admin_reports = client.get("/api/admin/reports", headers=admin_headers(client)).json()["reports"]
    assert admin_reports[0]["reference"] == report["reference"]
    assert "rep-trip" not in str(admin_reports)
    # Stored internally only for rate limiting.
    assert report["reference"] in [r["reference"] for r in op_reports]


def test_report_trip_id_takes_precedence_and_driver_operator_targets(client):
    # trip_id wins over client-sent driver_id / operator_id.
    resp = _report(client, device="rep-prec", trip_id="t-lp2-01", driver_id="drv-tebogo",
                   operator_id="limpopo-coaches")
    assert resp.status_code == 201, resp.text
    r = resp.json()["report"]
    assert r["trip_id"] == "t-lp2-01" and r["driver_id"] == "drv-thoriso"
    assert r["driver_name"] == "Thoriso Baloyi"
    assert r["operator_id"] == "polokwane-metro" and r["route_id"] == "lp2"

    # driver_id only → derive operator; trip/route/bus null.
    resp = _report(client, device="rep-driver", trip_id=None, driver_id="drv-kgaugelo", category="rude_behaviour",
                   message="The driver was rude when I asked about my luggage.")
    assert resp.status_code == 201, resp.text
    r = resp.json()["report"]
    assert r["driver_id"] == "drv-kgaugelo" and r["driver_name"] == "Kgaugelo Mphahlele"
    assert r["operator_id"] == "limpopo-coaches" and r["operator_name"] == "Limpopo Coaches"
    assert r["trip_id"] is None and r["route_id"] is None and r["bus_label"] is None

    # operator_id only → operator-level report.
    resp = _report(client, device="rep-op", trip_id=None, operator_id="limpopo-coaches", category="other",
                   message="The coach bay at Polokwane CBD was hard to find.")
    assert resp.status_code == 201, resp.text
    r = resp.json()["report"]
    assert r["operator_id"] == "limpopo-coaches"
    assert r["driver_id"] is None and r["driver_name"] is None
    assert r["trip_id"] is None and r["route_id"] is None and r["bus_label"] is None
    # LC operator sees both LC reports newest first.
    lc_reports = client.get("/api/operator/reports", headers=operator_headers(client, "LC-9T2M8V")).json()["reports"]
    refs = [x["reference"] for x in lc_reports]
    assert refs[:2] == [r["reference"], op_reports_reference(client, "rude_behaviour")]

    # Unknown targets → 404 TARGET_NOT_FOUND.
    for bad in ({"trip_id": "t-nope"}, {"trip_id": None, "driver_id": "drv-nope"},
                {"trip_id": None, "operator_id": "nope"}):
        resp = _report(client, device="rep-bad-target", **bad)
        assert resp.status_code == 404, (bad, resp.text)
        assert error_code(resp) == "TARGET_NOT_FOUND"
    # No target at all → 400 VALIDATION; non-string ids → 400.
    resp = _report(client, device="rep-none", trip_id=None, driver_id=None, operator_id=None)
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"
    for bad in ({"trip_id": 5}, {"trip_id": None, "driver_id": ["x"]}, {"trip_id": None, "operator_id": 7}):
        resp = _report(client, device="rep-bad-id", **bad)
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"


def op_reports_reference(client, category):
    reports = client.get("/api/operator/reports", headers=operator_headers(client, "LC-9T2M8V")).json()["reports"]
    return next(r["reference"] for r in reports if r["category"] == category)


def test_report_validation(client):
    good = {"category": "unsafe_vehicle", "message": "The back door would not close properly on the way to town.", "trip_id": "t-lp1-02"}
    for bad in (
        {"category": "speeding"}, {"category": None}, {"category": "OTHER"},
        {"message": "too short"}, {"message": "x" * 501}, {"message": 42}, {"message": None},
        {"trip_id": None, "driver_id": None, "operator_id": None},
    ):
        resp = _report(client, device="rep-val", **{**good, **bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    # All five categories are accepted; 10 and 500 char messages are accepted.
    for category in ("reckless_driving", "rude_behaviour", "unsafe_vehicle", "missed_stop", "other"):
        r = _report(client, device="rep-cat", **{**good, "category": category})
        assert r.status_code == 201, (category, r.text)
    assert _report(client, device="rep-len", **{**good, "message": "1234567890"[:10] + "x" * 0}).status_code == 201
    assert _report(client, device="rep-len2", **{**good, "message": "y" * 500}).status_code == 201

    # pass_reference: valid pass reference is accepted; unknown / non-string is 400.
    assert _report(client, device="rep-pass", pass_reference="TH-SEED01").status_code == 201
    # A reference created at runtime also works.
    from helpers import buy, wallet

    wallet(client, "rep-buyer", set_pin=True)
    new_pass = buy(client, "rep-buyer", passengers=1).json()["pass"]
    assert _report(client, device="rep-pass2", pass_reference=new_pass["reference"]).status_code == 201
    for bad_ref in ("TH-NOPE00", "nope", 5):
        resp = _report(client, device="rep-pass-bad", pass_reference=bad_ref)
        assert resp.status_code == 400, (bad_ref, resp.text)
        assert error_code(resp) == "VALIDATION"
    # pass_reference still requires a target.
    resp = _report(client, device="rep-pass-notarget", trip_id=None, pass_reference="TH-SEED01")
    assert resp.status_code == 400 and error_code(resp) == "VALIDATION"


def test_report_rate_limit_five_per_device_per_rolling_hour(client, db_path):
    for i in range(5):
        resp = _report(client, device="rate-device", message=f"Report number {i + 1} about the bus ride today.")
        assert resp.status_code == 201, (i, resp.text)
    resp = _report(client, device="rate-device", message="The sixth report in one hour should be blocked.")
    assert resp.status_code == 429, resp.text
    assert error_code(resp) == "TOO_MANY_REPORTS"
    # Other devices are unaffected.
    assert _report(client, device="other-rate-device").status_code == 201
    # Missing X-Device-Id header: allowed, no per-device limit.
    for i in range(7):
        assert _report(client, device=None, message=f"Anonymous report {i + 1} with no device header.").status_code == 201

    # Rolling hour: once the earlier reports are >60 min old, the device may report again.
    old = iso(utcnow() - timedelta(minutes=61))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE reports SET created_at = ? WHERE reporter_device_id = 'rate-device'", (old,))
    conn.commit()
    conn.close()
    assert _report(client, device="rate-device", message="A new report one hour later is fine.").status_code == 201
    # The stored device id is never exposed in API responses.
    all_admin = client.get("/api/admin/reports", headers=admin_headers(client)).json()["reports"]
    assert "rate-device" not in str(all_admin)
    for r in all_admin:
        assert "reporter_device_id" not in r


def test_report_on_hidden_operator_still_accepted_by_trip(client):
    ah = admin_headers(client)
    assert client.post("/api/admin/operators/polokwane-metro/suspend", headers=ah).status_code == 200
    resp = _report(client, device="rep-hidden", trip_id="t-lp1-01", category="missed_stop",
                   message="The bus drove past my stop while I was waving with my pass.")
    assert resp.status_code == 201, resp.text
    r = resp.json()["report"]
    assert r["operator_id"] == "polokwane-metro" and r["driver_id"] == "drv-tebogo"
    assert r["trip_id"] == "t-lp1-01" and r["route_code"] == "LP1"
    # Admin still sees it and can resolve it.
    reports = client.get("/api/admin/reports", headers=ah).json()["reports"]
    assert reports[0]["reference"] == r["reference"]
    # Reporter device never appears.
    assert "rep-hidden" not in str(reports)


# --------------------------------------------------------------------------- #
# Visibility: suspended operator / non-live region
# --------------------------------------------------------------------------- #
def test_suspending_operator_hides_it_from_every_public_endpoint(client):
    ah = admin_headers(client)
    assert client.post("/api/admin/operators/polokwane-metro/suspend", headers=ah).status_code == 200

    assert [o["id"] for o in client.get("/api/operators").json()["operators"]] == ["limpopo-coaches"]
    assert [r["id"] for r in client.get("/api/routes").json()["routes"]] == ["lc1", "lc2", "lc3"]
    assert client.get("/api/routes", params={"operator_id": "polokwane-metro"}).json() == {"routes": []}
    resp = client.get("/api/routes/lp1")
    assert resp.status_code == 404 and error_code(resp) == "ROUTE_NOT_FOUND"
    resp = client.get("/api/operators/polokwane-metro")
    assert resp.status_code == 404 and error_code(resp) == "OPERATOR_NOT_FOUND"

    live = client.get("/api/live").json()
    assert sorted(t["trip_id"] for t in live["trips"]) == ["t-lc1-01", "t-lc2-01", "t-lc3-01"]
    assert all(t["operator_id"] == "limpopo-coaches" for t in live["trips"])
    assert [a["id"] for a in live["alerts"]] == ["alert-002"]

    assert [a["id"] for a in client.get("/api/alerts").json()["alerts"]] == ["alert-002"]
    assert client.get("/api/alerts", params={"operator_id": "polokwane-metro"}).json() == {"alerts": []}
    assert client.get("/api/alerts", params={"route_id": "lp1"}).json() == {"alerts": []}
    # Limpopo Coaches still works.
    assert len(client.get("/api/routes/lc1").json()["stops"]) == 5
    assert client.get("/api/operators/limpopo-coaches").status_code == 200
    # Ads/regions are platform-level and unaffected.
    assert len(client.get("/api/ads").json()["ads"]) == 2
    assert len(client.get("/api/regions").json()["regions"]) == 9

    # Reactivate → everything is back.
    assert client.post("/api/admin/operators/polokwane-metro/activate", headers=ah).status_code == 200
    assert [o["id"] for o in client.get("/api/operators").json()["operators"]] == ["polokwane-metro", "limpopo-coaches"]
    assert len(live_by_trip(client)) == 8
    assert client.get("/api/routes/lp1").status_code == 200


def test_non_live_region_hides_operators_and_blocks_passes(client):
    ah = admin_headers(client)
    # Operator can still sign in while the region is coming soon (not suspended).
    oh = operator_headers(client, "PM-7K4Q2X")

    resp = client.patch("/api/admin/regions/limpopo", headers=ah, json={"status": "coming_soon"})
    assert resp.status_code == 200
    assert resp.json()["region"] == {"id": "limpopo", "name": "Limpopo", "status": "coming_soon", "sort_order": 1}

    assert client.get("/api/regions").json()["regions"][0]["status"] == "coming_soon"
    assert client.get("/api/operators").json() == {"operators": []}
    assert client.get("/api/routes").json() == {"routes": []}
    assert client.get("/api/routes/lp1").status_code == 404
    assert client.get("/api/operators/polokwane-metro").status_code == 404
    live = client.get("/api/live").json()
    assert live["trips"] == [] and live["alerts"] == []
    assert client.get("/api/alerts").json() == {"alerts": []}

    # Booking is blocked for passengers; operator dashboard still works for the company.
    device = "region-device"
    quote = client.post("/api/passes/quote", headers=h(device), json={
        "trip_id": "t-lp1-01", "boarding_stop_id": "flora-park",
        "alighting_stop_id": "mankweng-hospital", "passengers": 1,
    })
    assert quote.status_code == 409 and error_code(quote) == "OPERATOR_UNAVAILABLE"
    assert client.get("/api/operator/overview", headers=oh).status_code == 200
    assert client.get("/api/driver/trips", headers=driver_headers(client, "t-lp1-01")).status_code == 200

    # Back live → public data returns.
    assert client.patch("/api/admin/regions/limpopo", headers=ah, json={"status": "live"}).status_code == 200
    assert len(client.get("/api/operators").json()["operators"]) == 2
    assert len(live_by_trip(client)) == 8
