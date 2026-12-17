# TransitHub — Design System & UX Brief (v0.1 Pilot Demo)

> Shared by every UI contributor. **Lead owns** the scaffold (tokens, shared components, map, router, API client). Page owners must not edit files outside their write scope; ask the Lead via message if a shared component needs a change.

## 1. Brand & feel

- **Product:** TransitHub — working title for the bus pilot. Tagline: **"Buses, made easy."**
- **Audience:** first-time bus riders in South Africa (many currently use taxis), plus drivers and bus-company staff. The passenger experience must feel **friendly, calm, legible and trustworthy** — not corporate, not cluttered, not "another government app".
- **Vibe:** warm paper background, deep emerald brand, amber highlights, generous rounded cards, bold friendly headings, crisp data. Think a modern fintech-grade consumer app that happens to be about buses.
- **SA context:** 1 credit = R1; word fares in **credits** (show "≈ R15" small); rand symbol optional. Local copy uses simple English ("Buy a pass", "Where are you going?"). Avoid jargon like "alighting" in passenger UI — say **"getting off at"** / **"Get off at"**. Driver console may say "Alight".
- **Tone:** short, human, direct. Errors say what happened and what to do next. Never blame the user.
- **Honesty:** demo data is fictional; simulated bus positions are labelled as a demo simulation (subtle note e.g. "Demo: buses are simulated" on map/schedule). No real money moves.

## 2. Design tokens (implemented in `frontend/src/styles/tokens.css`)

Use CSS variables only — never hard-code brand colours.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#F4F1E9` | App/page background |
| `--surface` | `#FFFFFF` | Cards |
| `--surface-2` | `#F7F5EF` | Nested panels, inputs |
| `--surface-3` | `#EFEBE1` | Tracks, skeletons |
| `--ink` | `#13231D` | Primary text |
| `--ink-2` | `#41544C` | Secondary text |
| `--ink-3` | `#72817A` | Muted/meta text |
| `--line` | `#E6E1D5` | Hairlines |
| `--line-strong` | `#D3CCBC` | Input borders |
| `--brand` | `#0E6B4F` | Primary buttons, brand |
| `--brand-strong` | `#0A4E3A` | Hover/pressed |
| `--brand-soft` | `#E4F2EB` | Green badges/tints |
| `--amber` | `#F4B23F` | Highlights, warnings, CTA accents |
| `--amber-strong` | `#B77912` | Amber text on light |
| `--amber-soft` | `#FDF3DE` | Warning backgrounds |
| `--danger` | `#C43D32` | Errors/incidents |
| `--danger-soft` | `#FBEBE8` | Error backgrounds |
| `--info` | `#2F6FA8` | Info |
| `--info-soft` | `#EAF2FA` | Info backgrounds |
| `--violet` | `#4B3FC2` | Long-distance/Highveld |
| `--violet-soft` | `#EEECFB` | Long-distance tint |
| `--shadow-sm/md/lg`, `--radius-xs/sm/md/lg/xl/pill` | see tokens.css | elevation/rounding |

Fonts: **Plus Jakarta Sans Variable** (UI) and **IBM Plex Mono** (references, codes, figures). Font sizes in **rem** so the "Larger text" accessibility setting scales everything. Base 16px (1rem); `html[data-text-size="large"]` = 18.5px.

Dark driver console: scope `.driver-root` overrides (`--bg: #0E1714`, `--surface: #17241F`, `--surface-2: #1E2E28`, `--ink: #F5F2E9`, `--ink-2: #B9C6BF`, `--ink-3: #8A9A92`, `--line: rgba(255,255,255,.09)`, `--brand: #33B48A`, `--amber: #F4B23F`). Use tokens inside the driver scope.

## 3. Layout & shells (implemented by Lead)

