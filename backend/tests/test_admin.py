"""Admin console (platform owner): overview, operator onboarding + starter-network cloning,
suspend/activate/rotate, ads CRUD, regions and reports."""
from __future__ import annotations

import re
import sqlite3
from datetime import timedelta

from app.core import SAST, iso, parse_iso, utcnow
from helpers import (
    LC_CODE,
    PM_CODE,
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

CURRENT_YEAR = utcnow().astimezone(SAST).year


def _admin_op(**overrides):
    body = {
        "name": "Kalahari Coaches",
        "tagline": "Comfort on every road",
        "kind": "long_distance",
        "province": "Gauteng",
        "operating_area": "Gauteng & North West",
        "color": "#7C3AED",
        "description": "A fictional demo operator joining through the Admin console.",
        "since": 2024,
        "rating": 4.6,
        "starter_network": None,
    }
    body.update(overrides)
    return body


def _summary(client, operator_id):
    ops = client.get("/api/admin/operators", headers=admin_headers(client)).json()["operators"]
    return next(o for o in ops if o["id"] == operator_id)


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
def test_admin_overview_seed(client):
    ah = admin_headers(client)
    resp = client.get("/api/admin/overview", headers=ah)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == {
        "generated_at", "kpis", "operators", "regions", "ads", "recent_reports", "active_alerts",
    }
    assert body["generated_at"].endswith("Z")
    k = body["kpis"]
    assert set(k) == {
        "operators_total", "operators_active", "routes", "buses", "active_trips",
        "passengers_today", "passes_sold_today", "credits_redeemed_today", "open_reports",
        "active_alerts", "active_ads", "live_regions",
    }
    assert k["operators_total"] == 2 and k["operators_active"] == 2
    assert k["routes"] == 6 and k["buses"] == 8 and k["active_trips"] == 8
    assert 370 <= k["passengers_today"] <= 400
    assert k["passes_sold_today"] == 22
    assert k["credits_redeemed_today"] == 8919  # 319 PM + 8600 LC
    assert k["open_reports"] == 2
    assert k["active_ads"] == 2
    assert k["live_regions"] == 1
    assert all(isinstance(v, int) for v in k.values())

    # Operators: active first, then name → Limpopo Coaches, Polokwane Metro.
    assert [o["id"] for o in body["operators"]] == ["limpopo-coaches", "polokwane-metro"]
    pm = next(o for o in body["operators"] if o["id"] == "polokwane-metro")
    lc = next(o for o in body["operators"] if o["id"] == "limpopo-coaches")
    assert pm["access_code"] == PM_CODE and lc["access_code"] == LC_CODE
    assert pm["routes_count"] == 3 and pm["buses_count"] == 5 and pm["drivers_count"] == 5
    assert pm["passes_sold_today"] == 12 and pm["credits_redeemed_today"] == 319
    assert pm["open_reports"] == 1 and pm["active_alerts"] == 2 and pm["live"] is True
    assert pm["status"] == "active" and pm["province"] == "Limpopo"
    assert lc["routes_count"] == 3 and lc["buses_count"] == 3 and lc["drivers_count"] == 3
    assert lc["passengers_today"] == 87 and lc["passes_sold_today"] == 10
    assert lc["credits_redeemed_today"] == 8600 and lc["open_reports"] == 1
    assert lc["active_alerts"] == 1 and lc["live"] is True
    assert 180 <= pm["passengers_today"] <= 320
    assert pm["passengers_today"] + lc["passengers_today"] == k["passengers_today"]

    assert [r["id"] for r in body["regions"]] == [
        "limpopo", "gauteng", "western-cape", "kwazulu-natal", "eastern-cape",
        "free-state", "mpumalanga", "north-west", "northern-cape",
    ]
    assert [a["id"] for a in body["ads"]] == ["ad-002", "ad-001"]  # newest first
    assert [r["reference"] for r in body["recent_reports"]] == ["RPT-SEED01", "RPT-SEED03", "RPT-SEED02"]
    assert all("reporter_device_id" not in r for r in body["recent_reports"])
    assert [a["id"] for a in body["active_alerts"]] == ["alert-001", "alert-002", "alert-003"]

    listed = client.get("/api/admin/operators", headers=ah).json()["operators"]
    assert listed == body["operators"]


def test_admin_overview_tracks_sales_reports_ads_and_suspension(client):
    ah = admin_headers(client)
    before = client.get("/api/admin/overview", headers=ah).json()["kpis"]
    device = "admin-flow"
    wallet(client, device, set_pin=True)
    buy(client, device, passengers=2)
    after_buy = client.get("/api/admin/overview", headers=ah).json()["kpis"]
    assert after_buy["passes_sold_today"] == before["passes_sold_today"] + 1
    assert after_buy["credits_redeemed_today"] == before["credits_redeemed_today"] + 30

    # New rider report → open_reports +1 and it appears in recent_reports (newest first).
    r = client.post("/api/reports", headers=h("report-device"), json={
        "category": "missed_stop", "message": "The bus did not stop at Flora Park even though I waved.", "trip_id": "t-lp1-01",
    })
    assert r.status_code == 201
    new_ref = r.json()["report"]["reference"]
    after_report = client.get("/api/admin/overview", headers=ah).json()
    assert after_report["kpis"]["open_reports"] == before["open_reports"] + 1
    assert after_report["recent_reports"][0]["reference"] == new_ref
    assert "report-device" not in str(after_report["recent_reports"])

    # Suspend PM → operators_active -1; live flag false; active alerts exclude PM; totals still count it.
    assert client.post("/api/admin/operators/polokwane-metro/suspend", headers=ah).status_code == 200
    after_suspend = client.get("/api/admin/overview", headers=ah).json()
    ks = after_suspend["kpis"]
    assert ks["operators_active"] == 1 and ks["operators_total"] == 2
    assert ks["active_alerts"] == 1  # only alert-002 (Limpopo Coaches)
    assert all(a["operator_id"] == "limpopo-coaches" for a in after_suspend["active_alerts"])
    assert [o["id"] for o in after_suspend["operators"]] == ["limpopo-coaches", "polokwane-metro"]
    pm = next(o for o in after_suspend["operators"] if o["id"] == "polokwane-metro")
    assert pm["status"] == "suspended" and pm["live"] is False
    assert pm["routes_count"] == 3 and pm["buses_count"] == 5  # still counted in platform inventory
    assert ks["routes"] == 6 and ks["buses"] == 8 and ks["active_trips"] == 8


# --------------------------------------------------------------------------- #
# Onboard operators (scratch + starter networks)
# --------------------------------------------------------------------------- #
def test_create_operator_scratch_coming_soon_then_live(client):
    ah = admin_headers(client)
    resp = client.post("/api/admin/operators", headers=ah, json=_admin_op())
    assert resp.status_code == 201, resp.text
    op = resp.json()["operator"]
    assert op["id"] == "kalahari-coaches"
    assert op["name"] == "Kalahari Coaches" and op["short_name"] == "Kalahari Coaches"
    assert op["tagline"] == "Comfort on every road" and op["kind"] == "long_distance"
    assert op["province"] == "Gauteng" and op["operating_area"] == "Gauteng & North West"
    assert op["color"] == "#7C3AED" and op["since"] == 2024 and op["rating"] == 4.6
    assert op["status"] == "active"
    assert re.fullmatch(r"KC-[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}", op["access_code"])
    assert op["live"] is False  # Gauteng is coming_soon
    assert op["routes_count"] == 0 and op["buses_count"] == 0 and op["drivers_count"] == 0
    assert op["passengers_today"] == 0 and op["passes_sold_today"] == 0
    assert op["credits_redeemed_today"] == 0 and op["open_reports"] == 0 and op["active_alerts"] == 0
    code = op["access_code"]

    # Hidden from passengers while the province is coming soon; present for admin.
    assert [o["id"] for o in client.get("/api/operators").json()["operators"]] == ["polokwane-metro", "limpopo-coaches"]
    assert client.get("/api/operators/kalahari-coaches").status_code == 404
    overview = client.get("/api/admin/overview", headers=ah).json()
    assert overview["kpis"]["operators_total"] == 3 and overview["kpis"]["operators_active"] == 3
    assert overview["kpis"]["live_regions"] == 1

    # New operator can sign in and sees an empty but working dashboard.
    login = client.post("/api/operator/login", json={"code": code})
    assert login.status_code == 200, login.text
    assert login.json()["operator"]["id"] == "kalahari-coaches"
    oh = bearer(login.json()["token"])
    dash = client.get("/api/operator/overview", headers=oh).json()
    assert dash["operator"]["id"] == "kalahari-coaches"
    assert dash["kpis"] == {
        "active_buses": 0, "total_buses": 0, "passengers_today": 0, "passes_sold_today": 0,
        "credits_redeemed_today": 0, "topups_today_credits": 0, "active_alerts": 0,
        "on_time_percent": 90,
    }
    assert dash["routes"] == [] and dash["fleet"] == [] and dash["alerts"] == []
    assert len(dash["hourly_boardings"]) == 18 and all(x["boardings"] == 0 for x in dash["hourly_boardings"])
    assert dash["recent_activity"] == []
    assert client.get("/api/operator/drivers", headers=oh).json() == {"drivers": []}
    assert client.get("/api/operator/reports", headers=oh).json() == {"reports": []}

    # Switch Gauteng live → operator appears to passengers (empty network).
    resp = client.patch("/api/admin/regions/gauteng", headers=ah, json={"status": "live"})
    assert resp.status_code == 200
    assert [o["id"] for o in client.get("/api/operators").json()["operators"]] == [
        "polokwane-metro", "limpopo-coaches", "kalahari-coaches",
    ]
    profile = client.get("/api/operators/kalahari-coaches").json()
    assert profile["operator"]["id"] == "kalahari-coaches"
    assert profile["stats"] == {"routes": 0, "live_buses": 0, "drivers": 0, "passengers_today": 0}
    assert profile["routes"] == [] and profile["drivers"] == []
    admin_overview = client.get("/api/admin/overview", headers=ah).json()
    assert admin_overview["kpis"]["live_regions"] == 2
    assert next(o for o in admin_overview["operators"] if o["id"] == "kalahari-coaches")["live"] is True
    assert next(o for o in admin_overview["operators"] if o["id"] == "kalahari-coaches")["status"] == "active"
    # Public routes unaffected (new operator has none).
    assert [r["id"] for r in client.get("/api/routes").json()["routes"]] == ["lp1", "lp2", "lp3", "lc1", "lc2", "lc3"]
    # The new empty operator shows up in the admin operator list, without breaking sorting.
    ops = client.get("/api/admin/operators", headers=ah).json()["operators"]
    assert [o["id"] for o in ops] == ["kalahari-coaches", "limpopo-coaches", "polokwane-metro"]


def test_create_operator_defaults_and_slug_clash(client):
    ah = admin_headers(client)
    # Second "Kalahari Coaches" → slug suffix -2; defaults: color emerald, since current year, rating 4.8.
    body = _admin_op(province="Limpopo", kind="local", starter_network=None)
    for key in ("color", "since", "rating"):
        body.pop(key)
    resp = client.post("/api/admin/operators", headers=ah, json=body)
    assert resp.status_code == 201, resp.text
    op = resp.json()["operator"]
    assert op["id"] == "kalahari-coaches"
    resp2 = client.post("/api/admin/operators", headers=ah, json=body)
    assert resp2.status_code == 201, resp2.text
    second = resp2.json()["operator"]
    assert second["id"] == "kalahari-coaches-2"
    assert second["color"] == "#0E6B4F"
    assert second["since"] == CURRENT_YEAR
    assert second["rating"] == 4.8
    assert second["access_code"] != op["access_code"]
    assert second["province"] == "Limpopo" and second["live"] is True
    # Lowercase province name is accepted and canonicalised.
    third = client.post("/api/admin/operators", headers=ah, json=_admin_op(name="Vhembe Transit", province="  limpopo ", starter_network=None))
    assert third.status_code == 201
    assert third.json()["operator"]["province"] == "Limpopo"
    assert third.json()["operator"]["id"] == "vhembe-transit"


def test_create_operator_validation(client):
    ah = admin_headers(client)
    good = _admin_op()
    bad_cases = [
        {"name": "A"}, {"name": "x" * 61}, {"name": None}, {"name": 5},
        {"tagline": "x"}, {"tagline": "x" * 81},
        {"kind": "mixed"}, {"kind": None},
        {"province": "Atlantis"}, {"province": ""}, {"province": None},
        {"operating_area": "x"}, {"operating_area": "x" * 61},
        {"color": "red"}, {"color": "#12345"}, {"color": "#12345G"}, {"color": 5},
        {"description": "too short"}, {"description": "d" * 301},
        {"since": 1989}, {"since": CURRENT_YEAR + 1}, {"since": 2024.5}, {"since": "2024"},
        {"rating": -0.1}, {"rating": 5.1}, {"rating": "4.5"}, {"rating": True},
        {"starter_network": "nope"}, {"starter_network": 5},
    ]
    for bad in bad_cases:
        resp = client.post("/api/admin/operators", headers=ah, json={**good, **bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    # Nothing was created by the invalid attempts.
    ops = client.get("/api/admin/operators", headers=ah).json()["operators"]
    assert len(ops) == 2

    # Boundaries: valid custom colour lowercase gets normalised; rating 0 and 5 allowed.
    resp = client.post("/api/admin/operators", headers=ah, json=_admin_op(name="Boundary Co", color="#abcdef", rating=5, since=1990, province="Limpopo"))
    assert resp.status_code == 201, resp.text
    op = resp.json()["operator"]
    assert op["color"] == "#ABCDEF" and op["rating"] == 5.0 and op["since"] == 1990
    resp = client.post("/api/admin/operators", headers=ah, json=_admin_op(name="Zero Rating Co", rating=0, starter_network=None))
    assert resp.status_code == 201 and resp.json()["operator"]["rating"] == 0.0


def test_create_operator_with_polokwane_metro_starter_network(client):
    ah = admin_headers(client)
    resp = client.post("/api/admin/operators", headers=ah, json=_admin_op(
        name="Waterberg Bus Co", tagline="Your Waterberg ride", kind="local",
        province="Limpopo", operating_area="Waterberg", color="#7C3AED",
        description="A fictional Waterberg operator cloned from the Polokwane Metro starter network.",
        starter_network="polokwane-metro",
    ))
    assert resp.status_code == 201, resp.text
    op = resp.json()["operator"]
    slug = op["id"]
    assert slug == "waterberg-bus-co"
    assert op["live"] is True and op["status"] == "active"
    # The Polokwane Metro starter copies all 5 local buses/drivers across its 3 routes.
    assert op["routes_count"] == 3 and op["buses_count"] == 5 and op["drivers_count"] == 5
    assert op["passengers_today"] == 0 and op["passes_sold_today"] == 0 and op["credits_redeemed_today"] == 0
    assert op["open_reports"] == 0 and op["active_alerts"] == 0

    # Cloned routes: new ids/codes; colour replaced only where template colour == template operator colour.
    oh = bearer(client.post("/api/operator/login", json={"code": op["access_code"]}).json()["token"])
    dash = client.get("/api/operator/overview", headers=oh).json()
    assert dash["kpis"]["on_time_percent"] == 92  # cloned from template operator
    routes = dash["routes"]
    assert [r["route_id"] for r in routes] == [f"{slug}-r1", f"{slug}-r2", f"{slug}-r3"]
    assert [r["route_code"] for r in routes] == ["WA1", "WA2", "WA3"]
    assert [r["route_name"] for r in routes] == [
        "Polokwane – Seshego – Mankweng", "Polokwane – Bendor – Mall of the North",
        "Polokwane – Chuniespoort – Lebowakgomo",
    ]
    assert [r["color"] for r in routes] == ["#7C3AED", "#B45309", "#2F6FA8"]
    assert [r["live_buses"] for r in routes] == [2, 2, 1]
    assert [r["passengers_today"] for r in routes] == [0, 0, 0]
    assert [r["credits_today"] for r in routes] == [0, 0, 0]
    assert [r["on_time_percent"] for r in routes] == [89, 93, 94]

    public_routes = {r["id"]: r for r in client.get("/api/routes").json()["routes"]}
    for i, template_id in enumerate(("lp1", "lp2", "lp3"), start=1):
        clone = public_routes[f"{slug}-r{i}"]
        template = public_routes[template_id]
        assert clone["code"] == f"WA{i}"
        assert clone["operator_id"] == slug and clone["operator_name"] == "Waterberg Bus Co"
        assert clone["kind"] == "local" and clone["booking_enabled"] is True
        assert clone["fare_credits"] == template["fare_credits"]
        assert clone["frequency_minutes"] == template["frequency_minutes"]
        assert clone["operates"] == template["operates"]
        assert clone["duration_minutes"] == template["duration_minutes"]
        assert clone["origin"] == template["origin"] and clone["destination"] == template["destination"]
        assert clone["via"] == template["via"]
        assert clone["next_departure_minutes"] is not None and clone["crowding"] == "seats"
        detail = client.get(f"/api/routes/{slug}-r{i}").json()
        tdetail = client.get(f"/api/routes/{template_id}").json()
        assert [s["stop_id"] for s in detail["stops"]] == [s["stop_id"] for s in tdetail["stops"]]
        assert detail["path"] == tdetail["path"]
        expected_trip_ids = {
            1: [f"{slug}-t1", f"{slug}-t2"],
            2: [f"{slug}-t3", f"{slug}-t4"],
            3: [f"{slug}-t5"],
        }[i]
        assert [t["trip_id"] for t in detail["live_trips"]] == expected_trip_ids

    # Cloned trips: running from now at progress 0, crowding seats, no walk-ups or passes.
    live = live_by_trip(client)
    clone_driver_names = ["Tebogo Mokoena", "Masingita Mabasa", "Thoriso Baloyi", "Rendani Munyai", "Ntsako Chauke"]
    clone_route_codes = ["WA1", "WA1", "WA2", "WA2", "WA3"]
    for i in (1, 2, 3, 4, 5):
        t = live[f"{slug}-t{i}"]
        assert t["status"] == "running" and t["progress"] < 0.02
        assert t["crowding"] == "seats" and t["onboard"] == 0 and t["occupancy_percent"] == 0
        assert t["operator"]["id"] == slug and t["operator"]["name"] == "Waterberg Bus Co"
        assert t["operator"]["color"] == "#7C3AED"
        assert t["driver"]["id"] == f"{slug}-drv{i}"
        assert t["driver"]["name"] == clone_driver_names[i - 1]
        assert t["driver"]["experience_years"] > 0 and t["driver"]["languages"]
        assert t["bus_label"] == f"Bus {200 + i}"
        assert t["registration"] == f"DEMO 0{i} L"
        assert t["route_code"] == clone_route_codes[i - 1] and t["route_color"] in ("#7C3AED", "#B45309", "#2F6FA8")
    live_trip1 = live[f"{slug}-t1"]
    assert live_trip1["bus_label"] == "Bus 201" and live_trip1["registration"] == "DEMO 01 L"
    assert live_trip1["driver"]["name"] == "Tebogo Mokoena"
    # Operator profile: cloned drivers + empty-network stats (no passengers).
    profile = client.get(f"/api/operators/{slug}").json()
    assert profile["stats"] == {"routes": 3, "live_buses": 5, "drivers": 5, "passengers_today": 0}
    assert [d["name"] for d in profile["drivers"]] == clone_driver_names
    assert [r["code"] for r in profile["routes"]] == ["WA1", "WA2", "WA3"]

    # Cloned drivers have fresh codes and can sign in; each sees one cloned trip.
    admin_drivers = client.get("/api/operator/drivers", headers=oh).json()["drivers"]
    assert [d["id"] for d in admin_drivers] == [f"{slug}-drv{i}" for i in (1, 2, 3, 4, 5)]
    seed_codes = {"412806", "430917", "508221", "527640", "614308"}
    for i, d in enumerate(admin_drivers, start=1):
        assert d["operator_id"] == slug and d["status"] == "active"
        assert d["access_code"].isdigit() and len(d["access_code"]) == 6
        assert d["access_code"] not in seed_codes
        assert d["trip"]["trip_id"] == f"{slug}-t{i}"
        assert d["trip"]["route_code"] == clone_route_codes[i - 1]
        login = client.post("/api/driver/login", json={"code": d["access_code"]})
        assert login.status_code == 200, login.text
        dh = bearer(login.json()["token"])
        trips = client.get("/api/driver/trips", headers=dh).json()["trips"]
        assert [t["trip_id"] for t in trips] == [f"{slug}-t{i}"]
        manifest = client.get(f"/api/driver/trips/{slug}-t{i}/manifest", headers=dh).json()
        assert manifest["passes"] == []
        assert manifest["walkups"] == {"boardings": 0, "alightings": 0}
        assert manifest["summary"]["onboard"] == 0 and manifest["summary"]["expected_boardings"] == 0
        assert manifest["alerts"] == []
        assert manifest["trip"]["operator"]["id"] == slug

    # No analytics/alerts/passes/reports were copied to the new operator.
    dash2 = client.get("/api/operator/overview", headers=oh).json()
    assert dash2["kpis"]["passengers_today"] == 0 and dash2["kpis"]["active_alerts"] == 0
    assert all(x["boardings"] == 0 for x in dash2["hourly_boardings"])
    assert dash2["recent_activity"] == []
    assert client.get("/api/operator/reports", headers=oh).json() == {"reports": []}
    # Template (Polokwane Metro) data is untouched.
    pm = _summary(client, "polokwane-metro")
    assert pm["routes_count"] == 3 and pm["buses_count"] == 5 and pm["drivers_count"] == 5
    assert pm["passes_sold_today"] == 12 and pm["credits_redeemed_today"] == 319
    pm_dash = client.get("/api/operator/overview", headers=operator_headers(client, PM_CODE)).json()
    assert len(pm_dash["fleet"]) == 5 and len(pm_dash["routes"]) == 3

    # Admin overview totals include the clone: 9 routes, 13 buses, 13 active trips (8 seed + 5 cloned).
    overview = client.get("/api/admin/overview", headers=ah).json()
    assert overview["kpis"]["operators_total"] == 3 and overview["kpis"]["operators_active"] == 3
    assert overview["kpis"]["routes"] == 9 and overview["kpis"]["buses"] == 13
    assert overview["kpis"]["active_trips"] == 13
    assert overview["kpis"]["passes_sold_today"] == 22  # clone contributed none
    assert overview["kpis"]["credits_redeemed_today"] == 8919
    assert len(overview["active_alerts"]) == 3  # clone contributed none


def test_create_operator_with_limpopo_coaches_starter_network(client):
    ah = admin_headers(client)
    resp = client.post("/api/admin/operators", headers=ah, json=_admin_op(
        name="Mapungubwe Coaches", tagline="Heritage routes north", kind="long_distance",
        province="Limpopo", operating_area="Limpopo & Gauteng", color="#7C3AED",
        description="A fictional long-distance operator cloned from the Limpopo Coaches starter network.",
        starter_network="limpopo-coaches",
    ))
    assert resp.status_code == 201, resp.text
    op = resp.json()["operator"]
    slug = op["id"]
    assert slug == "mapungubwe-coaches"
    assert op["routes_count"] == 3 and op["buses_count"] == 3 and op["drivers_count"] == 3
    assert op["live"] is True

    oh = bearer(client.post("/api/operator/login", json={"code": op["access_code"]}).json()["token"])
    dash = client.get("/api/operator/overview", headers=oh).json()
    routes = dash["routes"]
    assert [r["route_code"] for r in routes] == ["MA1", "MA2", "MA3"]
    assert [r["kind"] for r in routes] == ["long_distance"] * 3
    assert [r["color"] for r in routes] == ["#7C3AED", "#B0463C", "#0F766E"]
    assert [r["live_buses"] for r in routes] == [1, 1, 1]
    assert dash["kpis"]["on_time_percent"] == 88  # cloned from Limpopo Coaches

    live = live_by_trip(client)
    for i, template in enumerate(("lc1", "lc2", "lc3"), start=1):
        t = live[f"{slug}-t{i}"]
        assert t["status"] == "running" and t["operator"]["id"] == slug
        assert t["operator"]["kind"] == "long_distance"
        assert t["route_code"] == f"MA{i}"
        assert t["bus_label"] == f"Bus {200 + i}" and t["registration"] == f"DEMO 0{i} L"
        assert t["driver"]["name"] in ("Kgaugelo Mphahlele", "Mpho Ramovha", "Tshilidzi Mudau")
        clone_route = client.get(f"/api/routes/{slug}-r{i}").json()
        template_route = client.get(f"/api/routes/{template}").json()
        assert clone_route["booking_enabled"] is False
        assert clone_route["booking_note"].startswith("Seat reservations open in Phase 2")
        assert clone_route["fare_credits"] == template_route["fare_credits"]
        assert clone_route["duration_minutes"] == template_route["duration_minutes"]
        assert [s["stop_id"] for s in clone_route["stops"]] == [s["stop_id"] for s in template_route["stops"]]
    # Long-distance clone routes can't be booked either (property is cloned).
    assert client.get("/api/routes/lc1").json()["booking_enabled"] is False
    # Driver codes are fresh for the clone.
    admin_drivers = client.get("/api/operator/drivers", headers=oh).json()["drivers"]
    assert [d["name"] for d in admin_drivers] == ["Kgaugelo Mphahlele", "Mpho Ramovha", "Tshilidzi Mudau"]
    assert not ({d["access_code"] for d in admin_drivers} & {"620451", "738512", "752903"})
    # Template LC untouched.
    lc = _summary(client, "limpopo-coaches")
    assert lc["routes_count"] == 3 and lc["buses_count"] == 3 and lc["passes_sold_today"] == 10
    # Admin totals: 9 routes, 11 buses (8 seed + 3 limpopo-coaches clone trips).
    overview = client.get("/api/admin/overview", headers=ah).json()
    assert overview["kpis"]["routes"] == 9 and overview["kpis"]["buses"] == 11 and overview["kpis"]["active_trips"] == 11


# --------------------------------------------------------------------------- #
# Suspend / activate / rotate
# --------------------------------------------------------------------------- #
def test_suspend_activate_and_rotate_operator_code(client):
    ah = admin_headers(client)
    lc_op_token = login_operator(client, LC_CODE)

    resp = client.post("/api/admin/operators/limpopo-coaches/suspend", headers=ah)
    assert resp.status_code == 200
    op = resp.json()["operator"]
    assert op["status"] == "suspended" and op["live"] is False
    assert op["access_code"] == LC_CODE and op["buses_count"] == 3
    # Idempotent.
    assert client.post("/api/admin/operators/limpopo-coaches/suspend", headers=ah).status_code == 200
    assert [o["id"] for o in client.get("/api/operators").json()["operators"]] == ["polokwane-metro"]
    assert [r["id"] for r in client.get("/api/routes").json()["routes"]] == ["lp1", "lp2", "lp3"]
    assert sorted(t["trip_id"] for t in client.get("/api/live").json()["trips"]) == [
        "t-lp1-01", "t-lp1-02", "t-lp2-01", "t-lp2-02", "t-lp3-01",
    ]
    assert [a["id"] for a in client.get("/api/live").json()["alerts"]] == ["alert-001", "alert-003"]
    assert client.get("/api/operator/overview", headers=bearer(lc_op_token)).status_code == 401
    assert client.post("/api/operator/login", json={"code": LC_CODE}).status_code == 403

    # Reactivate (idempotent) → public data returns; old session stays dead.
    resp = client.post("/api/admin/operators/limpopo-coaches/activate", headers=ah)
    assert resp.status_code == 200
    assert resp.json()["operator"]["status"] == "active" and resp.json()["operator"]["live"] is True
    assert client.post("/api/admin/operators/limpopo-coaches/activate", headers=ah).status_code == 200
    assert [o["id"] for o in client.get("/api/operators").json()["operators"]] == ["polokwane-metro", "limpopo-coaches"]
    assert client.get("/api/operators/limpopo-coaches").status_code == 200
    assert len(live_by_trip(client)) == 8

    # Rotate code: new LC-XXXXXX; old code dead; new code works; summary updated.
    resp = client.post("/api/admin/operators/limpopo-coaches/rotate-code", headers=ah)
    assert resp.status_code == 200, resp.text
    op = resp.json()["operator"]
    new_code = op["access_code"]
    assert new_code != LC_CODE and re.fullmatch(r"LC-[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}", new_code)
    assert client.post("/api/operator/login", json={"code": LC_CODE}).status_code == 401
    assert client.post("/api/operator/login", json={"code": new_code}).status_code == 200
    assert _summary(client, "limpopo-coaches")["access_code"] == new_code
    # PM's code is unaffected.
    assert client.post("/api/operator/login", json={"code": PM_CODE}).status_code == 200

    for action in ("suspend", "activate", "rotate-code"):
        resp = client.post(f"/api/admin/operators/nope/{action}", headers=ah)
        assert resp.status_code == 404, action
        assert error_code(resp) == "OPERATOR_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Ads CRUD
# --------------------------------------------------------------------------- #
def test_admin_ads_create_patch_delete(client):
    ah = admin_headers(client)
    # Seeded list newest first.
    ads = client.get("/api/admin/ads", headers=ah).json()["ads"]
    assert [a["id"] for a in ads] == ["ad-002", "ad-001"]

    body = {
        "advertiser": "Baobab Mobile", "title": "Data that goes the distance",
        "body": "Grab a 5GB bundle for the ride — from R49. Demo sponsor.",
        "cta_label": "See bundles", "cta_url": "https://example.com/baobab-mobile",
        "starts_at": None, "ends_at": None,
    }
    resp = client.post("/api/admin/ads", headers=ah, json=body)
    assert resp.status_code == 201, resp.text
    ad = resp.json()["ad"]
    assert ad["id"] == "ad-003"
    assert ad["advertiser"] == "Baobab Mobile" and ad["placement"] == "home_banner"
    assert ad["status"] == "active" and ad["click_count"] == 0
    assert ad["starts_at"] is None and ad["ends_at"] is None
    assert ad["created_at"].endswith("Z") and ad["updated_at"] == ad["created_at"]
    assert [a["id"] for a in client.get("/api/admin/ads", headers=ah).json()["ads"]] == ["ad-003", "ad-002", "ad-001"]
    assert [a["id"] for a in client.get("/api/ads").json()["ads"]] == ["ad-001", "ad-002", "ad-003"]

    # In-app path CTA is allowed too.
    resp = client.post("/api/admin/ads", headers=ah, json={**body, "advertiser": "TransitHub Guide", "title": "New to buses?", "cta_label": "Read the guide", "cta_url": "/guide", "body": "Five easy steps to your first bus ride."})
    assert resp.status_code == 201 and resp.json()["ad"]["cta_url"] == "/guide"
    assert resp.json()["ad"]["id"] == "ad-004"

    # PATCH: partial update; updated_at changes, created_at does not.
    resp = client.patch("/api/admin/ads/ad-003", headers=ah, json={
        "title": "Data that goes the distance — now 10GB", "cta_label": "Get 10GB", "status": "paused",
    })
    assert resp.status_code == 200, resp.text
    patched = resp.json()["ad"]
    assert patched["title"] == "Data that goes the distance — now 10GB"
    assert patched["cta_label"] == "Get 10GB" and patched["status"] == "paused"
    assert patched["advertiser"] == "Baobab Mobile" and patched["body"] == body["body"]
    assert patched["created_at"] == ad["created_at"]
    assert parse_iso(patched["updated_at"]) >= parse_iso(ad["updated_at"])
    # Paused ad is hidden from public.
    assert "ad-003" not in [a["id"] for a in client.get("/api/ads").json()["ads"]]
    # Schedule via PATCH (explicit datetimes normalised to UTC Z), then clear with null.
    start = iso(utcnow() + timedelta(days=1))
    end = iso(utcnow() + timedelta(days=3))
    r = client.patch("/api/admin/ads/ad-004", headers=ah, json={"starts_at": start, "ends_at": end})
    assert r.status_code == 200 and r.json()["ad"]["starts_at"] == start and r.json()["ad"]["ends_at"] == end
    assert r.json()["ad"]["starts_at"].endswith("Z")
    assert "ad-004" not in [a["id"] for a in client.get("/api/ads").json()["ads"]]  # starts in future
    r = client.patch("/api/admin/ads/ad-004", headers=ah, json={"starts_at": None, "ends_at": None})
    assert r.status_code == 200 and r.json()["ad"]["starts_at"] is None and r.json()["ad"]["ends_at"] is None
    assert "ad-004" in [a["id"] for a in client.get("/api/ads").json()["ads"]]

    # PATCH validation.
    for bad in (
        {"status": "archived"}, {"advertiser": "A"}, {"title": "x"}, {"body": "tiny"},
        {"cta_label": ""}, {"cta_label": "c" * 25}, {"cta_url": "ftp://example.com"},
        {"cta_url": "javascript:alert(1)"}, {"cta_url": "//evil.example"}, {"cta_url": "relative/path"},
        {"cta_url": "x" * 201}, {"starts_at": "not-a-date"}, {"ends_at": 5},
    ):
        resp = client.patch("/api/admin/ads/ad-003", headers=ah, json=bad)
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    # Cross-field: ends_at must be after starts_at (merged with the existing value).
    r = client.patch("/api/admin/ads/ad-003", headers=ah, json={"starts_at": start, "ends_at": end})
    assert r.status_code == 200
    r = client.patch("/api/admin/ads/ad-003", headers=ah, json={"ends_at": start})
    assert r.status_code == 400 and error_code(r) == "VALIDATION"
    r = client.patch("/api/admin/ads/ad-003", headers=ah, json={"starts_at": end})
    assert r.status_code == 400 and error_code(r) == "VALIDATION"
    # Unknown ad.
    assert client.patch("/api/admin/ads/ad-999", headers=ah, json={"title": "Nope"}).status_code == 404
    assert error_code(client.patch("/api/admin/ads/ad-999", headers=ah, json={"title": "Nope"})) == "AD_NOT_FOUND"

    # DELETE: hard delete; gone from admin + public; click 404; second delete 404.
    assert client.post("/api/ads/ad-003/click").status_code == 200
    assert client.delete("/api/admin/ads/ad-003", headers=ah).json() == {"ok": True}
    assert "ad-003" not in [a["id"] for a in client.get("/api/admin/ads", headers=ah).json()["ads"]]
    assert "ad-003" not in [a["id"] for a in client.get("/api/ads").json()["ads"]]
    assert client.post("/api/ads/ad-003/click").status_code == 404
    resp = client.delete("/api/admin/ads/ad-003", headers=ah)
    assert resp.status_code == 404 and error_code(resp) == "AD_NOT_FOUND"


def test_admin_ad_create_validation(client):
    ah = admin_headers(client)
    good = {
        "advertiser": "Baobab Mobile", "title": "Data that goes the distance",
        "body": "Grab a 5GB bundle for the ride — from R49. Demo sponsor.",
        "cta_label": "See bundles", "cta_url": "https://example.com/baobab-mobile",
        "starts_at": None, "ends_at": None,
    }
    bad_cases = [
        {"advertiser": "A"}, {"advertiser": "a" * 51}, {"advertiser": None},
        {"title": "x"}, {"title": "t" * 61}, {"title": None},
        {"body": "tiny"}, {"body": "b" * 161}, {"body": None},
        {"cta_label": ""}, {"cta_label": "c" * 25}, {"cta_label": None},
        {"cta_url": ""}, {"cta_url": "ftp://example.com"}, {"cta_url": "javascript:alert(1)"},
        {"cta_url": "//evil.example"}, {"cta_url": "relative/path"}, {"cta_url": None},
        {"starts_at": "nope"}, {"ends_at": "nope"}, {"starts_at": 5},
    ]
    for bad in bad_cases:
        resp = client.post("/api/admin/ads", headers=ah, json={**good, **bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"

    # ends_at must be strictly after starts_at when both are given.
    now = utcnow()
    for starts, ends in (
        (iso(now), iso(now)),
        (iso(now), iso(now - timedelta(hours=1))),
    ):
        resp = client.post("/api/admin/ads", headers=ah, json={**good, "starts_at": starts, "ends_at": ends})
        assert resp.status_code == 400, (starts, ends, resp.text)
        assert error_code(resp) == "VALIDATION"

    # No invalid ads were created: still only the two seeded ads.
    assert [a["id"] for a in client.get("/api/admin/ads", headers=ah).json()["ads"]] == ["ad-002", "ad-001"]

    # Boundary values and a normalisable offset timestamp.
    resp = client.post("/api/admin/ads", headers=ah, json={
        **good, "advertiser": "AB", "title": "Hi", "body": "Hello", "cta_label": "Go", "cta_url": "/x",
        "starts_at": "2026-01-01T10:00:00+02:00", "ends_at": iso(now + timedelta(days=1)),
    })
    assert resp.status_code == 201, resp.text
    ad = resp.json()["ad"]
    assert ad["starts_at"] == "2026-01-01T08:00:00.000Z"  # normalised to UTC
    assert ad["placement"] == "home_banner" and ad["status"] == "active"


# --------------------------------------------------------------------------- #
# Regions
# --------------------------------------------------------------------------- #
def test_admin_regions_list_and_patch(client):
    ah = admin_headers(client)
    regions = client.get("/api/admin/regions", headers=ah).json()["regions"]
    assert len(regions) == 9 and [r["id"] for r in regions][:2] == ["limpopo", "gauteng"]
    assert regions[0]["status"] == "live" and all(r["status"] == "coming_soon" for r in regions[1:])

    resp = client.patch("/api/admin/regions/gauteng", headers=ah, json={"status": "live"})
    assert resp.status_code == 200
    assert resp.json() == {"region": {"id": "gauteng", "name": "Gauteng", "status": "live", "sort_order": 2}}
    assert client.get("/api/regions").json()["regions"][1]["status"] == "live"
    assert client.get("/api/admin/overview", headers=ah).json()["kpis"]["live_regions"] == 2
    # Making a region live without operators just shows none; Limpopo data is unchanged.
    assert [o["id"] for o in client.get("/api/operators").json()["operators"]] == ["polokwane-metro", "limpopo-coaches"]

    resp = client.patch("/api/admin/regions/gauteng", headers=ah, json={"status": "coming_soon"})
    assert resp.status_code == 200 and resp.json()["region"]["status"] == "coming_soon"
    assert client.get("/api/admin/overview", headers=ah).json()["kpis"]["live_regions"] == 1

    for bad in ("soon", "LIVE", "", None, 1):
        resp = client.patch("/api/admin/regions/gauteng", headers=ah, json={"status": bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    resp = client.patch("/api/admin/regions/atlantis", headers=ah, json={"status": "live"})
    assert resp.status_code == 404 and error_code(resp) == "REGION_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Reports (admin: all operators)
# --------------------------------------------------------------------------- #
def test_admin_reports_list_filter_and_resolve(client):
    ah = admin_headers(client)
    reports = client.get("/api/admin/reports", headers=ah).json()["reports"]
    assert [r["reference"] for r in reports] == ["RPT-SEED01", "RPT-SEED03", "RPT-SEED02"]
    assert [r["operator_id"] for r in reports] == ["polokwane-metro", "limpopo-coaches", "polokwane-metro"]
    assert [r["status"] for r in reports] == ["open", "open", "resolved"]
    for r in reports:
        assert "reporter_device_id" not in r and "device_id" not in r
    assert client.get("/api/admin/reports", params={"status": "open"}, headers=ah).json()["reports"][0]["reference"] == "RPT-SEED01"
    assert [r["reference"] for r in client.get("/api/admin/reports", params={"status": "open"}, headers=ah).json()["reports"]] == ["RPT-SEED01", "RPT-SEED03"]
    assert [r["reference"] for r in client.get("/api/admin/reports", params={"status": "resolved"}, headers=ah).json()["reports"]] == ["RPT-SEED02"]
    assert len(client.get("/api/admin/reports", params={"status": "all"}, headers=ah).json()["reports"]) == 3
    for bad in ("pending", "OPEN", "done"):
        resp = client.get("/api/admin/reports", params={"status": bad}, headers=ah)
        assert resp.status_code == 400 and error_code(resp) == "VALIDATION"

    # Admin can resolve a Limpopo Coaches report with a note.
    resp = client.post("/api/admin/reports/report-seed-03/resolve", headers=ah,
                       json={"note": "Coach operator reminded to check for waiting passengers."})
    assert resp.status_code == 200, resp.text
    report = resp.json()["report"]
    assert report["status"] == "resolved" and report["resolved_at"].endswith("Z")
    assert report["resolution_note"] == "Coach operator reminded to check for waiting passengers."
    assert [r["reference"] for r in client.get("/api/admin/reports", params={"status": "open"}, headers=ah).json()["reports"]] == ["RPT-SEED01"]
    # Resolving again → 409; unknown → 404.
    resp = client.post("/api/admin/reports/report-seed-03/resolve", headers=ah, json={})
    assert resp.status_code == 409 and error_code(resp) == "ALREADY_RESOLVED"
    resp = client.post("/api/admin/reports/report-nope/resolve", headers=ah, json={})
    assert resp.status_code == 404 and error_code(resp) == "REPORT_NOT_FOUND"
    # Admin resolving a Polokwane Metro report without a note → resolution_note null.
    resp = client.post("/api/admin/reports/report-seed-01/resolve", headers=ah, json={})
    assert resp.status_code == 200
    assert resp.json()["report"]["status"] == "resolved" and resp.json()["report"]["resolution_note"] is None
    # Operator view reflects the admin resolution.
    pm_reports = client.get("/api/operator/reports", headers=operator_headers(client)).json()["reports"]
    assert all(r["status"] == "resolved" for r in pm_reports)
    assert client.get("/api/admin/overview", headers=ah).json()["kpis"]["open_reports"] == 0

    # Note validation.
    resp = client.post("/api/admin/reports/report-seed-02/resolve", headers=ah, json={"note": "x" * 301})
    assert resp.status_code in (400, 409)
    assert error_code(resp) in ("VALIDATION", "ALREADY_RESOLVED")


def test_admin_endpoints_require_admin_token(client):
    for method, path, body in (
        ("get", "/api/admin/overview", None),
        ("get", "/api/admin/operators", None),
        ("post", "/api/admin/operators", _admin_op()),
        ("get", "/api/admin/ads", None),
        ("get", "/api/admin/regions", None),
        ("get", "/api/admin/reports", None),
        ("patch", "/api/admin/regions/gauteng", {"status": "live"}),
        ("delete", "/api/admin/ads/ad-001", None),
    ):
        kwargs = {"json": body} if body is not None else {}
        resp = getattr(client, method)(path, **kwargs)
        assert resp.status_code == 401, (path, resp.text)
        assert error_code(resp) == "AUTH_REQUIRED"
        for headers in (operator_headers(client), driver_headers(client, "t-lp1-01")):
            resp = getattr(client, method)(path, headers=headers, **kwargs)
            assert resp.status_code == 403 and error_code(resp) == "FORBIDDEN", path
    # Logout then reuse the admin token.
    token = login_admin(client)
    assert client.post("/api/auth/logout", headers=bearer(token)).status_code == 200
    assert client.get("/api/admin/overview", headers=bearer(token)).status_code == 401
