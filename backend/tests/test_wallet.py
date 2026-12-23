"""Wallet, welcome credits, top-ups and PIN management."""
from __future__ import annotations

import sqlite3

from helpers import PIN, error_code, h, wallet


def test_wallet_auto_create_with_welcome_credits(client):
    resp = client.get("/api/wallet", headers=h("dev-new"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"].startswith("wal-")
    assert body["display_name"] == "Guest rider"
    assert body["credits"] == 120
    assert body["pin_set"] is False
    assert body["created_at"].endswith("Z")
    assert len(body["transactions"]) == 1
    txn = body["transactions"][0]
    assert txn["type"] == "welcome"
    assert txn["amount_credits"] == 120
    assert txn["description"] == "Welcome credits (demo)"
    assert txn["reference"] is None
    assert txn["created_at"].endswith("Z")
    assert body["passes"] == []
    assert body["active_pass"] is None


def test_wallet_is_persistent_and_device_scoped(client):
    first = client.get("/api/wallet", headers=h("dev-a")).json()
    second = client.get("/api/wallet", headers=h("dev-a")).json()
    assert first["id"] == second["id"]
    assert second["credits"] == 120
    assert len(second["transactions"]) == 1  # no duplicate welcome transaction
    other = client.get("/api/wallet", headers=h("dev-b")).json()
    assert other["id"] != first["id"]
    assert other["credits"] == 120


def test_device_id_required_on_wallet_and_pass_endpoints(client):
    checks = [
        client.get("/api/wallet"),
        client.patch("/api/wallet", json={"display_name": "Thandi"}),
        client.post("/api/wallet/topup", json={"amount_credits": 20}),
        client.post("/api/wallet/pin", json={"pin": "1234"}),
        client.get("/api/wallet/pin/status"),
        client.post("/api/passes/quote", json={
            "trip_id": "t-lp1-01", "boarding_stop_id": "flora-park",
            "alighting_stop_id": "mankweng-hospital", "passengers": 1,
        }),
        client.post("/api/passes", json={
            "trip_id": "t-lp1-01", "boarding_stop_id": "flora-park",
            "alighting_stop_id": "mankweng-hospital", "passengers": 1, "pin": PIN,
        }),
        client.post("/api/passes/anything/cancel"),
        client.get("/api/passes/anything"),
    ]
    for resp in checks:
        assert resp.status_code == 400, resp.text
        assert error_code(resp) == "DEVICE_ID_REQUIRED"

    # A blank header counts as missing.
    resp = client.get("/api/wallet", headers={"X-Device-Id": "   "})
    assert resp.status_code == 400
    assert error_code(resp) == "DEVICE_ID_REQUIRED"


def test_patch_display_name(client):
    headers = h("dev-profile")
    current = client.get("/api/wallet", headers=headers).json()

    resp = client.patch("/api/wallet", headers=headers, json={"display_name": "  Thandi  "})
    assert resp.status_code == 200
    assert resp.json() == {"id": current["id"], "display_name": "Thandi"}
    assert client.get("/api/wallet", headers=headers).json()["display_name"] == "Thandi"

    # Exactly 40 chars is allowed.
    name40 = "A" * 40
    assert client.patch("/api/wallet", headers=headers, json={"display_name": name40}).status_code == 200

    for bad in ["", "   ", "B" * 41, None, 123, ["Thandi"]]:
        resp = client.patch("/api/wallet", headers=headers, json={"display_name": bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    # Failed patches must not change the stored name.
    assert client.get("/api/wallet", headers=headers).json()["display_name"] == name40


def test_topup_allowed_values(client):
    headers = h("dev-topup")
    credits = 120
    for amount in (20, 50, 100, 20):
        resp = client.post("/api/wallet/topup", headers=headers, json={"amount_credits": amount})
        assert resp.status_code == 200, resp.text
        credits += amount
        body = resp.json()["wallet"]
        assert body["credits"] == credits
        txn = body["transactions"][0]
        assert txn["type"] == "topup"
        assert txn["amount_credits"] == amount
        assert txn["description"] == "Top-up (demo)"
        assert txn["reference"] is None
    assert len(client.get("/api/wallet", headers=headers).json()["transactions"]) == 5


def test_topup_rejects_invalid_amounts(client):
    headers = h("dev-topup-bad")
    for bad in (0, 10, 30, 60, 1000, -20, 20.0, "20", None, True):
        resp = client.post("/api/wallet/topup", headers=headers, json={"amount_credits": bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    assert client.get("/api/wallet", headers=headers).json()["credits"] == 120


def test_pin_set_store_hashed_and_never_returned(client, db_path):
    headers = h("dev-pin")
    body = wallet(client, "dev-pin")
    assert body["pin_set"] is False
    assert client.get("/api/wallet/pin/status", headers=headers).json() == {"pin_set": False}

    resp = client.post("/api/wallet/pin", headers=headers, json={"pin": "4821"})
    assert resp.status_code == 200
    assert resp.json() == {"pin_set": True}

    after = client.get("/api/wallet", headers=headers).json()
    assert after["pin_set"] is True
    assert "4821" not in str(after)
    assert client.get("/api/wallet/pin/status", headers=headers).json() == {"pin_set": True}

    # Stored as salted PBKDF2-HMAC-SHA256; plaintext PIN never stored.
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM wallets WHERE device_id = 'dev-pin'").fetchone()
    conn.close()
    assert row["pin_hash"] and row["pin_hash"] != "4821"
    assert row["pin_salt"] and row["pin_salt"] != "4821"
    assert row["pin_iterations"] >= 100_000
    assert len(row["pin_hash"]) == 64  # SHA-256 hex digest
    assert "4821" not in (row["pin_hash"] + row["pin_salt"])


def test_pin_change_requires_current_pin(client):
    headers = h("dev-pin-change")
    assert client.post("/api/wallet/pin", headers=headers, json={"pin": "4821"}).status_code == 200

    # Missing current PIN.
    resp = client.post("/api/wallet/pin", headers=headers, json={"pin": "1234"})
    assert resp.status_code == 400
    assert error_code(resp) == "PIN_REQUIRED"

    # Wrong current PIN.
    for wrong in ("1234", "0000", "4822", "", "abc"):
        resp = client.post("/api/wallet/pin", headers=headers, json={"pin": "1234", "current_pin": wrong})
        assert resp.status_code in (400, 403), (wrong, resp.text)
        assert error_code(resp) in ("INVALID_PIN", "PIN_REQUIRED")

    # Correct current PIN changes it; old PIN no longer works, new one does.
    resp = client.post("/api/wallet/pin", headers=headers, json={"pin": "1234", "current_pin": "4821"})
    assert resp.status_code == 200
    assert resp.json() == {"pin_set": True}
    # Setting the same PIN again with correct current PIN is allowed.
    assert client.post("/api/wallet/pin", headers=headers, json={"pin": "1234", "current_pin": "1234"}).status_code == 200


def test_pin_validation(client):
    headers = h("dev-pin-bad")
    for bad in ("12", "123", "12345", "12a4", " 1234", "1234 ", "", None, 1234, 4821, "4821\n"):
        resp = client.post("/api/wallet/pin", headers=headers, json={"pin": bad})
        assert resp.status_code == 400, (bad, resp.text)
        assert error_code(resp) == "VALIDATION"
    assert client.get("/api/wallet", headers=headers).json()["pin_set"] is False


def test_same_millisecond_transactions_stay_newest_first(client, monkeypatch):
    """Rows sharing a created_at millisecond must still list in creation order."""
    from datetime import timedelta

    import app.wallet as wallet_module

    frozen = wallet_module.utcnow() + timedelta(seconds=1)
    headers = h("dev-same-ms")
    client.get("/api/wallet", headers=headers)
    monkeypatch.setattr(wallet_module, "utcnow", lambda: frozen)
    for amount in (20, 50, 100, 20, 50, 100, 20, 50):
        body = client.post("/api/wallet/topup", headers=headers, json={"amount_credits": amount}).json()
        assert body["wallet"]["transactions"][0]["amount_credits"] == amount
    amounts = [t["amount_credits"] for t in body["wallet"]["transactions"][:8]]
    assert amounts == [50, 20, 100, 50, 20, 100, 50, 20]
