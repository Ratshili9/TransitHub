<div align="center">

# 🚌 TransitHub

### Buses, made easy.

A South African bus-transit pilot for the people who find buses hardest to use — first-time riders, the friends they pay for, the drivers who carry them and the operators who run the service.

**v0.1 pilot demo** · Passenger PWA + driver console + operator dashboard · FastAPI + React + SQLite
**Fictional operators and schedules · simulated buses · demo credits only — no real money**

</div>

---

## What is TransitHub?

Buses are easy if you already know them. For everyone else — the rider who takes taxis because a taxi rank makes sense — the questions pile up: *Which route? Where do I get on? What does it cost? When does it run? How do I know I'm on the right bus? Where do I get off?*

TransitHub answers those questions in one calm, mobile-first app, then connects the purchase to the bus:

- **For passengers:** an Uber-like live map of buses, routes and stops; plain-English route detail (fare in credits, frequency, operating hours, journey time, stop timeline); a how-to-ride guide; alerts; and a **boarding pass** bought with credits + a 4-digit PIN. Add friends without the app — one pass covers up to six people, and the driver sees the whole group boarding and where they are getting off. No login.
- **For drivers:** a dark, one-thumb console showing who is boarding at each stop, their destination, group size and 4-digit code; tap **Board** / **Alight**; count walk-ups and cash passengers; set crowding; report delays, breakdowns, accidents and diversions.
- **For operators:** a desktop dashboard with today's buses, passengers, passes, credits and alerts; route and fleet views; publish and resolve service alerts that reach passengers' phones within seconds.

The founder's brief for v0.1 was deliberately tight: **no logins, no real payments — get the UI and backend right, start small.** This repository is that demo: credits + PIN, no-login, mobile-first, with two fictional operators — **Jozi Metro** (local city routes) and **Highveld Coaches** (long-distance). Real payments and long-distance seat reservations are Phase 2.

> **Read the full product thinking:** [docs/PRODUCT.md](docs/PRODUCT.md) — personas, MVP scope, wallet/PIN model and risks, accessibility, SA context, commercial hypothesis, roadmap and open questions for the founder.

---

## Screenshots

Captured from the v0.1 pilot build. Click any image to open it full size (files live in [`docs/screenshots/`](docs/screenshots/)).

| | | |
|:---:|:---:|:---:|
| [![Home](docs/screenshots/01-home.png)](docs/screenshots/01-home.png) | [![Live bus map](docs/screenshots/02-live-map.png)](docs/screenshots/02-live-map.png) | [![Route detail](docs/screenshots/03-route-detail.png)](docs/screenshots/03-route-detail.png) |
| **Home** | **Live bus map** | **Route detail** |
| [![Buy a pass checkout](docs/screenshots/04-book-pass.png)](docs/screenshots/04-book-pass.png) | [![Boarding pass](docs/screenshots/05-boarding-pass.png)](docs/screenshots/05-boarding-pass.png) | [![Driver console](docs/screenshots/06-driver-console.png)](docs/screenshots/06-driver-console.png) |
| **Buy a pass** | **Boarding pass** | **Driver console** |
| [![Operator dashboard](docs/screenshots/07-operator-dashboard.png)](docs/screenshots/07-operator-dashboard.png) | [![How-to-ride guide](docs/screenshots/08-how-to-ride.png)](docs/screenshots/08-how-to-ride.png) | [![Credits wallet](docs/screenshots/09-wallet.png)](docs/screenshots/09-wallet.png) |
| **Operator dashboard** | **How to ride** | **Credits wallet** |

> Recaptured from the final v0.1 build after the QA contrast/colour fix — the JM2 badge is now the darker orange; otherwise the story is unchanged. All nine files are stored in [`docs/screenshots/`](docs/screenshots/).

---

## Quick start (Windows PowerShell)

**Prerequisites:** Windows 10/11 with PowerShell, Python 3.10+ (3.10 was used to build the pilot), Node.js 20.19+ or 22.12+ / npm (Vite 8 requirement; built on Node 24), and a modern browser. Internet is needed for the first `npm install` and for map tiles; the app itself runs locally with no external services.

### 1. One-time setup