- **Passenger shell** (`PassengerLayout`): centred app column, max-width `var(--app-width)` (480px). On desktop (>560px) the column floats on a warm patterned page background with a soft shadow + rounded frame; on mobile it is full-bleed. Sticky bottom tab bar inside the column: **Home** `/`, **Map** `/map`, **Wallet** `/wallet`, **Profile** `/profile`. Bottom nav hidden on `/book/*` and `/pass/*` (focused flows, own back/close buttons). Content bottom padding clearing the tab bar (`padding-bottom: calc(var(--nav-height) + 24px + env(safe-area-inset-bottom))`; class `.page` handles this).
- **Driver shell** (`DriverLayout`): dark, phone-first column max 480px, sticky top bar with brand mark + "Driver" chip + link back to passenger app. No bottom tab bar. Big touch targets (min 48px), high contrast, one-thumb use.
- **Operator dashboard**: full-width desktop web app (max ~1440px, light), left sidebar (brand + operator switcher + nav: Overview, Fleet, Routes, Alerts) and a main content area with top bar. Must still be usable at 1024px; collapse sidebar to top bar / horizontal nav under 900px. Include a link to open the passenger app and driver console.
- Page container helpers: `.page` (padding 20px, bottom nav clearance), `.page--flush` for map, `.section-title`, `.stack` utilities are in `base.css`.

## 4. Shared components (Lead-owned exports)

From `../components/ui` (in `frontend/src/components/ui.tsx`):
- `Button` — `variant`: `primary` (emerald, default) | `secondary` (white with border) | `ghost` | `amber` | `danger` | `dark`; `size`: `sm` | `md` | `lg`; `full`, `loading`, `icon` (ReactNode), `iconRight`. Renders `<button>`; min height 48px for md/lg.
- `Card` — white rounded surface; props `className`, `tone?` ("plain" | "brand" | "amber" | "dark"), `onClick?`, `pad?` ("sm"|"md"|"lg"), children.
- `Badge` — `tone`: `neutral` | `green` | `amber` | `red` | `blue` | `violet` | `dark`; optional `icon`; `dot?`.
- `SegmentedControl` — generic options `{value,label,icon?}[]`, `value`, `onChange(value)`, `ariaLabel`, `size?`.
- `Sheet` — bottom-sheet/dialog `{open, onClose, title?, children, footer?}`; closes on backdrop/Escape; focus-safe enough for demo. (Mobile: bottom sheet; desktop: centred dialog.)
- `Spinner`, `EmptyState` (`icon`, `title`, `description`, `action?`), `ErrorState` (`message`, `onRetry?`), `Skeleton` (`width?`, `height?`, `radius?`).
- `Stat` — small metric block (`label`, `value`, `hint?`, `icon?`) for dashboards.
- `Logo` — `{size?: number; light?: boolean; withWordmark?: boolean}` brand mark + wordmark.
- `CrowdingPill` — `{crowding: Crowding; occupancyPercent?: number; onboard?: number; capacity?: number}` renders "Seats available" (green) / "Almost full" (amber when standing & occupancy ≥ 80) / "Standing only" (amber) / "Full" (red). Use this everywhere instead of inventing labels.
- `AlertBanner` — `{alert: ServiceAlert; compact?: boolean}` small alert row/banner with type icon + title + message.
- `LiveDot` — pulsing green dot for "Live".

From `../components/TransitMap`:
- `TransitMap` — Leaflet map (OpenStreetMap standard tiles, no API key; tile failure is non-fatal — routes/pins still render). Props:
```ts
{
  routes?: { id: string; path: [number, number][]; color: string; faded?: boolean }[];
  stops?: { stop_id: string; name: string; lat: number; lng: number; eta_minutes?: number | null; order?: number }[];
  trips?: LiveTrip[];
  selectedTripId?: string | null;
  selectedRouteId?: string | null;
  onSelectTrip?: (tripId: string) => void;
  onSelectStop?: (stopId: string) => void;
  fit?: "routes" | "selected" | "trips";
  interactive?: boolean;
  className?: string;
  rounded?: boolean;
  compact?: boolean;
  showLegend?: boolean;
}
```
Bus markers are route-coloured pills with the route code; selected bus gets a highlight; stops are small dots with labels when a route is selected. Routes render with a white casing + coloured line. Callers should render a **list equivalent** of the map data (accessibility rule) and a "Demo: buses are simulated" note.

