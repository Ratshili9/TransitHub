# TransitHub — GEMINI.md (v0.2 Limpopo Launch)

> Entry point for Gemini CLI / Gemini-based agents. **Read [docs/TEAM.md](docs/TEAM.md) first** — roles, write scopes, task board, Definition of Done, git/GitHub flow.
> **Older notes are superseded.** The 2024 C++/route-master prototype was removed in the 2026 rebuild; an earlier unrelated YOLO/VLM/`claude-flow` setup does not apply. Repo: [github.com/Ratshili9/TransitHub](https://github.com/Ratshili9/TransitHub) (public for review; proprietary/all rights reserved, no LICENSE).

## What we are building

**TransitHub** is a South African bus-transit pilot. **v0.2 is the Limpopo launch**: live in Limpopo (Polokwane) with fictional **Polokwane Metro** (local) and **Limpopo Coaches** (intercity) — 3 local + 3 long-distance routes (LP1–LP3, LC1–LC3), 20 stops, 8 buses/drivers. Passengers stay login-free (device wallet + 4-digit PIN + demo credits): live map, routes/stops/fares/schedules, **driver + operator profiles** on bus tap, **Report a concern**, a first-timer guide, **Sponsored** home ads, **Where we're live** (Limpopo live; Gauteng, Western Cape, KZN + others coming soon), boarding passes for up to six people. Staff: **driver** `/driver` (6-digit code, assigned trips only); **operator** `/operator` (company code, scoped dashboard: Overview, Fleet, Routes, Drivers, Reports, Alerts); **platform owner** `/admin` (owner code: Overview, Operators onboard/suspend/activate/rotate + starter-network cloning, Ads, Regions, Reports). Backend: FastAPI + SQLite (121 tests) or PostgreSQL/Supabase via `DATABASE_URL` (adapter implemented & verified locally; hosted cutover pending credentials). New **“Sunrise Route”** icon. *Started 27 April 2024 · Rebuilt for the Limpopo launch, 2026.*

## Your role: frontend / UX engineer

Per [docs/TEAM.md](docs/TEAM.md): Gemini owns the React UI (frontend/UX) — passenger pages, driver console, operator dashboard, and (via the `admin` agent) the platform-owner console.

- Shared scaffold is **Lead-owned**: `frontend/src/lib/**`, `components/**`, styles `tokens/base/ui/map/shell.css`, `App.tsx`, `main.tsx`, configs, `public/**`, `scripts/**`. Page owners must not edit them; message the Lead with a missing prop/bug.
- Use `api.*` from `lib/api.ts` (token-aware), `auth` from `lib/auth.ts`, types from `lib/types.ts`, shared UI (`components/ui.tsx`), `TransitMap`, `ReportSheet`. Don't hand-roll fetch or add dependencies.
- Own only your assigned files; report blockers early. A shared component change is a Lead request, not a local fork.

## Read first

1. [docs/TEAM.md](docs/TEAM.md) — roles, ownership map, task board, DoD, git flow.
2. [docs/PRODUCT.md](docs/PRODUCT.md) — personas, scope, reports/ads/regions/auth model, risks.
3. [docs/DESIGN-V0.2.md](docs/DESIGN-V0.2.md) + [docs/DESIGN.md](docs/DESIGN.md) — v0.2 UX brief and baseline design system/tokens.
4. [docs/API-V0.2.md](docs/API-V0.2.md) + [docs/API.md](docs/API.md) — frozen API contracts, auth, Limpopo seed.
5. [README.md](README.md) — demo codes, walkthrough, real vs simulated.

## How to pick up work

- `team_task_list` → ready task in your area → `team_task_get` → `team_task_update` `claim` with expected revision.
- `cd frontend; npx tsc --noEmit` must pass; verify flows in a real browser (Vite :5173 or built :8000; Playwright-core + Chrome — see `scripts/README.md`); never run `npm run build` concurrently with the Lead.
- Work only in `write_scopes`; complete the task and send the Lead a concise report (files, flows + evidence, issues).
- Blocked / contract or shared-component gap → message the Lead early. Don't fork the contract.

## Non-negotiables

- **Passengers stay login-free; staff roles are enforced by the API** — UI follows (login screens, scoped views, no operator switcher, sign-out, 401/403 handling). Hiding a button is not access control.
- **Limpopo-first, data-driven, no Jozi remnants** in UI or docs (Johannesburg Park Station is a legitimate LC1 stop). No fake phone numbers or contact details for drivers/operators; ratings/bios/experience are labelled demo data; reports are anonymous.
- **Demo honesty:** simulated buses, demo credits (1 credit = R1, no real money), fictional operators/routes/ads/reports, no real GPS/sensors. Ads always "Sponsored · Demo sponsor". Never claim a hosted production service.
- **No real payments, card data or personal data.** Long-distance = info/alerts only (no pay CTA). Local pass = boarding pass, not a reserved seat.
- **Accessibility is a requirement:** semantic controls + labels, keyboard/focus, ≥44–48px targets, larger text (rem-based), list equivalents for maps, errors announced, no colour-only status, reduced-motion respected.
- **Strong visual bar:** warm paper/emerald/amber palette, Plus Jakarta Sans + IBM Plex Mono, rounded cards, generous spacing; dark driver cockpit; distinct platform-owner console. Don't regress the v0.1 design.
- **No secrets/junk in commits:** no `.env`, DB, `node_modules`, `dist`, `.tools`. No new npm dependency without Lead approval.

## Run and verify (Windows PowerShell)

```powershell
# Terminal 1 — API + built frontend on :8000 (Lead typically runs this)
cd backend; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# Terminal 2 — Vite dev :5173 (proxies /api → :8000)
cd frontend; npm run dev
# Typecheck
cd frontend; npx tsc --noEmit
```

- Demo codes: operators `Polokwane Metro PM-7K4Q2X`, `Limpopo Coaches LC-9T2M8V`; drivers `412806` Tebogo/Bus 101/LP1, `430917` Masingita/Bus 108/LP1, `508221` Thoriso/Bus 205/LP2, `527640` Rendani/Bus 219/LP2, `614308` Ntsako/Bus 301/LP3, `620451` Kgaugelo/Coach 501/LC1, `738512` Mpho/Coach 507/LC2, `752903` Tshilidzi/Coach 515/LC3. Owner code: `TH_ADMIN_CODE` env or local `backend/data/admin-code.txt` (never commit or print a real one).
- Passenger routes: `/`, `/routes`, `/routes/lp1`, `/map`, `/operators/polokwane-metro`, `/book/lp1`, `/pass/:id`, `/wallet`, `/profile`, `/guide`, `/alerts`. Staff: `/driver`, `/operator`, `/admin`.
- Map tiles: Esri World Street Map with OSM fallback (OSM public tiles rate-limit busy demo IPs). Don't switch back to CARTO (needs API key).

## v0.2 boundaries

- **In:** Limpopo passenger experience (Home/Regions/Sponsored/Routes/RouteDetail/Map/OperatorProfile/Guide/Alerts/Book/Pass/Wallet/Profile); public operator & driver profiles; Report a concern (map + pass + profile) → operator/admin reports; driver login + scoped console; operator login + Drivers/Reports/Alerts/Fleet/Routes/Overview; Admin console; sessions; new icon; PWA; larger text; English only.
- **Out:** real payments/PSPs; long-distance booking; real GPS/AVL; native apps; extra languages; real operator/driver/rating/ad data; individual staff accounts/2FA/login rate limits; ad/operator billing; hosted production URL / hosted Supabase cutover (pending founder credentials); Docker image build.
- **Status:** v0.2 Limpopo launch pilot demo — fictional data. v0.1 QA + v0.2 verification notes in [docs/QA-REPORT.md](docs/QA-REPORT.md). Open questions: [docs/PRODUCT.md](docs/PRODUCT.md) §12.
