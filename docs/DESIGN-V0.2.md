# TransitHub Design & UX Brief — v0.2 (Limpopo Launch, Platform Owner, Profiles & Reports)

> Extends [DESIGN.md](DESIGN.md) (tokens, components, layouts still apply) and pairs with [API-V0.2.md](API-V0.2.md). Lead-owned & frozen for this build.

## 1. What changes in v0.2

1. **Limpopo-first**: the app is live in **Limpopo** (Polokwane + surrounding routes). Home location chip = **Polokwane, Limpopo**. Operators: **Polokwane Metro** (local city bus) and **Limpopo Coaches** (intercity). Copy/examples/data must be Limpopo — no leftover "Johannesburg / Jozi Metro / Highveld Coaches / JM1 / Orlando Stadium / Park Station" in UI or docs (Johannesburg Park Station is a legitimate stop on LC1; "Johannesburg" as destination is fine, but the app's home city is Polokwane).
2. **New app icon & brand mark** ("Sunrise Route"): deep emerald tile, amber rising sun, cream road/route curve with a stop dot — Limpopo sunrise, the road ahead. Same palette/typography (`tokens.css` unchanged apart from brand mark). Lead regenerates `frontend/public/icons/*`, `favicon.*`, `manifest.webmanifest`, `Logo` in `ui.tsx`; all screenshots show the new mark. The repo keeps its original start date: **TransitHub was started 27 April 2024** (in README/site copy: "Started April 2024 · Rebuilt for Limpopo, 2026").
3. **Roles become real**:
   - **Platform owner (admin)** — new `/admin` console, admin code login.
   - **Operator (bus company)** — `/operator` now requires a company access-code login and shows only that company's dashboard. No operator switcher.
   - **Driver** — `/driver` now requires a 6-digit driver-code login and shows only trips assigned to that driver.
   - **Passenger** — still no login (device wallet + PIN).
4. **Public operator & driver profiles**: tap a bus on the live map → see who is driving (name, years driving, languages, demo rating, short bio), the operator (name, since, area, demo rating, link to profile) and a **Report a concern** action. New public page `/operators/:operatorId`.
5. **Rider reports**: report reckless driving, rude behaviour, unsafe vehicle, missed stop or other; goes to the operator's Reports view (and Admin Reports).
6. **Platform owner controls**: onboard a company (with optional starter network so they appear immediately), suspend/reactivate (block) them, rotate codes, manage ads shown on passenger Home, control province rollout (Limpopo live; others coming soon), monitor reports.
7. **Coverage**: Home shows a "Where we're live" strip from `/api/regions` — **Limpopo — Live now**; Gauteng, Western Cape, KwaZulu-Natal and the rest — *Coming soon*. (Phase plan: Limpopo → Gauteng → Western Cape → other provinces.)
8. **Ads**: a clearly-labelled **Sponsored** section on passenger Home (e.g., "Baobab Mobile · Data that goes the distance", "Sunrise Bakery Polokwane"). Admin creates/pauses/deletes ads; only active, in-schedule ads render. Always label "Sponsored · Demo sponsor" and use `rel="noopener noreferrer"`/`target="_blank"` for external links; call `api.clickAd(id)` when the CTA is clicked.
9. **Live DB**: Postgres/Supabase support is backend/infra; no UI changes.

## 2. New shared scaffold (Lead-owned; read before UI work)

- `frontend/src/lib/types.ts` — v0.2 shapes: `Operator` (+province/since/rating/status), `DriverPublic`, `LiveTrip` (+`driver`, `operator`), `Region`, `Ad`, `Report`, `OperatorProfile`, `DriverAdmin`, `AdminOperatorSummary`, `AdminOverview`, `OperatorDriver` etc.
- `frontend/src/lib/api.ts` — all new endpoints + token-aware requests. Exports: see [API-V0.2.md §9](API-V0.2.md#9-frontend-api-client-lead-scaffold--expected-methods). Existing operator methods lose the `operator_id` parameter.
- `frontend/src/lib/auth.ts` — `auth.getToken(role)`, `auth.setToken(role, token)`, `auth.clearToken(role)`, roles `"admin" | "operator" | "driver"`; tokens persisted in `localStorage` (`th_admin_token`, `th_operator_token`, `th_driver_token`). API automatically attaches the bearer token for matching endpoints. On `401 AUTH_REQUIRED/INVALID_TOKEN` a page should clear the token and show its login screen.
- `frontend/src/components/ReportSheet.tsx` — shared modal for reporting a concern. Props: `{ open, onClose, tripId?, driverId?, operatorId?, contextLabel? }` (e.g. contextLabel "Bus 101 · LP1 · Tebogo Mokoena" or "Polokwane Metro"). Categories: reckless driving, rude behaviour, unsafe vehicle, missed my stop, other. Message 10–500 chars with counter. Notes: "Reports go to the operator. We don't share your name or number." Success state with reference `RPT-…`. Uses `api.createReport`. Handles 429 (too many), network errors. Used by MapPage / OperatorProfilePage / PassPage.
- `frontend/src/App.tsx` — routes added: `/operators/:operatorId` (public profile), `/admin` (AdminApp). `/operator` and `/driver` still render the same components which now show login when unauthenticated.
- New page files owned by new agents: `frontend/src/pages/admin/**`, `frontend/src/styles/admin.css`.

## 3. Passenger changes

### Home (`HomePage.tsx`) — P1
- Location chip: **Polokwane, Limpopo** (pin icon). Greeting stays "Molo, rider 👋" (optionally use wallet display name if set — nice-to-have; if changed, fall back to "rider").
- Transport chooser, search CTA, alerts strip, live route cards, operators, guide card stay (all data-driven; no hardcoded Jozi names).
- **"Where we're live" strip/section** (from `api.getRegions()`): compact horizontally scrolling or wrapped pills/cards: Limpopo (Live now, green), Gauteng, Western Cape, KwaZulu-Natal, others "Coming soon" — order from API; maybe only show first 4–5 + "More provinces coming". Copy: "TransitHub is live in Limpopo first — Gauteng, Western Cape and more are next." Keep it light; don't dominate above-the-fold (place after "Buses near you" or just above operators).
- **Sponsored** section: from `api.getAds()`; each ad card: small "Sponsored · Demo sponsor" label, advertiser, bold title, body, CTA button/link (external `https://…` → new tab + clickAd; internal `/…` → route). If an ad has an image? No images — text/brand colour only. If no active ads → hide section. Place after "Buses near you" or before the guide card; make it feel native but clearly marked sponsored. Poll/refresh ads on mount; if fetch fails, hide gracefully (never break Home).
- Operators section: shows Polokwane Metro / Limpopo Coaches from API (`short_name`/`tagline`/`route count`), link → `/routes?operator=`; operator names not hardcoded.
- Home operator cards: maybe link to `/operators/:id` as a secondary; keep existing `→ /routes?operator=`.

### Live map (`MapPage.tsx`) — P1
- Selected-bus sheet becomes richer (must stay usable on 390px; sheet scrolls; map stage min-height 320px preserved):
  - Top: route badge + route name, Bus label + registration + operator name, close button. (existing)
  - **Next stop / ETA + crowding pill / "Almost full"** (existing).
  - **Driver card**: avatar initials (brand-soft circle), name, "Driving for 9 years" (or "9 yrs driving"), languages joined ("Sepedi · English"), "★ 4.8 · Demo rating", short bio (2 lines clamp or full), maybe "Assigned to Bus 101". Data from `trip.driver`.
  - **Operator card**: operator colour dot/badge, name, tagline, "Since 2018 · Polokwane & Capricorn", "★ 4.8 (demo)". Link **"View operator profile →"** to `/operators/:operatorId`.
  - Actions: existing "View route" + "Buy a pass" (if booking_enabled); plus a subtle danger/text button **"Report a concern"** (icon Flag) → opens `ReportSheet` with `tripId`, contextLabel `${bus_label} · ${route_code} · ${driver.name}`. For long-distance (no pass) keep "View route" + "Report a concern" + operator link.
  - Keep the "All live buses" list below (accessibility list equivalent) and its horizontal chips; tapping still selects. Demo/estimate microcopy stays.
- Bus markers/pills: route colours from data (LP2 darker orange #B45309, LC3 teal #0F766E).
- `?route=` handling unchanged (lp1 etc.).

### Operator public profile `/operators/:operatorId` — P1 (new `OperatorProfilePage.tsx` + `.css`)
- Back button → previous/home. Hero: operator colour accent, badge/avatar with operator initial, name, tagline, `★ rating (Demo rating)` · `Since <year>` · `<province>`, operating area, description. Chips: "Local bus" / "Long-distance coach" kind, "Verified operator" only if we want to imply; better "TransitHub partner · demo data" (all seeded are fictional). Do NOT invent phone numbers or emails. 
- Stats row (from `OperatorProfile.stats`): routes, live buses, drivers, passengers today (label "riders today (demo)") — or omit passengers if confusing; show routes / live buses / drivers.
- **Routes** list: route cards (code, name, origin → destination, fare, next bus, crowding) → `/routes/:id`.
- **Drivers** list: cards/rows with initials avatar, name, experience ("9 yrs driving"), languages, rating (demo), short bio. Note: "Driver profiles show only what riders need. No phone numbers or personal contact details are shared."
- CTA: **"Open live map"** → `/map`; **"Report a concern"** → `ReportSheet` with `operatorId`, contextLabel operator name.
- Unknown/suspended operator → friendly 404 state ("This operator isn't on TransitHub right now.") + link `/routes`.
- Demo note: "Operator profiles, ratings and driver experience are demo data."
- Must be reachable from map sheet and route detail operator row.

### Route detail (`RouteDetailPage.tsx`) — P1
- Operator row: link to `/operators/:operatorId` ("View profile →").
- Data-driven copy; remove any hardcoded Jozi numbers (the "How to ride this route" and facts already use route fields; check the fixed copy). Keep long-distance flow.
- Map preview unchanged (labels hidden in preview; route colours new).

### Guide (`GuidePage.tsx`) — P1
- Update all examples to Limpopo: **LP1 "Polokwane – Seshego – Mankweng"**, 15 credits ≈ R15, every 15 minutes, 05:30–21:30, "Polokwane CBD", "Seshego Circle", "Mankweng Hospital", "Mall of the North". Example "Say this: 'Does this bus go to Mankweng Hospital?'" / "Please stop at Seshego Circle." No "Orlando", "JM1", "Soweto", "Ellis Park". Add short "Where we're live" note: Limpopo first, then Gauteng, Western Cape and beyond.
- Keep all v0.1 content (pay-for-someone, full bus/crowding, plans change, safety 10111/10177, FAQ); update the account/refund FAQ if needed.

### Alerts (`AlertsPage.tsx`) — P1
- Data-driven (no hardcoded Jozi). Empty state copy generic. Ensure route chips link correctly.

### Book / Pass / Wallet / Profile — P2
- **BookPage**: data-driven already; check hardcoded "JM"/"Orlando"/"Park Station" only in placeholder/hint copy; update to generic or Limpopo examples. Operators/driver not needed. Keep flow identical (stops/passengers/trip/PIN/pay). After pay, pass id → PassPage.
- **PassPage**: add a subtle **"Report a concern"** link/button (icon Flag) near the bottom/help section, opening `ReportSheet` with `tripId` + contextLabel (`Bus 101 · LP1 · Tebogo Mokoena` from `pass`/trip data). Everything else same.
- **WalletPage**: data-driven; no Jozi text; top-ups/PIN/history unchanged.
- **ProfilePage**: update copy for Limpopo ("Polokwane, Limpopo" or "Limpopo pilot"); keep larger text, name save, reset device; links: How to ride, Service alerts, Driver sign-in (`/driver`), Operator sign-in (`/operator`), **Platform owner (`/admin`)** small link under "Are you a driver or bus operator?" or About; About copy mentions launch in Limpopo, demo data, credits, simulated buses. Update "TransitHub · Pilot demo v0.1" → **"TransitHub · Limpopo pilot v0.2"**.
- Hardcoded "v0.1" strings anywhere in passenger UI → "v0.2" / "Limpopo pilot".

## 4. Driver console (`/driver`) — DR

### Login screen
- When no driver token (`auth.getToken("driver")` absent or session invalid): render a dark `DriverLogin` inside DriverLayout (or full dark screen): brand mark, "Driver sign-in", short copy "Enter the 6-digit code your operator gave you.", large numeric code input (`inputMode="numeric"`, maxLength 6, autoComplete off) with show/hide or plain digits (code is not a password but mask it like a PIN? mask with dots; it's fine either way), Sign in button (loading), inline error for invalid/inactive/suspended, link "Passenger app" + subtle "Operator sign-in". A small "Pilot demo codes" hint is optional (README lists them) — if included, keep it in a collapsible `<details>` labelled "Demo driver codes" to avoid cluttering the real flow. After login: `auth.setToken("driver", token)` → show home.
- On API 401/403: clear token, show login with message.
- `GET /api/driver/session` on load to validate stored token; show loading splash.
- Sign out button in top bar/home (clears token, back to login). Top bar shows driver name + operator (e.g., "Tebogo Mokoena · Polokwane Metro") instead of generic "Driver"; keep brand + "Passenger app" link; remove "Operator dashboard" link (drivers don't have operator access).
- **DriverHomePage**: only the logged-in driver's trips (usually 1; API returns [] if unassigned → EmptyState "No trips assigned yet — ask your operator."). Header greeting uses driver name: "Molo, Tebogo" or "Driver console · Tebogo". Summary tiles adapt to their trips. Keep cards/Open console. If no trip assigned, still show sign out.
- **DriverTripPage**: same functionality (trip control, expected alightings, manifest by boarding stop, walk-ups, crowding, incidents, end/start/resume, toasts). Add a small **driver/operator identity card** or header line: driver name + "9 yrs driving" + operator name, and a "View my profile"? Not needed. Handle 403 NOT_YOUR_TRIP → friendly state + back.
- Update "Pilot demo · v0.1" → "v0.2 · Limpopo pilot". Dark tokens unchanged.

## 5. Operator dashboard (`/operator`) — OP

### Login
- If no operator token: light login page (full viewport, warm bg, centred card max ~420px): new icon/Logo, "Operator sign-in", "Enter your company access code", input (e.g. `PM-7K4Q2X`, uppercase, autoCapitalize), Sign in button with loading, inline error (`That code doesn't match an operator on TransitHub.` / `This operator is suspended. Contact TransitHub.`), link "Passenger app". Small demo hint (collapsible or muted): "Pilot demo codes: Polokwane Metro `PM-7K4Q2X` · Limpopo Coaches `LC-9T2M8V`." After login store token, load overview.
- On session invalid/401/403 (e.g., suspended by admin): clear token and show login with a notice.
- Sidebar: **remove operator switcher**; show signed-in operator (initial tile + name + kind/area) and **Sign out**; nav: **Overview, Fleet, Routes, Drivers, Reports, Alerts** (icons). Keep "Open passenger app" + "Driver console" links (driver console is just `/driver` login). Footer "Demo data · Pilot v0.2". Viewed operator title in topbar from session.
- All API calls: `api.getOperatorOverview()` (no operatorId), `api.createOperatorAlert` without operator_id, etc. Persisted `?operator=` no longer needed; `?view=` still works (`overview|fleet|routes|drivers|reports|alerts`).
- Existing Overview/Fleet/Routes/Alerts views keep their design; data now Limpopo (Polokwane Metro 5 buses / 3 routes; Limpopo Coaches 3 coaches / 3 routes).

### Drivers view (new `DriversView.tsx`)
- Header: "Drivers" + "Add driver" button. Intro copy: "Drivers belong to your company and sign in with a 6-digit code. Assign a driver to a bus so they see that trip on their console."
- List/cards (table on desktop like Fleet; cards on mobile): avatar initials, name, experience ("9 yrs driving"), languages, rating (demo), access code (mono, with copy button), status badge (Active / Inactive), assigned trip chip (route code + bus label) or "Not assigned".
- Actions per driver: **Assign to trip** (select from operator's trips; assign → POST assignDriver; show current; "Unassign" option), **Rotate code** (confirm; shows new code + toast), **Deactivate** (confirm; warns "Their trips will be unassigned and they won't be able to sign in.") / **Activate**.
- "Add driver" modal/sheet: Name, Years of experience (number 0–50), Languages (comma-separated; default "English"), Short bio (optional, ≤160), Assign to trip (optional select: Unassigned / each trip). Submit → API create; success toast + new driver card (shows generated code); refresh.
- Empty/error/loading states; validation inline; all actions refresh overview/list and show toasts.

### Reports view (new `ReportsView.tsx`)
- Header "Rider reports" + filter segmented: Open / Resolved / All (default Open), counts on tabs maybe.
- Cards: reference `RPT-…` + status badge (Open amber / Resolved green), category label + icon, message, meta: driver name, route code + bus label, time ago/absolute, "Rider report · identity not shared". Resolved: resolution note + resolved date.
- Action **Resolve**: opens modal/sheet with optional note textarea (≤300) → `api.resolveReport(id, note)` → toast, moves to resolved; errors inline. Empty state: "No open reports — nice and quiet." Demo note: "Reports come from riders on your buses. Seeded demo reports are included."
- Show both seeded reports (RPT-SEED01 open reckless driving, RPT-SEED02 resolved rude behaviour) and any new ones.

## 6. Platform owner Admin console (`/admin`) — new `admin` agent

Files: `frontend/src/pages/admin/AdminApp.tsx` + helper components + `frontend/src/styles/admin.css`. No shared-scaffold edits (message Lead if something is missing). Use `api`, `auth`, `types`, shared `ui.tsx` components (`Button`, `Card`, `Badge`, `Logo`, `Sheet`/custom modal, `Spinner`, `EmptyState`, `ErrorState`, `Skeleton`, `SegmentedControl`, `RouteBadge`, `CrowdingPill`, icons) and tokens. Scope styles under `.admin-viewport` / `.admin-*`. Must be a credible **platform-owner** console — visually distinct from the operator dashboard (e.g., dark ink sidebar with emerald/amber accents, light content; "TransitHub · Platform owner" / "Owner console" chip). Desktop-first (1440/1280/1024), usable at 900/768 (sidebar collapses to top bar), no horizontal overflow.

### Login
- `/admin` with no valid admin token → owner login screen (same warm background, centred card): new Logo, "Owner console", "Enter your owner access code", password-style input, Sign in; inline error for wrong code; helper "The owner code comes from `TH_ADMIN_CODE` (or `backend/data/admin-code.txt` in local demos)." Never print the code in the UI. On success store `auth.setToken("admin", token)`.
- `api.adminSession()` on load to validate; on 401 clear and show login. Sign out button.

### Shell
- Sidebar: Logo + "Platform owner" chip; nav: **Overview, Operators, Ads, Regions, Reports** (icons, active state, `?view=` optional); footer: "Demo data · v0.2"; links: "Passenger app" `/`, "Operator sign-in" `/operator`, "Driver sign-in" `/driver`; sign-out.
- Topbar: view title + subtitle; date; "Live" indicator + refresh (reuse patterns from operator).
- Data: `usePolling(() => api.getAdminOverview(), 3000)`; after mutations refresh. Loading skeleton; ErrorState retry; stale-data "paused" banner.

### Overview
- KPI cards: Operators (active / total), Routes, Buses, Active trips, Passengers today, Passes sold, Credits redeemed, Open reports, Active ads, Live regions — 6–8 compact cards (don't overload; e.g., Operators, Active buses, Passengers today, Passes sold, Credits redeemed, Open reports, Active ads, Live regions).
- "Operators" table/cards: name (+ colour tile), province, kind, status badge (Live / Suspended / Hidden — region not live), routes, buses, drivers, passengers today, open reports, actions: view → Operators view; Suspend/Activate quick action; access code copy. "Onboard operator" CTA prominent.
- "Recent reports" list (newest 5; open highlighted; link to Reports view) and "Active alerts" (newest 5; across operators).
- Maybe "Rollout" mini card: Limpopo live, next regions coming soon, link Regions.
- Quick actions: Onboard operator / New ad / Manage regions.

### Operators view
- Header + **Onboard operator** button. Summary strip: total, active, suspended, live.
- Table/cards: operator (colour tile + name + tagline), province, kind, status badges, routes/buses/drivers, passengers today, access code (mono + copy), actions: **Suspend** / **Activate**, **Rotate code**, view details (maybe expand: access code, counts, link to `/operator` sign-in). Confirm dialogs (Sheet or custom modal): Suspend → "Suspend {name}? Riders will no longer see their routes or buses and their team can't sign in until you reactivate them."; Activate → "Reactivate {name}? Their routes and buses will appear in the app again." Rotate → "Generate a new access code? The old code will stop working immediately." Show new code in toast/inline + table updates.
- **Onboard operator** modal (multi-field, scrollable): Company name*, Tagline*, Type (Local bus / Long-distance coach segmented or select), Province* (select from regions), Operating area*, Brand colour (colour swatches + hex input; default emerald), Year started (since; default current year), Demo rating (0–5; default 4.8), Description* (textarea, 10–300), **Starter network** select: "Start from scratch (no routes yet — add them later)" | "Polokwane Metro local network (demo starter — copies 3 local routes, buses & drivers)" | "Limpopo Coaches intercity network (demo starter — copies 3 long-distance routes, coaches & drivers)" → default scratch; helper: "Starter networks are copies of demo routes/drivers so you can show a new company live immediately. Replace with their real network before launch." On submit → API create → success panel/toast showing **company name + access code** ("Share this code with {name} so they can sign in at /operator") + note if province isn't live yet ("Gauteng is coming soon — this operator will stay hidden until you switch the province to Live in Regions."). Refresh list; new operator visible in Operators. Validation inline (required fields, description length, etc.).
- If the new operator's province isn't live, show status "Hidden — region coming soon" badge and hint to go to Regions.

### Ads view
- Header + "New ad" button. Intro: "Ads appear in the Sponsored section on the passenger Home screen. Pause or delete them any time." Table/cards: advertiser, title/body preview, status badge (Active / Paused / Scheduled / Ended), schedule (starts–ends, or "Always on"), clicks, actions: Pause/Activate toggle (PATCH status), Delete (confirm). 
- **New ad** modal: Advertiser*, Headline*, Body* (textarea, 5–160 with counter), CTA label* (e.g. "See bundles"), CTA link* (https://… or /path), Starts (optional datetime-local), Ends (optional). Preview card showing how it reads on Home ("Sponsored · Demo sponsor"). Submit → create → toast + list refresh. Validation inline.
- Empty state when no ads.

### Regions view
- Intro: "Control where TransitHub is live. Operators only appear to riders in live provinces. Launch plan: Limpopo first, then Gauteng, Western Cape, KwaZulu-Natal and the rest." (from data).
- Cards/rows for all 9 provinces in order: province name, status badge (Live now green / Coming soon neutral), operators count in that province, routes count, action toggle button: "Make live" / "Set coming soon". Confirm for setting coming soon: "Hide {province} from riders? Its operators will disappear from the passenger app until you switch it back." When making live: if 0 active operators, confirm/warn "No operators in {province} yet — riders will see an empty network until you onboard one." Toast + refresh. Limpopo should stay live in demos.
- Show "Live now" summary: e.g., 1 of 9 provinces live.

### Reports view
- Filter: Open / Resolved / All; list: reference, category, message, operator (name + code?), driver, bus/route, time, status; Resolve with optional note → `api.resolveAdminReport`; resolved shows note. Empty states. Demo note that seeded reports are included.

## 7. File ownership v0.2 (avoid collisions)

| Area | Owner | Files |
|---|---|---|
| Contracts, scaffold, icon, DB docs, deploy, QA oversight, push | Lead (`lead`) | `docs/API-V0.2.md`, `docs/DESIGN-V0.2.md`, `docs/DEPLOYMENT.md`, `frontend/src/lib/**`, `frontend/src/components/**`, `frontend/src/styles/{tokens,base,ui,map,shell}.css`, `frontend/src/App.tsx`, `frontend/src/main.tsx`, `frontend/public/**`, `frontend/index.html`, `scripts/**`, root config |
| Backend v0.2 | `backend` | `backend/**` (all app + tests + README + requirements) |
| Postgres/Supabase migration | `db-migrate` | `backend/app/db.py`, new `backend/app/db_pg.py` / `backend/supabase/**`, `backend/tests/test_postgres*`, selected query adaptations (coordinated with Lead; runs after backend v0.2 lands) |
| Passenger browse: Home, Routes, RouteDetail, Map, OperatorProfile, Guide, Alerts | `passenger-browse` (P1) | `frontend/src/pages/passenger/{HomePage,RoutesPage,RouteDetailPage,MapPage,OperatorProfilePage,GuidePage,AlertsPage}.{tsx,css}` |
| Passenger transact: Book, Pass, Wallet, Profile | `passenger-wallet` (P2) | `frontend/src/pages/passenger/{BookPage,PassPage,WalletPage,ProfilePage}.{tsx,css}` |
| Driver console + login | `driver` (DR) | `frontend/src/pages/driver/**`, `frontend/src/styles/driver.css` |
| Operator dashboard + login + Drivers + Reports | `operator` (OP) | `frontend/src/pages/operator/**`, `frontend/src/styles/operator.css` |
| Admin console | `admin` (new) | `frontend/src/pages/admin/**`, `frontend/src/styles/admin.css` |
| Docs v0.2 (README, PRODUCT, TEAM, AGENTS/CLAUDE/GEMINI) | `docs` | those six files (Lead writes `docs/DEPLOYMENT.md`; docs links it) |
| QA v0.2 | `qa` | `docs/QA-REPORT.md` (v0.2 sections / addendum) |

- Do not edit outside your scope. Shared missing prop/bug → message Lead (`send_message agent="lead"`), keep going.
- Keep the strong visual bar from v0.1. Don't regress v0.1 flows. Data-driven names; **no Jozi remnants** in UI.
- New screenshots will be captured by Lead after integration; README will reference them (final list in docs ping).