```powershell
# Frontend: install deps and build the production bundle → frontend\dist
cd frontend
npm install
npm run build

# Backend: create a virtual environment and install deps
cd ..\backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

### 2. Run the all-in-one demo

```powershell
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **<http://127.0.0.1:8000>** — FastAPI serves both the API (`/api/*`) and the built PWA. Health check: <http://127.0.0.1:8000/api/health>.

From the repo root you can also use the convenience wrappers (Lead-owned):

```powershell
.\scripts\start-demo.ps1            # build the frontend if needed, then serve everything on :8000
.\scripts\start-demo.ps1 -Reset     # recreate + reseed the demo database first (clean demo)
.\scripts\start-demo.ps1 -NoBuild   # skip the frontend build and use the existing dist/
.\scripts\start-demo.ps1 -Port 8080 # serve on another port (e.g. if :8000 is busy)
.\scripts\dev.ps1                   # dev mode: backend :8000 + Vite :5173 together
```

If `npm` is blocked by PowerShell execution policy, use `npm.cmd` in the same commands. If you prefer system Python (already provisioned on the build machine), skip the venv lines and run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend/`. See [scripts/README.md](scripts/README.md) for what each script does and the optional dev-only Playwright QA tooling (`.tools/`, git-ignored — not needed to run the app).

### 3. Dev mode (hot reload)

Run the backend in one terminal and Vite in another:

```powershell
# Terminal 1 — API on :8000
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Vite on :5173, proxies /api → http://127.0.0.1:8000
cd frontend
npm run dev
```

Open **<http://127.0.0.1:5173>**. Use `npm run build` when you want the all-in-one server on :8000 to serve the latest UI.

### 4. Reset the demo

| To reset… | Do this |
|---|---|
| **Server data** (passes, wallets, alerts, trips, analytics) | Start with `$env:TH_RESET="1"` set for that terminal, or run `.\scripts\start-demo.ps1 -Reset`. Or delete `backend\data\transithub.db` while the server is stopped — it is recreated and reseeded on next start. |
| **This device's wallet** (device ID, PIN, passes, local preferences) | In the app: **Profile → About this demo → Reset this device**. A fresh guest wallet with 120 welcome credits is created on next use. |
| **A different DB file** | Set `$env:TH_DB_PATH="C:\path\to\transithub.db"` before starting uvicorn. |

> `TH_RESET=1` wipes seeded and demo-created data. Device wallets live in the DB too, so resetting the server means using **Reset this device** in the browser to get a clean wallet.

### 5. Install it like an app (PWA)

The pilot is an installable PWA: web app manifest, icons and a service worker that caches the app shell and static assets (API calls are always live from the network). On desktop Chrome/Edge use the install icon in the address bar; on Android Chrome use **Install app / Add to Home screen**; on iOS Safari use **Share → Add to Home Screen**. Local `http://127.0.0.1:8000` is treated as a secure context. If you open the app from another device over LAN, install prompts require HTTPS. Offline data is not available — the app shell can load, but live buses, wallet and passes need the backend.

---

## Demo walkthrough (about 7 minutes)

No credentials are needed. The passenger wallet is created automatically on first use with **120 welcome credits**; the **PIN is set by you in the app** the first time you pay. Use a throwaway 4-digit PIN such as `4821` — not a PIN you use anywhere real. `/driver` and `/operator` are open in this demo by design.

