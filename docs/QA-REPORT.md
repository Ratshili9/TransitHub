# TransitHub — QA Report

> **This file has two parts.** **Part A** is the v0.2 Limpopo-launch verification (18 Dec 2026, run by the Lead after the v0.2 QA subagent failed repeatedly with transport errors). **Part B** is the original independent v0.1 audit (17 Dec 2026) — kept as history; its verdict, counts and defect list apply to **v0.1 only**.
>
> **Part A update (18 Dec 2026, evening):** the **PostgreSQL/Supabase adapter** was implemented and verified against a local PostgreSQL after Part A was first written — see **§A0**. Hosted Supabase cutover remains pending founder credentials. This turns the earlier "Postgres adapter not implemented" caveat into "implemented & locally verified; hosted cutover pending".

---

# Part A — v0.2 Limpopo Launch: Verification Update (18 Dec 2026)

| | |
|---|---|
| **Scope** | v0.2 build: Limpopo network + new icon, staff auth & scoping, public driver/operator profiles, rider reports, Admin console (operators/ads/regions/reports), operator Drivers/Reports, driver login, updated booking/pass/profile. |
| **Verdict** | **GO WITH CAVEATS for the January Limpopo pilot.** Core passenger → driver → operator → owner loop, role scoping, onboarding/suspension, reports, ads and regions are verified at API level; all 17 screenshots and 14 routes render cleanly in the browser. **PostgreSQL/Supabase support is implemented & verified against a local PostgreSQL** — 6 integration tests (incl. concurrent double-spend, idempotent retry, restart persistence) and 78/78 API checks on a Postgres-backed uvicorn (§A0); **SQLite** remains the default and is deploy-ready. **Still pending:** hosted Supabase cutover / public URL (founder credentials) and Docker image build; UI click-throughs for some new Admin/Operator modal actions were not exhaustively exercised (see §A2). |
| **Who verified** | **Lead** (author of the scaffold/contracts — not independent). The v0.2 `qa` subagent could not complete its audit because of repeated subagent-transport failures; its independent v0.1 work is Part B. Treat this section as *build verification*, not an independent audit; a short independent pass on the new Admin/Operator/driver flows is recommended before real riders. |
| **Environment** | Windows 11 · Python 3.10.10 · Node 24.12.0 · Chrome 159 (headless, Playwright-core) · FastAPI 0.128.8 · SQLite (`backend/data/transithub.db`, schema v3) · v0.2.0 |
| **Tests run** | `cd backend && python -m pytest -q` → **121 passed** on SQLite (24.96 s on 18 Dec; fresh temp DB per test). `TEST_DATABASE_URL=<local pg> python -m pytest tests/test_postgres.py -q` → **6 passed** against a local PostgreSQL (pgserver; 18 Dec). `QA_BASE_URL=http://127.0.0.1:8022 python scripts/qa-api-v02.py` → **78/78 PASS** against a Postgres-backed uvicorn on a fresh PG DB; the same script on SQLite (`:8021`) → **78/78**. `python scripts/qa-smoke.mjs` → 14 routes render, no pageerrors/console errors. `node scripts/qa-shots.mjs` → 17 screenshots from a real fresh-wallet flow, 0 browser errors. |
| **Artifacts** | `docs/screenshots/01…17` (recaptured 17–18 Dec 2026), `scripts/qa-api-v02.py` (accepts `QA_BASE_URL`), `backend/tests/test_postgres.py`, `backend/app/db_pg.py`, `backend/supabase/schema.sql` + `README.md`, `scripts/qa-shots.mjs`, `scripts/qa-smoke.mjs`; 121 SQLite + 6 Postgres tests. Raw verification JSON lived in the git-ignored `.tools/` folder. |

## A0. PostgreSQL / Supabase adapter — implemented & verified locally (18 Dec 2026)

**What was delivered:** `backend/app/db_pg.py` (psycopg 3 adapter: `?`→`%s`, `BEGIN IMMEDIATE`→`BEGIN`, dict rows with `row[0]`, `executescript`, `prepare_threshold=None` for Supabase's transaction pooler); `db.py` selects Postgres when `DATABASE_URL` is set (`TH_DB_PATH` ignored) and creates/version-checks/seeds the schema on first boot (`schema_version` in `meta`; `TH_RESET=1` drops only TransitHub's tables); `passes.py` takes `SELECT … FOR UPDATE` on the wallet row (and pass row for cancel) before re-checking idempotency/balance/status, closing the double-spend and concurrent-idempotent-retry races; `schema.sql` matches the code; `tests/test_postgres.py` (6 tests); `backend/requirements.txt` adds `psycopg[binary]` (dev-only `pgserver` in `requirements-dev.txt`).

**Evidence (local bundled PostgreSQL via `pgserver` on 127.0.0.1:61757, fresh schema per test):**
1. `pytest tests/test_postgres.py -q` → **6 passed in 5.20 s**: (a) seed/public reads + operator profile + admin/operator/driver logins + driver-trip scoping/role boundaries; (b) wallet→PIN→quote→2-pax purchase (30)→manifest→board (onboard 38, 84%)→cancel-after-board refused→anonymous report→operator resolve (other operator 404)→unboarded cancel/refund→wrong PIN/long-distance/stop-order rejected; (c) admin overview, ad create/click/pause/delete, region toggle, onboard "Mopani Bus Co" from starter (3 routes/5 buses/5 drivers), operator login, driver code rotate, suspend (hidden + old token 401 + login 403 `OPERATOR_SUSPENDED`) → activate, operator rotate, admin resolves seeded report; (d) **concurrent double-spend** — 30 credits left, two simultaneous 30-credit buys → exactly one 201 + one 402, balance 0, 2 passes total; (e) **concurrent idempotent retry** — same `Idempotency-Key` in two threads → both 201 with the same pass id, one −15 fare, balance 105; (f) **restart persistence** — buy a pass, restart without `TH_RESET` → wallet 105 + pass + PIN persist; restart with `TH_RESET=1` → fresh seed (wallet 120, 0 passes, 8 trips).
2. **Full API suite on Postgres:** `scripts/qa-api-v02.py` against a Postgres-backed uvicorn (`:8022`, fresh PG DB) → **TOTAL 78 PASS 78 FAIL 0** — auth/scoping, booking→manifest→board, reports, onboarding-clone→suspend→activate→rotate, ads, regions, driver incidents/resume.
3. `pytest -q` (SQLite) → **121 passed**; the 6 Postgres tests are collected and skipped when `TEST_DATABASE_URL` is unset.

**Not verified:** a **hosted Supabase project** (no account/credentials in the build environment) — the adapter has only run against local PostgreSQL (same wire protocol; pooler/SSL/IPv6 differences are the residual risk; cutover steps in `DEPLOYMENT.md` §2 / `backend/supabase/README.md`); Docker image build.

## A1. What was verified (Lead, 17–18 Dec 2026)