From `../lib`:
- `types.ts` — all API response interfaces (snake_case, matches `docs/API.md`).
- `api.ts` — `api` object with every endpoint + `ApiError { code, message, status }`. Wallet/pass calls send `X-Device-Id` automatically. Use it; don't hand-roll fetch.
- `wallet.tsx` — `WalletProvider` + `useWallet()` → `{ wallet, loading, error, refresh, setWallet }`; header credits pill and wallet page use it. `wallet` is `WalletResponse | null`.
- `format.ts` — `formatCredits(n)`, `formatRand(n)`, `formatTime(iso)`, `formatRelative(iso)`, `formatDuration(minutes)`, `formatEta(minutes)`, `formatDateShort(iso)`, `crowdingInfo(crowding, occupancyPercent?)` → `{label, tone, icon}`.
- `hooks.ts` — `useLive(intervalMs?)` → `{ live, loading, error, refresh }` (polls `/api/live`; uses `document.visibilityState` to pause when hidden); `usePolling`; `useDocumentTitle`.
- `prefs.ts` — `useLargeText()` toggle persisted in localStorage and applied to `<html data-text-size>`. Profile page uses it.

## 5. Page specs

### Passenger

**Home `/`** (`HomePage.tsx` + `HomePage.css`) — scope: P1
- Top row: brand `Logo` + location chip "Johannesburg" (with pin icon) + profile/wallet mini-pill (credits). Maybe greeting "Molo, rider 👋" / "Good morning" — no login, so "Hi there".
- Transport chooser card/section: **Bus** selected (emerald card / active), **Taxi** and **Train** shown as "Soon" muted chips (modal/toast not needed; disabled state).
- Big search-style CTA: "Where are you going?" → links to `/routes` (origin optional; copy "Find a bus route").
- Active service alert strip (latest alert) → tap → `/alerts`; if none, skip.
- "Buses near you" / "Live now": horizontal scroll cards (or list) of routes with live bus count, next bus ETA, fare, crowding, colour-coded route badge → `/routes/:id`. Pull from `useLive()` + routes. Must feel alive (updates every 2s).
- "Operators on TransitHub": operator cards (Jozi Metro, Highveld Coaches) with tagline + route count → `/routes?operator=...` (RoutesPage reads `operator` query param to preselect filter).
- "New to buses?" onboarding card: "Never taken a bus? We'll walk you through it." → `/guide`.
- "Pay for someone without a phone" mini-feature note/tile (link to `/guide#paying-for-someone` or book page).
- Keep above-the-fold tight; mobile 390×844 should show header, transport chooser, search, and live routes without excessive scrolling.

**Routes `/routes`** (`RoutesPage.tsx` + `RoutesPage.css`) — scope: P1
- Header: back to home, title "Find a bus", subtitle. Search input filtering by route name / stop / operator.
- Segmented filter: All / Local / Long-distance; operator chips (All operators, Jozi Metro, Highveld Coaches). Read `?operator=` and `?kind=` query params to initialise.
- Route cards: route code badge (route colour), route name (`Origin → Destination`), operator, via line, fare in credits, next departure ETA, frequency/headway, live bus count, crowding pill, alert indicator. Long-distance cards clearly tagged "Long-distance" and show duration/headways. Tap → `/routes/:id`.
- Empty state when filters exclude all (with reset).
- Loading skeletons and error retry.

