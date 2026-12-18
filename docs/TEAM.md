# TransitHub — Team Charter & Working Agreement (v0.2 Limpopo Launch)

> **Who this is for:** everyone building TransitHub — Claude, Gemini, Codex/DeepSeek, `admin`, `db-migrate`, QA and docs — human or agent.
> **What it answers:** which stack we use, who owns what, how work is picked up, how we coordinate, and what "done" means for v0.2.
> **Canonical contracts:** [API-V0.2.md](API-V0.2.md) and [DESIGN-V0.2.md](DESIGN-V0.2.md) are **Lead-owned and frozen for v0.2**; they extend [API.md](API.md) and [DESIGN.md](DESIGN.md), which remain the base contracts. [DEPLOYMENT.md](DEPLOYMENT.md) (Lead-owned) covers live DB/hosting. This file is owned by docs; it does not override the contracts.
> **Product context:** [PRODUCT.md](PRODUCT.md). **How to run and demo:** [README.md](../README.md). **Repo:** [github.com/Ratshili9/TransitHub](https://github.com/Ratshili9/TransitHub) (public; started 27 April 2024 · rebuilt for the Limpopo launch, 2026).

---

## 1. The answer: which app, which stack, who does what

**v0.2 is the Limpopo launch**: the app is live in Limpopo (Polokwane) with fictional **Polokwane Metro** (local) and **Limpopo Coaches** (intercity); **real staff roles** (platform owner `/admin`, operator `/operator`, driver `/driver`); public driver/operator profiles; rider reports; sponsored home ads; province rollout; and a PostgreSQL/Supabase database path. Passengers stay login-free with a device wallet, credits and PIN. No real payments; long-distance seat bookings are Phase 2.

### 1.1 Stack

| Layer | Choice for v0.2 | Why | Evolution (not now) |
|---|---|---|---|
| Passenger client | React + TypeScript + Vite, mobile-first installable PWA (480px column) | Fast, installable, one codebase; no app-store friction | Native app if pilot data demands it |
| Driver client | Same app, dark phone-first `/driver` with 6-digit driver-code login | One scaffold, high-contrast one-thumb controls; scoped to assigned trips | Expo/React Native for offline, push, camera/QR |
| Operator dashboard | Same app, desktop `/operator` with company access-code login; Overview/Fleet/Routes/Drivers/Reports/Alerts | Company-scoped desktop workspace | Dedicated admin app if it grows |
| Platform owner console | Same app, `/admin` with owner-code login; Overview/Operators/Ads/Regions/Reports | Onboarding, suspension, codes, rollout, ads and reports in one place | Multi-admin accounts, audit log, 2FA |
| Map | Leaflet + Esri World Street Map tiles (free, no key for the demo; OSM fallback) | Route polylines, moving markers, driver/operator cards; tile failure is non-fatal | Licensed tile provider/key + real AVL/GPS feed |
| Backend | Python 3 + FastAPI, Pydantic, asyncio simulator tick; additive `sessions` auth | Small, typed, testable; one process serves `/api` + built frontend | Managed services; PostGIS |
| Database | **SQLite** default (v0.2 demo/tests/single-host pilot); **PostgreSQL/Supabase** via `DATABASE_URL` — adapter `db_pg.py` implemented & verified locally; hosted Supabase cutover pending credentials | Zero-setup laptop demo + a real hosted path; SQLite + PG tests green | Supabase project provisioned (pending founder credentials) |
| Auth | Opaque bearer tokens (32 random bytes hex, `sessions` table, 7 days) for admin/operator/driver; shared rotatable access codes; passenger device wallet | Real scoping without SSO overhead; pilot-grade | Individual staff accounts, 2FA, rate limiting, SSO |
| Passenger identity | Anonymous device wallet (`X-Device-Id`) + 4-digit PBKDF2 PIN | No login for riders | Recovery/accounts in Phase 2+ |
| Money | Demo credits (1 credit = R1), no PSP | Tests credits + PIN without payment risk | PSP, biometrics, refunds, operator/ad billing |
| Realtime-ish | Polling: `/api/live` ~2 s; driver manifest ~2 s; operator/admin dashboards ~3 s | Simple, robust for a pilot | WebSockets/push if needed |
| Tests | **121** pytest + httpx tests on SQLite + **6** PostgreSQL integration tests (`TEST_DATABASE_URL`, incl. concurrent double-spend/idempotency/persistence) | Contract proof + real Postgres proof | CI, end-to-end suite |

**Why this stack:** the Limpopo launch needs real roles and an owner console without turning a pilot into a platform rewrite. A PWA keeps riders and staff on one installable app; FastAPI + SQLite keeps the laptop demo one command; the PostgreSQL/Supabase adapter is implemented and verified locally; the hosted Supabase cutover is the remaining step. Auth is deliberately a shared-code pilot model — honest, rotatable, and flagged as a blocker for real scale.

### 1.2 Roles

The role is the accountability; the model/tool is who is doing it in the v0.2 build.

| Role | Who (v0.2 build) | Accountable for | Writes |
|---|---|---|---|
| **Lead / architect / integrator** | DeepSeek Harness (Codex/DeepSeek) — `lead` | Architecture; scaffold + design system; v0.2 contracts; new icon/"Sunrise Route"; integration; product calls; deployment guide; final verification; git, tags, GitHub force-push | `docs/API-V0.2.md`, `docs/DESIGN-V0.2.md`, `docs/DEPLOYMENT.md`, frontend scaffold (`package.json`, configs, `index.html`, `public/**`, `src/main.tsx`, `src/App.tsx`, `src/lib/**`, `src/components/**`, `src/styles/{tokens,base,ui,map,shell}.css`), `scripts/**`, root config |
| **Backend v0.2** | Claude — `backend` | Limpopo seed; sessions + admin/operator/driver login & scoping; operator drivers/reports; admin operators/ads/regions/reports; public regions/ads/profiles/reports; driver scoping; alerts; pytest suite; `backend/README.md` | `backend/**` (all app + tests + README + requirements) |
| **Postgres/Supabase support** (delivered by Lead, 18 Dec 2026) | Lead (db-migrate workstream absorbed) | `backend/app/db_pg.py` adapter; `DATABASE_URL` selection + schema/seed/version; `lock_wallet`/`lock_pass` in `passes.py`; `tests/test_postgres.py` (6); `backend/supabase/schema.sql` + `README.md`; `docs/DEPLOYMENT.md` cutover. **Remaining:** hosted Supabase project/cutover (founder credentials). |
| **Frontend / UX engineer** | Gemini — `passenger-browse` (P1), `passenger-wallet` (P2), `driver` (DR), `operator` (OP) | Passenger pages incl. new `OperatorProfilePage`; ReportSheet integration; driver login + scoped console; operator login + scoped dashboard + Drivers/Reports views; accessibility; browser verification | `src/pages/passenger/**` (except Lead-owned `PassengerLayout.tsx`), `src/pages/driver/**`, `src/pages/operator/**`, `src/styles/driver.css`, `src/styles/operator.css` |
| **Admin console engineer** | `admin` (new in v0.2; within Gemini's frontend remit) | `/admin` owner console: login, shell, Overview, Operators (onboard/clone/suspend/activate/rotate), Ads, Regions, Reports; responsive desktop-first; accessible; browser-verified | `src/pages/admin/**`, `src/styles/admin.css` |
| **QA & release checks** | `qa` (v0.1 audit) + Lead (v0.2 verification) | Independent v0.1 audit; v0.2 verification update in `docs/QA-REPORT.md` (subagent QA transport failed for v0.2 — Lead ran the checks; noted honestly) | `docs/QA-REPORT.md` (v0.2 sections); fixes only by agreement with the file owner |
| **Docs / product editor** | `docs` | This charter, product brief, README, agent entry files; verifying every claim against the built app, deployment guide and screenshots | `docs/TEAM.md`, `docs/PRODUCT.md`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` |
| **Founder** | Product owner | Limpopo launch decisions, cloud credentials/Supabase & host, admin code custody, pricing, real operator data, legal/POPIA, go-live | — |

**Model-agnostic note:** if the tool mix changes, the roles and write scopes stay. Claude is our backend/data and verification counterpart, Gemini our frontend/UX lead (including the new Admin console via the `admin` agent), DeepSeek/Codex the Lead. New v0.2 agents are `admin` and `db-migrate`.

### 1.3 Team norms (v0.2)

- **Passengers first.** A first-time Limpopo rider understanding the bus and paying for a pass is still the point; staff consoles exist to make that loop real and accountable.
- **Honesty is a feature.** Simulated buses, demo credits, fictional operators/drivers/ratings/ads/reports data are labelled. "Live in Limpopo" means the in-app launch region with demo data; cloud provisioning is pending founder credentials. Never present the demo as a real public service.
- **Data-driven, Limpopo-first.** No hardcoded Jozi names/IDs in UI or docs (Johannesburg Park Station is a legitimate LC1 stop). Copy, examples and screenshots use Limpopo data: Polokwane Metro, Limpopo Coaches, LP1–LP3, LC1–LC3.
- **Roles are server-enforced.** Hiding a button is not access control. Every staff endpoint derives the actor from the bearer token; operator data is scoped to the token's company; drivers only touch assigned trips; suspended/non-live operators and their sessions are blocked. Tests must prove the 401/403 paths, not just the happy path.
- **Demo codes are demo-only.** Operator codes (`PM-7K4Q2X`, `LC-9T2M8V`), driver 6-digit codes and the admin owner code are documented demo credentials. Never commit a real admin code, `.env`, `backend/data/admin-code.txt`, DB files or real credentials. Rotate every operator/driver code before any real launch.
- **Report privacy.** Rider reports may contain personal information. Never expose the reporter's device ID, name or contact details to operators/admins; use the device ID only for rate limiting. No driver phone numbers or contact details are collected or shown anywhere.
- **Ads are labelled.** Any sponsored card says "Sponsored · Demo sponsor"; never disguise an ad as an alert, route info or operator message.
- **The contract is frozen.** `API-V0.2.md` and `DESIGN-V0.2.md` are the single source of truth for v0.2. If they are wrong or incomplete, **message the Lead** — do not silently diverge, rename fields or edit the contracts.
- **Owner decides, Lead integrates.** Each owner decides how to implement inside their files. Cross-cutting changes, shared components and contract changes go through the Lead.
- **Evidence over assertion.** "Done" means the build, test or browser check was actually run and the result reported. "Unverified" is an acceptable status; "probably works" is not.
- **Security review is part of the job.** Flag anything that would let a driver read another driver's trip, an operator see another company's data, a suspended operator stay visible, or a rider's identity leak. These are launch blockers even in a pilot demo.

---

## 2. Repository map and ownership (v0.2)

```
Transithub/
├─ backend/                     # FastAPI app, SQLite + Postgres adapter, tests → backend / lead
│  ├─ app/                      # main, public, auth/sessions, admin, operator, driver, passes, wallet, sim, catalog, seed_data…
│  ├─ supabase/                 # Postgres/Supabase schema.sql + cutover guide (adapter implemented & verified locally) → lead
│  ├─ tests/                    # 121 SQLite tests + test_postgres.py (6 PG)          → backend / lead
│  ├─ requirements.txt          # FastAPI, uvicorn, pytest, httpx, psycopg[binary]    → backend
│  ├─ README.md                 # backend-specific notes                           → backend
│  └─ data/                     # generated SQLite DB + local admin-code.txt (gitignored, never commit)
├─ frontend/                    # React + TypeScript + Vite PWA
│  ├─ public/                   # manifest, new "Sunrise Route" icons, SW           → lead
│  ├─ src/
│  │  ├─ main.tsx, App.tsx, lib/** (api, auth, types, wallet, hooks, format, prefs), components/** (ui, TransitMap, ReportSheet), styles/{tokens,base,ui,map,shell}.css → lead
│  │  ├─ pages/passenger/PassengerLayout.tsx (shell)                               → lead
│  │  ├─ pages/passenger/HomePage, RoutesPage, RouteDetailPage, MapPage, OperatorProfilePage, GuidePage, AlertsPage → passenger-browse (P1)
│  │  ├─ pages/passenger/BookPage, PassPage, WalletPage, ProfilePage               → passenger-wallet (P2)
│  │  ├─ pages/driver/** (incl. driver login) + styles/driver.css                  → driver (DR)
│  │  ├─ pages/operator/** (login, Drivers, Reports) + styles/operator.css         → operator (OP)
│  │  └─ pages/admin/** + styles/admin.css                                         → admin (new)
│  ├─ package.json, vite.config.*, tsconfig*, index.html, dist/ (generated)        → lead
├─ docs/
│  ├─ API-V0.2.md, DESIGN-V0.2.md  # frozen v0.2 contracts (extend API.md / DESIGN.md) → lead
│  ├─ API.md, DESIGN.md            # v0.1 base contracts                           → lead
│  ├─ DEPLOYMENT.md                # Supabase/Postgres + hosting, Google One/Firebase comparison → lead
│  ├─ PRODUCT.md, TEAM.md          # product brief + this charter                  → docs
│  ├─ QA-REPORT.md                 # v0.1 audit + v0.2 verification (incl. PG)     → qa / lead
│  └─ screenshots/                 # 17 v0.2 screenshots (01-home … 17-wallet)      → lead
├─ scripts/                        # start-demo.ps1, dev.ps1, qa-smoke.mjs, qa-shots.mjs, make_icons.py, README → lead
├─ README.md, AGENTS.md, CLAUDE.md, GEMINI.md                                       → docs
├─ .env.example                    # documents env vars (no real secrets)            → lead
├─ .gitignore                      # deps, dist, DBs, admin-code.txt, .env, .tools   → lead
└─ .tools/                         # local QA tooling (gitignored, not shipped)
```

- **Write scope is per file/directory, not per intention.** If you need a change outside your scope, message the owner (or the Lead if unsure) with the exact file, the change and why. Do not "just fix it" in someone else's files.
- **Scaffold and shared components are Lead-owned.** Page owners must not edit `src/lib/**`, `src/components/**`, `src/styles/{tokens,base,ui,map,shell}.css`, `App.tsx`, `pages/passenger/PassengerLayout.tsx` or route config. New v0.2 shared pieces — `lib/auth.ts`, `components/ReportSheet.tsx`, the extended `types.ts`/`api.ts`, new routes for `/admin`, `/operators/:operatorId` — are Lead-owned; if a prop or method is missing, message the Lead and keep working around it.
- **Backend owns `backend/**`.** PostgreSQL/Supabase support is delivered (adapter + tests); only the hosted Supabase cutover remains, pending founder credentials.
- **Admin console is its own scope** (`src/pages/admin/**`, `src/styles/admin.css`); it uses shared UI, tokens and `api`/`auth`/`types` but does not edit the operator or passenger pages.
- **QA and docs are read-mostly.** QA may fix by agreement with the owning agent; docs edits only its six files. Neither edits code unilaterally.
- **Do not create files outside your scope.** No stray `notes.md`, scratch scripts or copies. Keep each file under ~500 lines where practical.
- **Dependencies:** no new npm or pip dependency without Lead approval. Frontend: react, react-dom, react-router-dom, leaflet, lucide-react, fonts. Backend: fastapi, uvicorn, pydantic, pytest, httpx, `psycopg[binary]` (PostgreSQL adapter); `pgserver` is dev/test only (`requirements-dev.txt`); stdlib otherwise.
- **Legacy note:** the repo's 2024 C++ route-master prototype is removed; the v0.2 rebuild replaces it in place. Old `claude-flow`/YOLO/VLM instructions from an unrelated project are superseded — do not revive them.

---

## 3. How work is picked up

Work is tracked on the **shared Agent Teams task board** (tools: `team_task_list`, `team_task_get`, `team_task_update`, `send_message`). It is the only source of truth for who is doing what — not chat memory, not a markdown TODO.

1. **Look before you build.** Call `team_task_list` and find a **ready, unowned** task in your area. Read the task description in full, plus any `blocked_by` tasks. If your area has no ready task, message the Lead rather than inventing one.
2. **Claim with the current revision.** `team_task_get` → `team_task_update` with `action: "claim"` and the exact `expected_revision`. Never claim by editing a description; never work a task someone else owns. If two agents race, the board's revision check decides — the loser picks another task.
3. **Respect dependencies and write scopes.** Do not start a blocked task; do not write outside the task's `write_scopes`. Scopes are advisory for coordination, not a lock — overlapping scopes (notably `backend` and `db-migrate` on the DB layer) need a message to the other owner before you start.
4. **Build against the frozen contract.** Backend implements `backend/**`; frontend owners consume `src/lib/api.ts`, `src/lib/types.ts`, `src/lib/auth.ts` and `components/ReportSheet.tsx` from the Lead's scaffold. If the scaffold lacks something you need, message the Lead — do not fork the API client or hand-roll `fetch`.
5. **Verify your own work.** Run the commands in §6 and the browser checks that apply. Fix what you find inside your scope; report what you cannot.
6. **Complete the task with evidence.** `team_task_get` for the latest revision → `team_task_update action: "complete"` → send the Lead a concise report: files changed, commands run + results, anything unverified, deviations/assumptions, follow-ups.
7. **Release if you stop.** If you cannot finish (blocked, out of scope, out of time), `action: "release"` with a short status in the task or a message to the Lead. Do not leave a claimed task silently idle.
8. **Board tools unavailable?** (e.g. running in a CLI session that cannot reach the board.) Ask the Lead to claim/reassign the task to you and to mark it complete on your report; do not invent a parallel board or edit docs to track status.

**v0.2 dependency order (roughly):** Lead scaffold + contracts → `backend` v0.2 API/seed/tests → `admin`/`operator`/`driver`/passenger page work in parallel against the contract → Lead integrates, adds PostgreSQL/Supabase adapter + tests (after backend landed; delivered 18 Dec) → QA/docs/verification → GitHub force-push (`v0.2.0-limpopo`).

**Task hygiene:** one deliverable per task; concrete acceptance criteria; scopes relative to the repo root; add `blocked_by` only for real dependencies; report deviations in the completion message and, if they affect design/product, ask the Lead to record them in the canonical docs.

### 3.1 Hand-offs and communication

- **Message the Lead** when: a task is complete; you are blocked for more than ~20–30 minutes; you need a contract or shared-component change; you find a scope conflict or a mismatch between the contracts and reality; you are about to make a product-visible deviation; you find a security/scoping hole.
- **Message the owner directly** for file-local hand-offs (e.g. `admin` → `operator` about shared patterns, `db-migrate` ↔ `backend` about query changes, `driver` → Lead about a shared component prop), and copy the Lead only if it changes scope or timing.
- **Keep messages short and actionable:** what you need, why, the exact file/endpoint, and what you will do while waiting. Use evidence (command, output, URL, screenshot path). No secrets, tokens, real admin codes or real personal data in messages.
- **Do not idle-poll.** If you are waiting on another agent, continue useful work in your scope or end your turn; the runtime delivers replies.
- **Decisions are recorded, not remembered.** Product decisions belong in [PRODUCT.md](PRODUCT.md) (docs owner, Lead approval); contract changes in the v0.2 docs (Lead); status/blockers on the board. If a chat decision is not written down, it is not yet a decision.

### 3.2 Escalation and decision rights

| Decision | Decided by | Recorded in |
|---|---|---|
| Product scope, priorities, cuts (v0.2) | Lead (with founder) | `docs/PRODUCT.md`, task board |
| API shapes, auth model, seed data, error codes | Lead | `docs/API-V0.2.md` (+ `API.md`) |
| UX flows, page ownership, shared component props, new routes | Lead | `docs/DESIGN-V0.2.md` (+ `DESIGN.md`) |
| Live DB/hosting, env, PostgreSQL adapter + Supabase cutover | Lead (db workstream absorbed) | `docs/DEPLOYMENT.md`, `backend/supabase/`, `backend/app/db_pg.py`, `tests/test_postgres.py` |
| Implementation details inside an owned area | Area owner | code / task report |
| Changing a frozen contract | Lead only, after checking both sides | API-V0.2.md / DESIGN-V0.2.md |
| Adding a dependency, changing the stack | Lead | README.md / task report |
| Release go/no-go, tag, force-push to GitHub | Lead (+ QA) | task board, QA report, git tag |
| Pricing, launch partner, cloud credentials, admin-code custody, legal/POPIA, payment provider | Founder | `docs/PRODUCT.md` open questions |

---

## 4. Git, GitHub, commit and release etiquette

**Current state (v0.2 round):** `main` already holds the v0.1 commit + tag `v0.1.0-pilot`. The v0.2 work is committed on `main`, tagged **`v0.2.0-limpopo`**, and the public GitHub repo **`Ratshili9/TransitHub`** (created 27 April 2024) is **replaced in place via force-push** at the end so its `main` = v0.2. The old 2024 C++/routeMaster prototype files are removed; the repo name, creation date and start date are preserved. The original start date lives on: *Started 27 April 2024 · Rebuilt for the Limpopo launch, 2026.*

- **During the v0.2 build**, small cohesive commits directly on `main` are fine — everyone shares one working tree and integration is continuous. Never rewrite history, force-push or `git reset --hard` another owner's work. Only the **Lead** performs the final force-push to GitHub.
- **For parallel feature work** use short-lived branches named `feat/<area>-<slug>` (e.g. `feat/admin-console`, `feat/backend-auth`, `feat/db-postgres`), rebase/merge `main`, and hand back to the Lead to integrate. One area per branch; don't mix docs, backend and frontend in one branch unless the Lead asks.
- **Conventional commits**, imperative, one logical change: `feat(auth): ...`, `feat(admin): ...`, `feat(db): ...`, `fix(driver): ...`, `docs(readme): ...`, `test(api): ...`, `chore(web): ...`, `refactor(lead): ...`. Say *why* in the body when behaviour affects another owner.
- **Commit only what you changed.** Do not stage another owner's in-progress files. Never commit: `.env` / `.env.*`, real admin codes, `backend/data/admin-code.txt`, `backend/data/*.db`, `.venv/`, `node_modules/`, `frontend/dist/`, `.tools/`, logs, caches, tokens or real personal data. `.gitignore` is Lead-owned.
- **Demo codes are not secrets.** The demo operator/driver codes (and the fact that the admin code comes from `TH_ADMIN_CODE`/`admin-code.txt`) are documented in README and contract docs — they are demo-only and must be rotated before any real launch. A **real** admin code, database URL/password, session token or API key is a secret: never in a commit, message, screenshot or log.
- **Repository visibility ≠ licence.** `Ratshili9/TransitHub` is public for review, but the code stays **proprietary — all rights reserved**, with no `LICENSE` file. Do not add an open-source licence or claim one; third-party packages remain under their own licences.
- **No pushing to a remote, no tags, no deleting branches, no history rewrites** without the Lead's explicit go-ahead. The Lead's release sequence: final build + tests → QA → docs verification → commit `v0.2` on `main` → tag `v0.2.0-limpopo` → force-push `main` (+ tags) to GitHub → confirm the public repo shows v0.2 and the old 2024 prototype is gone.
- **Screenshots, docs and tags must all describe the same build.** If anything changes after screenshots/tests (code, seed, colour, copy), rebuild/reseed, recapture and re-run before commit.

---

## 5. Definition of Done (v0.2)

A task is done when **all** of these hold for the work it covers:

**Every task**
- [ ] Acceptance criteria in the task description are met; changes are inside the task's write scope.
- [ ] The relevant build/tests were run after the last change; output is reported, not assumed.
- [ ] No secrets, real credentials/tokens, real admin code, real personal data or `.env` files added; demo codes documented as demo-only.
- [ ] No real money, real operator claims, real driver contact details or real reviews introduced.
- [ ] Demo-only reality labelled honestly (simulated buses, fictional operators/drivers/ratings/ads, demo credits, pending cloud provisioning).
- [ ] Access considered for new surfaces: semantic controls/labels, keyboard/focus, ≥48px primary touch targets, not colour-only, errors announced, map has a list equivalent.
- [ ] Task completed on the board with a report to the Lead (files, evidence, unverified items, deviations).

**Backend v0.2**
- [ ] Everything in `docs/API-V0.2.md` implemented: auth (`admin`/`operator`/`driver` login, logout, sessions, 7-day tokens, role checks, revocations), public regions/ads/ad-click/operator-profile/reports, operator drivers CRUD/assign/rotate, operator reports, admin overview/operators/suspend/activate/rotate-code/ads/regions/reports, driver scoping; existing v0.1 behaviour preserved with the Limpopo seed.
- [ ] All public reads exclude suspended operators and non-live regions; suspended operators can't log in; driver gets `403 NOT_YOUR_TRIP` for others' trips; operator/admin cannot read/resolve another company's data; hidden operators' existing passes stay readable/cancellable.
- [ ] Admin code bootstrap: `TH_ADMIN_CODE` env, else generated 12-char code written to `backend/data/admin-code.txt` (gitignored) and printed to stderr; compared with `hmac.compare_digest`; never returned in API responses.
- [ ] Reports: 5 categories, 10–500 chars, target derivation, 5/device/rolling-hour rate limit (`429 TOO_MANY_REPORTS`), reference `RPT-…`, reporter device never exposed; resolve with note; `409 ALREADY_RESOLVED`.
- [ ] Ads: CRUD + validation, active/in-schedule public filtering, click increment, delete; region toggle; starter-network clones routes/trips/drivers without copying passes/wallets/alerts/analytics.
- [ ] `python -m pytest -q` passes on SQLite; seed counts match §7 of API-V0.2 (2 operators, 6 routes, 20 stops, 8 trips/drivers, 22 seed passes, 3 alerts, 2 ads, 2–3 reports); Jozi/Highveld IDs are gone.
- [ ] Postgres path works (`DATABASE_URL`; `TH_DB_PATH` ignored) and `backend/supabase/schema.sql` matches the code — verified by `db-migrate`; SQLite tests still green.
- [ ] Static SPA serving unchanged; `/admin`, `/operators/:id`, `/driver`, `/operator` deep links refresh correctly; a live smoke check was run.

**Frontend v0.2**
- [ ] `cd frontend && npm run build` passes TypeScript strict + Vite build.
- [ ] Passenger: Home (Polokwane/Limpopo, Where we're live strip, Sponsored ads labelled, live cards, alerts), Routes, Route detail (operator link), Map (driver/operator cards + Report a concern), `/operators/:operatorId`, Guide (Limpopo examples), Alerts, Book, Pass (report link), Wallet, Profile (v0.2 copy, owner link) — data-driven, **no Jozi remnants**.
- [ ] `/driver`: 6-digit login, session validation, scoped trip list, 401/403 handling, sign out, identity in header, v0.2 copy; cross-driver trip URL fails gracefully.
- [ ] `/operator`: company-code login, scoped dashboard with no switcher, Overview/Fleet/Routes/**Drivers**/**Reports**/Alerts, driver add/assign/rotate/deactivate, report resolve with note, alerts, sign out, suspended-operator handling.
- [ ] `/admin`: owner-code login, Overview, Operators (onboard incl. starter network + generated code + hidden-if-region-not-live notice, suspend/activate/rotate), Ads (create/edit/pause/delete), Regions (live/coming soon toggles), Reports (filter + resolve), sign out, responsive 1440→768, no horizontal overflow.
- [ ] ReportSheet works from map, pass and operator profile; 5 categories; 10–500 chars; `RPT-…` success; 429 handled; note about identity; keyboard/screen-reader labels.
- [ ] Auth errors clear the token and show sign-in; no cross-role token bleed; `api.*`/`auth`/types/icons shared; no hard-coded brand colours; no new dependencies.
- [ ] Browser-verified against the real backend (passenger/driver at 390/360; operator 1440/1024; admin 1440/1280/1024/900/768) with loading/empty/error states and no console errors.

**QA / docs**
- [ ] QA v0.2 evidence in `docs/QA-REPORT.md`: method, environment, matrix (roles/scoping, passenger, reports, ads, regions, admin onboarding/suspend, a11y, docs), defects with owners/retest, residual risks; verdict stated.
- [ ] Docs claims checked against the built repo, a live run, `docs/DEPLOYMENT.md` and the final 17 screenshots: commands, ports, scripts, demo codes/admin-code route, feature list, "what is real vs simulated".
- [ ] Every relative link resolves; screenshots exist, match captions and are from the final build; no over-promising beyond v0.2.

**Not done if:** the build is broken; a role guard exists only in the UI; a suspended operator still appears or can log in; a driver can open another driver's trip; an admin/operator sees another company's report/alert; a demo code is presented as secure; the admin code is committed or printed in the README/UI; old Jozi data/IDs remain in UI or docs; "live in Limpopo" is described as a hosted production service; "done" is claimed without a command or browser check.

---

## 6. How to run and verify (v0.2)

All commands are Windows PowerShell unless noted. Run from the repo root unless a `cd` is shown. The full demo script is in [README.md](../README.md).

### Backend — SQLite (default)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q                       # full v0.1 + v0.2 contract suite
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# or, if using system Python:
python -m pytest -q
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
- Health: `Invoke-RestMethod http://127.0.0.1:8000/api/health` → `{"status":"ok",...}`.
- DB: `backend/data/transithub.db`; `$env:TH_DB_PATH` overrides; `$env:TH_RESET="1"` recreates + reseeds. A reset clears staff sessions, so sign in again after resetting.
- **Owner/admin code:** set `$env:TH_ADMIN_CODE="your-demo-code"` before starting, or read the generated code from `backend/data/admin-code.txt` (written on first startup when env is unset, gitignored; also printed to stderr). Never commit a real code or `admin-code.txt`.
- **Demo staff codes:** operator `PM-7K4Q2X` (Polokwane Metro) / `LC-9T2M8V` (Limpopo Coaches); driver 6-digit codes as in [README.md](../README.md) / [API-V0.2.md §7.5](API-V0.2.md). Demo only — rotate before live.

### Postgres / Supabase
```powershell
# defaults to SQLite (backend/data/transithub.db). For Postgres/Supabase set DATABASE_URL:
$env:DATABASE_URL = "postgresql://postgres.<ref>:<password>@<session-pooler-host>:5432/postgres?sslmode=require"
$env:TH_ADMIN_CODE = "<long-random-owner-code>"
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# first boot creates the schema + seeds an empty DB; TH_RESET=1 forces rebuild (demo only).
```
- **Status:** implemented & verified locally (18 Dec 2026) — `db_pg.py` adapter, row locks for purchases/refunds, 6 integration tests (`TEST_DATABASE_URL=... pytest tests/test_postgres.py -q`), 78/78 API checks on a Postgres-backed server. **Hosted Supabase cutover pending founder credentials** — follow [DEPLOYMENT.md](DEPLOYMENT.md) §2 and `backend/supabase/README.md`. Never commit `DATABASE_URL`, passwords or service keys. When `DATABASE_URL` is set, `TH_DB_PATH` is ignored.

### Frontend
```powershell
cd frontend
npm install
npm run build        # tsc --noEmit && vite build → frontend/dist (served by FastAPI at http://127.0.0.1:8000)
npm run dev          # Vite at http://127.0.0.1:5173, proxies /api → http://127.0.0.1:8000
```
Production-style demo: build the frontend, then run uvicorn from `backend/` and open `http://127.0.0.1:8000`. Dev mode: backend on 8000 + `npm run dev` on 5173.

### Convenience scripts (Lead-owned)
`scripts/start-demo.ps1 -Reset` builds the frontend if needed and starts uvicorn for the all-in-one demo at `http://127.0.0.1:8000`; it also accepts `-NoBuild` and `-Port`. `scripts/dev.ps1` starts backend + Vite for development. See [scripts/README.md](../scripts/README.md) for every script, including the dev-only Playwright helpers (`qa-smoke.mjs`, `qa-shots.mjs`; `.tools/` is git-ignored) and any DB helper from `db-migrate`. Scripts are optional wrappers around the commands above.

### Manual checks before any "done" claim
- **Passenger:** Home shows Polokwane, Limpopo, regions strip (Limpopo live; others coming soon), Sponsored ads labelled "Demo sponsor", live cards, alert strip; LP1 route detail (15 credits, every 15 min, 05:30–21:30, Limpopo stops, operator link); map selects Bus 101 with driver/operator cards; `/operators/polokwane-metro` loads; Report a concern from map (category + 10–500 message) → `RPT-…`; buy 2-pax LP1 pass with PIN (120 → 90 credits); pass page shows boarding code; wallet reflects fare; cancel refunds; long-distance LC1 info only; Guide has Limpopo examples; larger text works; no Jozi strings.
- **Driver:** `/driver` shows sign-in with no token → 412806 signs in as Tebogo Mokoena (Polokwane Metro) and shows only Bus 101 / LP1; 620451 shows only Coach 501 / LC1; wrong/inactive code errors inline; a direct URL to another driver's trip shows a friendly error, not data; manifest shows a freshly bought pass with group/destination/code; Board switches it to On board and raises occupancy; walk-ups/crowding/incident/end/resume work; sign out returns to sign-in.
- **Operator:** `/operator` sign-in: `PM-7K4Q2X` → Polokwane Metro only (5 buses / 3 routes, no switcher); `LC-9T2M8V` → Limpopo Coaches only (3 coaches / 3 routes); wrong code errors; **Drivers** add/assign/rotate/deactivate; **Reports** shows seeded RPT-SEED01 (open) + RPT-SEED02 (resolved) and a newly filed rider report → resolve with note; **Alerts** publish + resolve → passenger side sees it (Home, route page, `/alerts` — not the map); sign out.
- **Admin:** `/admin` owner login with the env/file code (wrong code errors; no code printed); overview KPIs/operators/reports/alerts; onboard e.g. "Kalahari Coaches" in Gauteng with the Limpopo Coaches starter network → created with access code, hidden (`live: false`) until Regions makes Gauteng live; switch Gauteng live → routes/buses appear for riders; suspend Limpopo Coaches → disappears from the app + login blocked; activate → returns; rotate code → old code fails, new works; create/pause/delete an ad → Sponsored section changes; resolve a rider report → operator Reports shows resolved; sign out.
- **Scoping/security:** operator A's token cannot read/resolve operator B's report or alert; driver cannot board on another driver's trip; no `access_code` in public operator payloads; report responses/operator lists never include a reporter device ID; a suspended operator's alerts/routes/live buses vanish; admin endpoints 401 without token.
- **Robustness:** refresh on deep links (`/pass/...`, `/routes/lp1`, `/operators/lor...`, `/driver/trip/...`, `/operator?view=drivers`, `/admin?view=operators`); unknown/expired/suspended sessions return to sign-in with a message; API down shows an error with retry; no uncaught console errors; no horizontal overflow at 360/390 (passenger/driver) or 768–1440 (operator/admin).
- **Honesty pass:** "Demo: buses are simulated", "Demo credits only", "Demo rating", "Sponsored · Demo sponsor", "Fictional operators/drivers"; no real phone numbers or driver contact details; no claim of a hosted cloud deployment; no claim of real reviews or sensor data.

### QA status
- **v0.2:** the independent QA audit and verdict are recorded in [QA-REPORT.md](QA-REPORT.md) — read the report for the current verdict, evidence matrix and residual risks before repeating any claim. (v0.1 closed as GO WITH CAVEATS, 0 open defects; see the report's v0.1 sections.)
- **Release gate:** no open Blocker/Major defects; any accepted caveats documented in `PRODUCT.md` and README; build, tests and screenshots all from the same final state.

---

## 7. Non-negotiables (quick reference)

1. **Passengers stay login-free; staff roles are real and server-enforced.** Driver → assigned trips only; operator → own company only; admin → owner only.
2. **No real payments, no card data, no real personal data; demo credits only.** Long-distance seat reservations stay Phase 2.
3. **Demo labelled, always.** Simulated buses/ETAs/occupancy, fictional operators/drivers/ratings/ads, demo sponsors, pending cloud provisioning. "Live in Limpopo" is the in-app launch region with demo data — not a hosted production service.
4. **Never commit or print real secrets:** no real admin code, `admin-code.txt`, `.env`, `DATABASE_URL`/passwords, tokens or API keys. Demo codes are public only because they are demo-only — **rotate operator/driver codes before a real launch.**
5. **Rider reports are anonymous to operators/admins; never expose the reporter's device ID.** No driver phone numbers or contact details collected or shown.
6. **Ads say "Sponsored · Demo sponsor";** never disguised as info or alerts.
7. **Frozen contracts.** API-V0.2.md + DESIGN-V0.2.md are Lead-owned; propose changes, don't fork them.
8. **Stay in your write scope.** Shared scaffold, new auth/ReportSheet clients and contracts are Lead-only; `db-migrate` coordinates with `backend` on the DB layer.
9. **Limpopo-first, data-driven, no Jozi remnants** in UI or docs (Park Station as an LC1 stop is fine).
10. **Accessibility is required** — labels/focus/48px targets/larger text/list equivalents/plain English; report and staff forms included.
11. **Evidence before "done".** Run it; report it; state what remains unverified. Passengers first when trade-offs are needed.
12. **Public repo ≠ open source.** `Ratshili9/TransitHub` is public for review; code is proprietary/all rights reserved; no LICENSE; only the Lead force-pushes/tags.

---

## 8. Before the Limpopo launch — owner checklist (beyond the demo)

The v0.2 repo is the launch-shaped pilot; it is **not** a public production service yet. Before opening Limpopo to real riders:

- [ ] **Cloud:** provision Supabase/Postgres + an always-on Python host per [DEPLOYMENT.md](DEPLOYMENT.md); set `DATABASE_URL`, `TH_ADMIN_CODE`, `TH_CORS_ORIGINS`, HTTPS; run schema/seed; verify backups and a restore.
- [ ] **Credentials:** rotate **all** demo operator and driver codes; replace the admin code; remove demo hints from the sign-in screens; restrict access to any local admin-code file.
- [ ] **Real data:** replace fictional operators/routes/stops/drivers/ratings/bios/ads with real, consented operator data; do not use starter-network clones in production; validate schedules and fares.
- [ ] **Auth hardening:** named staff accounts, 2FA for owner/operator, login rate limiting/lockout, audit log, session policy, HTTPS-only; decide whether the owner code stays single.
- [ ] **Reports & POPIA:** publish a reports policy and SLA, moderation/abuse handling, retention/deletion, privacy notice covering device IDs/reports, data-processing terms with operators, driver-profile consent/verification.
- [ ] **Payments:** if real credits/fares are in scope, complete Phase 3 (PSP, refunds, reconciliation, operator/ad billing); until then keep "demo credits only" explicit.
- [ ] **Accessibility & languages:** formal WCAG 2.2 AA/assistive-tech audit; decide Limpopo language priorities and localisation.
- [ ] **Support & ops:** rider/operator/driver support channels, incident process, province rollout criteria (start with Limpopo, then Gauteng, Western Cape, others), monitoring and on-call.
- [ ] **Launch comms:** real operator agreements, honest marketing (no "live GPS", no fake reviews/sponsors), repo/licence/consent for public screenshots.

---

*Questions about this charter or the task board: message the Lead. Questions about product scope: [PRODUCT.md](PRODUCT.md) and its open questions. Ready to build? Check the task board.*