### API — 78/78 checks (isolated fresh DB; `scripts/qa-api-v02.py`)
- **Seed/public (9):** health `0.2.0`; 9 regions (Limpopo live, 8 coming soon); 2 operators (Polokwane Metro, Limpopo Coaches); routes LP1–LP3 + LC1–LC3; 8 live trips + 3 alerts; every `LiveTrip` embeds `driver` (experience, rating, bio, languages) + `operator` (since, area, rating; no `access_code` leaked); operator profile (routes/drivers/stats); 2 seeded Sponsored ads.
- **Auth (8):** wrong admin code → `401 INVALID_ADMIN_CODE`; admin login; PM/LC operator logins; driver login `412806` → Tebogo Mokoena (9 yrs); wrong driver code → `401`; operator endpoint without token → `401`; operator token on admin endpoint rejected.
- **Scoping (4):** driver sees only `t-lp1-01`; other driver's trip → `403 NOT_YOUR_TRIP`; PM overview = 5 buses/3 routes; LC = 3 coaches/3 routes with its own alert.
- **Passenger booking → manifest → board → report (16):** fresh wallet 120; PIN; quote 30 for 2 pax LP1; buy → 90 credits, active pass, 4-digit code; **manifest shows the pass at Flora Park, 2 passengers, get off Mankweng Hospital, matching code**; Board → onboard 38; cancel-after-boarding → 409; report created (`RPT-…`, anonymous), visible to own operator only, resolve with note works, other operator gets 404; cancel-before-boarding refunds (wallet 90 after 120−30−15+15); stop-order, wrong PIN, long-distance booking all rejected correctly.
- **Operator drivers (7):** list 5 PM drivers with codes/trips; add driver + assign to `t-lp1-02`; rotate code; new driver signs in and sees only `t-lp1-02`; deactivate → trip unassigned, old token 401, login 403 `DRIVER_INACTIVE`.
- **Admin (23):** overview KPIs incl. `active_alerts`; **Ads** create → public → click counter → pause hides → delete; **Regions** Gauteng live → coming soon; **Onboard operator** "Waterberg Bus Co" from Polokwane Metro starter → 3 cloned routes, 5 buses, 4 assigned drivers (one template trip had been unassigned by an earlier test step), live=true, cloned routes public, generated code logs in; **suspend** → hidden from `/operators` + `/routes`, login 403 `OPERATOR_SUSPENDED`, old token 401; **activate** → visible; **rotate code** → old dead/new works; suspend seeded LC → routes/trips hidden, old token revoked → reactivate restored.
- **Driver incidents (5):** delay → warning alert, trip keeps running, alert visible in public `/live`; breakdown → critical alert + trip suspended/frozen; resume → running.

### Browser — screenshots & smoke (17–18 Dec 2026)
- `scripts/qa-shots.mjs` ran the real story on a fresh seed: fresh wallet → Home (Limpopo, Sponsored, new icon) → Live map → select bus (driver + operator cards + Report) → LP1 route detail → buy 2-pax pass (Flora Park → Mankweng Hospital, Bus 101, PIN 4821, 30 credits) → boarding pass (`TH-CKQV2J`, code 4658) → operator profile → filled Report a concern sheet → driver sign-in (`412806`) + console → operator sign-in (`PM-7K4Q2X`) + Overview/Drivers/Reports → owner sign-in + Overview/Operators/Ads/Regions → guide → wallet (90 credits). **0 pageerrors / 0 console errors**; all 17 files saved in `docs/screenshots/`.
- Driver login flow checked in a separate Playwright run: `/driver` login → code `412806` → "Molo, Tebogo", 1 trip (Bus 101) → console `/driver/trip/t-lp1-01` (Tebogo Mokoena · 9 yrs driving), 0 errors.
- `scripts/qa-smoke.mjs` on :8000: `/`, `/routes`, `/routes/lp1`, `/routes/lc1`, `/map`, `/operators/polokwane-metro`, `/guide`, `/alerts`, `/wallet`, `/profile`, `/book/lp1`, `/driver`, `/operator`, `/admin` all render with correct titles; no page/console errors (the 4 unauthenticated consoles correctly show their sign-in screens).

### Defects found & fixed during v0.2
1. **Map tiles (fixed):** OSM public tiles returned 103-byte rate-limit responses after the day's demo traffic; switched `TransitMap` primary to **Esri World Street Map** with OSM fallback, recaptured 02/03. (CARTO remains unusable without a key.) **Residual:** Esri is a demo-grade tile source; use a licensed tile provider for production.
2. **`isAuthError` typing (fixed):** plain `Error` from polling vs `ApiError`; widened signature; driver login/guard now typechecks & works.
3. **Admin overview KPI (fixed):** added `active_alerts` to `kpis` (type + test + contract note).
4. **Test expectations corrected to contract-correct behaviour (not product bugs):** expected alightings includes boarded + active (11 on LC1); starter clone counts = template's trips (PM 5 buses; if a template trip's driver is unassigned, fewer cloned drivers); seed driver mapping Masingita/Masingita; driver-token vs operator-token negative test; ad window test needs ends>starts; loop position tolerance. Two Lead verification-script assumptions were corrected (refund arithmetic 90; clone drivers 4 after an earlier unassign) — final run 78/78.

## A2. Not verified / gaps (be honest)

- **Independent QA of the new v0.2 surfaces did not happen** (transport failure). Admin/Operator/Driver UI *modal interactions* — onboarding wizard submit, suspend/activate buttons, rotate-code dialogs, add-driver modal, resolve-report modal, ad composer, region toggles — were exercised through the API (78 checks) and visually confirmed in the captured views, but **not all were clicked end-to-end in the browser** by the Lead. A short manual click-through (or an independent QA pass) is recommended before the pitch.
- **Hosted Supabase cutover is NOT done.** The adapter + schema + tests exist and pass against a local PostgreSQL (§A0), but no hosted Supabase project has been used (no credentials); pooler/SSL/TLS cutover is untested on a real Supabase URI. The Postgres acceptance criterion in API-V0.2 §8 is now met locally; the hosted part is pending.
- **Cloud hosting is not provisioned.** No public URL. `Dockerfile` / `render.yaml` were written but **not built** (Docker daemon was not running and no host account exists). SQLite single-host and Postgres cutover are both documented and the app paths are verified locally; the hosted deployment itself is not.
- **No formal accessibility audit** for v0.2's new forms/login/admin screens; contrast tokens from v0.1 retained (LP2 darkened, amber/red tokens fixed). `Escape`/focus behaviour of the Admin/Operator modals was not independently verified.
- **Not tested:** real devices/browsers, screen-reader sessions, PWA install prompt, multi-tab concurrency, long soak, alert expiry over hours (seeded alerts expire; restart with `TH_RESET=1` refreshes), report-rate-limit UI message, wrong-code UI on driver/operator/admin login (backend 401/403 verified), 360px overflow on the new Admin/Operator/Driver screens (operator agent reported tsc + pre-backend responsive work; Lead verified 390/1440 screenshots only).
- **Seed data is demo content** — fictional operators/drivers/routes/ratings/bios/ads/reports; must be replaced before real riders.
- **Pilot-grade auth** — shared rotatable owner/operator/driver codes, no 2FA, no login rate limiting. Rotate all demo codes before any live use.

## A3. Residual pilot blockers (unchanged, now including v0.2)

Open staff/owner endpoints are gone (tokens now enforced), but: shared codes instead of individual accounts; no 2FA/login throttling; owner code via env (single admin, no audit log); no PIN/account recovery; demo credits only / no PSP; simulated buses; no real AVL/GPS; reports one-way (no rider acknowledgement); no formal a11y/POPIA review; **hosted Supabase cutover (Postgres adapter is done & locally verified) + hosted deployment + backups not yet done**; map tiles are demo-grade; UI click-through gaps in A2.

## A4. Recommendation

**Proceed with the Limpopo pilot demo on a single SQLite host for January**, while completing before real riders: (1) rotate every demo code & set a strong `TH_ADMIN_CODE`; (2) deploy via Docker/Render on an HTTPS host with a persistent disk and test it; (3) run a 30-minute independent click-through of Admin/Operator/Driver modal flows; (4) when going beyond SQLite: create the Supabase project, set `DATABASE_URL` and run the cutover/smoke list (`DEPLOYMENT.md` §2; adapter is implemented and locally verified); (5) replace fictional operators/routes with real Limpopo pilot data.

---

---

# Part B — TransitHub v0.1 Independent QA Report (historical, 17 Dec 2026)

| | |
|---|---|
| **Test window** | 2026-12-17 19:14 – 19:46 SAST (UTC+2) · **QA-01 fix retested 19:47 – 19:50 SAST** · report revised 19:50 SAST |
| **Commit / state** | Branch `main`; audited as a working tree and committed immediately after QA sign-off as **`v0.1.0-pilot`** (see `git log`). Original audit: `frontend/dist` built 19:12:55 SAST. **Final build retested:** `tokens.css` 19:43:48, `driver.css` 19:44:01, `frontend/dist` rebuilt 19:44:10, `backend/app/seed_data.py` + `tests/test_public.py` 19:44:53 (JM2 `#B45309`), README/docs corrected 19:48. QA made **no app/test/doc edits**; only this file was written. |
| **Environment** | Windows 11 Home 10.0.26300 · PowerShell 7 · Node v24.12.0 · Python 3.10.10 · FastAPI 0.128.8 / uvicorn 0.40.0 / Pydantic 2.12.5 · Chrome 159.0.8154.59 (headless) |
| **Backend under test** | Isolated `uvicorn app.main:app` on **127.0.0.1:8011**, temp DB `%TEMP%\th-qa-20261217.db` (retest: `th-qa-final-20261217.db`), `TH_RESET=1`, serving the production `frontend/dist`. Lead's demo on `:8000` was never touched; `npm run build` was not run. |
| **Tester** | `qa` (independent QA agent) — not an author of the application code |