**Route detail `/routes/:routeId`** (`RouteDetailPage.tsx` + `RouteDetailPage.css`) — scope: P1
- Header with back, route code + operator, colour-tinted hero band, route name (Origin → Destination), kind badge (Local bus / Long-distance coach).
- Live next-bus card: next departure ETA, live buses, crowding of next bus; "Demo: buses are simulated" microcopy.
- Map preview (`TransitMap` with route path, stops, live trips, `selectedRouteId`, fit selected, height ~230px, rounded) → tapping stops not required; link "Open live map" → `/map?route=:id`.
- Key facts grid: Fare (`15 credits ≈ R15`), Frequency ("Every 12 min"), Operating hours ("Mon–Sun · 05:15–22:30"), Journey time ("≈ 54 min"), Operator.
- Service alerts for route (`AlertBanner`) — show prominently above facts if any.
- Stop timeline: ordered stops with time offset (`+0 min`, etc.), next-bus ETA per stop, first stop marked "Start", last "End"; highlight the origin/destination. Accessible list.
- "How to ride this route" short 3–4 step strip + link to full guide `/guide`.
- Sticky bottom CTA (above safe area): for local routes — **"Buy a pass · 15 credits"** → `/book/:routeId` (default trip = nearest bus, or pass `?trip=` if a bus is selected); note "Boarding pass only — not a reserved seat. You can stand if the bus is full." For long-distance — disabled/secondary CTA "Seat reservations coming soon" with the booking note, plus "Call the operator" (non-functional demo; no phone claim) — better: an info box with the booking note and "How to book" steps (counter/Phase 2). Do not invent real phone numbers.
- Handle unknown route: friendly 404 state with link to `/routes`.

**Live map `/map`** (`MapPage.tsx` + `MapPage.css`) — scope: P1
- Full-height (100dvh minus bottom nav) map, `TransitMap` with all local routes + stops + live trips (split filter Local / Long-distance; long-distance uses its own fit). Top floating header: "Live buses" + live count + demo note.
- Bottom floating sheet/card: selected bus (trip) details → route code/name, bus label, next stop + ETA, crowding pill, "View route" and "Buy a pass" (goes to `/book/:routeId?trip=:tripId`); if none selected: list of live buses as horizontal scroll chips/cards (tap selects + focuses). Also list-equivalent toggle or below list; accessibility: the list is always present in the sheet.
- Tapping route in list can highlight; keep interactions simple and robust. Handle `?route=jm1` query to pre-select that route's bus/filter.
- Map must not break if tiles fail to load (tile fallback) and must be usable offline-ish (route lines still drawn on grey).

**Book a pass `/book/:routeId`** (`BookPage.tsx` + `BookPage.css`) — scope: P2
- Focused checkout flow, back button, title "Buy a pass", route summary chip (code, name, operator).
- Steps in one scrollable page:
  1. **Where are you getting on?** — stop selector list (radio cards) of route stops. Default origin (or from `?board=` if provided). Exclude last stop.
  2. **Where are you getting off?** — stops after the boarding stop (radio list). Default destination for convenience.
  3. **Who's riding?** — stepper 1–6 passengers: "Me" + "Friends without the app" (+/- buttons, large touch targets). Show helper: "Paying for someone without a phone? Add them here — the driver will see {n} passengers getting on and where they're getting off." Total = passengers × fare.
  4. **Trip / bus** — which bus? If `?trip=` given use it; otherwise the next bus at the chosen boarding stop (compute from live trips; default nearest trip on route). Show a select if >1 live bus: "Bus 412 · arriving in 3 min". Simpler: auto-pick the trip with lowest ETA at boarding stop, refresh if none; display it read-only with live ETA (and allow switching via small select). Book request must send the selected `trip_id`, so the right driver sees it. If no running trip, show "No bus running right now" and disable pay.
  5. **Pay with credits** — wallet balance + fare summary (fare × passengers, total, balance after). PIN:
     - If `wallet.pin_set` false: show "Set your 4-digit PIN" with PIN + confirm fields (numeric, 4 digits, masked), then "Set PIN & pay" (call setPin then createPass). Explain "Your PIN protects payments on this device. It's not a login."
     - If set: masked PIN field (inputMode numeric, maxLength 4, autoComplete off) + "Pay X credits" button.
     - On success → navigate to `/pass/:passId` (replace history). On INSUFFICIENT_CREDITS → inline error with "Add credits" link to `/wallet` (maybe inline top-up buttons: +20/+50/+100 then retry). On INVALID_PIN → shake/error text, clear PIN.