1. **Start clean.** Start the backend with `$env:TH_RESET="1"` as described above, open <http://127.0.0.1:8000>, and if you have used the app before choose **Profile → Reset this device**.
2. **Passenger: find your bus.** From **Home**, point out the transport chooser (Bus; Taxi/Train "Soon"), "Where are you going?", any active service alerts (the clean seed includes a delay on JM1), live route cards and the "New to buses?" guide card. Go to **Routes** → **JM1 Soweto – CBD**. On the route page show: fare **15 credits ≈ R15**, **Every 12 min**, **Mon–Sun · 05:15–22:30**, journey time, service alert, the stop-by-stop timeline with ETAs, and the live map preview. ("Demo: buses are simulated.")
3. **Passenger: pay for yourself and a friend.** Choose **Buy a pass · 15 credits**. Pick **getting on at Orlando Stadium** and **getting off at Park Station**, set passengers to **2** ("Me" + "Friends without the app"). The total is **30 credits**. Set a 4-digit PIN (e.g. `4821`) when prompted and press **Set PIN & pay 30 credits** (on later purchases the button reads **Pay 30 credits**). You land on the **boarding pass** with a 4-digit boarding code, reference `TH-…`, the group size and the destination. The wallet now shows the −30 fare alongside the +120 welcome credits.
4. **Driver: see who is getting on.** Open **`/driver`** (or use the "Driver console" link in Profile / the operator sidebar). Open the bus named on the pass — e.g. **Bus 412** (`t-jm1-01`) or whichever bus the pass shows. The manifest lists the pass under **Orlando Stadium** as **"2 passengers · get off at Park Station"**, with the reference and the matching 4-digit boarding code. The **Expected alightings** strip is a per-stop aggregate of app passengers on board and still to board: on the clean seed Park Station shows 4 getting off and Ellis Park 2; once you buy your 2-person pass Park Station shows 6. It changes on purchase, not when you tap Board, and drops back to 4 after your group alights. Tap **Board**: the pass card switches from **Ready to board** to **On board**, and the estimated load rises from 36 to 38 on board (80% → 84%). Try **+1 boarded** under walk-ups, set crowding to **Standing only** or **Full**, and report a **Delay** or **Breakdown**. (Bus 412 is already at standing; "Almost full" = standing and occupancy ≥ 80%.)
5. **Operator: watch it land.** Open **`/operator`** with **Jozi Metro** selected. Passengers today, passes sold, credits redeemed and recent activity include the purchase and boarding; Fleet shows the bus and occupancy. Go to **Alerts** and publish, e.g., a **Diversion** on JM1 — within a couple of seconds it appears on the passenger side: the **Home alert strip**, the **JM1 route page** and **`/alerts`**. (The live map does not list alerts; a selected suspended bus shows a "Service paused" note and a link to service alerts.) Resolve it again and it disappears. Switch to **Highveld Coaches** to show the long-distance operator (2 coaches, HC1/HC2, its own alerts).
6. **Show the edges.** **Wallet** (`/wallet`): transactions, pass history, demo top-ups (+20 / +50 / +100 credits — no real payment) and PIN change. Buy another pass then **Cancel pass & refund** before boarding — credits come back. Open the long-distance **HC1 Johannesburg – Durban** route: info and alert only, no pay button ("Seat reservations open in Phase 2"). Visit **How to ride** (`/guide`) — the first-timer walkthrough, including paying for someone without a phone and what to do when the bus is full. Toggle **Larger text** in **Profile**. Check **`/map`** for moving buses and the accessible bus list.

**What to emphasise in the pitch:** the first-time rider can plan, pay and know where to get off without a login; paying for a friend without the app shows up as two people on the driver's manifest; the operator sees the same trip and can warn riders about a delay or breakdown; and the app is honest about what it is — a working pilot with simulated buses and demo credits, not a live production service.

---

## What is real vs simulated

