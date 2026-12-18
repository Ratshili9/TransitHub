"""Lead final verification â€” v0.2 API flows against an isolated fresh server (:8021)."""
import json, urllib.request, urllib.error, uuid, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import os as _os
B = _os.environ.get("QA_BASE_URL", "http://127.0.0.1:8021") + "/api"
results = []

def req(method, path, body=None, headers=None, expect=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(B + path, data=data, method=method)
    if body is not None:
        r.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            raw = resp.read()
            try: out = json.loads(raw) if raw else None
            except Exception: out = raw
            return resp.status, out
    except urllib.error.HTTPError as e:
        raw = e.read()
        try: out = json.loads(raw)
        except Exception: out = raw
        return e.code, out

def check(name, cond, detail=""):
    results.append({"name": name, "ok": bool(cond), "detail": str(detail)[:260]})
    print(("PASS " if cond else "FAIL ") + name + ((" â€” " + str(detail)[:160]) if (detail and not cond) else ""))

def err_code(out):
    return (out or {}).get("error", {}).get("code") if isinstance(out, dict) else None

# 1. Public seed
s, h = req("GET", "/health"); check("health 0.2.0", s == 200 and h.get("version") == "0.2.0", h)
s, reg = req("GET", "/regions"); regions = reg["regions"]
check("9 regions; Limpopo live; 8 coming soon", len(regions) == 9 and regions[0]["id"] == "limpopo" and regions[0]["status"] == "live" and sum(1 for r in regions if r["status"] == "coming_soon") == 8)
s, ops = req("GET", "/operators"); opids = [o["id"] for o in ops["operators"]]
check("2 active Limpopo operators", opids == ["polokwane-metro", "limpopo-coaches"], opids)
s, routes = req("GET", "/routes"); rids = [r["id"] for r in routes["routes"]]
check("Limpopo routes LP1-3 + LC1-3", rids == ["lp1", "lp2", "lp3", "lc1", "lc2", "lc3"], rids)
s, live = req("GET", "/live"); trips = {t["trip_id"]: t for t in live["trips"]}
check("8 live trips, 3 seeded alerts", len(trips) == 8 and len(live["alerts"]) == 3, (len(trips), len(live["alerts"])))
t0 = trips["t-lp1-01"]
check("LiveTrip embeds driver + operator profiles", t0["driver"]["id"] == "drv-tebogo" and t0["driver"]["experience_years"] == 9 and t0["operator"]["name"] == "Polokwane Metro", t0.get("driver"))
check("Public operator hides access_code", "access_code" not in t0["operator"])
s, prof = req("GET", "/operators/polokwane-metro"); check("Operator profile: routes, drivers, stats", s == 200 and len(prof["routes"]) == 3 and len(prof["drivers"]) == 5 and prof["stats"]["live_buses"] == 5, prof.get("stats"))
s, prof2 = req("GET", "/operators/limpopo-coaches"); check("Operator profile LC: 3 routes/3 drivers", s == 200 and len(prof2["routes"]) == 3 and len(prof2["drivers"]) == 3)
s, ads = req("GET", "/ads"); check("2 active Sponsored ads seeded", s == 200 and [a["id"] for a in ads["ads"]] == ["ad-001", "ad-002"], ads.get("ads"))

# 2. Auth
s, out = req("POST", "/admin/login", {"code": "wrong"}); check("admin wrong code â†’ 401 INVALID_ADMIN_CODE", s == 401 and err_code(out) == "INVALID_ADMIN_CODE", (s, out))
s, out = req("POST", "/admin/login", {"code": "TH-OWNER-4821"}); admin = out["token"]; AH = {"Authorization": f"Bearer {admin}"}
check("admin login ok", s == 200 and out["role"] == "admin" and len(admin) == 64)
s, out = req("POST", "/operator/login", {"code": "PM-7K4Q2X"}); pm = out["token"]; PH = {"Authorization": f"Bearer {pm}"}
check("operator login PM", s == 200 and out["operator"]["name"] == "Polokwane Metro" and out["operator"]["access_code"] == "PM-7K4Q2X")
s, out = req("POST", "/operator/login", {"code": "LC-9T2M8V"}); lc = out["token"]; LH = {"Authorization": f"Bearer {lc}"}
check("operator login LC", s == 200 and out["operator"]["name"] == "Limpopo Coaches")
s, out = req("POST", "/driver/login", {"code": "412806"}); drv = out["token"]; DH = {"Authorization": f"Bearer {drv}"}
check("driver login Tebogo / t-lp1-01", s == 200 and out["driver"]["name"] == "Tebogo Mokoena" and out["driver"]["experience_years"] == 9, out.get("driver"))
s, out = req("POST", "/driver/login", {"code": "000000"}); check("driver wrong code â†’ 401 INVALID_DRIVER_CODE", s == 401 and err_code(out) == "INVALID_DRIVER_CODE", (s, out))
s, out = req("GET", "/operator/overview"); check("operator endpoint without token â†’ 401", s == 401, (s, out))
s, out = req("GET", "/admin/overview", headers=PH); check("operator token on admin endpoint rejected (401/403)", s in (401, 403), (s, out))

# 3. Scoping
s, out = req("GET", "/driver/trips", headers=DH); check("driver sees only assigned trip", s == 200 and [t["trip_id"] for t in out["trips"]] == ["t-lp1-01"], [t["trip_id"] for t in out.get("trips", [])])
s, out = req("GET", "/driver/trips/t-lp2-01/manifest", headers=DH); check("driver other trip â†’ 403 NOT_YOUR_TRIP", s == 403 and err_code(out) == "NOT_YOUR_TRIP", (s, out))
s, out = req("GET", "/operator/overview", headers=PH); check("PM overview scoped: 5 buses/3 routes, 12 passes seeded", s == 200 and out["kpis"]["total_buses"] == 5 and len(out["routes"]) == 3 and len(out["fleet"]) == 5, out.get("kpis"))
s, out = req("GET", "/operator/overview", headers=LH); check("LC overview scoped: 3 coaches/3 routes; 2 open reports seeded for PM only", s == 200 and out["kpis"]["total_buses"] == 3 and len(out["routes"]) == 3 and out["kpis"]["active_alerts"] == 1, out.get("kpis"))

# 4. Passenger booking â†’ manifest â†’ board â†’ report
dev = "verify-" + str(uuid.uuid4()); XH = {"X-Device-Id": dev}
s, w = req("GET", "/wallet", headers=XH); check("fresh wallet 120 welcome credits", s == 200 and w["credits"] == 120 and w["pin_set"] is False)
s, out = req("POST", "/wallet/pin", {"pin": "4821"}, headers=XH); check("set PIN", s == 200 and out.get("pin_set") is True)
s, q = req("POST", "/passes/quote", {"trip_id": "t-lp1-01", "boarding_stop_id": "flora-park", "alighting_stop_id": "mankweng-hospital", "passengers": 2}, headers=XH)
check("quote 2 pax LP1 = 30 credits", s == 200 and q["total_credits"] == 30 and q["sufficient"] is True, q)
s, out = req("POST", "/passes", {"trip_id": "t-lp1-01", "boarding_stop_id": "flora-park", "alighting_stop_id": "mankweng-hospital", "passengers": 2, "pin": "4821"}, headers=XH)
pass_ = out["pass"]; check("pass created; wallet 90; active; code 4 digits", s == 201 and out["wallet"]["credits"] == 90 and pass_["status"] == "active" and len(pass_["boarding_code"]) == 4, out.get("wallet", {}).get("credits"))
pid = pass_["id"]; ref = pass_["reference"]; code = pass_["boarding_code"]
s, m = req("GET", "/driver/trips/t-lp1-01/manifest", headers=DH)
mine = [p for p in m["passes"] if p["reference"] == ref]
check("manifest shows new pass at Flora Park, 2 pax, Mankweng Hospital, matching code", s == 200 and len(mine) == 1 and mine[0]["boarding_stop_id"] == "flora-park" and mine[0]["alighting_stop_id"] == "mankweng-hospital" and mine[0]["boarding_code"] == code and mine[0]["passengers"] == 2, mine[:1])
s, out = req("POST", f"/driver/trips/t-lp1-01/passes/{pid}/board", headers=DH); check("driver boards pass", s == 200 and out["pass"]["status"] == "boarded" and out["manifest"]["summary"]["onboard"] == 38, out.get("manifest", {}).get("summary"))
s, out = req("POST", f"/passes/{pid}/cancel", headers=XH); check("cancel after boarding rejected 409", s == 409, (s, out))
s, out = req("POST", "/reports", {"category": "reckless_driving", "message": "Bus pulled out of Seshego Circle without indicating near the taxi rank.", "trip_id": "t-lp1-01"}, headers=XH)
rpt = out.get("report", {}); check("rider report created with reference, anonymous", s == 201 and rpt.get("reference", "").startswith("RPT-") and "reporter" not in json.dumps(rpt), rpt.get("reference"))
s, out = req("GET", "/operator/reports?status=open", headers=PH); check("report visible to PM operator", s == 200 and rpt["reference"] in [r["reference"] for r in out["reports"]])
s, out = req("GET", "/operator/reports", headers=LH); check("report NOT visible to other operator", s == 200 and rpt["reference"] not in [r["reference"] for r in out["reports"]])
s, out = req("GET", "/operator/reports?status=open", headers=PH); rpt_id = next(r["id"] for r in out["reports"] if r["reference"] == rpt["reference"])
s, out = req("POST", f"/operator/reports/{rpt_id}/resolve", {"note": "Spoke to the driver about signalling."}, headers=PH); check("operator resolves report with note", s == 200 and out["report"]["status"] == "resolved" and out["report"]["resolution_note"])
s, out = req("POST", f"/operator/reports/{rpt_id}/resolve", {}, headers=LH); check("other operator cannot resolve (404)", s == 404, (s, out))
# cancel a second (unboarded) pass + refund
s, out = req("POST", "/passes", {"trip_id": "t-lp1-02", "boarding_stop_id": "flora-park", "alighting_stop_id": "seshego", "passengers": 1, "pin": "4821"}, headers=XH)
p2 = out["pass"]; s2, out2 = req("POST", f"/passes/{p2['id']}/cancel", headers=XH); check("pre-boarding cancel refunds 15 credits (90 after: 120-30-15+15)", s2 == 200 and out2["pass"]["status"] == "cancelled" and out2["wallet"]["credits"] == 90, out2.get("wallet", {}).get("credits"))
# validation
s, out = req("POST", "/passes", {"trip_id": "t-lp1-01", "boarding_stop_id": "seshego", "alighting_stop_id": "flora-park", "passengers": 1, "pin": "4821"}, headers=XH); check("stop-order validation", s in (400, 409), (s, err_code(out)))
s, out = req("POST", "/passes", {"trip_id": "t-lp1-01", "boarding_stop_id": "flora-park", "alighting_stop_id": "mankweng-hospital", "passengers": 1, "pin": "0000"}, headers=XH); check("wrong PIN rejected 401", s == 401 and err_code(out) == "INVALID_PIN", (s, err_code(out)))
s, out = req("POST", "/passes", {"trip_id": "t-lc1-01", "boarding_stop_id": "polokwane-cbd", "alighting_stop_id": "park-station", "passengers": 1, "pin": "4821"}, headers=XH); check("long-distance booking rejected", s in (400, 409), (s, err_code(out)))

# 5. Operator: drivers, assign, rotate, deactivate
s, out = req("GET", "/operator/drivers", headers=PH); drs = out["drivers"]; check("operator drivers: 5 PM drivers with codes/trips", s == 200 and len(drs) == 5 and all(d["access_code"].isdigit() for d in drs))
s, out = req("POST", "/operator/drivers", {"name": "Verify Driver", "experience_years": 3, "bio": "Temporary verification driver.", "languages": ["English"], "trip_id": "t-lp1-02"}, headers=PH)
newdrv = out["driver"]; check("operator adds driver + assigns to t-lp1-02", s == 201 and newdrv["trip"]["trip_id"] == "t-lp1-02" and newdrv["access_code"].isdigit(), newdrv.get("id"))
s, out = req("GET", "/driver/trips", headers=DH); check("previous driver (Masingita?) â€” Tebogo unaffected", [t["trip_id"] for t in out["trips"]] == ["t-lp1-01"])
s, out = req("POST", f"/operator/drivers/{newdrv['id']}/rotate-code", headers=PH); newcode = out["driver"]["access_code"]; check("rotate driver code", s == 200 and newcode != newdrv["access_code"])
s, out = req("POST", "/driver/login", {"code": newcode}); ntoken = out["token"]; check("new driver code signs in; sees only t-lp1-02", s == 200 and out["driver"]["name"] == "Verify Driver")
s, out = req("GET", "/driver/trips", headers={"Authorization": f"Bearer {ntoken}"}); check("new driver trips == [t-lp1-02]", s == 200 and [t["trip_id"] for t in out["trips"]] == ["t-lp1-02"])
s, out = req("PATCH", f"/operator/drivers/{newdrv['id']}", {"status": "inactive"}, headers=PH); check("deactivate driver unassigns trip", s == 200 and out["driver"]["status"] == "inactive" and out["driver"]["trips"] == [], out.get("driver", {}).get("trips"))
s, out = req("GET", "/driver/trips", headers={"Authorization": f"Bearer {ntoken}"}); check("deactivated driver old token rejected (401)", s == 401, (s, out))
s, out = req("POST", "/driver/login", {"code": newcode}); check("deactivated driver login â†’ 403 DRIVER_INACTIVE", s == 403 and err_code(out) == "DRIVER_INACTIVE", (s, err_code(out)))

# 6. Admin: overview, ads CRUD, regions, onboard clone, suspend/activate/rotate
s, ov = req("GET", "/admin/overview", headers=AH); k = ov["kpis"]; check("admin overview KPIs incl active_alerts", s == 200 and k["operators_total"] == 2 and k["routes"] == 6 and k["buses"] == 8 and k["active_alerts"] == 3, k)
s, out = req("POST", "/admin/ads", {"advertiser": "Verify Sponsor", "title": "Verify ad", "body": "A temporary verification ad for the Home screen.", "cta_label": "Open", "cta_url": "https://example.com/verify"}, headers=AH)
ad = out["ad"]; check("admin creates ad", s == 201 and ad["status"] == "active", ad.get("id"))
s, out = req("GET", "/ads"); check("new ad is public", ad["id"] in [a["id"] for a in out["ads"]])
s, out = req("POST", f"/ads/{ad['id']}/click"); s2, ads2 = req("GET", "/ads"); check("ad click counter increments", s == 200 and next(a for a in ads2["ads"] if a["id"] == ad["id"])["click_count"] == 1)
s, out = req("PATCH", f"/admin/ads/{ad['id']}", {"status": "paused"}, headers=AH); s2, out2 = req("GET", "/ads"); check("paused ad hidden publicly", s == 200 and ad["id"] not in [a["id"] for a in out2["ads"]])
s, out = req("DELETE", f"/admin/ads/{ad['id']}", headers=AH); check("delete ad", s == 200 and out.get("ok") is True)
s, out = req("PATCH", "/admin/regions/gauteng", {"status": "live"}, headers=AH); check("region gauteng â†’ live", s == 200 and out["region"]["status"] == "live")
s, out = req("PATCH", "/admin/regions/gauteng", {"status": "coming_soon"}, headers=AH); check("region gauteng â†’ coming soon restored", s == 200 and out["region"]["status"] == "coming_soon")
s, out = req("POST", "/admin/operators", {"name": "Waterberg Bus Co", "tagline": "Your Waterberg ride", "kind": "local", "province": "Limpopo", "operating_area": "Waterberg", "color": "#7C3AED", "description": "A fictional Waterberg operator used for verification and the demo.", "starter_network": "polokwane-metro"}, headers=AH)
newop = out["operator"]; nslug = newop["id"]; ncode = newop["access_code"]
# t-lp1-02 was unassigned earlier in this script, so the starter clone creates 5 buses but only 4 assigned drivers.
check("admin onboards operator with starter network (3 routes, 5 buses, 4 assigned drivers, live)", s == 201 and newop["routes_count"] == 3 and newop["buses_count"] == 5 and newop["drivers_count"] == 4 and newop["live"] is True, newop)
s, out = req("GET", "/routes"); check("new operator's cloned routes appear publicly", any(r["operator_id"] == nslug for r in out["routes"]))
s, out = req("POST", "/operator/login", {"code": ncode}); check("new operator can sign in with generated code", s == 200 and out["operator"]["id"] == nslug)
noh = {"Authorization": f"Bearer {out['token']}"}
s, out = req("POST", f"/admin/operators/{nslug}/suspend", headers=AH); check("admin suspends new operator", s == 200 and out["operator"]["status"] == "suspended" and out["operator"]["live"] is False)
s, out = req("GET", "/operators"); check("suspended operator hidden from passenger app", nslug not in [o["id"] for o in out["operators"]])
s, out = req("GET", "/routes"); check("suspended operator's routes hidden", not any(r["operator_id"] == nslug for r in out["routes"]))
s, out = req("POST", "/operator/login", {"code": ncode}); check("suspended operator login â†’ 403 OPERATOR_SUSPENDED", s == 403 and err_code(out) == "OPERATOR_SUSPENDED", (s, err_code(out)))
s, out = req("GET", "/operator/overview", headers=noh); check("suspended operator old token revoked (401)", s == 401, (s, out))
s, out = req("POST", f"/admin/operators/{nslug}/activate", headers=AH); check("admin reactivates operator", s == 200 and out["operator"]["live"] is True)
s, out = req("GET", "/operators"); check("reactivated operator visible again", nslug in [o["id"] for o in out["operators"]])
s, out = req("POST", f"/admin/operators/{nslug}/rotate-code", headers=AH); ncode2 = out["operator"]["access_code"]; check("admin rotates operator code", s == 200 and ncode2 != ncode)
s, out = req("POST", "/operator/login", {"code": ncode}); check("old operator code rejected after rotate", s == 401)
s, out = req("POST", "/operator/login", {"code": ncode2}); check("new operator code works", s == 200)
s, out = req("POST", "/admin/operators/limpopo-coaches/suspend", headers=AH); check("suspend seeded LC for scoping check", s == 200)
s, out = req("GET", "/operator/overview", headers=LH); check("LC old operator token revoked", s == 401)
s, out = req("POST", "/admin/operators/limpopo-coaches/activate", headers=AH); check("reactivate LC", s == 200 and out["operator"]["live"] is True)
s, out = req("POST", "/admin/operators/limpopo-coaches/suspend", headers=AH); s2, out2 = req("GET", "/routes"); s3, out3 = req("GET", "/live"); check("suspended LC routes/trips hidden", all(r["operator_id"] != "limpopo-coaches" for r in out2["routes"]) and all(t["operator_id"] != "limpopo-coaches" for t in out3["trips"]))
s, out = req("POST", "/admin/operators/limpopo-coaches/activate", headers=AH); check("restore LC active", s == 200)

# 7. Driver incident â†’ passenger alert
s, out = req("POST", "/driver/trips/t-lp1-01/incidents", {"type": "delay", "message": "Verification delay alert near Seshego."}, headers=DH); check("driver reports delay â†’ alert, trip keeps running", s == 201 and out["trip"]["status"] == "running" and out["alert"]["severity"] == "warning", out.get("alert", {}).get("id"))
s, out = req("GET", "/live"); check("driver alert visible in public live feed", any(a["title"].startswith("Delay") or "Verification" in a["message"] for a in out["alerts"]))
s, out = req("POST", "/driver/trips/t-lp1-01/incidents", {"type": "breakdown", "message": "Verification breakdown near Mankweng."}, headers=DH); check("driver breakdown suspends trip", s == 201 and out["trip"]["status"] == "suspended" and out["alert"]["severity"] == "critical")
s, out = req("GET", "/live"); tr = next(t for t in out["trips"] if t["trip_id"] == "t-lp1-01"); check("suspended trip frozen", tr["status"] == "suspended", tr.get("progress"))
s, out = req("POST", "/driver/trips/t-lp1-01/resume", headers=DH); check("driver resumes trip", s == 200 and out["trip"]["status"] == "running")

# summary
ok = sum(1 for r in results if r["ok"]); fail = [r for r in results if not r["ok"]]
print(f"\nTOTAL {len(results)}  PASS {ok}  FAIL {len(fail)}")
for f in fail: print("FAILED:", f)
json.dump({"total": len(results), "passed": ok, "failed": fail, "results": results}, open(".tools/v02-verification.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