- Sticky footer summary with total + pay button. Disable while loading. Show demo disclaimer small: "Demo payments — no real money is charged."
- Long-distance route: show notice that seat booking is not enabled yet, link back to route (should not reach checkout normally).
- Pass semantics note: "This is a boarding pass for the bus you chose, not a reserved seat. If the bus is full you may stand when the operator allows it."

**Boarding pass `/pass/:passId`** (`PassPage.tsx` + `PassPage.css`) — scope: P2
- Ticket-like card: brand, route badge + code/name, **big boarding code** (e.g. 4 8 2 1 in mono, spaced), reference `TH-…`, passengers count (e.g. "2 passengers · You + 1 friend"), boarding stop → getting-off stop, bus label, status badge (Active / Boarded / Completed / Cancelled / Expired), valid until time. "Show this code to the driver."
- Live bus strip if trip running: bus label, next stop + ETA, crowding pill, link to route/map.
- Primary action: if `active` → "Cancel pass & refund" (confirm via `Sheet`: "You'll get 15 credits back" → cancelPass → refresh, stay on page showing cancelled state); "Back to home" secondary.
- Status-specific helper text: active "Waiting for your bus — board at {stop}", boarded "You're on board. Get off at {stop}.", completed "Trip complete — hope it was a smooth ride.", cancelled "Cancelled — credits refunded.", expired "This pass expired." 
- Handle invalid/not-owned pass (404) with friendly state + link to wallet.
- Demo note.

**Wallet `/wallet`** (`WalletPage.tsx` + `WalletPage.css`) — scope: P2
- Balance hero card (emerald, decorative route motif): "86 credits ≈ R86" + "1 credit = R1"; note "Device wallet · no login needed". 
- Top-up demo buttons (+20, +50, +100 credits) → `topup(amount)` → refresh wallet, brief success toast/inline message ("Added 20 demo credits"). Mark clearly "Demo top-up — no real payment".
- PIN card: status (Set / Not set), "Set PIN" or "Change PIN" → `Sheet` with PIN + confirm (+ current PIN when changing); validates 4 digits; calls setPin. Explain PIN is used to pay.
- Active pass card (if `wallet.active_pass`) → `/pass/:id`.
- Pass history list (status badges, route, stops, passengers, credits) → `/pass/:id`.
- Transactions list (icon by type, description, signed credits, date/time), limit shown e.g. 8 with "Show all" toggle.
- Empty states as needed. Ensure refresh after top-up/pin/cancel.

**Profile `/profile`** (`ProfilePage.tsx` + `ProfilePage.css`) — scope: P2
- Guest header: avatar circle with initial/emoji, editable display name (inline input + save via `PATCH /api/wallet`; optional if backend supports, else static "Guest rider").
- Credits mini card → `/wallet`; pass count.
- **Accessibility**: "Larger text" toggle (useLargeText) with description; note "More language options (isiZulu, Sesotho, Afrikaans) coming soon — English for now."
- "How to ride a bus" link `/guide`; "Service alerts" `/alerts`.
- "Are you a driver or bus operator?" → `/driver` and `/operator` buttons.
- "About this demo": explain simulated buses, fictional operators, no real payments, device-only wallet; reset demo data? (skip or simple "Clear device" that removes localStorage and reloads — useful for testing; include button "Reset this device" → clears device id + reloads with confirm).
- Footer "TransitHub · Pilot demo v0.1".

