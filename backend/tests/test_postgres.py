"""PostgreSQL integration tests (skipped unless TEST_DATABASE_URL is set).

Run against a disposable local Postgres, e.g. with pgserver:

    $env:TEST_DATABASE_URL = "postgresql://postgres:@127.0.0.1:61757/postgres"
    python -m pytest tests/test_postgres.py -q

Each test starts the app with ``DATABASE_URL`` pointing at that database and
``TH_RESET=1`` so only TransitHub's own tables are dropped and reseeded.
Set ``TH_RESET`` inside ``pg_client``; other tests keep using SQLite.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.main import app
from helpers import (
    ADMIN_CODE,
    LC_CODE,
    PIN,
    PM_CODE,
    admin_headers,
    bearer,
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

PG_URL = os.environ.get("TEST_DATABASE_URL") or ""
pytestmark = pytest.mark.skipif(
    not PG_URL, reason="PostgreSQL tests need TEST_DATABASE_URL (e.g. a local pgserver / Supabase test DB)"
)


@pytest.fixture()
def pg_client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", PG_URL)
    monkeypatch.setenv("TH_RESET", "1")
    monkeypatch.setenv("TH_ADMIN_CODE", ADMIN_CODE)
    monkeypatch.delenv("TH_DB_PATH", raising=False)
    with TestClient(app) as client:
        yield client


def test_pg_seed_public_reads_and_auth_roles(pg_client):
    c = pg_client
    assert c.get("/api/health").json()["version"] == "0.2.0"
    routes = {r["id"]: r for r in c.get("/api/routes").json()["routes"]}
    assert list(routes) == ["lp1", "lp2", "lp3", "lc1", "lc2", "lc3"]
    ops = [o["id"] for o in c.get("/api/operators").json()["operators"]]
    assert ops == ["polokwane-metro", "limpopo-coaches"]
    live = live_by_trip(c)
    assert len(live) == 8 and live["t-lp1-01"]["driver"]["name"] == "Tebogo Mokoena"
    assert live["t-lp1-01"]["operator"]["name"] == "Polokwane Metro"
    assert "access_code" not in live["t-lp1-01"]["operator"]
    regions = c.get("/api/regions").json()["regions"]
    assert regions[0]["id"] == "limpopo" and regions[0]["status"] == "live" and len(regions) == 9
    ads = c.get("/api/ads").json()["ads"]
    assert [a["id"] for a in ads] == ["ad-001", "ad-002"]
    prof = c.get("/api/operators/polokwane-metro").json()
    assert len(prof["routes"]) == 3 and len(prof["drivers"]) == 5 and prof["stats"]["live_buses"] == 5

    # Role logins + scoping
    ah = admin_headers(c)
    pm = login_operator(c, PM_CODE)
    lc = login_operator(c, LC_CODE)
    tebogo = driver_headers(c, "t-lp1-01")
    assert c.get("/api/admin/session", headers=ah).json()["role"] == "admin"
    assert c.get("/api/operator/session", headers=bearer(pm)).json()["operator"]["id"] == "polokwane-metro"
    assert c.get("/api/driver/session", headers=tebogo).json()["driver"]["name"] == "Tebogo Mokoena"
    assert [t["trip_id"] for t in c.get("/api/driver/trips", headers=tebogo).json()["trips"]] == ["t-lp1-01"]
    other = c.get("/api/driver/trips/t-lp2-01/manifest", headers=tebogo)
    assert other.status_code == 403 and error_code(other) == "NOT_YOUR_TRIP"
    assert c.get("/api/admin/overview", headers=bearer(pm)).status_code in (401, 403)
    assert c.get("/api/operator/overview", headers=bearer(lc)).json()["kpis"]["total_buses"] == 3
    assert c.post("/api/operator/login", json={"code": "wrong"}).status_code == 401


def test_pg_pass_purchase_manifest_board_cancel_report_and_refund(pg_client):
    c = pg_client
    dev = "pg-device-flow"
    w = wallet(c, dev, set_pin=True)
    assert w["credits"] == 120 and w["pin_set"] is True

    quote = c.post(
        "/api/passes/quote",
        headers=h(dev),
        json={"trip_id": "t-lp1-01", "boarding_stop_id": "flora-park", "alighting_stop_id": "mankweng-hospital", "passengers": 2},
    )
    assert quote.status_code == 200 and quote.json()["total_credits"] == 30

    bought = buy(c, dev, passengers=2)
    assert bought.status_code == 201, bought.text
    p = bought.json()["pass"]
    assert bought.json()["wallet"]["credits"] == 90 and p["status"] == "active"
    assert c.get("/api/wallet", headers=h(dev)).json()["credits"] == 90

    tebogo = driver_headers(c, "t-lp1-01")
    manifest = c.get("/api/driver/trips/t-lp1-01/manifest", headers=tebogo).json()
    mine = [x for x in manifest["passes"] if x["reference"] == p["reference"]]
    assert len(mine) == 1 and mine[0]["boarding_code"] == p["boarding_code"]
    assert mine[0]["boarding_stop_id"] == "flora-park" and mine[0]["alighting_stop_id"] == "mankweng-hospital"
    assert manifest["summary"]["expected_boardings"] == 5  # 3 seeded active + our 2
    assert manifest["summary"]["onboard"] == 36

    board = c.post(f"/api/driver/trips/t-lp1-01/passes/{p['id']}/board", headers=tebogo)
    assert board.status_code == 200 and board.json()["pass"]["status"] == "boarded"
    assert board.json()["manifest"]["summary"]["onboard"] == 38
    assert board.json()["manifest"]["summary"]["occupancy_percent"] == 84

    # Cancel after boarding is refused.
    assert error_code(c.post(f"/api/passes/{p['id']}/cancel", headers=h(dev))) == "PASS_NOT_CANCELLABLE"

    # Rider report → operator reports → resolve
    rep = c.post(
        "/api/reports",
        headers=h(dev),
        json={"category": "reckless_driving", "message": "The bus pulled out of Seshego Circle without indicating.", "trip_id": "t-lp1-01"},
    )
    assert rep.status_code == 201, rep.text
    report = rep.json()["report"]
    assert report["reference"].startswith("RPT-") and "reporter" not in report
    pm = operator_headers(c, PM_CODE)
    lc = operator_headers(c, LC_CODE)
    open_reps = c.get("/api/operator/reports?status=open", headers=pm).json()["reports"]
    assert report["reference"] in [r["reference"] for r in open_reps]
    assert report["reference"] not in [r["reference"] for r in c.get("/api/operator/reports", headers=lc).json()["reports"]]
    rid = next(r["id"] for r in open_reps if r["reference"] == report["reference"])
    assert c.post(f"/api/operator/reports/{rid}/resolve", headers=lc, json={}).status_code == 404
    resolved = c.post(f"/api/operator/reports/{rid}/resolve", headers=pm, json={"note": "Driver spoken to."})
    assert resolved.status_code == 200 and resolved.json()["report"]["status"] == "resolved"

    # Unboarded pass: cancel refunds; wallet ends at 90 (120 - 30 + 15 - 15 ... see below).
    second = buy(c, dev, trip_id="t-lp1-02", boarding="flora-park", alighting="seshego", passengers=1)
    assert second.status_code == 201
    p2 = second.json()["pass"]
    assert second.json()["wallet"]["credits"] == 75
    cancel = c.post(f"/api/passes/{p2['id']}/cancel", headers=h(dev))
    assert cancel.status_code == 200 and cancel.json()["pass"]["status"] == "cancelled"
    assert cancel.json()["wallet"]["credits"] == 90
    # Second cancel must fail (status already cancelled).
    assert error_code(c.post(f"/api/passes/{p2['id']}/cancel", headers=h(dev))) == "PASS_NOT_CANCELLABLE"

    # Wrong PIN / long-distance / stop order still rejected on PG.
    assert error_code(buy(c, dev, pin="0000")) == "INVALID_PIN"
    assert buy(c, dev, trip_id="t-lc1-01", boarding="polokwane-cbd", alighting="park-station", passengers=1).status_code in (400, 409)
    assert buy(c, dev, boarding="seshego", alighting="flora-park", passengers=1).status_code in (400, 409)


def test_pg_admin_onboard_clone_suspend_rotate_ads_regions(pg_client):
    c = pg_client
    ah = admin_headers(c)
    ov = c.get("/api/admin/overview", headers=ah).json()
    assert ov["kpis"]["operators_total"] == 2 and ov["kpis"]["routes"] == 6 and ov["kpis"]["buses"] == 8
    assert ov["kpis"]["active_alerts"] == 3 and ov["kpis"]["open_reports"] == 2

    # Ads CRUD + click + public visibility
    ad = c.post(
        "/api/admin/ads",
        headers=ah,
        json={"advertiser": "PG Sponsor", "title": "PG test ad", "body": "A temporary ad created by the Postgres test.", "cta_label": "Open", "cta_url": "https://example.com/pg"},
    )
    assert ad.status_code == 201, ad.text
    ad_id = ad.json()["ad"]["id"]
    assert ad_id in [a["id"] for a in c.get("/api/ads").json()["ads"]]
    assert c.post(f"/api/ads/{ad_id}/click").status_code == 200
    assert next(a for a in c.get("/api/ads").json()["ads"] if a["id"] == ad_id)["click_count"] == 1
    assert c.patch(f"/api/admin/ads/{ad_id}", headers=ah, json={"status": "paused"}).status_code == 200
    assert ad_id not in [a["id"] for a in c.get("/api/ads").json()["ads"]]
    assert c.delete(f"/api/admin/ads/{ad_id}", headers=ah).json()["ok"] is True

    # Regions
    assert c.patch("/api/admin/regions/western-cape", headers=ah, json={"status": "live"}).json()["region"]["status"] == "live"
    assert c.patch("/api/admin/regions/western-cape", headers=ah, json={"status": "coming_soon"}).json()["region"]["status"] == "coming_soon"

    # Onboard a company with the Polokwane Metro starter network.
    created = c.post(
        "/api/admin/operators",
        headers=ah,
        json={
            "name": "Mopani Bus Co", "tagline": "Mopani moves", "kind": "local", "province": "Limpopo",
            "operating_area": "Mopani", "color": "#7C3AED",
            "description": "A fictional Mopani operator created by the Postgres integration test.",
            "starter_network": "polokwane-metro",
        },
    )
    assert created.status_code == 201, created.text
    op = created.json()["operator"]
    slug, code = op["id"], op["access_code"]
    assert slug == "mopani-bus-co" and op["live"] is True
    assert op["routes_count"] == 3 and op["buses_count"] == 5 and op["drivers_count"] == 5
    assert any(r["operator_id"] == slug for r in c.get("/api/routes").json()["routes"])

    oh = bearer(c.post("/api/operator/login", json={"code": code}).json()["token"])
    dash = c.get("/api/operator/overview", headers=oh).json()
    assert len(dash["routes"]) == 3 and len(dash["fleet"]) == 5
    assert [r["route_code"] for r in dash["routes"]] == ["MO1", "MO2", "MO3"]

    # Driver admin + code rotation on a cloned driver.
    drv = c.get("/api/operator/drivers", headers=oh).json()["drivers"][0]
    assert drv["trip"]["trip_id"].startswith(f"{slug}-t")
    assert c.post(f"/api/operator/drivers/{drv['id']}/rotate-code", headers=oh).status_code == 200

    # Suspend → hidden, login blocked, old token revoked. Activate → back.
    susp = c.post(f"/api/admin/operators/{slug}/suspend", headers=ah)
    assert susp.status_code == 200 and susp.json()["operator"]["live"] is False
    assert slug not in [o["id"] for o in c.get("/api/operators").json()["operators"]]
    assert not any(r["operator_id"] == slug for r in c.get("/api/routes").json()["routes"])
    assert c.get("/api/operator/overview", headers=oh).status_code == 401
    blocked = c.post("/api/operator/login", json={"code": code})
    assert blocked.status_code == 403 and error_code(blocked) == "OPERATOR_SUSPENDED"
    act = c.post(f"/api/admin/operators/{slug}/activate", headers=ah)
    assert act.status_code == 200 and act.json()["operator"]["live"] is True
    assert slug in [o["id"] for o in c.get("/api/operators").json()["operators"]]

    # Rotate operator code: old dead, new works. Admin PDF report resolution.
    rot = c.post(f"/api/admin/operators/{slug}/rotate-code", headers=ah).json()["operator"]["access_code"]
    assert rot != code and c.post("/api/operator/login", json={"code": code}).status_code == 401
    assert c.post("/api/operator/login", json={"code": rot}).status_code == 200
    # Admin resolve a seeded open report.
    open_admin = c.get("/api/admin/reports?status=open", headers=ah).json()["reports"]
    seeded = next(r for r in open_admin if r["reference"] == "RPT-SEED01")
    done = c.post(f"/api/admin/reports/{seeded['id']}/resolve", headers=ah, json={"note": "Reviewed by owner."})
    assert done.status_code == 200 and done.json()["report"]["status"] == "resolved"


def test_pg_concurrent_purchases_cannot_double_spend(pg_client):
    """Two simultaneous buys that each need the whole remaining balance: exactly one succeeds."""
    c = pg_client
    dev = "pg-device-race"
    wallet(c, dev, set_pin=True)
    first = buy(c, dev, passengers=6)  # 90 credits → 30 left
    assert first.status_code == 201 and first.json()["wallet"]["credits"] == 30

    def attempt(_):
        return buy(c, dev, boarding="polokwane-cbd", alighting="mankweng-hospital", passengers=2)  # 30 credits

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))
    statuses = sorted(r.status_code for r in results)
    assert statuses == [201, 402], [r.text[:200] for r in results]
    w = c.get("/api/wallet", headers=h(dev)).json()
    assert w["credits"] == 0
    # 6-pax + exactly one 2-pax pass succeeded; the failed request created nothing.
    assert len(w["passes"]) == 2
    assert sum(1 for p in w["passes"] if p["status"] == "active") == 2


def test_pg_idempotent_retry_creates_one_pass(pg_client):
    """Two concurrent retries with the same Idempotency-Key charge once and return the same pass."""
    c = pg_client
    dev = "pg-device-idem"
    wallet(c, dev, set_pin=True)
    key = "pg-idem-key-001"

    def attempt(_):
        return buy(c, dev, passengers=1, extra_headers={"Idempotency-Key": key})

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))
    assert all(r.status_code == 201 for r in results), [r.status_code for r in results]
    ids = {r.json()["pass"]["id"] for r in results}
    assert len(ids) == 1, ids
    w = c.get("/api/wallet", headers=h(dev)).json()
    assert w["credits"] == 105 and len(w["passes"]) == 1
    fares = [t for t in w["transactions"] if t["type"] == "fare"]
    assert len(fares) == 1 and fares[0]["amount_credits"] == -15


def test_pg_data_persists_across_restart_and_reset_reseeds(monkeypatch):
    """Data written through the app survives an app restart; TH_RESET=1 restores the seed."""
    monkeypatch.setenv("DATABASE_URL", PG_URL)
    monkeypatch.setenv("TH_ADMIN_CODE", ADMIN_CODE)
    monkeypatch.delenv("TH_DB_PATH", raising=False)
    monkeypatch.setenv("TH_RESET", "1")
    with TestClient(app) as c:
        w = wallet(c, "pg-device-persist", set_pin=True)
        bought = buy(c, "pg-device-persist", passengers=1)
        assert bought.status_code == 201 and bought.json()["wallet"]["credits"] == 105

    # Restart WITHOUT reset → the wallet + pass are still there.
    monkeypatch.delenv("TH_RESET", raising=False)
    with TestClient(app) as c:
        w2 = c.get("/api/wallet", headers=h("pg-device-persist")).json()
        assert w2["credits"] == 105 and len(w2["passes"]) == 1 and w2["pin_set"] is True

    # Restart WITH reset → fresh seed, our device wallet is gone (new wallet gets 120 welcome).
    monkeypatch.setenv("TH_RESET", "1")
    with TestClient(app) as c:
        w3 = c.get("/api/wallet", headers=h("pg-device-persist")).json()
        assert w3["credits"] == 120 and w3["passes"] == [] and w3["pin_set"] is False
        assert len(live_by_trip(c)) == 8


# --------------------------------------------------------------------------- #
# Operator network management (stops / routes / buses) on Postgres
# --------------------------------------------------------------------------- #
def test_pg_operator_builds_network_and_riders_use_it(pg_client):
    import test_network

    net = test_network.operator_builds_network_flow(pg_client)
    import psycopg

    with psycopg.connect(PG_URL) as conn:
        sim = conn.execute(
            "SELECT sim_duration_seconds FROM routes WHERE id = %s", (net["route"]["id"],)
        ).fetchone()[0]
    assert sim == 40 * 60


def test_pg_network_stops_routes_buses_rules(pg_client):
    import test_network

    test_network.test_stop_validation_duplicates_and_ownership(pg_client)
    test_network.test_route_validation(pg_client)


def test_pg_network_edits_and_shared_stops(pg_client):
    import test_network

    test_network.test_moving_a_stop_redraws_routes_and_shared_stops_are_locked(pg_client)


def test_pg_network_route_edits_and_fares(pg_client):
    import test_network

    test_network.test_route_edits_fares_and_stop_changes(pg_client)
    test_network.test_seeded_route_fare_can_be_edited_by_its_operator_only(pg_client)


def test_pg_network_buses_retire_and_archive(pg_client):
    import test_network

    test_network.test_bus_validation_and_scoping(pg_client)


def test_pg_network_lifecycle(pg_client):
    import test_network

    test_network.test_retire_bus_and_archive_route_lifecycle(pg_client)


def test_pg_v3_database_is_upgraded_in_place(monkeypatch):
    """A v0.2 (schema 3) Postgres database gains the v4 columns and keeps its data."""
    import psycopg

    monkeypatch.setenv("DATABASE_URL", PG_URL)
    monkeypatch.setenv("TH_ADMIN_CODE", ADMIN_CODE)
    monkeypatch.delenv("TH_DB_PATH", raising=False)
    monkeypatch.setenv("TH_RESET", "1")
    with TestClient(app) as c:
        wallet(c, "dev-pg-v3")
    with psycopg.connect(PG_URL, autocommit=True) as conn:
        for table, column in (("stops", "operator_id"), ("stops", "created_at"),
                              ("routes", "archived_at"), ("trips", "retired_at")):
            conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
        conn.execute("UPDATE meta SET value = '3' WHERE key = 'schema_version'")
    monkeypatch.setenv("TH_RESET", "0")
    with TestClient(app) as c:
        assert c.get("/api/wallet", headers=h("dev-pg-v3")).json()["credits"] == 120
        assert len(c.get("/api/routes").json()["routes"]) == 6
        assert c.get("/api/operator/routes", headers=operator_headers(c)).status_code == 200
    with psycopg.connect(PG_URL) as conn:
        version = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()[0]
        cols = {r[0] for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'trips'").fetchall()}
    assert version == "4" and "retired_at" in cols
