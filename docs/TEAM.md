# TransitHub — Team Charter & Working Agreement (v0.1)

> **Who this is for:** everyone building TransitHub — Claude, Gemini, Codex/DeepSeek, QA and docs — human or agent.
> **What it answers:** which stack we use, who owns what, how work is picked up, how we coordinate, and what "done" means.
> **Canonical contracts:** [API.md](API.md) (technical contract) and [DESIGN.md](DESIGN.md) (UX brief) are **Lead-owned and frozen for v0.1**. This file is owned by docs; it does not override either.
> **Product context:** [PRODUCT.md](PRODUCT.md). **How to run and demo:** [README.md](../README.md).

---

## 1. The answer: which app, which stack, who does what

We are building a **mobile-first installable web app (PWA) + FastAPI backend**, runnable on one laptop for the founder's operator pitch. The passenger experience comes first; the driver console and operator dashboard prove the operational loop. No login, no real payments, simulated buses, fictional operators. Long-distance seat reservations and real payments are Phase 2.

### 1.1 Stack

| Layer | Choice for v0.1 | Why | Evolution (not now) |
|---|---|---|---|
| Passenger client | React + TypeScript + Vite, mobile-first PWA at a 480px app column | Fast to build, installable on a phone, one codebase for the demo; no app-store friction | Native app only if pilot data demands it |
| Driver client | Same React app, dark phone-first route `/driver` | One scaffold, no new distribution; high-contrast, one-thumb controls | Expo/React Native driver app for offline, push, camera |
| Operator dashboard | Same React app, desktop route `/operator` | Shared components/types; desktop-friendly layout at 1024px+ | Dedicated admin app if it grows |
| Map | Leaflet + OpenStreetMap standard tiles (free, no API key) | Route polylines and moving markers are easy to draw; tile failure is non-fatal | Real AVL/GPS feed |
| Backend | Python 3 + FastAPI, Pydantic, stdlib `sqlite3`, asyncio simulator tick | Small, typed, testable; one process serves the API and built frontend | PostgreSQL + PostGIS; managed services |
| Data | SQLite file `backend/data/transithub.db`, auto-seeded; `TH_DB_PATH` / `TH_RESET=1` | Zero setup for a laptop demo; deterministic seed data | PostgreSQL/PostGIS in the pilot |
| Money | Demo credits (1 credit = R1), 4-digit PIN, no PSP | Tests the credits + PIN product model without payment risk | PSP, tokenisation, refunds, operator settlement |
| Tests | pytest + httpx | Contract-level proof of every endpoint and the demo story | CI + end-to-end suite |

**Why this stack:** the founder asked for UI + backend, no login and no real payments, starting small. A PWA gets a credible, installable passenger experience in front of an operator fastest; a single FastAPI service keeps the pilot to one laptop and one command; SQLite removes all setup until real scale is the problem. We are not claiming this is the final production architecture — it is the smallest stack that can prove the product.

### 1.2 Roles

The role is the accountability; the model/tool is who is doing it in the v0.1 build.

