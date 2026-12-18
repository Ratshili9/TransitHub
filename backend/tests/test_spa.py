"""Static SPA serving: dist fallback, asset files, API precedence and missing-build 404s."""
from __future__ import annotations

import app.main as main_module


def test_missing_frontend_build_returns_json_404(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main_module, "FRONTEND_DIST", tmp_path / "no-dist-here")
    resp = client.get("/")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"
    resp = client.get("/routes/lp1")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"
    # API still works and unknown API paths stay JSON 404s.
    assert client.get("/api/health").status_code == 200
    resp = client.get("/api/nope")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


def test_spa_is_served_with_fallback_when_dist_exists(client, tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    index_html = "<!doctype html><html><body><div id=\"root\">TransitHub</div></body></html>"
    (dist / "index.html").write_text(index_html, encoding="utf-8")
    (dist / "assets" / "app-abc123.js").write_text("console.log('transithub');", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg></svg>", encoding="utf-8")
    monkeypatch.setattr(main_module, "FRONTEND_DIST", dist)

    root = client.get("/")
    assert root.status_code == 200
    assert "TransitHub" in root.text
    assert "text/html" in root.headers.get("content-type", "")

    # Client-side routes fall back to index.html.
    for path in ("/routes", "/routes/lp1", "/book/lp1", "/pass/pass-123", "/driver", "/driver/trip/t-lp1-01",
                 "/operator", "/admin", "/operators/polokwane-metro", "/wallet"):
        resp = client.get(path)
        assert resp.status_code == 200, path
        assert "TransitHub" in resp.text, path

    # Real files are served directly.
    asset = client.get("/assets/app-abc123.js")
    assert asset.status_code == 200
    assert "console.log('transithub');" in asset.text
    assert "javascript" in asset.headers.get("content-type", "")
    favicon = client.get("/favicon.svg")
    assert favicon.status_code == 200
    assert "<svg>" in favicon.text

    # API routes still win over the SPA fallback.
    health = client.get("/api/health")
    assert health.status_code == 200 and health.json()["status"] == "ok"
    live = client.get("/api/live")
    assert live.status_code == 200 and len(live.json()["trips"]) == 8
    unknown_api = client.get("/api/not-a-real-endpoint")
    assert unknown_api.status_code == 404
    assert unknown_api.json()["error"]["code"] == "NOT_FOUND"

    # Path traversal cannot escape the dist directory: it falls back to index.html.
    traversal = client.get("/%2e%2e/%2e%2e/README.md")
    assert traversal.status_code in (200, 404)
    if traversal.status_code == 200:
        assert "TransitHub" in traversal.text
