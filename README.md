<div align="center">

# 🚌 TransitHub

### Buses, made easy.

A South African bus-transit platform for the people who find buses hardest to use — first-time riders, the friends they pay for, the drivers who carry them and the operators who run the service.

**v0.2 · Limpopo launch** · Passenger PWA · Driver console · Operator dashboard · Platform-owner Admin console · FastAPI + SQLite / PostgreSQL (Supabase)
**Fictional operators, drivers, routes, ratings and demo sponsors · simulated buses · demo credits only — no real money**

Started by the TransitHub team on **27 April 2024** · Rebuilt for the Limpopo launch, **2026** · [github.com/Ratshili9/TransitHub](https://github.com/Ratshili9/TransitHub)

</div>

---

## What is TransitHub?

Buses are easy if you already know them. For everyone else — the rider who takes taxis because a taxi rank makes sense — the questions pile up: *Which route? Where do I get on? What does it cost? When does it run? How do I know I'm on the right bus? Where do I get off? Who is driving?* TransitHub answers those questions in one calm, mobile-first app, and connects the purchase to the bus.

**Passengers (no login):** live map of moving buses with a plain-English route sheet; bus tap opens the **driver's public profile** (name, years driving, languages, short bio, demo rating) and the **operator's profile** (since, area, routes, drivers); **Report a concern**; a how-to-ride guide; service alerts; a **Sponsored** home section; and a **boarding pass** bought with credits + a 4-digit PIN. Add friends without the app — one pass covers up to six people, and the driver sees the group and where they're getting off. Wallet, top-ups (demo) and cancel-before-boarding refunds included.

**Drivers (6-digit code login):** a dark, one-thumb console showing only their assigned trip(s) — who is boarding at each stop, their destination, group size and 4-digit code; **Board / Alight**; count walk-ups and cash passengers; set crowding; report delays, breakdowns, accidents and diversions.

**Operators (company access-code login):** a desktop dashboard scoped to one company only — Overview KPIs, boardings chart, Fleet, Routes, **Drivers** (add, assign to bus, rotate sign-in codes, deactivate/activate) and **Rider reports** (review and resolve), plus service alerts.

**Platform owner (owner-code login at `/admin`):** the creator's own console — **onboard a bus company** (with an optional demo *starter network* that copies routes/buses/drivers so the new company appears in the app immediately), **suspend / reactivate** (block them from the app and their sign-in), rotate access codes, manage **Sponsored** ads, control the **province rollout** (Limpopo live; the rest of South Africa coming soon), and review all rider reports.

**v0.2 is Limpopo-first.** The app is live in **Limpopo** (Polokwane + surrounding communities) with fictional **Polokwane Metro** (local) and **Limpopo Coaches** (intercity). Expansion plan: Limpopo → Gauteng → Western Cape → other provinces, controlled from Admin → Regions.

> **Read the product thinking:** [docs/PRODUCT.md](docs/PRODUCT.md) (personas, scope, wallet/PIN & auth risks, commercial hypothesis, roadmap, open questions). **Deployment / live DB:** [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). **Team & roles (Claude, Gemini, Lead, QA, docs):** [docs/TEAM.md](docs/TEAM.md).

---

## Screenshots

Captured from the v0.2 build (17 images in [`docs/screenshots/`](docs/screenshots/)).

| | | |
|:---:|:---:|:---:|
| [![Home](docs/screenshots/01-home.png)](docs/screenshots/01-home.png) | [![Live map with driver & operator profiles](docs/screenshots/02-live-map.png)](docs/screenshots/02-live-map.png) | [![Route detail](docs/screenshots/03-route-detail.png)](docs/screenshots/03-route-detail.png) |
| **Home** — Limpopo live, Sponsored, new icon | **Live map** — tap a bus → driver + operator + report | **Route detail** — fare, times, stops, live bus |
| [![Buy a pass](docs/screenshots/04-buy-pass.png)](docs/screenshots/04-buy-pass.png) | [![Boarding pass](docs/screenshots/05-boarding-pass.png)](docs/screenshots/05-boarding-pass.png) | [![Operator profile](docs/screenshots/06-operator-profile.png)](docs/screenshots/06-operator-profile.png) |
| **Buy a pass** — 2 riders, credits + PIN | **Boarding pass** — code, stops, refund | **Operator profile** — about, routes, drivers |
| [![Report a concern](docs/screenshots/07-report-concern.png)](docs/screenshots/07-report-concern.png) | [![Driver console](docs/screenshots/08-driver-console.png)](docs/screenshots/08-driver-console.png) | [![Operator dashboard](docs/screenshots/09-operator-dashboard.png)](docs/screenshots/09-operator-dashboard.png) |
| **Report a concern** — from the bus card | **Driver console** — assigned trip, manifest, walk-ups | **Operator dashboard** — Polokwane Metro |
| [![Operator drivers](docs/screenshots/10-operator-drivers.png)](docs/screenshots/10-operator-drivers.png) | [![Operator reports](docs/screenshots/11-operator-reports.png)](docs/screenshots/11-operator-reports.png) | [![Admin overview](docs/screenshots/12-admin-overview.png)](docs/screenshots/12-admin-overview.png) |
| **Operator → Drivers** — codes, assign, rotate | **Operator → Reports** — open, resolve | **Admin console** — the platform owner's overview |
| [![Admin operators](docs/screenshots/13-admin-operators.png)](docs/screenshots/13-admin-operators.png) | [![Admin ads](docs/screenshots/14-admin-ads.png)](docs/screenshots/14-admin-ads.png) | [![Admin regions](docs/screenshots/15-admin-regions.png)](docs/screenshots/15-admin-regions.png) |
| **Admin → Operators** — onboard, suspend, rotate | **Admin → Ads** — Sponsored home ads | **Admin → Regions** — Limpopo live, others next |
| [![How to ride](docs/screenshots/16-how-to-ride.png)](docs/screenshots/16-how-to-ride.png) | [![Wallet](docs/screenshots/17-wallet.png)](docs/screenshots/17-wallet.png) | |
| **How to ride** — first-timer guide | **Wallet** — credits, passes, transactions | |

> Screenshots are from the v0.2 build (fictional demo data). The new **Sunrise Route** icon appears in the header, PWA icons and favicon.

---

## Quick start (Windows PowerShell)

**Prerequisites:** Windows 10/11, Python 3.10+ (built on 3.10), Node.js 20.19+ / npm (built on Node 24), modern browser. Internet needed for `npm install` and map tiles; the app itself runs locally with no external services.

```powershell
# from the repo root
.\scripts\start-demo.ps1                 # builds the frontend and serves everything on http://127.0.0.1:8000
.\scripts\start-demo.ps1 -Reset          # fresh Limpopo seed (wipes demo data) then serve
.\scripts\start-demo.ps1 -NoBuild        # reuse an existing frontend/dist
```

Open **<http://127.0.0.1:8000>** — FastAPI serves the PWA and the API on one origin. Health: <http://127.0.0.1:8000/api/health> → `version: 0.2.0`.

**First-time setup manually** (if you prefer not to use the script):

```powershell
cd frontend; npm install; npm run build; cd ..
cd backend; python -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Owner console code:** set `$env:TH_ADMIN_CODE="<a-long-random-code>"` before starting (recommended), or let the server generate one on first boot — it is written to `backend/data/admin-code.txt` (git-ignored) and its path is printed. **Never commit a real code.** For the local demo the build team used a throwaway code; use your own.

**Dev mode** (hot reload): `.\scripts\dev.ps1` → FastAPI on `:8000` + Vite on `:5173` (proxies `/api`). Or run `uvicorn` and `npm run dev` in two terminals.

**Reset:** `-Reset` / `$env:TH_RESET="1"` wipes & reseeds the demo DB (also clears staff sessions). In-app: **Profile → Reset this device** gives a fresh wallet (120 welcome credits). DB env: `TH_DB_PATH`; delete `backend\data\transithub.db` while stopped. **Docker / hosting:** see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — `Dockerfile` + `render.yaml` included.

---

## Demo codes (fictional, demo-only — rotate before any real launch)

| Sign-in | Who | Code |
|---|---|---|
| **Owner** `/admin` | Platform owner | your `TH_ADMIN_CODE` env (or `backend/data/admin-code.txt` in local demos) |
| **Operator** `/operator` | Polokwane Metro (local) | `PM-7K4Q2X` |
| **Operator** `/operator` | Limpopo Coaches (intercity) | `LC-9T2M8V` |
| **Driver** `/driver` | Tebogo Mokoena · Bus 101 · LP1 | `412806` |
| Driver | Masingita Mabasa · Bus 108 · LP1 | `430917` |
| Driver | Thoriso Baloyi · Bus 205 · LP2 | `508221` |
| Driver | Rendani Munyai · Bus 219 · LP2 | `527640` |
| Driver | Ntsako Chauke · Bus 301 · LP3 | `614308` |
| Driver | Kgaugelo Mphahlele · Coach 501 · LC1 | `620451` |
| Driver | Mpho Ramovha · Coach 507 · LC2 | `738512` |
| Driver | Tshilidzi Mudau · Coach 515 · LC3 | `752903` |

Passengers need no credentials: the wallet is created automatically on first use (120 welcome credits) and the **PIN is set by you in the app** the first time you pay (use a throwaway PIN such as `4821`). Operator/driver codes can be rotated from `/admin → Operators` and `/operator → Drivers`.

---

## 10-minute demo walkthrough

1. **Start clean.** `.\scripts\start-demo.ps1 -Reset`, open <http://127.0.0.1:8000> (if reusing a browser: **Profile → Reset this device**).
2. **Passenger: discover.** Home shows **Polokwane, Limpopo**, the transport chooser (Bus live; Taxi/Train “Soon”), the LP1 delay alert, live route cards, **Where we're live** (Limpopo live; others coming soon), **Sponsored** (Baobab Mobile / Sunrise Bakery — demo sponsors), operators and the “Never taken a bus?” guide. Open **LP1 Polokwane – Seshego – Mankweng**: fare **15 credits ≈ R15**, every 15 min, 05:30–21:30, stop timeline, live map preview, alert, `View profile` on the operator.
3. **Passenger: see who's driving.** Open **`/map`** → tap a local bus (e.g. **Bus 101**). The sheet shows next stop/ETA, crowding, **your driver** (Tebogo Mokoena · 9 years driving · Sepedi, English · ★4.8 demo rating · bio), **the operator** (Polokwane Metro · since 2018 · Polokwane & Capricorn), links to the full **operator profile**, and **Report a concern**.
4. **Passenger: pay for yourself and a friend.** On LP1 tap **Buy a pass · 15 credits**. Choose **Flora Park** → **Mankweng Hospital**, set passengers to **2** (“You + 1 friend”), pick the bus, set a 4-digit PIN (e.g. `4821`) → **Set PIN & pay 30 credits**. You land on the **boarding pass** with a 4-digit code, reference, group size, destination and live bus strip. Wallet = **90 credits**. (Try **Report a concern** on the pass, then **Cancel pass & refund** — 30 credits come back.)
5. **Driver: see who's getting on.** Open **`/driver`** → sign in with `412806` (Tebogo Mokoena, Bus 101). The console shows **only his trip**; the manifest lists the pass under **Flora Park** with “2 passengers · get off at Mankweng Hospital”, the matching boarding code and reference. Tap **Board** → expected alightings/on-board update. Try **+1 boarded** under walk-ups, change crowding to **Standing only** (“Almost full”), report a **Delay**, or **Breakdown** (bus pauses on the map; **Resume** to continue). End trip / start a new run are here too.
6. **Operator: run the company.** Open **`/operator`** → `PM-7K4Q2X` (Polokwane Metro). Overview KPIs, chart, fleet and recent activity include your sale/boarding; **Drivers** lets you add a driver, assign them to a bus, rotate codes, deactivate/activate; **Reports** shows rider reports (seeded + yours) — resolve with a note; **Alerts** publishes a diversion to passengers. Sign out. Try `LC-9T2M8V` (Limpopo Coaches) to see it scoped to that company only.
7. **Owner: control the platform.** Open **`/admin`** with your `TH_ADMIN_CODE`. See the whole network. **Operators → Onboard operator**: create e.g. “Waterberg Bus Co” in Limpopo with the **Polokwane Metro local starter** → it appears in the passenger app with cloned routes/buses/drivers, and you get its access code for `/operator`. **Suspend** it → it disappears from `/api/operators`, `/api/routes`, the live map and sign-in is blocked; **Activate** to bring it back; **Rotate code**. **Ads → New ad** → appears in Sponsored on Home; pause/delete. **Regions** → toggle Gauteng/Western Cape live or coming soon. **Reports** → resolve any rider report.
8. **Show the edges.** Long-distance **LC1 Polokwane – Pretoria – Johannesburg** is information + alerts only (no pay button; “Seat reservations open in Phase 2”). Guide (`/guide`) covers first-timer steps, paying for someone without a phone, full buses and safety (10111 / 10177). Profile → **Larger text**; Reset device.

**Pitch emphasis:** the first-time rider can plan, pay, see who's driving and know where to get off without a login; paying for a friend shows up as two people at the right stop on the driver's manifest; a rider concern reaches the operator and the platform owner; the owner can onboard a bus company, switch its region on/off and block it — without touching code; and the app is honest about being a working pilot with simulated buses, demo credits and fictional data.

---

## What's new in v0.2 (Limpopo launch)

- **Limpopo-first network:** 2 fictional operators · 6 routes (LP1–LP3 local, LC1–LC3 long-distance: Pretoria/Johannesburg, Tzaneen/Giyani, Makhado/Musina) · 20 stops · 8 buses/drivers · 3 alerts · 2 demo ads · 3 seed reports · 9 regions. All v0.1 Jozi content removed.
- **New icon & brand mark — “Sunrise Route”:** emerald tile, amber Limpopo sunrise, cream road winding toward it; regenerated PWA icons, favicon and in-app Logo (`scripts/make_icons.py`). Original start date kept.
- **Real staff roles & logins:** `/operator` company access-code login scoped to one company (no switcher); `/driver` 6-digit driver-code login, assigned trips only (`403 NOT_YOUR_TRIP` otherwise); `/admin` owner console. Tokens are DB-backed (7-day), revoked on suspend/deactivate/rotate. Passengers stay login-free.
- **Platform-owner Admin console:** overview KPIs/operators/reports/alerts; onboard operator (with demo starter-network cloning — Polokwane Metro local or Limpopo Coaches intercity); suspend/activate; rotate access codes; Ads CRUD with preview/clicks; 9-province Regions rollout; all rider reports with resolve notes.
- **Public profiles & rider reports:** driver + operator cards when tapping a bus; public operator page `/operators/:operatorId`; “Report a concern” (reckless driving, rude behaviour, unsafe vehicle, missed stop, other) from the map bus card and boarding pass — anonymous to operators/admins, rate-limited (5/device/hour), resolvable in Operator + Admin consoles. No driver phone numbers or contact details are collected or shown.
- **Sponsored ads on Home** (clearly labelled “Sponsored · Demo sponsor”), managed in Admin; fictional advertisers (Baobab Mobile, Sunrise Bakery Polokwane).
- **Map:** Limpopo routes; Esri World Street Map tiles with OSM fallback (OSM's public tile servers rate-limit demo IPs; CARTO now needs a key). Selected-bus sheet now includes driver, operator, report, and the live bus list.
- **Live database ready:** PostgreSQL/Supabase support via `DATABASE_URL` (`backend/app/db_pg.py`): same schema/seed/features on Postgres, schema auto-created on first start, wallet row locks for concurrent purchases/refunds, idempotent retries; verified with 6 Postgres integration tests + 78/78 API checks on a Postgres-backed server (hosted Supabase project pending your credentials). SQLite stays the default for the laptop demo and single-host pilot.
- **Docs & deployment:** [docs/API-V0.2.md](docs/API-V0.2.md), [docs/DESIGN-V0.2.md](docs/DESIGN-V0.2.md), [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), [docs/QA-REPORT.md](docs/QA-REPORT.md); `Dockerfile`, `render.yaml`, `.env.example`, `backend/supabase/schema.sql`.

See [docs/PRODUCT.md](docs/PRODUCT.md) for scope, risks, commercial hypothesis and open questions.

---

## Live database & hosting (the short answer)

- **SQLite (default) — ready for a single-host pilot today:** the demo and 121 SQLite tests run on it; Dockerfile + `render.yaml`, DB on a persistent disk, daily backup = copy one file. Zero extra services for January.
- **Supabase (PostgreSQL) — supported and verified locally:** set `DATABASE_URL` (a Supabase session-pooler URI) and the same app runs on Postgres — startup creates the schema and seeds an empty DB; 6 Postgres integration tests (concurrent double-spend, idempotent retry, restart persistence, admin/operator/driver/report flows) and the full 78/78 API suite pass on a Postgres-backed server. **What's left is the hosted cutover:** create the Supabase project (needs your credentials) and follow [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) §2 — ~15–30 minutes. Supabase is also the right home for future file buckets.
- **Google AI Pro's 5 TB = Google One storage for Gmail/Drive/Photos — not an app database or public bucket.** Use it for design files, pitch videos and backups. Firebase/Google Cloud Storage buckets are a separate Google Cloud product (Blaze billing required for Firebase Storage since Feb 2026; no relational DB); raw GCS is cheap for bytes but you build DB/auth/API yourself. Supabase bundles Postgres + storage buckets + auth in one dashboard (Free; Pro from $25/mo with 8 GB DB disk + 100 GB file storage). **What's still needed to go live:** your Supabase/host credentials (none exist in the build environment), so no public URL is live yet.
- Full details, costs, sources and security checklist: **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**.

---

## What is real vs simulated

| Area | v0.2 reality |
|---|---|
| **Passenger app, driver console, operator dashboard, admin console** | Real working UI backed by the FastAPI service; state in SQLite (persists across restarts unless reset). |
| **Auth & roles** | Real DB-backed bearer sessions: owner code, operator access codes, driver 6-digit codes; API-enforced scoping (operator → own company; driver → assigned trips); suspending an operator hides it from passengers and revokes its sessions. **Pilot-grade shared codes**, not individual accounts/2FA. |
| **Credits wallet & PIN** | Real ledger logic: 120 welcome credits, integer credits (1 credit = R1), PBKDF2-hashed 4-digit PIN, atomic fare deduction/refund, idempotent purchase. **Demo money only** — no cash value, no payment instrument, no payout. |
| **Passes & manifest** | Real end-to-end: buying, manifest by boarding stop with group size + destination + code, board/alight, cancel/refund, statuses. A local pass is a **boarding pass, not a reserved seat**. |
| **Buses on the map** | **Simulated** along route polylines on a fast demo clock, looping at the destination. No GPS/AVL, no real vehicles. |
| **Routes, stops, fares, schedules, drivers, operators, ratings, bios** | **Fictional demo data** for the Limpopo launch (real place names/approximate coordinates; invented schedules, registrations and people). Not official timetables or partnerships. |
| **Crowding / “people on board”** | Driver-reported category (seats / standing / full) + **estimate** = boarded pass passengers + driver-counted walk-ups − walk-up alightings, over seat capacity. “Almost full” = standing and ≥80%. No sensors. |
| **Reports** | Real create/list/resolve workflow; seeded demo reports included. Rider identity is not shared with operator/admin. Not an emergency service (10111 / 10177). |
| **Ads** | Real CRUD + Sponsored display + click counter; advertisers/copy are fictional demo sponsors. Not paid placements. |
| **Regions** | Limpopo live; other 8 provinces shown “coming soon” and can be toggled by the owner; only Limpopo has operators seeded. |
| **Operator analytics** | Today's KPIs/boardings combine seeded demo activity with your session; on-time % seeded. Demo analytics. |
| **Payments** | None — no cards, EFT, PSP, PCI, settlement. |
| **Long-distance** | Information + alerts only; no seat inventory/bookings (Phase 2). |
| **PWA / offline** | Installable; app shell + static assets cached by service worker; API data never cached. |
| **Accessibility** | Larger text, labels/focus states, keyboard booking, map list equivalents, report/admin forms accessible; v0.1 contrast issue fixed and retested. No formal WCAG 2.2 AA / screen-reader audit yet. English only. |
| **Live database / hosting** | **PostgreSQL/Supabase support implemented** (`DATABASE_URL`; verified locally against Postgres, 6 PG tests + 78/78 API checks); **SQLite** default ready for single-host deploy; **hosted Supabase project + public URL still pending founder credentials** (no hosted cutover yet). |

**Not in v0.2 (do not claim):** real payments or top-ups, PIN/account recovery, individual staff accounts/2FA/login rate limiting, long-distance bookings/seat reservations, real GPS tracking, push notifications, native apps, extra languages, operator/ad billing, real operator data, cloud-provisioned production service.

---

## Tech stack and why

| Layer | v0.2 choice | Why |
|---|---|---|
| Passenger & driver UI | **React 19 + TypeScript + Vite**, installable **PWA**, mobile-first 480px column; driver console dark & one-thumb | Fast, credible, installable without app stores; shared types/components with operator/admin |
| Operator & Admin UI | Same React app at `/operator` and `/admin`, desktop-first | One codebase, shared API/types/design tokens; clear role logins |
| Map | **Leaflet** + Esri World Street Map tiles (OSM fallback), no key for the demo | Route polylines + moving markers + stop lists; non-fatal tile failure; plug in your own licensed tiles for production |
| Backend | **Python 3 + FastAPI**, Pydantic, asyncio simulation tick, DB-backed sessions | Typed, testable, one process serves UI + API + health |
| Database | **SQLite** default (demo + single-host pilot); **PostgreSQL/Supabase** via `DATABASE_URL` (adapter `db_pg.py`; 6 PG integration tests) | Zero setup for the laptop demo; same SQL runs on Postgres/Supabase when you're ready to go live |
| Money model | Demo **credits** (1 credit = R1), 4-digit PIN, no PSP | Tests the founder's credits + PIN + no-login model without payment risk |
| Tests | **pytest + httpx** — 121 SQLite tests + 6 Postgres integration tests (`TEST_DATABASE_URL`) | Contract-level proof of auth/scoping, wallet/passes, driver, operator, admin, simulator, SPA; Postgres concurrency/idempotency/persistence |
| Hosting | Docker image + `render.yaml`; SQLite on a persistent disk **or** `DATABASE_URL` → Supabase Postgres; any HTTPS host | One container, one origin, cheap and fast to stand up; hosted cutover pending credentials |
| Later | Supabase Storage buckets (images/logos), Expo/React Native driver app, PSP, pooling for multi-instance | When real operators/payments arrive |

---

## Repository map

```
Transithub/
├─ backend/                  FastAPI app (SQLite + PostgreSQL adapter), schema/seed, simulator, auth, tests
│  ├─ app/                   main, db, db_pg (Postgres adapter), seed(_data), sim, auth, wallet, passes, driver, operator, admin, ads, public, catalog, shapes
│  ├─ tests/                 121 SQLite pytest tests + test_postgres.py (6 PG integration tests)
│  ├─ supabase/              PostgreSQL/Supabase schema.sql + cutover guide (adapter implemented & verified locally)
│  ├─ requirements.txt · pytest.ini · README.md · data/transithub.db (generated, git-ignored)
├─ frontend/                 React + TypeScript + Vite PWA
│  ├─ public/                manifest, service worker (v4), NEW “Sunrise Route” icons + favicon
│  ├─ src/
│  │  ├─ lib/                api (token-aware), auth, types, wallet, hooks, format, prefs, device
│  │  ├─ components/         shared UI, TransitMap (Esri/OSM), ReportSheet
│  │  ├─ styles/             tokens, base, ui, map, shell, driver, operator, admin CSS
│  │  ├─ pages/passenger/    Home, Routes, RouteDetail, Map, OperatorProfile, Book, Pass, Wallet, Profile, Guide, Alerts
│  │  ├─ pages/driver/       DriverLayout + login, home, trip console + cards
│  │  ├─ pages/operator/     OperatorApp + login, Overview, Fleet, Routes, Drivers, Reports, Alerts
│  │  └─ pages/admin/        Owner console: login, Overview, Operators (onboard/suspend), Ads, Regions, Reports
│  └─ dist/                  production build (generated, git-ignored)
├─ docs/                     API.md, DESIGN.md (v0.1) · API-V0.2.md, DESIGN-V0.2.md (current) · PRODUCT.md · TEAM.md · DEPLOYMENT.md · QA-REPORT.md · screenshots/ (17)
├─ scripts/                  start-demo.ps1, dev.ps1, make_icons.py, qa-smoke.mjs, qa-shots.mjs — see scripts/README.md
├─ Dockerfile · render.yaml · .env.example · .dockerignore (backend/requirements-dev.txt adds local Postgres test tooling)
├─ README.md · AGENTS.md · CLAUDE.md · GEMINI.md
```

Roughly: **2 fictional operators · 6 routes (3 local, 3 long-distance) · 20 stops · 8 simulated buses/drivers · 9 regions · 2 demo ads · 3 seed reports**.

---

## Documentation & team

| Read this | What's in it |
|---|---|
| [docs/PRODUCT.md](docs/PRODUCT.md) | Product brief, Limpopo launch, personas, scope in/out, roles & auth model, reports/ads/regions, wallet risks, accessibility, commercial hypothesis, roadmap, open questions. |
| [docs/API-V0.2.md](docs/API-V0.2.md) + [docs/DESIGN-V0.2.md](docs/DESIGN-V0.2.md) | Frozen v0.2 contracts: auth, all new/changed endpoints, Limpopo seed data, admin/driver/report/ads rules; UX brief for every new/changed screen. Baseline: [API.md](docs/API.md), [DESIGN.md](docs/DESIGN.md). |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Going live: SQLite single-host + Docker/Render, Supabase/Postgres cutover (implemented; host steps), env vars, security checklist, Google One 5 TB vs Firebase vs Supabase, smoke test, troubleshooting. |
| [docs/TEAM.md](docs/TEAM.md) | Roles (Lead, Claude backend, Gemini frontend, `admin`, QA, docs), ownership, task board, git/GitHub flow, Definition of Done; original project history (started 27 April 2024). |
| [docs/QA-REPORT.md](docs/QA-REPORT.md) | Independent QA report (v0.1 full audit + v0.2 verification update), defects/residual risks. |
| [AGENTS.md](AGENTS.md) · [CLAUDE.md](CLAUDE.md) · [GEMINI.md](GEMINI.md) | Short project entry points for Codex/DeepSeek, Claude Code and Gemini CLI. |
| [scripts/README.md](scripts/README.md) | Scripts + optional Playwright QA tooling setup. |

**History:** TransitHub was started on **27 April 2024** as a C++/route-master prototype (repo `Ratshili9/TransitHub`, created 27 April 2024). In December 2026 the repository contents were replaced in place with this rebuild — the name, original creation date and start date are kept; the old prototype files were removed. v0.1 (pilot demo) and v0.2 (Limpopo launch) are tagged `v0.1.0-pilot` and `v0.2.0-limpopo`.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `http://127.0.0.1:8000` shows JSON `Not Found` or no UI | Frontend not built — `cd frontend; npm run build`, then restart/serve. Check `frontend\dist\index.html`. |
| Port 8000 already in use | Stop the other process or `.\scripts\start-demo.ps1 -Port 8080`. |
| Owner console says the code is wrong | The code is `TH_ADMIN_CODE` from the env of the **running** server; if unset, read `backend\data\admin-code.txt`. Restart after changing env. |
| Operator/driver code rejected | Codes may have been rotated in Admin/Operator → use the current code shown there (or rotate again). Suspended operators/deactivated drivers cannot sign in. |
| I was signed out suddenly | Token expired (7 days), operator suspended, driver deactivated, or code rotated — sign in again with the current code. |
| Old UI after rebuilding | Hard refresh (`Ctrl+Shift+R`), or clear the service worker in DevTools → Application; `sw.js` cache version is `transithub-shell-v4`. |
| Map tiles blank / grey | Demo tiles are Esri with OSM fallback; check internet/ad-blockers. Route lines and bus pills still draw without tiles. Don't hammer OSM public tiles. |
| Credits/pass state looks odd during a demo | `.\scripts\start-demo.ps1 -Reset` + **Profile → Reset this device**. |
| Forgot a seeded demo code | Table above; or admin rotation; or `-Reset` restores the documented seed codes. |
| `npm run build` errors | Node 20.19+/22.12+; re-run `npm install`. |
| `.\.venv\Scripts\python` not found | Create the venv from `backend/` (`python -m venv .venv`) or use system Python. |
| Data lost after redeploy | No persistent disk/volume on the host — see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) §3. |