**How to ride `/guide`** (`GuidePage.tsx` + `GuidePage.css`) — scope: P1
- Hero: "Never taken a bus? You've got this." Friendly intro: taxis are easy because you go to a rank; buses work a bit differently — here's everything, step by step.
- 6 numbered steps with icons, short copy and "what you need / what to say": 1) Find your route & stop (use Home → route → stop list/map), 2) Check the fare & times (credits, hours, frequency), 3) Buy your pass in the app (credits + PIN; or pay the driver cash where accepted — demo note), 4) Wait at the right stop & check the bus destination sign (bus label/route code; ask driver "Does this bus go to ___?"), 5) Board & show your code / tap, 6) Know your stop & ask for it (watch route timeline, tell driver / app shows destination; get off at your stop).
- "Paying for someone without a phone" section with id `paying-for-someone`: add friends in the passenger stepper; driver sees total count and destination; people without smartphones can still ride with cash where the operator accepts it.
- "If the bus is full": standing allowed when operator permits; crowding pill meanings; "almost full" heads-up. "If something goes wrong": service alerts (delay/breakdown/accident) appear in app; ask the driver/operator.
- Accessibility & safety: step-free/boarding assistance — "Tell the driver you need help; priority seating near the front"; large text toggle in Profile; keep phone/belongings safe; emergency numbers 10111 (police) / 10177 (ambulance) — real SA numbers; use only generic verified ones. Could mention "Ask a bus marshal or driver if you're unsure — you're not the only first-timer."
- FAQ (native `<details>`): Do I need an account? (No — device wallet + PIN), What if I miss the bus? (pass expiry 60 min demo; buy again), Can I get a refund? (cancel before boarding), Do I need data? (app is light; map/schedule; offline note).
- CTA to `/routes` and `/wallet`.

**Alerts `/alerts`** (`AlertsPage.tsx` + `AlertsPage.css`) — scope: P1
- Header with back, title "Service alerts", subtitle "Delays, diversions and disruptions — updated by operators and drivers."
- List of active alerts grouped/ordered newest first: severity indicator, type icon, title, message, route chip, operator, time ago ("15 min ago"), source badge (Operator update / Driver report).
- Empty state: "All clear — no active alerts right now." Link back.
- Note: "Alerts appear here as soon as an operator or driver reports them."
- Live updates: use `useLive` (alerts included) so new driver incidents appear.

### Driver console (dark) — scope: DR (`DriverHomePage.tsx`, `DriverTripPage.tsx`, `DriverLayout.tsx`, `driver.css`)
- **`/driver`**: greeting with driver-friendly header "Driver console" + demo note; list of trips (`api.getDriverTrips()`): route code badge, route name, bus label + registration, driver name, status badge (Running / Suspended / Scheduled / Completed), occupancy bar + crowding pill, expected boardings, "Open console" → `/driver/trip/:tripId`. Poll every 2–3s. Start a scheduled/completed trip from here if needed (optional; console has it).
- **`/driver/trip/:tripId`**: 
  - Sticky top: back, bus label + registration, route code + name, status badge. 
  - Big live control card: if running → "End trip" (with confirm Sheet); if suspended → "End trip" and "Start new run"; if scheduled/completed → "Start trip". Show current → next stop, ETA, progress bar, "Demo sim".
  - **Manifest by boarding stop**: for each stop in route order, list passes to board there (if any) — show group size and destination prominently: e.g. "2 passengers · get off at Park Station", reference + 4-digit boarding code, buttons **Board** (if active) / **On board** state with **Alight** (if boarded, enabled near any time) — driver can tap Alight when they get off. Also show expected alighting summary ("3 getting off at Park Station") — from `manifest.summary.expected_alightings`.
  - **Walk-up / cash passengers**: stepper card "Walk-ups without the app": On board count, `+1 boarded` and `+1 alighted` buttons (or steppers). Explain: cash or no-phone passengers counted here; keeps the "almost full" estimate accurate.
  - **Crowding**: three big segmented buttons "Seats available" / "Standing only" / "Full"; saving via API; show onboard/capacity bar & "Almost full" hint when standing & ≥80%. Auto-suggest? Just let driver set.
  - **Incident / alert**: buttons: "Report delay", "Report breakdown", "Report accident", "Report diversion" → Sheet with quick title/message (prefill sensible default; require message 3–240 chars) → API; on success show confirmation and the trip status/alert; those alerts reach passengers via `/api/live`. Show active alerts for this trip/route.
  - Poll manifest every 2s (`usePolling`) + optimistic refresh after actions; show last updated time. Handle errors inline.
  - When trip is completed: show summary state + "Start new run" + back to list.
