# TransitHub — GEMINI.md

> Entry point for Gemini CLI on TransitHub. **Read [docs/TEAM.md](docs/TEAM.md) before claiming work** — it is the canonical team charter (roles, write scopes, task board, Definition of Done, commits, run/verify).
> **Older notes are superseded.** This repo previously held an unrelated YOLO/VLM bus-stop auditing project and `claude-flow`/Ruflo instructions. Those do not apply to TransitHub; ignore `claude-flow`, VLM/ONNX and the old transit-infrastructure notes for this app.

## What we are building

**TransitHub** is a South African bus-transit pilot app for a founder pitch to bus operators. v0.1 is an installable mobile-first PWA + FastAPI backend: passengers see live buses on a map and route timelines, buy a pass with demo credits (1 credit = R1) and a 4-digit PIN, and can pay for friends without the app; drivers get a manifest of who is boarding and where they are getting off; operators get a dashboard and publish service alerts. It is a **demo** — no login, no real payments, simulated buses, fictional operators (Jozi Metro local; Highveld Coaches long-distance). Long-distance seat bookings and real payments are Phase 2. Tagline: *Buses, made easy.*

## Your role: frontend / UX engineer

Per [docs/TEAM.md §1.2](docs/TEAM.md), Gemini owns the UI pages and their CSS, as scoped in [docs/DESIGN.md §6](docs/DESIGN.md):

- **Passenger browse (`passenger-browse`, P1):** `src/pages/passenger/{HomePage,RoutesPage,RouteDetailPage,MapPage,GuidePage,AlertsPage}.tsx` + `.css`.
- **Passenger wallet/booking (`passenger-wallet`, P2):** `src/pages/passenger/{BookPage,PassPage,WalletPage,ProfilePage}.tsx` + `.css`.
- **Driver console (`driver`, DR):** `src/pages/driver/**`, `src/styles/driver.css`.
- **Operator dashboard (`operator`, OP):** `src/pages/operator/**`, `src/styles/operator.css`.
- **Accessibility and visual polish:** larger-text scaling, labels/focus, 48px touch targets, list equivalents for maps, plain English, honest demo labels; verify every page in a real browser against the running backend.

**Do not edit the Lead-owned scaffold:** `package.json`, configs, `index.html`, `public/**`, `src/main.tsx`, `src/App.tsx`, `src/lib/**`, `src/components/**`, `src/styles/{tokens,base,ui,map,shell}.css`, `scripts/**`. Do not edit backend, `docs/API.md` or `docs/DESIGN.md`. If a shared component, prop, type or API helper is missing or wrong, message the Lead and keep working around it.

## Read first

1. [docs/TEAM.md](docs/TEAM.md) — roles, ownership, task board, DoD, commit etiquette.
2. [docs/PRODUCT.md](docs/PRODUCT.md) — product brief, personas, v0.1 scope, accessibility, honesty rules.
3. [docs/DESIGN.md](docs/DESIGN.md) — **frozen** UX brief: tokens, shells, shared components, page specs, ownership map.
4. [docs/API.md](docs/API.md) — **frozen** API contract and seed data (the types in `src/lib/types.ts` mirror it).
5. [README.md](README.md) — run commands and the demo walkthrough.

## How to pick up work

- `team_task_list` → pick a ready, unowned page task → `team_task_get` → `team_task_update` `claim` with the current `expected_revision`.
- Stay inside your task's `write_scopes`; use `api.*` from `src/lib/api`, types from `src/lib/types`, helpers from `src/lib/format`, shared components and CSS tokens. No new npm dependencies without Lead approval.
- Complete the task only after `npm run build` passes and the page was checked in a browser against the real backend. Send the Lead a short report: files, screenshots/URLs/evidence, unverified items, follow-ups.
- Blocked or need a contract/shared-component change? Message the Lead early. If your CLI cannot reach the task board, ask the Lead to claim/assign on your behalf.

## Non-negotiables

- **No login, no real payments, no card data, no real personal data** — founder cuts for v0.1.
- **Demo honesty:** label simulated buses ("Demo: buses are simulated"), demo credits/no real money, fictional operators and estimated occupancy. Long-distance routes never reach checkout; local passes are boarding passes, not reserved seats. No invented schedules, phone numbers or claims of GPS/sensors.
- **Accessibility is a requirement:** semantic controls and labels, keyboard/focus, ≥48px primary targets, larger text, plain English on the rider side ("getting off at", not "alighting"), never colour-only, and a list equivalent for every map.
- **Passengers first:** warm, calm, legible, not corporate; mobile 390×844 is the reference for passenger and driver; operator dashboard is usable at ≥1024px (stacks gracefully below ~900px).
- **Stay in your scope; frozen contract.** Do not edit backend, contracts, scaffold or another owner's files.
- **No secrets or generated junk in commits** (`.env`, `node_modules/`, `frontend/dist/`, DB files).

## Run and verify (Windows PowerShell)

```powershell
# Backend (needs to be running for real data): from backend/
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# (or: python -m uvicorn app.main:app --host 127.0.0.1 --port 8000)

# Frontend: from frontend/
npm install
npm run dev        # Vite at http://127.0.0.1:5173 (proxies /api → :8000)
npm run build      # tsc --noEmit && vite build → frontend/dist
```

- Full demo after `npm run build`: `http://127.0.0.1:8000` (driver `/driver`, operator `/operator`). Health: `/api/health`.
- Verify each page against the real API: loading, empty, error, 404; deep links and refresh; 360–390px mobile for passenger/driver; ≥1024px for operator; no console errors.
- Check the end-to-end story: buy a 2-passenger pass → it appears in the driver manifest under the right boarding stop → board/alight → operator dashboard KPIs and recent activity update → incident/alert visible to passengers on **Home**, the **relevant route page** and **`/alerts`**. The live map does not list alerts — a selected suspended bus only shows "Service paused" + a link to them. Reset data with `TH_RESET=1` on the backend, or "Reset this device" in Profile for a fresh wallet.

## v0.1 boundaries

- **In:** passenger pages in [docs/DESIGN.md §5](docs/DESIGN.md) (Home, Routes, Route detail, Live map, Buy a pass, Boarding pass, Wallet, Profile, How to ride, Alerts); driver console list + trip console; operator Overview/Fleet/Routes/Alerts with operator switcher; warnings/advisories; PWA installable; larger text; English only.
- **Out:** logins, real payments/PSPs, long-distance booking/seat inventory (Phase 2), real GPS/AVL, native apps, extra languages (isiZulu/Sesotho/Afrikaans planned), operator billing, multi-city scale.
- **Status:** v0.1 pilot demo — fictional data; not for public distribution or commercial use. Independent QA (17 Dec 2026): **GO WITH CAVEATS** — 98/98 checks, no open defects; QA-01 contrast fixed and independently re-tested (0/614 below AA) — [docs/QA-REPORT.md](docs/QA-REPORT.md). Product open questions: [docs/PRODUCT.md §11](docs/PRODUCT.md); team workflow: [docs/TEAM.md](docs/TEAM.md).