| Area | v0.1 reality |
|---|---|
| **Passenger app, driver console, operator dashboard** | Real, working UI backed by the local FastAPI service; state is stored in SQLite and survives restarts (unless reset). |
| **Credits wallet & PIN** | Real ledger logic: 120 welcome credits, integer credits (1 credit = R1), PBKDF2-hashed 4-digit PIN, atomic fare deduction, refund on pre-boarding cancellation. **Money is demo only** — welcome credits and top-ups are free, there is no cash value, no payment instrument and no payout. |
| **Passes & manifest** | Real end-to-end: buying a pass, the driver seeing it on the chosen trip, boarding, alighting, cancel/refund and status transitions all work against the API. A local pass is a **boarding pass, not a reserved seat**. |
| **Buses on the map** | **Simulated.** Buses move along the route polylines on a fast demo clock (a local lap takes 6–8 minutes; long-distance 15) and loop at the destination. No GPS/AVL, no real vehicles, no real operators. |
| **Routes, stops, fares, schedules, drivers, buses** | **Fictional demo data** set in Johannesburg and beyond (JM1–JM3 local, HC1–HC2 long-distance). Place names and coordinates are real-ish; operators, schedules, registrations and people are invented. Not official timetables or partnerships. |
| **Crowding & "people on board"** | Driver-reported state (seats / standing / full) plus an **estimate** = boarded pass passengers + driver-counted walk-ups − walk-up alightings, over seat capacity. "Almost full" = standing and occupancy ≥ 80%. No sensors, no automatic passenger counting. |
| **Service alerts** | Real create/resolve flow, authored by an operator or reported by a driver; they expire (driver alerts after 2 hours, operator alerts by chosen expiry). They appear on the **Home alert strip**, the relevant **route page** and **`/alerts`**, delivered by the `/api/live` feed the app polls every ~2 s. The **live map does not list alert messages** — a selected suspended bus shows "Service paused" and a link to service alerts. |
| **Operator analytics** | Today's KPIs and boardings-by-hour combine **seeded demo activity** with what happens in your demo session. On-time % is seeded. Not real historical reporting. |
| **Auth & identity** | None. A passenger wallet is an anonymous wallet bound to a random device ID in the browser; driver and operator endpoints are open for the demo. This is a **pilot blocker**, not a design for production. |
| **Payments** | None. No cards, EFT, wallets, PSP, PCI scope or operator settlement in v0.1. |
| **Long-distance** | Information and alerts only; no booking, no seat inventory or reservations (Phase 2). |
| **PWA / offline** | Installable; app shell and static assets cached by a service worker. API data is never cached — live data needs the network. |
| **Accessibility** | Larger-text mode, labels/focus states, 48px primary touch targets, plain-English passenger copy, map list equivalents, pay-for-a-friend, guide. Independent QA flagged a token-level contrast gap (QA-01); it was fixed in the final build and independently re-tested at **0 below WCAG AA across 614 sampled text elements** (419 core states + 195 add-on; the Lead's own run: 426/0). Still not a formal WCAG 2.2 AA audit; English only. |

**Not in v0.1 (do not claim it):** logins/accounts, real payments or top-ups, PIN recovery or cross-device wallets, long-distance bookings/seat reservations, real GPS tracking, push notifications, native apps, extra languages, operator billing/subscriptions, multi-city scale. See [docs/PRODUCT.md](docs/PRODUCT.md) for scope, risks and the roadmap.

---

## Tech stack and why

| Layer | v0.1 choice | Why this, for now |
|---|---|---|
| Passenger & driver UI | **React 19 + TypeScript + Vite**, installable **PWA** (manifest + service worker), mobile-first 480px app column; driver console dark & one-thumb | Fastest way to put a credible, installable, mobile-first product in front of an operator — no app-store or device-management friction. |
| Operator UI | Same React app at `/operator`, desktop layout ≥1024px | One codebase, shared types/components; desktop-first dashboard where operators actually work. |
| Map | **Leaflet** with OpenStreetMap standard tiles (free, no API key) | Route polylines + moving markers + stop list are straightforward; degrades when tiles fail. |
| Backend | **Python 3 + FastAPI** (Pydantic, stdlib `sqlite3`, asyncio simulator tick) | Small, typed, testable; one process serves `/api` and the built frontend on `:8000`; zero external services. |
| Database | **SQLite** at `backend/data/transithub.db`, auto-seeded, `TH_DB_PATH` / `TH_RESET` | Laptop demo with no setup; deterministic seed data. **PostgreSQL + PostGIS** is the production path for the pilot. |
| Money model | Demo **credits** (1 credit = R1), 4-digit PIN, no PSP | Tests the founder's credits + PIN + no-login model without payment risk; real payments via a PSP are Phase 2. |
| Tests | **pytest + httpx** | Contract-level proof of every endpoint and the full passenger → driver → operator loop. |
| Native driver app (later) | **Expo / React Native** | Offline manifests, push and camera/QR boarding for a real operator pilot — only once the PWA loop is validated. |

**Why not a native app now?** Native adds app-store, device and release overhead before the product story is proven. The PWA gets riders and drivers testing the same flow today. **Why not PostgreSQL/PostGIS now?** SQLite removes every moving part from a laptop demo; the schema and API are designed to move. **Why not real payments now?** The founder explicitly cut them from v0.1; adding a PSP, PCI scope, refunds and operator settlement would dwarf the product questions the demo is meant to answer.

---

## Repository map

```
Transithub/
├─ backend/                  FastAPI app, SQLite schema/seed, simulator, tests
│  ├─ app/                   main.py, database, seed, simulation + domain logic
│  ├─ tests/                 pytest contract suite
│  ├─ requirements.txt       pinned-ish Python deps
│  └─ data/transithub.db     generated SQLite DB (not committed)
├─ frontend/                 React + TypeScript + Vite PWA
│  ├─ public/                manifest.webmanifest, service worker, icons
│  ├─ src/
│  │  ├─ lib/                api client, types, wallet context, live polling, formatting, prefs
│  │  ├─ components/         shared UI + Leaflet map
│  │  ├─ styles/             tokens, base, UI, map, shell, driver, operator CSS
│  │  ├─ pages/passenger/    Home, Routes, Route detail, Map, Book, Pass, Wallet, Profile, Guide, Alerts
│  │  ├─ pages/driver/       trip list + driver trip console
│  │  └─ pages/operator/     overview, fleet, routes, alerts
│  └─ dist/                  production build (generated; served by FastAPI)
├─ docs/
│  ├─ PRODUCT.md             product brief, scope, wallet risks, roadmap, open questions
│  ├─ TEAM.md                roles, ownership, task board, DoD, git etiquette, run/verify
│  ├─ API.md                 frozen API contract, enums, error codes, seed data
│  ├─ DESIGN.md              frozen UX brief: tokens, components, page specs, ownership
│  ├─ QA-REPORT.md           independent QA report — GO WITH CAVEATS; QA-01 fixed + retested
│  └─ screenshots/           01-home.png … 09-wallet.png
├─ scripts/                  start-demo.ps1, dev.ps1 (wrappers), qa-smoke.mjs, qa-shots.mjs, make_icons.py — see scripts/README.md
├─ README.md                 this file
├─ AGENTS.md · CLAUDE.md · GEMINI.md   short entry points for each agent
└─ LICENSE                   not present — pilot demo, proprietary (see Status)
```

Roughly: **2 fictional operators · 5 routes (3 local, 2 long-distance) · 21 stops · 7 simulated buses**. Local routes are bookable; long-distance routes are information-only in v0.1.

---

## Documentation and team

| Read this | What's in it |
|---|---|
| [docs/PRODUCT.md](docs/PRODUCT.md) | Product brief and vision; personas & jobs-to-be-done; v0.1 scope vs out-of-scope; core journeys; credits/PIN/device-wallet model and risks (lost device, PIN, refunds, PCI/PSP, POPIA); accessibility; local vs long-distance rules; alert & crowding honesty; SA context; commercial model hypothesis; roadmap; **open questions for the founder**. |
| [docs/TEAM.md](docs/TEAM.md) | Which stack and why; roles for Claude (backend/data & verification), Gemini (frontend/UX), DeepSeek/Codex Lead (architecture, scaffold, contracts, product), QA/docs; ownership & write scopes; how to pick up work on the shared task board; hand-offs; branch/commit etiquette; Definition of Done; run/verify; non-negotiables. |
| [docs/API.md](docs/API.md) | Frozen technical contract: every endpoint, request/response shape, enums, error codes, simulation rules, seed data and backend acceptance criteria. |
| [docs/DESIGN.md](docs/DESIGN.md) | Frozen UX brief: brand, tokens, shells, shared components, page-by-page specs, accessibility rules and the file ownership map. |
| [AGENTS.md](AGENTS.md) · [CLAUDE.md](CLAUDE.md) · [GEMINI.md](GEMINI.md) | Short project entry points for Codex/DeepSeek, Claude Code and Gemini CLI. |
| [scripts/README.md](scripts/README.md) | What each script does, plus setup for the optional Playwright QA tooling. |
| [docs/QA-REPORT.md](docs/QA-REPORT.md) | Independent QA report (17 Dec 2026, revised 19:50 after retest): **GO WITH CAVEATS** — 98 of 98 browser/API checks pass, **no open defects**; QA-01 contrast fixed and independently re-tested (0 of 614 below AA); QA-02/03/04 docs corrections applied. Includes the evidence matrix, accessibility notes, pilot blockers and residual risks. |

**How the team works:** work is split by area on a shared task board, with one owner per file/directory; the Lead owns the API and design contracts and integrates, Claude owns backend/data and verification, Gemini owns frontend/UX pages, QA checks the demo end to end, and docs keeps the product brief, README and entry files true to what was built. The full working agreement — including scope, hand-offs and Definition of Done — is in [docs/TEAM.md](docs/TEAM.md).

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `http://127.0.0.1:8000` shows a JSON error (`{"error":{"code":"NOT_FOUND","message":"Not found. The frontend build isn't available yet."}}`) or no UI | The frontend hasn't been built. Run `cd frontend; npm install; npm run build`, then restart/refresh. Check `frontend\dist\index.html` exists. |
| Port 8000 already in use | Stop the other process, or run uvicorn on another port — but then Vite's `/api` proxy (target `:8000`) must be updated in `vite.config.ts` (Lead-owned) or run only the all-in-one demo. |
| I changed a page but `:8000` still shows the old UI | `npm run build` again (the backend serves `frontend\dist`, not source). Use `:5173` (`npm run dev`) while iterating. |
| Old UI after a rebuild / stale cache | Hard refresh (`Ctrl+Shift+R`), or unregister the service worker in DevTools → Application → Service Workers, or clear site data. The SW caches the app shell and static assets; API responses are never cached. |
| Credits/pass state looks odd during a demo | Reset the server (`TH_RESET=1`) and use **Profile → Reset this device** for a clean wallet, then reload. |
| `npm run build` errors about Node/TypeScript | Use Node.js 20.19+ or 22.12+ and re-run `npm install` (built on Node 24). |
| `.\.venv\Scripts\python` not found | Create the venv from `backend/`: `python -m venv .venv`, then install `requirements.txt`. |
| Map tiles don't load | The map still draws route lines and the bus list; check internet access. Tile failure is non-fatal by design. |

---

## Status, license and disclaimer

- **Status:** **v0.1 pilot demo** for a founder pitch to bus operators. Not a production service. Not for public distribution. The demo data is fictional; any resemblance to real schedules, operators or people is unintended.
- **License:** **proprietary — all rights reserved.** No `LICENSE` file is included; the pilot is not licensed for public distribution or commercial use. Third-party open-source packages (React, Vite, FastAPI, Leaflet, fonts, etc.) remain under their own licenses.
- **No real payments or money transmission.** Credits are demo units with no cash value; no card data is collected; welcome credits and top-ups are free demo actions.
- **No real passengers or personal data.** The driver manifest shows only group size, stops, reference and boarding code — no names or contact details. Do not enter real personal data into the demo.
- **Known pilot blockers before any real use:** staff authentication for driver/operator endpoints, PIN recovery and account recovery, real payments/PSP and refund policy, POPIA compliance and data-retention review, real AVL/GPS and trustworthy occupancy sources, accessibility audit, privacy/consent copy.
- **Independent QA (17 Dec 2026, revised 19:50 after retest):** **GO WITH CAVEATS** — the passenger → driver → operator loop passed end to end; **98 of 98** browser/API checks pass, **no open defects**, and backend `pytest` passed (77 tests). The one accessibility finding (QA-01: token-level contrast on muted text, amber/red pills and the JM2 orange badge) was fixed in the final build (darker tokens + JM2 colour) and independently re-tested by QA at **0 of 614** sampled text elements below AA (419 core states + 195 add-on; the Lead's run: 426/0). Three documentation findings (QA-02 expected-alightings wording, QA-03 alert coverage, QA-04 scripts list) are corrected in this README. The caveats still stand — open staff endpoints, device-only wallet, demo credits, simulated buses, no screen-reader/real-device/formal WCAG audit; never expose this build publicly. Full evidence: [docs/QA-REPORT.md](docs/QA-REPORT.md).
- **Questions, feedback or a demo:** contact the founder/Lead. Product open questions are tracked in [docs/PRODUCT.md §11](docs/PRODUCT.md).

<div align="center">
<sub>TransitHub · Buses, made easy. · v0.1 pilot demo · South Africa 🇿🇦</sub>
</div>