- Accessibility: large tap targets (≥48px), no hover-only interactions, works at 360px wide.
- Do not expose passenger personal data — manifest only shows group size, stops, pass reference/code. (Seed passes are seed devices; no names.)

### Operator dashboard — scope: OP (`OperatorApp.tsx`, `operator.css`, helper components)
- Route `/operator` (single-page app; internal view state `overview | fleet | routes | alerts`, optionally driven by `?view=`); sidebar nav with Logo, operator switcher (Jozi Metro / Highveld Coaches — switching reloads overview for that operator), nav items, footer "Demo data · Pilot v0.1", links "Open passenger app" (`/`) and "Driver console" (`/driver`).
- Top bar: page title (e.g. "Good afternoon, Jozi Metro"), date, live indicator + "Updated 2s ago", maybe refresh button.
- **Overview**: KPI cards (Active buses, Passengers today, Passes sold, Credits redeemed, Active alerts, On-time %); "Boardings by hour" bar chart (pure CSS/SVG bars, labels 05..22 or every 2h, highlight peak, tooltip via title); "Route performance" table/cards (route colour+code+name, live buses, passengers today, credits today, on-time %, crowding/status); "Fleet snapshot" list with occupancy bars; "Active alerts" panel with resolve buttons + compose button; "Recent activity" feed. 
- **Fleet**: full table/cards of fleet: bus label, registration, driver, route, status, next stop + ETA, onboard/capacity bar, crowding; live indicator. (Poll `/api/operator/overview` every ~3s.)
- **Routes**: route cards/table with colour, code, name, kind, fare, schedule info, live buses, passengers today, credits today, on-time %. Include small map? Optional (reuse `TransitMap` with operator's routes + trips to make dashboard feel alive) — if time allows; keep robust.
- **Alerts**: active alerts list with resolve buttons; compose form/modal: route select (All routes / each route), type select, title, message, expires (15/30/60/120 min), publish → `createOperatorAlert`; success feedback; errors inline.
- Switching operator to Highveld Coaches must work with its 2 coaches/routes (fleet 2, alerts etc.).
- Visual: professional, crisp; light warm background `--bg`; white cards; emerald accents; operator colour accents. Responsive ≥1024; gracefully stack at 768–900.
- Polling: every 3s while visible.

## 6. File ownership map

| Area | Owner | Files |
|---|---|---|
| Contracts/docs | Lead + Docs | `docs/API.md`, `docs/DESIGN.md` (Lead); `docs/TEAM.md`, `docs/PRODUCT.md`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` (Docs) |
| Backend | Backend | `backend/**` (except `docs/API.md`) |
| Scaffold | Lead | `frontend/package.json`, configs, `index.html`, `public/**`, `src/main.tsx`, `src/App.tsx`, `src/styles/tokens.css`, `base.css`, `ui.css`, `map.css`, `shell.css`, `src/lib/**`, `src/components/**` |
| Passenger browse | P1 | `src/pages/passenger/HomePage.tsx`, `RoutesPage.tsx`, `RouteDetailPage.tsx`, `MapPage.tsx`, `GuidePage.tsx`, `AlertsPage.tsx` + their `.css` |
| Passenger wallet/booking | P2 | `src/pages/passenger/BookPage.tsx`, `PassPage.tsx`, `WalletPage.tsx`, `ProfilePage.tsx` + their `.css` |
| Driver | DR | `src/pages/driver/**`, `src/styles/driver.css` |
| Operator | OP | `src/pages/operator/**`, `src/styles/operator.css` |
| QA | QA | read + fix by agreement; `docs/QA-REPORT.md` |

- **Do not edit another owner's files.** If a shared component/API needs a fix, message the Lead (and keep going on the rest).
- Create only the files you need; keep each file < 500 lines where practical. TypeScript strict must pass (`npm run build`).
- Use `api.*` from `lib/api`, types from `lib/types`, formatting helpers from `lib/format`. No new npm dependencies without Lead approval (available: react, react-dom, react-router-dom, leaflet, lucide-react, fonts).
- Verify your pages in a real browser with the backend running; report anything unverified.