---

## Status, license and disclaimer

- **Status:** **v0.2 Limpopo-launch pilot demo** for a founder pitch to bus operators (January 2026). Not a public production service; no hosted production URL yet. Demo data is fictional; ratings, bios, routes, schedules, sponsors and reports are invented.
- **License:** **proprietary — all rights reserved.** No `LICENSE` file is included; the public repository is for review, not an open-source licence. Third-party packages remain under their own licences.
- **No real payments or money transmission.** Credits are demo units with no cash value; welcome credits/top-ups are free demo actions; no card data is collected.
- **No real personal data.** The manifest shows group size, stops, reference and boarding code only; driver profiles are fictional and contain no phone numbers; rider reports are anonymous to operators/admins.
- **Known pilot blockers before real use:** individual staff accounts + 2FA + login rate limits (today: shared rotatable codes), owner-code handling, PIN/account recovery, real payments/PSP + refund policy, real AVL/GPS, trustworthy occupancy, formal accessibility audit, POPIA/data-retention review, PostgreSQL/Supabase migration, real operator data replacing the demo seed.
- **Questions / feedback:** open an issue on [github.com/Ratshili9/TransitHub](https://github.com/Ratshili9/TransitHub) or contact the founder. Product open questions are tracked in [docs/PRODUCT.md](docs/PRODUCT.md).

<div align="center">
<sub>TransitHub · Buses, made easy. · v0.2 Limpopo launch · Started 27 April 2024 · South Africa 🇿🇦</sub>
</div>