| Role | Who (v0.1 build) | Accountable for | Writes |
|---|---|---|---|
| **Lead / architect / integrator** | DeepSeek Harness (Codex/DeepSeek) — `lead` | Architecture; shared scaffold and design system; `API.md` + `DESIGN.md`; integration; product calls; final verification; git | `docs/API.md`, `docs/DESIGN.md`, frontend scaffold (`package.json`, configs, `index.html`, `public/**`, `src/main.tsx`, `src/App.tsx`, `src/styles/tokens.css`, `base.css`, `ui.css`, `map.css`, `shell.css`), `src/lib/**`, `src/components/**`, `scripts/**` |
| **Backend & data engineer + verification partner** | Claude — `backend` | FastAPI app, SQLite schema/seed, wallet/PIN/pass logic, simulator, driver/operator endpoints, pytest suite; correctness and security review of contracts | `backend/**` |
| **Frontend / UX engineer** | Gemini — `passenger-browse` (P1), `passenger-wallet` (P2), `driver` (DR), `operator` (OP) | Passenger pages and flows, driver console, operator dashboard; accessibility; visual polish; browser verification | `src/pages/passenger/**` (except the Lead-owned `PassengerLayout.tsx` shell), `src/pages/driver/**`, `src/pages/operator/**`, `src/styles/driver.css`, `src/styles/operator.css` (per the ownership map in [DESIGN.md §6](DESIGN.md)) |
| **QA & release checks** | `qa` | End-to-end demo walkthrough, regression pass, accessibility and mobile checks, defect reports; verdict **GO WITH CAVEATS** on the v0.1 build (see [QA-REPORT.md](QA-REPORT.md)) | `docs/QA-REPORT.md`; fixes only by agreement with the file owner |
| **Docs / product editor** | `docs` | This charter, product brief, README, agent entry files; verifying every documented claim against the built app | `docs/TEAM.md`, `docs/PRODUCT.md`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` |
| **Founder** | Product owner | Scope, pricing, which operator/city, launch decisions; reviews the pitch | — |

**Model-agnostic note:** if the tool mix changes, the roles and write scopes stay. Claude is our backend/data and verification counterpart, Gemini our frontend/UX counterpart, DeepSeek/Codex the Lead. If a different model fills a role, it inherits that role's scope and rules.

### 1.3 Team norms

- **Passengers first.** When effort is short, a first-time rider understanding the bus and paying for a pass beats an internal nicety. Driver and operator views exist to make that loop real.
- **Honesty is a feature.** Simulated buses are labelled; demo credits are labelled; estimates are called estimates; no invented schedules, phone numbers, partnerships or sensor capability. Never present a demo as live production.
- **The contract is frozen.** `docs/API.md` and `docs/DESIGN.md` are the single source of truth. If they are wrong or incomplete, **message the Lead** — do not silently diverge, rename fields, or edit the contract.
- **Owner decides, Lead integrates.** Each owner decides how to implement inside their files. Cross-cutting changes, shared components and contract changes go through the Lead.
- **Evidence over assertion.** "Done" means the build, test or browser check was actually run and the result reported. "Unverified" is an acceptable status; "probably works" is not.

---

## 2. Repository map and ownership

```
Transithub/
├─ backend/                 # FastAPI app, SQLite, simulator, tests        → backend
│  ├─ app/                  # main.py, db, seed, services, simulator
│  ├─ tests/                # pytest suite
│  └─ requirements.txt      # pinned-ish deps
├─ frontend/                # React + TypeScript + Vite PWA               → see split below
│  ├─ public/               # manifest, icons, static assets               → lead
│  ├─ src/
│  │  ├─ main.tsx, App.tsx, lib/**, components/**, styles/{tokens,base,ui,map,shell}.css → lead
│  │  ├─ pages/passenger/PassengerLayout.tsx (shell)                      → lead
│  │  ├─ pages/passenger/HomePage, RoutesPage, RouteDetailPage, MapPage, GuidePage, AlertsPage → passenger-browse (P1)
│  │  ├─ pages/passenger/BookPage, PassPage, WalletPage, ProfilePage      → passenger-wallet (P2)
│  │  ├─ pages/driver/** (incl. DriverLayout) + styles/driver.css          → driver (DR)
│  │  └─ pages/operator/** + styles/operator.css                           → operator (OP)
│  ├─ package.json, vite.config.*, tsconfig*, index.html                   → lead
│  └─ dist/                 # build output (generated, not committed)      → lead
├─ docs/
│  ├─ API.md, DESIGN.md     # frozen contracts + seed data                 → lead
│  ├─ TEAM.md, PRODUCT.md   # this charter + product brief                 → docs
│  ├─ QA-REPORT.md          # independent QA report — GO WITH CAVEATS; QA-01 fixed + retested → qa
│  └─ screenshots/          # 01-home.png … 09-wallet.png                  → lead
├─ scripts/                 # start-demo.ps1, dev.ps1, qa-smoke.mjs, qa-shots.mjs, make_icons.py + README → lead
├─ README.md                # pitch, quick start, demo script, stack        → docs (verified by lead)
├─ AGENTS.md, CLAUDE.md, GEMINI.md  # short entry points for each agent    → docs
└─ .gitignore               # excludes deps, build output, DBs, env, caches → lead
```

- **Write scope is per file/directory, not per intention.** If you need a change outside your scope, message the owner (or the Lead if unsure) with the exact file, the change and why. Do not "just fix it" in someone else's files.
- **Scaffold and shared components are Lead-owned.** Page owners must not edit `src/lib/**`, `src/components/**`, `src/styles/tokens.css`, `base.css`, `ui.css`, `map.css`, `shell.css`, `App.tsx`, `pages/passenger/PassengerLayout.tsx` or route config. If a shared component is missing a prop or has a bug, message the Lead and keep working around it if you can.
- **Backend owns `backend/**` only.** It does not rewrite the frontend to match its output; if the contract is ambiguous, raise it. The Lead arbitrates.
- **QA and docs are read-mostly.** QA may fix by agreement with the owning agent; docs edits only its six files. Neither edits code unilaterally.
- **Do not create files outside your scope.** No stray `notes.md`, scratch scripts or copies. Keep each file under ~500 lines where practical.
- **Dependencies:** no new npm or pip dependency without Lead approval. Available frontend packages: react, react-dom, react-router-dom, leaflet, lucide-react, fonts. Backend: fastapi, uvicorn, pydantic, pytest, httpx; stdlib otherwise.
- **Legacy note:** root `AGENTS.md` and `CLAUDE.md` previously described an unrelated YOLO/VLM transit-infrastructure project and `claude-flow` orchestration. Those instructions are **superseded for TransitHub**; the entry files now point here. Do not revive `claude-flow`/Ruflo, VLM or YOLO instructions for this app.

---

## 3. How work is picked up

Work is tracked on the **shared Agent Teams task board** (tools: `team_task_list`, `team_task_get`, `team_task_update`, `send_message`). It is the only source of truth for who is doing what — not chat memory, not a markdown TODO.

1. **Look before you build.** Call `team_task_list` and find a **ready, unowned** task in your area. Read the task description in full, plus any `blocked_by` tasks. If your area has no ready task, message the Lead rather than inventing one.
2. **Claim with the current revision.** `team_task_get` → `team_task_update` with `action: "claim"` and the exact `expected_revision`. Never claim by editing a description; never work a task someone else owns. If two agents race, the board's revision check decides — the loser picks another task.
3. **Respect blockers and write scopes.** Do not start a blocked task; do not write outside the task's `write_scopes`. The scopes are advisory for coordination, not a lock — overlapping scopes need a message to the other owner before you start.
4. **Work in the real files.** Backend implements `backend/**`; the matching frontend owners consume `src/lib/api.ts` and `src/lib/types.ts` from the Lead's scaffold. Do not wait for everything to be perfect; build against the frozen contract.
5. **Verify your own work.** Run the commands in §6 and do the browser checks that apply. Fix what you find inside your scope; report what you cannot.
6. **Complete the task with evidence.** `team_task_get` for the latest revision → `team_task_update action: "complete"` → send the Lead a concise report: files changed, commands run + results, anything unverified, deviations/assumptions, follow-ups.
7. **Release if you stop.** If you cannot finish (blocked, out of scope, out of time), `action: "release"` with a short status in the task or a message to the Lead. Do not leave a claimed task silently idle.
8. **Board tools unavailable?** (e.g. running in a CLI session that cannot reach the board.) Ask the Lead to claim/reassign the task to you and to mark it complete on your report; do not invent a parallel board or edit docs to track status.

**Task hygiene:** one deliverable per task; concrete acceptance criteria; scopes relative to the repo root; add `blocked_by` only for real dependencies; report deviations in the completion message and, if they affect design/product, ask the Lead to record them in the canonical docs.

### 3.1 Hand-offs and communication

- **Message the Lead** when: a task is complete; you are blocked for more than ~20–30 minutes; you need a contract or shared-component change; you find a scope conflict or a mismatch between API.md/DESIGN.md and reality; you are about to make a product-visible deviation.
- **Message the owner directly** for file-local hand-offs (e.g. passenger-wallet → backend about an error code, or driver → Lead about a shared component prop), and copy the Lead only if it changes scope or timing.
- **Keep messages short and actionable:** what you need, why, the exact file/endpoint, and what you will do while waiting. Use evidence (command, output, URL, screenshot path). No secrets, tokens or personal data in messages.
- **Do not idle-poll.** If you are waiting on another agent, continue useful work in your scope or end your turn; the runtime delivers replies.
- **Decisions are recorded, not remembered.** Product decisions belong in [PRODUCT.md](PRODUCT.md) (docs owner, Lead approval); contract changes in API.md/DESIGN.md (Lead); status/blockers in the task board. If a chat decision is not written down, it is not yet a decision.

### 3.2 Escalation and decision rights

| Decision | Decided by | Recorded in |
|---|---|---|
| Product scope, priorities, cuts | Lead (with founder) | `docs/PRODUCT.md`, task board |
| API shapes, enums, seed data, error codes | Lead | `docs/API.md` |
| UX flows, page ownership, shared component props | Lead | `docs/DESIGN.md` |
| Implementation details inside an owned area | Area owner | code / task report |
| Changing a frozen contract | Lead only, after checking both sides | API.md / DESIGN.md |
| Adding a dependency, changing the stack | Lead | README.md / task report |
| Release go/no-go for the demo | Lead + QA | task board, QA report |
| Pricing, pilot operator, legal/POPIA, payment provider | Founder | `docs/PRODUCT.md` open questions |

---

## 4. Branch and commit etiquette

The Lead initialises and owns the git repository; the pilot ships from `main`.

- **During the v0.1 build**, small cohesive commits directly on `main` are fine — everyone shares one working tree and integration is continuous. Never rewrite published history, force-push, or `git reset --hard` another owner's work.
- **For parallel feature work** (especially once Claude/Gemini are working concurrently across areas), use short-lived branches named `feat/<area>-<slug>` (e.g. `feat/driver-manifest`, `feat/backend-wallet`), rebase or merge `main` in, and hand back to the Lead to integrate. One area per branch; do not mix docs, backend and frontend in one branch unless the Lead asks.
- **Conventional commits**, imperative, one logical change: `feat(wallet): ...`, `fix(driver): ...`, `docs(readme): ...`, `test(api): ...`, `chore(web): ...`, `refactor(lead): ...`.
- **Commit only what you changed.** Do not stage or commit another owner's in-progress files; do not commit `backend/data/*.db`, `.venv/`, `node_modules/`, `frontend/dist/`, `.env`, logs, caches, secrets or real personal data. `.gitignore` is Lead-owned.
- **No pushing to a remote, no releases/tags, no deleting branches** without the Lead's explicit go-ahead. Releases and tags (e.g. `v0.1.0-pilot`) are the Lead's call after the release checklist.
- **Commit message should explain why.** If a commit changes behaviour in a way that affects another owner, say so and message them.

---

## 5. Definition of Done

A task is done when **all** of these hold for the work it covers:

**Every task**
- [ ] Acceptance criteria in the task description are met; changes are inside the task's write scope.
- [ ] The relevant build/tests were run after the last change; output is reported, not assumed.
- [ ] No secrets, real credentials, real personal data, real payment details or `.env` files added.
- [ ] No login/auth, real money or real operator claims introduced silently.
- [ ] Demo-only reality is labelled honestly in UI copy and docs (simulated buses, fictional operators, demo credits, no real payments).
- [ ] Accessibility considered: semantic controls, labels, keyboard/focus, ≥48px primary touch targets, not colour-only, map has a list equivalent.
- [ ] Task completed on the board with a report to the Lead (files, evidence, unverified items, deviations).

**Backend**
- [ ] Every endpoint in `docs/API.md` implemented with the exact shapes, enums, status codes and error codes.
- [ ] `cd backend && python -m pytest` passes (wallet/PIN/top-up, quote/pass, insufficient credits, stop order, long-distance rejection, cancel refund, board/alight/walk-ups/crowding, incident→suspended+alert, start/end, operator overview + alerts).
- [ ] Fresh DB seeds correctly and resets via `TH_RESET=1`; live positions advance on read; suspended trips stay frozen.
- [ ] Static frontend serving works when `frontend/dist` exists and does not break when absent; SPA fallback does not swallow `/api`.
- [ ] A live smoke check (`/api/health` + a wallet→pass→manifest flow) was run on port 8000.

**Frontend**
- [ ] `cd frontend && npm run build` passes TypeScript strict and Vite build.
- [ ] The page works against the real backend at `http://127.0.0.1:8000` in a real browser (not just a mocked story).
- [ ] Mobile check for passenger/driver at ~390×844 (and usable at 360px); desktop check for operator at ≥1024px.
- [ ] Loading, empty, error and 404 states handled where relevant; no console errors; no dead-end navigation.
- [ ] Uses `api.*`, shared types/format helpers, shared components and tokens — no hard-coded brand colours or hand-rolled fetch.
- [ ] Copy follows [DESIGN.md §1](DESIGN.md): plain English on the passenger side ("getting off at"), no "alighting" in rider UI, demo labels where buses or payments appear.
- [ ] Long-distance routes never reach checkout; local pass is described as a boarding pass, not a reserved seat.

**QA / docs**
- [ ] QA evidence in `docs/QA-REPORT.md`: what was tested, environment, result, defects (with owner) and retest status.
- [ ] Docs claims checked against the built repo and a live run: commands, routes, ports, scripts, screenshots, feature list, "what is real vs simulated".
- [ ] Every relative link resolves; screenshots exist and match their captions; no over-promising beyond v0.1.

**Not done if:** the build is broken; the happy path only works on one machine/screen; an endpoint is stubbed or mocked in the demo; a contract was changed without the Lead; files outside the write scope were edited; "done" is claimed without a command or browser check.

---

## 6. How to run and verify

All commands are for Windows PowerShell unless noted. Run from the repo root unless a `cd` is shown. Details and the demo script are in [README.md](../README.md).

### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest                       # full contract suite
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# or, if using system Python:
python -m pytest
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
- Health: `Invoke-RestMethod http://127.0.0.1:8000/api/health` → `{"status":"ok",...}`.
- DB: `backend/data/transithub.db`; `$env:TH_DB_PATH` overrides the path; `$env:TH_RESET="1"` recreates and reseeds on startup.

### Frontend
```powershell
cd frontend
npm install
npm run build        # tsc + vite build → frontend/dist (served by FastAPI at http://127.0.0.1:8000)
npm run dev          # Vite dev server at http://127.0.0.1:5173, proxies /api → http://127.0.0.1:8000
```
Production-style demo: build the frontend, then run uvicorn from `backend/` and open `http://127.0.0.1:8000`. Dev mode: run the backend on 8000 and `npm run dev` on 5173.

### Convenience scripts (Lead-owned)
`scripts/start-demo.ps1 -Reset` builds the frontend if needed and starts uvicorn for the all-in-one demo at `http://127.0.0.1:8000`; it also accepts `-NoBuild` and `-Port`. `scripts/dev.ps1` starts backend + Vite for development. See [scripts/README.md](../scripts/README.md) for every script, including the dev-only Playwright helpers (`qa-smoke.mjs` for a route smoke check, `qa-shots.mjs` for the README screenshots; `.tools/` is git-ignored). Scripts are optional wrappers around the commands above.

### QA status (v0.1, 17 December 2026)

Independent QA (agent `qa`, not an author of the app) returned **GO WITH CAVEATS**: the passenger → driver → operator loop passed end to end; **98 of 98** browser/API checks pass with **no open defects**, and 77 backend tests passed. The single accessibility finding — **QA-01**, token-level text contrast (muted helper text, amber/red pills, white on the JM2 orange badge) — was fixed in the final build (darker contrast tokens in `tokens.css`/`driver.css` and JM2 colour `#D97828 → #B45309`) and independently re-tested by QA at **0 below WCAG AA across 614 sampled text elements** (419 core states + 195 add-on; the Lead's run: 426/0). The documentation findings **QA-02** (expected-alightings aggregate wording), **QA-03** (alerts do not appear on the live map) and **QA-04** (scripts list) are corrected in [README.md](../README.md). The caveats remain the documented pilot blockers — open staff endpoints, device-only wallet, demo credits, simulated buses, no screen-reader/real-device/formal WCAG audit — so never expose this build publicly. Evidence and method: [QA-REPORT.md](QA-REPORT.md).

### Manual checks before any "done" claim
- **Passenger:** Home → Routes → Route detail → Buy a pass (set PIN; try 2 passengers) → Boarding pass → Wallet reflects fare and transaction; cancel before boarding refunds credits; top-up adds demo credits; long-distance route shows no pay button; guide and alerts render; larger text switches at Profile.
- **Driver (`/driver`):** open the matching trip → new pass appears in the manifest under its boarding stop with group size, destination, reference and boarding code → Board → walk-ups and crowding update the occupancy/"Almost full" state → report incident → bus suspends and alert appears for passengers → resume or end trip.
- **Operator (`/operator`):** overview KPIs, fleet, routes and alerts load for both Jozi Metro and Highveld Coaches; passengers/credits/passes move after the passenger purchase; compose an alert (route or network-wide) and see it on the passenger side (Home alert strip, the relevant route page, `/alerts` — **not** the live map; a selected suspended bus only shows "Service paused" + a link); resolve it.
- **Robustness:** refresh on deep links (e.g. `/pass/...`, `/routes/jm1`), unknown route shows a friendly 404, API down shows an error with retry (not a blank screen), no uncaught console errors.
- **Honesty pass:** every bus map says demo simulation; every payment/top-up says demo/no real money; no invented operator claims, phone numbers or "live GPS" wording.

---

## 7. Non-negotiables (quick reference)

1. **No login, no real payments, no card data, no real personal data.** Not "temporarily" added; these are founder cuts for v0.1.
2. **Demo labelled, always.** Simulated buses, fictional operators/schedules, demo credits, estimated occupancy. No claim of GPS, sensors or automatic passenger counting.
3. **Frozen contract.** API.md and DESIGN.md are Lead-owned; propose changes, don't fork them.
4. **Stay in your write scope.** Ask the owner; shared components and scaffold are Lead-only.
5. **Accessibility is required, not optional** — larger text, labels/focus, 48px targets, list equivalents for maps, plain English, pay-for-a-friend.
6. **No secrets, no `.env`, no DB files, no real data in commits.**
7. **Backend/operator endpoints are open by design in this demo** — flag them as a pilot blocker; never expose this build publicly.
8. **Evidence before "done".** Run it; report it; state what remains unverified.
9. **Passengers first** when trade-offs are needed.
10. **Ask early, record decisions, keep the pitch honest.**

---

*Questions about this charter or the task board: message the Lead. Questions about product scope: [PRODUCT.md](PRODUCT.md) and the open questions in §11. Ready to build? Check the task board.*