---

## 1. Verdict: **GO WITH CAVEATS**

The v0.1 pilot demo is coherent and works end to end **for real**: an independent passenger → driver → operator → passenger loop passed on a pristine database — wallet 120 → set PIN → buy a 2-passenger pass → matching code appears at the right boarding stop on the driver manifest → board/alight → walk-ups → crowding → driver Delay and Breakdown alerts reach passenger screens in ~2–5 s → breakdown suspends and freezes the bus → Resume → operator KPIs/activity/fleet move → operator Diversion reaches passenger Home and `/alerts` → resolve hides it. All 77 backend tests pass on rerun. PWA install assets, service-worker shell caching, offline shell, deep-link refresh, unknown-ID states and ownership checks on passes all behaved as documented. The 98 browser/API checks resolved to **98 PASS / 0 FAIL** after retest. **No open defects.**

**QA-01 resolved:** the one accessibility finding from the original audit (token-level WCAG AA contrast: 129 of 478 sampled text elements below 4.5:1 on the pre-fix build) was fixed by the Lead in the final build (darker light/dark tokens + JM2 route colour `#D97828 → #B45309`) and **independently retested by QA on a fresh `:8011` DB against the rebuilt `frontend/dist`**: **0 of 419** text elements below AA across the five core states, plus **0 of 195** in an add-on pass (driver dark incident sheet, driver dark end-trip sheet, `/alerts`, `/profile`) → **0 of 614** sampled text elements below AA. (Lead's independent run on `:8000`: 426 measured, 0 below AA.) **QA-02 / QA-03 / QA-04** documentation findings are corrected in the final README (verified: updated walkthrough lines 127–128, accessibility table line 151, repo map line 200, and the report linked at lines 198/220/248).

**Caveats:** the pilot limitations stay exactly as documented — open driver/operator endpoints, device-only wallet with no PIN/account recovery or rate limiting, demo credits only, simulated buses/ETAs and seeded occupancy/analytics, and no screen-reader/real-device/formal WCAG 2.2 AA audit. Those are **pilot blockers: never expose this build publicly**. QA-01's contrast retest is a spot-check on five core states + four add-on surfaces, not a full accessibility certification.

| Counts | |
|---|---|
| Checks executed (browser + API, scripted and probed) | **98** → **98 PASS, 0 FAIL** (A07 retested PASS on final build) |
| Backend `pytest` (rerun by QA) | **77 passed** — 42.06 s original build; **17.41 s on final build** |
| Defects | **0 open** — 0 Blocker · 0 Major · 0 Minor open. QA-01 (Minor a11y) **fixed in final build & retested**; QA-02/03/04 docs corrections **applied** |
| QA-01 contrast retest | **0 below AA / 614 text elements** (QA: 419 core states + 195 add-on; Lead: 426/0 on `:8000`) |
| Observations / polish (not defects) | 4 (OBS-01…04) |
| Raw automation note | First scripted pass recorded 85/98: 12 "fails" were wrong assumptions in the QA harness/state (exact-text vs aggregate, stale state between sections, case-sensitive regex, expected 4xx console logs) and were re-verified with targeted probes → PASS; 1 was genuine (QA-01, now fixed & retested). Every reclassification is explained in the matrix. |

---

## 2. Scope & method

- **Black-box, independent:** fresh Chrome contexts for each persona; state driven through real UI except where noted (API used to drain credits for the insufficient-credits case and to inspect contract state). No application source was read for expected values; interfaces were judged against `README.md`, `docs/PRODUCT.md`, `docs/DESIGN.md`, `docs/API.md` and what the screens actually say.
- **Isolation:** own backend on `:8011` with `TH_DB_PATH` temp DB + `TH_RESET=1`; every destructive step confined to that DB. State was reset once mid-audit to rerun the core loop cleanly.
- **Tools:** Playwright-core driving system Chrome (`.tools/node_modules/playwright-core`, dev-only, outside app deps); Node `fetch` for API checks; Python `sqlite3` for DB/hash inspection; pytest for the backend suite.
- **Views:** passenger at 390×844 and 360×800 (large-text pass too); driver at 390/360; operator at 1440/1280/1024/900/768/390; keyboard-only booking; `prefers-reduced-motion`; offline via Playwright `context.setOffline(true)`.
- **Evidence artefacts** (git-ignored dev tooling, not shipped): `.tools/qa/{core,browse,booking,driver2,operator2,a11y,tech,contrast}-results.json`, `.tools/qa/contrast.json`, 30 screenshots in `.tools/qa/shots/`.
- **Post-fix retest (19:47–19:50 SAST):** new isolated backend on `:8011` with a fresh temp DB (`th-qa-final-20261217.db`, `TH_RESET=1`) serving the rebuilt `frontend/dist`; `contrast.mjs` (five core states) + `contrast-sheet.mjs` (dark driver sheets, `/alerts`, `/profile`) → 0 below AA; `qa-smoke.mjs` on 12 paths → all render; `pytest -q` → 77 passed; fresh-seed API check → JM2 `#B45309`, 5 routes, 7 trips, 3 alerts; README link checker → 19 local links, 0 missing. Evidence: `.tools/qa/contrast-retest.json`, `.tools/qa/contrast.json` (now the 419/0 run; pre-fix A07 detail remains in `.tools/qa/a11y-results.json`), 30 screenshots incl. `26-driver-incident-sheet-retest.png`, `27-driver-end-sheet-retest.png`.
- **Time-boxed out:** see §8; nothing that blocks the demo.

---

## 3. Results matrix

Legend: **PASS** = observed as expected · **FAIL** = defect · **OBS** = observation/doc mismatch (not a functional failure). "Adjudicated" rows had a harness assumption corrected and were re-verified by a focused probe (evidence quoted).

Rows C00–C23, B01–B14, K01–K16, D01–D06, O01–O08, A01–A06 and A08–A09 were executed on the **original build** (dist 19:12:55). The QA-01 fix changed only shared colour tokens, one route colour in the seed and tests — no flow logic — and the **final build** was retested for contrast (A07), 12-path smoke, fresh-seed counts/JM2 colour and the backend suite; those retest results are in A07, §3.7 and the header. QA did not rerun the full 98-check matrix on the rebuilt dist (Lead asked for a contrast retest; the fixes are presentation/seed-colour only).

### 3.1 Core demo loop — 32/32 PASS (`core.mjs`, fresh 390 px context, pristine DB)

| Check | Expected | Result | Evidence |
|---|---|---|---|
| C00–C02 baseline | Jozi 5 fleet/3 routes; fresh wallet 120, PIN unset; Home alert strip + live cards | PASS | `fleet=5 routes=3`; device wallet `credits=120 pin_set=false`, 1 welcome txn; Home shows "M1 northbound delays", 5 live route cards |
| C03–C05 book 2 pax | Orlando Stadium→Park Station, Bus 412, total 30, CTA "Set PIN & pay 30 credits" → pass page shows code/ref/2 pax/stops | PASS | Selection `board=orlando-stadium alight=park-station trip=t-jm1-01 total="30 credits"`; `201`, ref **TH-2QRU2X**, code **5256**, 2 pax, 30 cr, `t-jm1-01`; `/pass/pass-6c9367a5f214` shows code, ref, "2 passengers", Park Station |
| C06 wallet after pay | 90 credits, PIN set, one −30 fare, active pass | PASS | `credits=90 pin_set=true`, txn `fare −30`, active `TH-2QRU2X`; Wallet UI shows ref, 90, −30 |
| C07–C08 driver manifest | 7 trips; pass grouped under Orlando Stadium with 2 pax, "get off at Park Station", matching code | PASS | UI `ref=true code=true pax2=true stop=true dest=true`; API `expected_boardings=5`, onboard 36/45, expected alightings `Park Station:6 · Ellis Park:2` |
| C09–C09b Board | Pass `boarded`; onboard 36→38; occupancy 80%→84%; pass card switches to "On board" | PASS | `200`, `passStatus=boarded`, onboard `36→38`, occupancy `84%`; expected-alightings aggregate **not** changed by Board (seed 4 → after buy 6 → after board 6; see QA-02) |
| C10–C11 operator KPIs | Passes sold +1, credits redeemed +30, passengers today +2, fleet onboard 38, activity shows sale + boarding | PASS | baseline→after: passes `11→12`, credits `313→343`, pax `292→294`; fleet onboard 38; activity "2 passengers boarded · JM1 \| Pass TH-2QRU2X sold · JM1 · 2 pax"; overview UI shows KPIs + Bus 412 |
| C12–C13b Alight, walk-ups, floor | Alight → completed, onboard back to 36; +1 boarded → 37; +1 alighted → 36; alight beyond onboard rejected | PASS | `completed`, onboard 36; walkups `38→39` board, `5→6` alight; 2nd over-alight `409 NOT_ENOUGH_ONBOARD` ("Only 2 people are estimated on board…") |
| C14 crowding | "Full" selected, `aria-pressed=true`, summary `crowding=full` | PASS | `crowding=full`; aria-pressed: Seats `false`, Standing `false`, Full `true` |
| C15–C15b driver Delay | 201 warning `delay` alert, trip stays **running**, passenger `/alerts` updates without reload | PASS | `201 delay/warning/driver`, trip `running`, "QA delay on JM1" appeared on passenger `/alerts` within the 7 s wait; driver list shows own alert |
| C16–C17 Breakdown + Resume (t-jm2-02) | 201 critical, trip **suspended**, bus frozen, UI "Trip suspended" + Resume; passenger sees alert; Resume → running and moving | PASS | `201 critical`, status `suspended`, progress `0.7997→0.7997` over 2.3 s, UI suspended + Resume; passenger saw "QA breakdown on JM2"; Resume → `running`, progress `0.80204→0.80798` |
| C18–C20 operator alert lifecycle | Publish Diversion JM1 in Alerts workspace → 201 warning operator alert; passenger `/alerts` auto-updates & Home strip shows it; Resolve → API gone, auto-hidden on `/alerts` and Home | PASS | `201`, `alert-006`, `diversion/warning/operator`, route `jm1`, "Alert published"; `/alerts` auto-seen and Home strip shown; resolve `200`, `apiGone=true`, `paxAutoGone=true`, `homeGone=true` |
| C21–C22b operator state | Overview reflects session; Highveld = 2 coaches/2 routes; operator choice persists reload | PASS | passes `11→12`, active alerts 4, `hourly_boardings` 18 pts sum 295; Highveld `Coach 501, Coach 507`; after reload still Highveld |
| C23 console/page errors | None on passenger/driver/operator pages across the loop | PASS | 0 pageerrors, 0 console errors |

### 3.2 Passenger browse — 14/14 PASS (`browse.mjs` + probes; 390 px)

| Check | Expected | Result | Evidence |
|---|---|---|---|
| B01 Home | Transport chooser (Bus live, Taxi/Train disabled "Soon"), "Where are you going?", guide card, live cards, no overflow | PASS | taxi/train disabled, 5 live cards, guide + search links, overflow 0 |
| B02 alert strip | Seed strip shows latest alert + "+N more" → `/alerts` | PASS* | Fresh probe: "M1 northbound delays" + "+2 more"; after session "+4 more", navigated `/alerts` (count tracks 5 active alerts) |
| B03–B05 routes filters/search | 5 routes; `?kind=long_distance`→2; `?operator=jozi-metro`→3; combined→empty state; search "Durban"→HC1; "zzzz"→empty; clear→5; chips update URL | PASS* | all=5, long=2, jozi=3, cards=0 on `kind=local&operator=highveld-coaches` with friendly empty state; Durban=1 (HC1), zzzz=0, clear=5; chips → `?kind=long_distance`, `+&operator=highveld-coaches`; "All" clears only kind (operator stays filtered: 2 cards) — as designed |
| B06 JM1 route detail | 15 credits ≈ R15, "Every 12 min", "Mon–Sun · 05:15–22:30", 6 stops, seeded alert, map preview, CTA → `/book/jm1` | PASS | all text true; `bookLinks=1`; Leaflet preview; "M1 northbound delays"; overflow 0 |
| B07 HC1 long-distance | Booking note, counter steps, no pay CTA, no `/book/` link, 5 stops | PASS | "Seat reservations open in Phase 2 — buy at the counter for now.", "How to book this coach", `bookLinks=0`, `payButtons=0`, "5 stops" |
| B08–B09 map | 5 local buses with `aria-pressed` list equivalent; long-distance toggle → 2 coaches; select from list and from map marker opens detail | PASS | list buttons 5, `aria-pressed false→true`, detail close button present; markers have `role=button` ("Bus 418 on JM1, next stop Ellis Park"), click opens detail; long toggle → 2 coaches |
| B10 map `?route=` | `?route=hc1` switches to long-distance and opens Coach 501; `?route=jm1` selects Bus 412 and shows its detail | PASS* | `hc1`: 2 coach buttons + Coach 501 detail; `jm1`: "Bus 412 shown" detail, 5 local buses in list (filter is kind, preselection is by route — matches DESIGN "pre-select that route's bus/filter") |
| B11 guide | 6 anchors exist & jump; FAQ `<details>` expands; paying-for-someone/full-bus sections | PASS | anchors `steps,paying-for-someone,full-bus,plans-change,safety,faq`; FAQ opened; hash `#faq`; overflow 0 |
| B12 alerts page | 3 seeded alerts, types/severity as text, "Operator update", expiry, "How alerts work" | PASS* | Fresh probe: "3 active alerts" with "M1 northbound delays", "Durban coach departs from Bay 4", "Roadworks near Crown Mines"; after session 5 (3 seed + QA delay + QA breakdown) |
| B13 unknown ids | `/routes/nope` friendly; unknown path 404 page | PASS* | "We can't find that route …" and "This stop doesn't exist … Let's get you back on route." with recovery links |
| B14 console | No unexpected errors | PASS* | Only the expected 404 resource log from the intentional `/routes/nope` probe; 0 pageerrors |

### 3.3 Booking edges, wallet, PIN, profile — 17/17 PASS (`booking.mjs`, 390 px, fresh device)

| Check | Expected | Result | Evidence |
|---|---|---|---|
| K01 first purchase sets PIN | JM3 Clearwater Mall→Park Station, 12 cr, PIN 4821 → 201, balance 108, PIN set | PASS | `201`, ref TH-A6USTY, `credits=108`, `pin_set=true` |
| K02 wrong PIN | Inline error, no charge, still 1 pass | PASS* | 1 POST → 401; probe: alert "That PIN doesn't match. Try again.", `aria-invalid=true`; credits 108, passes 1 (RAW script looked for `.book-error`; actual is `.book-pin__error` role=alert) |
| K03–K03b cancel + refund | Confirm sheet → cancelled, +12 refund, wallet 120; UI shows refund/cancelled pass | PASS | sheet "Cancel this pass? You'll get 12 credits back…"; `200`, status `cancelled`, wallet 120, txn `refund +12`; wallet UI has ref + refund |
| K04–K05 blocked/unknown | `/book/hc1` blocked info-only; `/book/nope`, `/pass/pass-nope`, `/driver/trip/t-nope` friendly | PASS | "Seat bookings aren't open yet", Phase-2 note, 0 pay CTA/PIN fields; "We couldn't find that route", "We couldn't find that pass", "Trip not found" |
| K06 insufficient → inline top-up | After 90-cr API pass (balance 30), a 45-cr pass shows "Not enough credits yet", "Short by 15 credits", CTA disabled; +20 → 50 → "Pay 45 credits" → 201 → balance 5 | PASS | `before=120 → mid=50 → end=5`; CTA "Not enough credits" disabled; short-15 true; top-up 200; pass pax 3 |
| K07 passenger bounds | 6 max with group-limit note, 1 min | PASS | add disabled at 6 + "A group can be up to 6 people…"; remove disabled at 1 |
| K08 changing boarding stop | Invalid alighting is cleared/reset; no dead-end at last stop | PASS* | Orlando→Park, then board=Park Station → alight auto-reset to **Ellis Park** (only valid stop); Ellis Park is not offered as a boarding radio (last stop excluded) — safe by design |
| K09–K11 top-up, double-click, idempotency | 3 top-up options; +50 → 55; rapid double-click = 1 POST/one charge; same `Idempotency-Key` twice = same pass, one deduction | PASS | topup options 3, +50 → 55; double-click: `passPOSTs=1`, 55→42, one new pass; idempotency: `201,201`, same pass TH-CY72KP, 42→30 |
| K12 change PIN | Wrong current rejected inline; correct current + new PIN saved; old PIN 401, new PIN 201 | PASS | alert "That current PIN doesn't match. Try again."; save `200`, "PIN updated"; old `401 INVALID_PIN`, new `201` |
| K13 profile name | Save "Thandi QA" → "Name saved.", API updated, persists | PASS | `display_name="Thandi QA"`; after reload still shown ("Hi, Thandi QA") |
| K14 larger text | Toggle + persist; no horizontal overflow at 360/390 across 10 pages incl. driver | PASS | `data-text-size=large`, localStorage `large`, `aria-checked=true` after reload; overflow **0** at 360 and 390 on `/`, `/routes`, `/routes/jm1`, `/wallet`, `/profile`, `/map`, `/guide`, `/alerts`, `/driver`, `/driver/trip/t-jm1-01` |
| K15 Reset this device | Confirm sheet → new device id, fresh 120-credit guest wallet | PASS | device changed; `credits=120 passes=0 pin_set=false display_name="Guest rider"`; Home "120", "Molo, rider" |
| K16 console | No unexpected errors | PASS* | Only expected 403 resource log from the wrong-current-PIN probe |

### 3.4 Driver console — 6/6 PASS (`driver2.mjs` + `core.mjs`, 390/360 px)

| Check | Expected | Result | Evidence |
|---|---|---|---|
| D01 trip list | All 7 trips/consoles, running count, live-updated banner | PASS* | 7/7 labels present, 7 `/driver/trip/` links, "Live · updated just now"; running text is "7 RUNNING NOW of 7 trips" (regex order assumption only) |
| D02 End confirm / cancel | "End this run?" sheet with warning; "Keep running" leaves trip running | PASS | sheet text + "Active passes will expire…"; closed; trip `running` |
| D03 End trip | 200 → completed, active passes expire, live feed drops it; UI ended + Start new run | PASS | `200`, manifest trip `completed`, 3 active before → seed boarded pass `completed`, 3 expired (not listed); UI "This run has ended", "Start new run" |
| D04 Start new run | Confirm sheet → running, progress ~0, walkups 0/0, crowding `seats`, no carried passes | PASS | "Start a new run?"; `200`; `running`, progress 0.005, walkups `0/0`, crowding `seats`, passes 0; UI "Trip is running" |
| D05 responsive | Overflow 0 at 390 and 360 for list + 3 trip consoles | PASS | all eight `w/page` values = 0 |
| D06 console | No errors | PASS | 0 console/page errors |
| (also K05) | Unknown trip → friendly "Trip not found" | PASS | included in K05 |

### 3.5 Operator dashboard — 8/8 PASS (`operator2.mjs`, 1440 px, plus probes)

| Check | Expected | Result | Evidence |
|---|---|---|---|
| O01 KPIs + chart | KPI values match API; chart total = sum(hourly_boardings); aria-label carries total; 18 points | PASS | API `{passengers_today:295, passes_sold_today:17, credits_redeemed_today:515, on_time_percent:92, active_alerts:4}`; sum 295; chart text + aria-label "Total 295 boardings"; 18 points; overflow 0 |
| O02 views + `?view=` | Fleet/Routes/Alerts/Overview update URL and content | PASS* | `?view=fleet` 5 table rows; `?view=routes` links `/routes/jm1,jm2,jm3`; `?view=alerts` composer; Overview `/operator` (strict-mode violation from duplicate mobile+desktop nav; fixed with `:visible`) |
| O03 links + switcher | `/` and `/driver` links; Highveld = 2 coaches/2 routes | PASS | links present; switch → Highveld, Coach 501/507 |
| O04 modal composer | "New service alert" dialog; empty submit shows title+message errors, focus title, stays open; fill JM3 Info → 201, close, toast + list | PASS* | errors both true, focus `_r_4_-title`; `201 info/info`, alert-007; closed; "Alert published"; list shows — previous run failed because operator persistence was still Highveld (no `jm3` option) |
| O05 optimistic resolve | Alert disappears from panel before the resolve response, then stays gone | PASS* | Probe with resolve delayed 1.7 s on "QA delay on JM1": resolve button `1→0` and panel text gone at **~150 ms**; response `200`; toast "Alert resolved — passengers no longer see it."; `/api/live` gone. RAW check looked at whole body, which still contained the title in Recent activity → false fail |
| O06 inline composer validation | Empty publish blocked with field errors, no request, no new alert; driver incidents listed | PASS | title+message errors; `posts=0`; active alerts 5→5; "Driver incident" shown |
| O07 responsive | No horizontal overflow at 1440/1280/1024/900/768/390 on all 4 views; mobile switcher works at 390 | PASS | every width/view overflow = **0**; visible select at 390 switched to Highveld; screenshots `23-operator-*.png` |
| O08 console | No errors | PASS | 0 |

### 3.6 Accessibility basics — 9/9 PASS after QA-01 fix retest (`a11y.mjs`, `contrast.mjs`, `contrast-sheet.mjs`)

| Check | Expected | Result | Evidence |
|---|---|---|---|
| A01 accessible names (passenger+driver, 390) | Every visible button/link/input/select named; no placeholder-only names | PASS | 13 pages, **180 controls**, `unnamed=[]`, `placeholderOnly=[]` |
| A02 accessible names (operator, 1440) | 4 views | PASS | 75 controls, `unnamed=[]`, `placeholderOnly=[]` |
| A03 headings | One `h1` per page, no skipped heading levels | PASS | all 13 pages; document titles unique ("Home · TransitHub" … "Bus 412 · Driver console · TransitHub") |
| A04 images | No broken images | PASS | 0 `<img>` elements on swept pages (SVG icons inline); PWA PNG icons verified separately (T09) |
| A05 map equivalent / crowding not colour-only | List buttons `aria-pressed` + crowding in text/accessible name; crowding words on cards | PASS | 5 list buttons; label "… Crowding: Full. Show details"; home has "Seats available / Standing only / Almost full / Full" words |
| A06 keyboard-only booking | Tab/Arrows/Enter/typing only: Orlando→Park, Bus 412, 2 pax, PIN, pay → boarding pass | PASS* | Trace: Back → wallet → board radio `ArrowDown×2` → orlando; alight `ArrowUp` → park; Tab "Add one passenger" Enter; trip `ArrowDown` → t-jm1-01; typed PIN + confirm; Enter on "Set PIN & pay 30 credits" → `/pass/…`; manifest confirms **TH-RGKA7M**, 2 pax, 30 cr, active. Focus ring: `rgba(14,107,79,0.35) 0 0 0 3px`, `:focus-visible=true` (RAW regex expected "Show this code" lowercase; UI renders uppercase) |
| A07 contrast spot-check | No non-disabled visible text below 4.5:1 (normal) / 3:1 (large) | **PASS on retest** (was FAIL) | **Original build:** 129/478 below AA. **Final build retest (fresh DB, :8011, rebuilt dist):** `contrast.mjs` → **419 measured, 0 below AA, 0 style groups** across `/`, `/book/jm1`, `/driver/trip/t-jm1-01`, `/operator`, `/operator?view=alerts`; add-on `contrast-sheet.mjs` → **195 measured, 0 below AA** (dark incident sheet 59, dark end-trip sheet 56, `/alerts` 34, `/profile` 46). Total **614 measured, 0 below AA**. Lead's run on `:8000`: 426 / 0. See **QA-01**. |
| A08 reduced motion | Pages load & render with motion collapsed | PASS | `/`, `/map`, `/book/jm1`, `/driver/trip/t-jm1-01`: animation/transition `1e-06s`, overflow 0, 0 errors |
| A09 console | No unexpected errors during sweep | PASS | 0 unexpected (1 expected 404 log from intentional unknown pass) |

### 3.7 API, PWA & technical — 12/12 PASS (`tech.mjs` + DB/repo probes)

| Check | Expected | Result | Evidence |
|---|---|---|---|
| T01 seed counts | 2 operators, 5 routes (3 local + 2 long), 21 unique stops, 7 trips | PASS | `jozi-metro, highveld-coaches`; JM1‑JM3, HC1‑HC2; `uniqueStops=21`; 7 live trips (5 local, 2 long) |
| T02 health | 200 JSON ok | PASS | `{"status":"ok","service":"transithub-api","version":"0.1.0","time":"…Z"}` |
| T03 unknown API | JSON 404s, never HTML | PASS | `/api/nope` 404 JSON `NOT_FOUND`; `/api/routes/nope` `ROUTE_NOT_FOUND`; operator `OPERATOR_NOT_FOUND` |
| T04 auth boundaries | Wallet needs header; staff endpoints open (documented) | PASS | no header → `400 DEVICE_ID_REQUIRED`; `/api/driver/trips` 200, operator overview 200 unauthenticated |
| T05 pass ownership | Other device gets 404 on read/cancel; untouched wallet | PASS | device B: `404 PASS_NOT_FOUND` both; B wallet 120→120; A pass TH-8ZWVZP |
| T06 validation contract | 401 wrong PIN; 409 stop order; 400 pax 7; 409 long-distance; no charge | PASS | `INVALID_PIN`, `STOP_ORDER`, `VALIDATION`, `ROUTE_NOT_BOOKABLE` ("Seat reservations open in Phase 2…"); credits unchanged 105 |
| T07 insufficient | 402, no negative balance | PASS | drained 6+2 pax → 0; 9th pax attempt `402 INSUFFICIENT_CREDITS`; balance 0, passes 2 |
| T08 PIN leak | No PIN/hash/salt fields in wallet or pass responses | PASS | wallet keys `id,display_name,credits,pin_set,created_at,transactions,passes,active_pass`; `pin_set=true`; `leak=false` |
| T09 manifest/icons | Manifest 200; real PNG icons 200; SW 200 JS | PASS | manifest "TransitHub — Buses, made easy", `display=standalone`, `start_url=/`; icon 192=12.9 KB, 512=42.2 KB, maskable=41.6 KB, all PNG 200; `sw.js` 200 JS |
| T10 SW + cache | Registers, activates, controls page, caches shell + assets | PASS | scope `/`, active `activated`, controller `true`; cache `transithub-shell-v3`, 9 entries incl. `/` and `/assets/…` |
| T11 deep links | Direct load + reload for `/routes/jm1`, `/pass/<id>` (TH-8ZWVZP), `/driver/trip/t-jm1-01`, `/operator` | PASS | all four rendered correct content after reload; 0 pageerrors |
| T12 offline | Offline reload shows app shell; API failure graceful; online restore works | PASS | SW served shell: root rendered, title "Home · TransitHub", "We can't load buses…" state, 0 pageerrors; online reload restored "Buses near you" (screenshot `25-offline-home.png`) |
| pytest | Backend suite | PASS | `77 passed in 42.06s` on the original build; **final build rerun: `77 passed in 17.41s`** (after JM2 colour + `tests/test_public.py` update; `python -m pytest -q`) |
| DB PIN storage | No plaintext; salted PBKDF2-HMAC-SHA256 hash | PASS | `wallets` cols `pin_hash, pin_salt, pin_iterations`; hash 64 hex chars, salt 32 chars; none equals the PIN; backend `wallet_logic.py` uses `hashlib.pbkdf2_hmac("sha256", pin, salt, PIN_ITERATIONS)` |
| Repo hygiene | `.gitignore` covers DB/dist/node_modules/.venv/.tools/env; no secrets | PASS | `git status` filtered for ignored artefacts → none; no `.env`/`*.pem`/`*.key`; raw `git status` shows only `.gitignore`, `AGENTS/CLAUDE/GEMINI/README`, `backend/`, `docs/`, `frontend/`, `scripts/` |
| QA-01 fix present in final build | Darker tokens in built CSS; JM2 seed colour darkened; API serves it; 12-path smoke renders | PASS | `tokens.css`: `--ink-3 #5f6b66`, `--amber-strong #8a5a00`, `--danger #b2352b`, `--danger-strong #8f2a22`; dark scope `--danger #ff958b`, `--danger-strong #ffb3ab` (+ `driver.css` dark sheet override); built `dist/assets/index-*.css` contains `--ink-3:#5f6b66`; fresh-seed `GET /api/routes` → `JM2 color=#B45309` (others unchanged); `/api/live` 3 alerts / 7 trips; `qa-smoke.mjs` 12/12 paths render (Home, Routes, JM1, map, guide, alerts, wallet, profile, driver, driver trip, operator, book) |

### 3.8 Docs & repo accuracy (spot-check; see §4, §6)

| Check | Result | Evidence |
|---|---|---|
| Counts: 2 operators, 3 local + 2 long-distance, 21 stops, 7 buses | PASS | API counts T01; Home/Routes show 5 routes, 7 driver trips; final seed JM2 colour `#B45309` (rest unchanged) |
| README local links (19, incl. `scripts/README.md` and this report) + 9 screenshots `01…09` exist and are all linked | PASS | link checker: 0 missing; `docs/screenshots/` has exactly 01-home … 09-wallet, all referenced |
| Quick-start commands/flags | PASS (inspected) | `start-demo.ps1` has `-Port`, `-NoBuild`, `-Reset` + build/uvicorn; `dev.ps1` :8000 + :5173; `vite.config.ts` proxy → :8000; `package.json` scripts `dev/build/typecheck`; pytest/uvicorn commands in README run as shown. Wrappers were **not executed** (to protect Lead's `:8000` / avoid build). |
| Demo-walkthrough labels & claims | PASS (QA-02/03 corrected) | "Buy a pass · 15 credits", "Set PIN & pay 30 credits" / "Pay 45 credits", "Cancel pass & refund", "Larger text", "Driver console"/"Operator dashboard", "Reset this device", "How to ride a bus" all match UI. README:127 now correctly describes the expected-alightings aggregate (seed 4 → 6 on purchase → unchanged by Board → 4 after Alight; pass card On board; 36→38, 80%→84%); README:128 now lists Home strip, JM1 route page, `/alerts` and explicitly says the live map does not list alerts (paused selected bus → "Service paused" note + link). Both verified against measured behaviour. |
| "What is real vs simulated" table | PASS | verified: PBKDF2 hash, demo wallet/top-up, passes+manifest real, bus movement on fast sim clock, seeded on-time %, crowding = driver state + estimate, alerts create/resolve/expire architecture, SW caches shell not API, larger text, map list equivalents, pay-for-friend |
| TEAM roles/write scopes vs repo | PASS | Lead scaffold/contracts/scripts, backend/**, Gemini page dirs + driver/operator CSS, QA `docs/QA-REPORT.md`, docs six files — matches repository map and this audit's write scope |
| PRODUCT open questions present | PASS | `docs/PRODUCT.md §11` has 12 numbered open questions (pricing, operator/city, PIN recovery, cash, languages, POPIA/PSP, commercial model, accessibility standard, native app, brand, metrics, long-distance) |
| AGENTS / CLAUDE / GEMINI consistency | PASS | all three supersede legacy YOLO notes, point to `docs/TEAM.md`, `PRODUCT.md`, `API.md`, `DESIGN.md`, `README.md` — all exist |
| LICENSE absent, declared "proprietary — no LICENSE file" | PASS | `LICENSE` absent; README §Status says so |
| README repo map vs `scripts/` | PASS (QA-04 corrected) | README:200 now lists `qa-shots.mjs` and `scripts/README.md`; README:86 and :219 link `scripts/README.md`; link checker: README 19 local links, 0 missing |
| QA-01 documented honestly | PASS | README:151/248 and AGENTS/CLAUDE state the contrast gap, the fix and the retest (README reports the Lead's 426/0; QA's independent retest: 614/0 across core + add-on states); "not a formal WCAG 2.2 AA audit" retained |

---

## 4. Defects

**No open defects.** One Minor accessibility defect (QA-01) and three documentation items (QA-02, QA-03 Minor; QA-04 Cosmetic) were found in the original audit and **all are resolved in the final build / README**. QA-01 was fixed by the Lead and independently retested by QA (0 below AA); QA-02/03/04 are edits in the final README, verified against measured behaviour. The original findings and their resolution are kept below for the record.

| ID | Severity | Title | Repro / expected vs actual | Evidence | Suggested fix / owner |
|---|---|---|---|---|---|
| **QA-01** | **Minor** (accessibility, broad) — **FIXED in final build; retested 0 below AA** | Text contrast below WCAG AA 4.5:1 in shared tokens/badges | Load `/`, `/book/jm1`, `/driver/trip/t-jm1-01`, `/operator`, `/operator?view=alerts`; sample visible text colours. **Expected:** normal text ≥4.5:1, large ≥3:1 (WCAG 2.2 AA 1.4.3). **Actual (original build):** 129 of 478 sampled text elements / 42 style groups below AA: muted `--ink-3 #72817a` = 4.09:1 on white, 3.75 on `--surface-2 #f7f5ef`, 3.78 on mint; amber badge/pill text `--amber-strong #b77912` on `--amber-soft #fdf3de` = **3.31:1** ("Warning", "Standing only", "Almost full", "Driver incident"); white on JM2 orange `#D97828` = **3.15:1**; `--danger #c43d32` on `--danger-soft #fbebe8` = 4.47:1 ("Critical", "Full"); driver dark `.crowd-pill--red` `#f0756a` on `#3b382f` = 4.15:1. No colour-only reliance (all have text/`aria-pressed`); no false WCAG certification in docs, but PRODUCT §6 says "high contrast". **Fix applied (Lead, final build):** `tokens.css` — `--ink-3: #5f6b66`, `--amber-strong: #8a5a00`, `--danger: #b2352b`, `--danger-strong: #8f2a22`; dark driver scope `--danger: #ff958b`, `--danger-strong: #ffb3ab` + dark-sheet override in `driver.css`; JM2 route colour in seed `#D97828 → #B45309` (white on orange 5.07:1) with `backend/tests/test_public.py` updated; `frontend/dist` rebuilt. | **Pre-fix:** 129/478 below AA (`a11y-results.json` A07; original report revision; 42 style groups). **Post-fix retest (QA, 19:47–19:50 SAST, fresh `:8011` DB `TH_RESET=1`, rebuilt dist):** `contrast.mjs` → **419 measured / 0 below AA / 0 groups**; add-on `contrast-sheet.mjs` → **195 measured / 0 below AA** (dark incident sheet 59, dark end-trip sheet 56, `/alerts` 34, `/profile` 46); **total 614 / 0**. Lead's run on `:8000`: 426 / 0. Evidence: `.tools/qa/contrast-retest.json`, `.tools/qa/contrast.json` (now the 419/0 run), screenshots `26-driver-incident-sheet-retest.png`, `27-driver-end-sheet-retest.png`. | **Applied as suggested** (tokens.css / driver.css / seed + test, all Lead-owned). Re-run `.tools/qa/contrast.mjs` and `.tools/qa/contrast-sheet.mjs` on the final build. No further action required. |
| **QA-02** | **Minor** (docs) — **FIXED in README** | README walkthrough misdescribes the expected-alightings strip | Original README line 127: "Tap Board. The expected-alightings summary updates ('2 getting off at Park Station')". **Actual:** expected-alightings is an aggregate of on-board **and** to-board app passengers per stop: with seed it is `Park Station 4 getting off · Ellis Park 2` before purchase, `Park Station 6` after purchase, **unchanged by Board** (`6`) and back to `4` after Alight. The per-pass card says "2 passengers get off at Park Station" and changes "Ready to board"→"On board"; onboard rises 36→38 and occupancy 80%→84%. | C00 seed `["Park Station:4","Ellis Park:2"]`; C08 after buy `["Park Station:6","Ellis Park:2"]`; C09 after board same; C12 after alight `4`; driver UI "Park Station 6 getting off". **Fixed:** README:127 now states the per-stop aggregate, "changes on purchase, not when you tap Board, and drops back to 4 after your group alights", and the pass-card/36→38/80%→84% behaviour — matches measured values. | Docs agent/Lead. **Verified corrected** (re-read 19:48). No further action. |
| **QA-03** | **Minor** (docs) — **FIXED in README** | README said alerts appear on the live map; `/map` shows no alerts | Original README: published alert "appears on the passenger side (Home alert strip, route page, `/alerts`, live map)". With 5 active alerts, `/map` body text contained **none** of their titles; map only shows "Service paused" + "Check service alerts" link when a *suspended* bus is selected; it never lists alert title/message. Home, `/alerts`, route pages and operator copy are correct. | probe `probe-map2.mjs`: `MAP mentions any alert title: []`, `map has 'service alert' text: false`; DESIGN §Live map does not require map alerts. **Fixed:** README:128 now lists Home alert strip, JM1 route page and `/alerts`, and explicitly adds "(The live map does not list alerts; a selected suspended bus shows a 'Service paused' note and a link to service alerts.)"; README:145 agrees. | Docs agent/Lead. **Verified corrected** (re-read 19:48). No further action. |
| **QA-04** | **Cosmetic** (docs) — **FIXED in README** | README repo map omitted two scripts | Original README repo map listed only start-demo.ps1, dev.ps1, make_icons.py, qa-smoke.mjs; `qa-shots.mjs` and `scripts/README.md` also exist (TEAM.md §2 lists them). | **Fixed:** README:200 lists `qa-shots.mjs` and `scripts/README.md`; README:86/219 link `scripts/README.md`; README local links 19, 0 missing. | Docs agent/Lead. **Verified corrected.** No further action. |

---

## 5. Observations & polish (not defects)

- **OBS-01 — Name not used on Home.** "What should we call you?" saves `display_name` and Profile greets "Hi, Thandi QA", but Home always says "Molo, rider". Works as implemented; consider using the name on Home or rewording the field. Cosmetic UX.
- **OBS-02 — Expected-alightings is deliberately aggregate.** Driver UI explains "App passengers on board or still to board, grouped by where they get off" and the summary rows show "5 to board · 3 boarded", so the aggregate is not misleading; only the old README wording was (QA-02, now corrected).
- **OBS-03 — `/api/operator/overview` returned no `Access-Control-Allow-Origin` header for a header-less Node fetch; CORS middleware is configured `allow_origins=["*"]` for browser origins.** Not a functional issue for the same-origin production build; cross-origin browser use was not exercised.
- **OBS-04 — Optimistic resolve is well handled:** at ~150 ms the row and Resolve button are gone, while the success toast ("Alert resolved — passengers no longer see it.") appears only after the 200. The failure/rollback branch was not exercised. Nice touch for demos.

---

## 6. Accessibility review (automated + manual; not a formal WCAG 2.2 AA audit)

**Passed:** accessible names on all 255 visibly sweepable controls across 13 passenger/driver pages and 4 operator views (0 unnamed, 0 placeholder-only); one `h1` per page and no skipped heading levels; native radios/steppers/buttons; visible focus ring (`rgba(14,107,79,.35) 0 0 0 3px`; `:focus-visible`); **a complete keyboard-only booking** (Tab/Arrows/Enter/typing) produced a real 2-passenger, 30-credit pass; map has an always-present list of 5 buses with `aria-pressed` buttons and descriptive labels ("Crowding: Full. Show details") and map markers are `role=button`; crowding/severity/status are words + icons + `aria-pressed`, never colour-only; larger text works on passenger **and** driver pages at 360/390 with zero horizontal overflow; `prefers-reduced-motion` collapses animations/transitions and pages still render; sheets/dialogs open as labelled modals with close/cancel controls and moved focus to the headline on validation error.
**QA-01 resolved in the final build:** the pre-fix contrast gap (129/478 sampled text elements below AA: muted metadata/helper text 3.75–4.09:1; amber pills 3.31:1; white-on-JM2 3.15:1; red-on-light 4.47:1; red-on-dark 4.15:1) was fixed via the tokens listed in §4 and independently retested: **0 below AA across 614 sampled text elements** (419 core five states + 195 add-on incl. both dark driver sheets and `/alerts`/`/profile`). QA's retest is a computed-colour spot-check of the states named, not a full accessibility certification; screen-reader and real-device testing remain pilot gates.
**Not audited:** screen-reader session (NVDA/TalkBack/VoiceOver), full axe-core ruleset, measured 48 px touch targets (only source claims / visual sizing), focus-trap completeness beyond the sheets exercised, zoom/reflow at 200%, contrast of text over map tiles, non-English.

---

## 7. Demo honesty & content review

- **Simulated / demo labels are present where it matters:** "Demo: bus positions are simulated, not GPS" (map, route detail), "Demo credits only" / "DEMO WALLET", "Demo payment — no real money is charged", "Demo boarding pass — buses are simulated and credits aren't real money", "estimated on board", "Crowding is reported by the driver; onboard counts are estimates, not sensor readings", "Demo: buses are simulated. Occupancy is…" (operator), "Demo data · Pilot v0.1", "On-time running — **Seeded demo metric**" (on-time 92%), "Demo analytics · boardings include walk-ups…", "Fictional operators…" and "No login in this pilot" (Profile), "Long-distance … Phase 2".
- **No invented contact details or real-operator claims:** source scan found no phone patterns, 0800/WhatsApp/email, or real operators; the only numbers are the genuine SA emergency numbers **10111 / 10177** in the Guide, clearly framed as emergency services. Operators, buses, registrations, drivers and schedules are explicitly fictional/demo.
- **Long-distance honesty:** HC1/HC2 show "Seat bookings aren't open yet", the counter note and counter steps; no pay/pin controls; API rejects with `ROUTE_NOT_BOOKABLE`; no `/book/` links from the route page.
- **Payments:** free demo top-ups only; no card fields; wallet "no real money" copy; refunds restore demo credits only.
- **Passes:** "boarding pass, not a reserved seat" stated on route, checkout and pass footers; standing allowed; no seat inventory implied.
- **README "What is real vs simulated" table** matches observed behaviour (see §3.8); the only honesty-adjacent wording issues were QA-02/QA-03 (under-describing what updates and over-claiming map alerts), not exaggeration of real-world capability, and both are corrected in the final README. README:151/248 now also disclose QA-01 and the retest without claiming a formal WCAG audit.

---

## 8. Residual risks, pilot blockers & not tested

**Pilot blockers (already documented; independently confirmed):**
- Driver and operator endpoints are open — `/api/driver/trips` and `/api/operator/overview` returned 200 with no credentials; anyone reaching the server can board/alight passes, end trips, publish/resolve alerts. Never expose this build publicly.
- Device-ID-only wallet: anyone holding the UUID (`localStorage th_device_id`, sent as `X-Device-Id`) can use that wallet; no PIN recovery, no account recovery, clearing site data/resetting device loses passes/credits. Cross-device access to a pass correctly 404s (T05) — ownership is enforced, but identity is not authenticated.
- 4-digit PIN with PBKDF2 hash/salt/iterations (not plaintext) but **no rate limiting/lockout** was tested or seen; no OTP/account recovery.
- Demo credits only: no PSP, no real refunds/settlement; top-ups free.
- Simulated buses/AVL, fast demo clock, driver-reported crowding, seeded on-time/analytics; not sensor/GPS data.
- Accessibility: QA-01 contrast is fixed and retested (0/614 below AA on the sampled states), but this is a computed-colour spot-check, not a certification — there is still no full WCAG 2.2 AA or assistive-tech audit. POPIA/data-retention and real device/browser coverage are pilot gates.

**Not tested (honest gaps):** real phones/tablets, iOS Safari/Android Chrome/Firefox/Edge; PWA install prompt flow; offline map tiles/route drawing; full offline navigation beyond Home shell; screen-reader/assistive-tech session; automated axe; measured touch-target sizes; alert timer expiry over 2 h / chosen durations (creation, visibility and resolve were tested); long-soak simulator lap wrap-around; concurrent multi-user load/race beyond the double-click/idempotency cases; `start-demo.ps1`/`dev.ps1`/`npm run build` (intentionally not run — Lead's `:8000` and current dist protected); visual review of the 9 Lead-captured screenshots; operator CORS from a cross-origin browser; e-mail/SMS (none exist).

---

## 9. Recommendation & next steps

**GO WITH CAVEATS** for the pilot pitch/demo: the story the team will tell — passenger pays in credits, driver sees the group and boards them, operator sees the same trip and warns riders, alerts reach phones within seconds — is true and works end to end, and the final build has no open defects. The caveats are the documented pilot limitations in §8, not gaps in the demo loop. Do not publish this build as a service.

**Resolved before commit (final build):**
1. **QA-01** — darker light/dark tokens in `tokens.css` + dark-sheet override in `driver.css` + JM2 seed colour `#B45309` (test updated); `frontend/dist` rebuilt; **independently retested: 0 below AA across 614 sampled text elements** (Lead's run: 426/0). No further action.
2. **QA-02 / QA-03 / QA-04** — README walkthrough (expected-alightings aggregate; alert coverage without "live map") and repo map (`qa-shots.mjs`, `scripts/README.md`) corrected; this report is linked from README:198/220/248. Verified against measured behaviour. No further action.
3. **Final-build sanity** — fresh-seed API: 5 routes, 21 stops, 7 trips, 3 alerts, JM2 `#B45309`; `qa-smoke.mjs` 12/12 paths render; `pytest` 77 passed (17.41 s); README links 19/19 valid.

Before any real operator pilot: staff auth/roles for driver & operator, wallet/PIN recovery + rate limiting, PSP/refunds/settlement, POPIA review, real AVL and trustworthy occupancy, assistive-tech + cross-device/browser audit, touch-target measurement and axe run, HTTPS install path, and the `PRODUCT.md §11` founder decisions.

**QA tooling:** the scripts that produced this evidence live in `.tools/qa/` (git-ignored, dev-only; they are not shipped app dependencies). To re-run (from repo root, with the QA backend on `:8011`, or set `QA_BASE`):

```powershell
# isolated backend with pristine seed (leave Lead's :8000 alone)
cd backend; $env:TH_DB_PATH="$env:TEMP\th-qa-20261217.db"; $env:TH_RESET="1"; python -m uvicorn app.main:app --host 127.0.0.1 --port 8011
# in another terminal, from repo root:
node .tools/qa/core.mjs      # 32-check passenger→driver→operator→passenger loop
node .tools/qa/browse.mjs; node .tools/qa/booking.mjs; node .tools/qa/driver2.mjs; node .tools/qa/operator2.mjs
node .tools/qa/a11y.mjs; node .tools/qa/contrast.mjs; node .tools/qa/tech.mjs
node .tools/qa/contrast-sheet.mjs   # add-on: dark driver sheets, /alerts, /profile
cd backend; python -m pytest -q
```

Note: the scripts print raw scripted assertions; the handful that encoded wrong assumptions are documented in §3 and were adjudicated with the probes named there. Restart the backend with a fresh temp DB between destructive reruns of `core.mjs`/`booking.mjs`/`driver2.mjs` (operator/alert state is session-mutated). `contrast.mjs` / `contrast-sheet.mjs` work best on a fresh `TH_RESET=1` DB (seed state) so measurements are comparable; the post-fix retest used that setup.

*Report: `docs/QA-REPORT.md` (revised 19:50 SAST 2026-12-17) · QA task `task-7` · evidence screenshots: `.tools/qa/shots/` (30 files) · raw results: `.tools/qa/*-results.json`, `.tools/qa/contrast.json` (post-fix 419/0), `.tools/qa/contrast-retest.json`.*

