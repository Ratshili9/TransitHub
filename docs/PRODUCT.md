# TransitHub — Product Brief (v0.2 Limpopo Launch)

> **Status:** v0.2 "Limpopo launch" pilot build — the first province, real staff roles and a platform-owner console on top of the v0.1 demo.
> **Owner:** Lead (product/architecture), with docs — see [TEAM.md](TEAM.md).
> **Tagline:** *Buses, made easy.*
> **Continuity:** Started 27 April 2024 · Rebuilt for the Limpopo launch, 2026.
> **Read with:** [API-V0.2.md](API-V0.2.md) and [DESIGN-V0.2.md](DESIGN-V0.2.md) (frozen v0.2 contracts; they extend [API.md](API.md) / [DESIGN.md](DESIGN.md)), [DEPLOYMENT.md](DEPLOYMENT.md) (live DB and hosting), [README.md](../README.md) (how to run and demo).

TransitHub is a South African bus-transit app that starts with the people most likely to be put off by buses — first-time and occasional riders who reach for a taxi because a taxi rank is easy to understand — and gives them a calm, Uber-like way to see the bus, know the fare, buy a pass and know where to get off. The same trip shows up in the driver console, the operator dashboard and now the platform owner's console.

**v0.2 is the Limpopo launch.** The network is live in **Limpopo** (Polokwane and surrounding routes) with two fictional operators — **Polokwane Metro** (local city bus) and **Limpopo Coaches** (intercity) — 3 local + 3 long-distance routes, 20 stops and 8 buses/drivers. Gauteng, Western Cape and the other provinces are listed as *coming soon* in the app until the owner switches them on in the Regions console. The plan is Limpopo → Gauteng → Western Cape → other provinces.

**This is still a pilot demo.** Operators, drivers, ratings, biographies, routes, schedules, ads and reports are fictional demo data; buses are simulated; credits are demo credits with no cash value; no real payments, no seat reservations and no real personal data. The PostgreSQL/Supabase path is built and documented, but **cloud provisioning is pending founder credentials** — the code and schema are ready, not a hosted production service. See §2 and §9.

---

## 1. What changed in v0.2 (and why)

v0.1 proved the rider → driver → operator loop on a Johannesburg demo with open staff consoles. v0.2 turns that into a launch-shaped product: a first province, named operators, accountable roles and the tools a platform owner needs to run a rollout.

| Area | v0.1 (Johannesburg demo) | v0.2 (Limpopo launch) |
|---|---|---|
| Market | Johannesburg demo data; Jozi Metro & Highveld Coaches | **Limpopo first** — Polokwane Metro & Limpopo Coaches; 3 local + 3 long-distance routes, 20 stops, 8 buses/drivers; 9 provinces with rollout state |
| Passenger | Live map, routes, guide, alerts, credits + PIN, boarding pass, wallet | Same, plus **public operator/driver profiles**, **Report a concern**, **Sponsored** home section and a **Where we're live** region strip |
| Driver | `/driver` open; all trips visible | `/driver` requires a **6-digit driver code**; sees only trips assigned to them; sign out; scoped API |
| Operator | `/operator` open; operator switcher | `/operator` requires a **company access code**; scoped to that company; no switcher; new **Drivers** and **Reports** views |
| Platform owner | — | New `/admin` console: platform overview, onboard operators (with starter-network cloning), suspend/activate, rotate codes, Ads CRUD, Regions rollout, all rider reports |
| Identity | Anonymous device wallet + PIN | Same for passengers; **staff get real sessions** (admin / operator / driver) with 7-day bearer tokens |
| Reports | — | Rider reports (5 categories) → operator Reports + Admin Reports → resolve with a note |
| Revenue surfaces | None | Clearly labelled **Sponsored · Demo sponsor** home ads, managed by the owner (demo only; no ad billing) |
| Database | SQLite only | **SQLite** default (demo, 121 tests, single-host pilot); **PostgreSQL/Supabase** via `DATABASE_URL` — adapter `db_pg.py` implemented & verified locally (6 PG tests; 78/78 API on Postgres); hosted Supabase cutover pending founder credentials; [DEPLOYMENT.md](DEPLOYMENT.md) |
| Brand / repo | New pilot; repo replaced | **"Sunrise Route" icon** (emerald tile, amber rising sun, cream road curve); public repo `Ratshili9/TransitHub` (created 27 April 2024) rebuilt in place; original start date kept |

**Founder's brief for v0.2 (paraphrased):** make it a Limpopo-first launch in Polokwane; give the platform owner an admin console to onboard companies (with a demo starter network so they appear immediately), suspend or reactivate them, rotate codes, manage ads, control which provinces are live and see all reports; give operators a real company login scoped to their own dashboard with Drivers and Reports; give drivers a login that shows only their trips; show riders who is driving and which company runs the bus, and let them report a concern; keep the passenger app login-free with credits and PIN; be honest about what is still simulated and what cloud setup is pending.

**Decisions fixed for v0.2:** Limpopo is the only live region; staff roles are enforced by the API, not just hidden in the UI; passengers stay login-free; no real payments; long-distance seat reservations remain Phase 2; riders are never shown driver contact details; reports never expose the reporter's identity.

---

## 2. What v0.2 is — and what it is not

| v0.2 includes | v0.2 explicitly excludes |
|---|---|
| Limpopo network: Polokwane Metro (LP1–LP3 local) and Limpopo Coaches (LC1–LC3 long-distance); 20 stops; 8 buses/drivers | Real operators, real routes/schedules/fares, real drivers or real ratings |
| Passenger app: home (regions strip, Sponsored, live routes, alerts), routes, route detail, live map, operator profiles, guide, alerts, book/pass, wallet, profile | Logins or accounts for passengers; cross-device wallets; PIN/account recovery |
| Public driver & operator profiles reachable from the live map, route detail and pass | Driver phone numbers, emails, home areas or any contact details; real reviews |
| **Report a concern** (reckless driving, rude behaviour, unsafe vehicle, missed stop, other) → operator + admin reports, resolve with note | Emergency dispatch, live incident response, replies to the reporter, appeals/reopen, or a moderation team |
| Driver login + scoped console (assigned trips only): manifest, board/alight, walk-ups, crowding, incidents, start/end/resume | Driver self-service sign-up, rosters/shifts, turn-by-turn directions, offline/push, native app |
| Operator login + scoped dashboard: Overview, Fleet, Routes, **Drivers** (add, assign, rotate code, activate/deactivate), **Reports** (resolve), Alerts | Individual staff accounts/roles inside one company, company self-onboarding, billing |
| Platform owner `/admin`: overview, operators (onboard + starter network, suspend/activate, rotate code), Ads CRUD, Regions toggles, all rider reports | Approval workflows, audit log, multi-admin accounts, 2FA, owner-code rotation UI, ad billing/settlement |
| Regions: 9 provinces; Limpopo live, others coming soon; owner can toggle; operators hidden when suspended or in a non-live province | Automatic rollout, per-city regions, province-level pricing or languages |
| Sponsored home ads (clearly labelled demo) with status/schedule/clicks; admin CRUD | Real advertisers, ad payments, targeting, image uploads, performance reporting beyond clicks |
| Staff sessions: opaque bearer tokens (7 days), logout, session revocation on suspend/deactivate/rotate | SSO, OAuth, 2FA, login rate limiting/lockout, password managers, per-user permissions |
| SQLite single-host deployment (Docker/Render) + backups; **PostgreSQL/Supabase via `DATABASE_URL`** (adapter + 6 integration tests verified locally; hosted cutover pending credentials) | A provisioned Supabase project / public URL (pending founder credentials), Docker image build, multi-instance scaling, backups/HA, production monitoring |
| New "Sunrise Route" icon; PWA installable; larger-text setting; accessible names, map list equivalents, plain English | Formal WCAG 2.2 AA certification, screen-reader/real-device audit, local languages |
| 3 local routes bookable as boarding passes; long-distance routes shown for information only | Long-distance bookings/seat inventory; real payments/top-ups; refunds to money; operator payouts |

**Out of scope by decision, not neglect:** real payments and biometrics, long-distance reservations, cash/USSD/feature-phone channels, native apps, local-language UI, ad billing and operator subscription billing.

---

## 3. Users and jobs-to-be-done

### 3.1 Passenger — the first-time or occasional rider (primary)

- **Context:** in Polokwane and across Limpopo, uses taxis because they are easy; unsure about routes, fares, operating hours, frequency, where to get on/off, and whether the bus is the right one. May be older, may have low data, may be paying for a friend or relative without a smartphone.
- **Job to be done:** *"Help me get from where I am to where I'm going by bus, without making me feel stupid; let me pay for myself and the people with me; and let me tell the company if something went wrong."*
- **v0.2 gives them:** a Polokwane, Limpopo home; a Where we're live strip (Limpopo live, others coming soon); routes and route detail in plain English (fare in credits, frequency, hours, journey time, stop timeline, next bus); a live map with a list equivalent; operator and driver profiles when a bus is selected; a how-to-ride guide with Limpopo examples; alerts; a boarding pass with a 4-digit code; a wallet with pass history; **pay for up to six people**; and **Report a concern** from the map, pass or operator profile.
- **Not yet:** accounts across devices, favourites, seat guarantees, navigation to the stop, voice, local languages (Sepedi, Xitsonga, Tshivenda, Afrikaans and others), offline data, native app.

### 3.2 Passenger — friend / group payer

- **Job:** *"I'm paying for my gogo / my friend / my child who doesn't have the app — the driver must know two of us are getting on and where we're getting off."*
- **v0.2 gives them:** 1–6 passenger stepper with "Me" and "Friends without the app"; one pass covering the group; the driver manifest shows group size, destination and boarding code; walk-ups are counted separately.
- **Not yet:** separate tickets per person, transferable passes, splits or reimbursements.

### 3.3 Passenger — someone with a concern

- **Job:** *"That bus cut me off / the driver was rude / the bus was unsafe / they missed my stop — I want the company to know, without giving my name or number."*
- **v0.2 gives them:** **Report a concern** from the live map's selected bus, from a boarding pass, or from an operator profile; five categories; a short message (10–500 characters); a reference (`RPT-…`); a clear note that reports go to the operator and the reporter's name/number are not shared; a success state. Rate limit: 5 reports per device per rolling hour.
- **Not yet:** replies to the reporter, case updates, appeals, emergency response. A report is a message to the company, not an emergency service — emergencies are 10111 / 10177.

### 3.4 Driver

- **Context:** drives a Polokwane Metro or Limpopo Coaches bus; needs one-thumb controls in a dark console, high contrast and no typing; has a 6-digit code from their operator.
- **Job:** *"Let me sign in and see the trips assigned to me, who is getting on and off, walk-ups, how full the bus is, and let me report an incident."*
- **v0.2 gives them:** a dark `/driver` sign-in (6-digit code); only their assigned trips; the v0.1 manifest by boarding stop (group size, destination, reference, boarding code), board/alight, expected alightings, walk-ups, crowding, incident reporting, start/end/resume; sign out. Their public profile data (name, years driving, languages, demo rating, short bio) is what riders see; no phone number is collected or shown.
- **Not yet:** individual accounts beyond the shared driver code, rosters/shifts, driving directions, offline mode, push notifications, chat with the operator.

### 3.5 Operator (bus company) — dispatcher / admin

- **Context:** runs the company from a desktop; signs in with the company access code; needs to see only their own network and to manage their drivers and rider reports.
- **Job:** *"Let me see how my network is doing today, manage my drivers and which bus they drive, resolve rider concerns, and warn riders about disruptions."*
- **v0.2 gives them:** `/operator` company-code login (demo: `PM-7K4Q2X` / `LC-9T2M8V`); dashboard scoped to the company (no switcher): Overview KPIs/chart/route performance/fleet snapshot/activity, Fleet, Routes, **Drivers** (add driver, assign to a trip, rotate code, activate/deactivate), **Reports** (own rider reports; resolve with an optional note), **Alerts** (compose/resolve own alerts); sign out.
- **Not yet:** multiple staff users per company, company self-onboarding, billing/settlement, historical analytics beyond seeded "today", export, route/bus management, passenger messaging.

### 3.6 Platform owner — TransitHub admin (new)

- **Context:** the founder/operator of the platform, running the Limpopo launch from the owner console; needs to onboard companies quickly, control rollout and codes, and keep an eye on reports and ads.
- **Job:** *"Let me run the platform: onboard a bus company so it appears in the app immediately, suspend or reactivate it, rotate its codes, decide which provinces are live, manage what sponsors show on Home, and see every rider report."*
- **v0.2 gives them:** `/admin` owner-code login; **Overview** (operators, active trips, passengers today, passes sold, credits redeemed, open reports, active ads, live regions; operator table; recent reports; active alerts); **Operators** (onboard with a starter network or from scratch, suspend/activate, rotate code, see access codes); **Ads** (create, edit, pause/activate, delete; schedules; clicks); **Regions** (9 provinces; make live / set coming soon; Limpopo live); **Reports** (all operators; filter open/resolved/all; resolve with a note).
- **Not yet:** multi-admin accounts, audit log, 2FA, owner-code rotation UI, billing, ad payments, data export, direct driver messaging.

### 3.7 Future users (acknowledged, not built)

- **Riders without smartphones or data.** Still counted by the driver as walk-ups; a cash/USSD/feature-phone path remains a future item.
- **Company finance/admin staff** — billing and reconciliation later.
- **Provinces and cities** — no interface or reporting commitment in v0.2; rollout is controlled by the owner.

---

## 4. Core journeys (v0.2)

### 4.1 Discover and plan (passenger)

1. Open the app at `/` — no sign-up, location chip **Polokwane, Limpopo**. See the transport chooser, "Where are you going?", alerts, live route cards, a **Where we're live** strip (Limpopo live; Gauteng, Western Cape, KwaZulu-Natal and the rest coming soon), a **Sponsored** section (clearly labelled demo sponsors), operators and the "New to buses?" guide card.
2. Browse/filter routes (**LP1–LP3** local, **LC1–LC3** long-distance), then open a route for fare, frequency, operating hours, journey time, stop timeline with ETAs, map preview and route alerts. Operators on the route link to their public profile. Long-distance routes show the counter/Phase 2 note and no buy button.
3. Check the live map (`/map`) for buses, routes, stops and a list of live buses; select a bus to see its next stop, crowding, **driver card** (name, years driving, languages, demo rating, bio), **operator card** (tagline, since, area, demo rating, link to the profile) and **Report a concern**.
4. Open an operator profile (`/operators/:operatorId`) for the company story, stats (routes, live buses, drivers), its routes and its drivers.
5. Read the guide (`/guide`, with Limpopo examples) if unsure how buses work.

### 4.2 Buy a pass and ride (passenger + driver)

1. Choose **where to get on** and **where to get off** (a later stop) on LP1/LP2/LP3, **who's riding** (1–6, including friends without the app), and the bus (defaults to the soonest live bus at the boarding stop). Total = route fare × passengers (LP1 15, LP2 12, LP3 16 credits).
2. Pay with the device wallet and 4-digit PIN (a first-time payer sets a PIN in the same step; demo top-ups of +20/+50/+100 are on the wallet page or inline when short). A local pass is a **boarding pass for the chosen bus, not a reserved seat**.
3. The driver signs in at `/driver` with their 6-digit code (e.g. **412806** → Tebogo Mokoena, Bus 101, LP1), opens the assigned trip and sees the pass under its boarding stop with group size, destination, reference and boarding code. **Board** → the pass card switches to **On board** and the estimated load rises by the group; the **Expected alightings** strip is a per-stop aggregate of app passengers on board and still to board. Walk-ups, crowding and incidents work as in v0.1; **Alight** completes the pass.
4. A pass can be cancelled for a full credits refund before it is boarded. Long-distance routes remain information-only.

### 4.3 Report a concern (passenger → operator / owner)

1. From the live map's selected bus, a boarding pass, or an operator profile, tap **Report a concern**.
2. Pick a category — **Reckless driving**, **Rude behaviour**, **Unsafe vehicle**, **Missed my stop**, **Other** — and write 10–500 characters. The sheet says reports go to the operator and the reporter's name/number are not shared.
3. Submit → a report (`RPT-…`, status open) is created with snapshots of operator, driver, trip, bus and route where available. It appears in the operator's **Reports** and in Admin **Reports**; the reporter's device ID is never exposed to either (it is used only for rate limiting: 5 reports per device per rolling hour).
4. The operator or the platform owner resolves it with an optional note (0–300 characters); it then shows as resolved with the note and timestamp. There is no reopen in v0.2.

### 4.4 Drive a shift (driver)

1. `/driver` → driver sign-in with the 6-digit code; invalid/inactive/suspended errors are inline; a demo-codes hint is available in a collapsible section.
2. The driver sees only their assigned trip(s) — e.g. Tebogo sees Bus 101 / LP1; Kgaugelo sees Coach 501 / LC1. No trips → "No trips assigned yet — ask your operator."
3. Console: start/end/resume, manifest by boarding stop, expected alightings, board/alight, walk-ups, crowding, incident reporting. The session is validated on load; 401/403 clears the token and returns to sign-in. Sign out in the header.
4. Attempting another driver's trip is refused by the API (`403 NOT_YOUR_TRIP`), not merely hidden.

### 4.5 Run the company (operator)

1. `/operator` → company access-code sign-in (`PM-7K4Q2X` for Polokwane Metro; `LC-9T2M8V` for Limpopo Coaches). A suspended company cannot sign in.
2. Overview: KPIs, boardings by hour, route performance, fleet snapshot, active alerts, recent activity — only this company's data; no operator switcher.
3. **Drivers**: add a driver (name, years of experience, languages, short bio, optional trip assignment); the company gets a unique 6-digit code; assign/unassign a driver to a trip, rotate a driver's code, deactivate/reactivate a driver (deactivating unassigns their trips and kills their sessions).
4. **Reports**: open/resolved/all; read the report (category, message, driver, route, bus, reference), resolve with a note. Only own reports; another operator's report is 404.
5. **Alerts**: publish route or company-wide alerts and resolve them; Fleet/Routes as before.

### 4.6 Run the platform (platform owner)

1. `/admin` → owner sign-in with the code from `TH_ADMIN_CODE` (or the local `backend/data/admin-code.txt`). The owner code is never printed in the UI.
2. **Overview**: platform KPIs (operators active/total, routes, buses, active trips, passengers today, passes sold, credits redeemed, open reports, active ads, live regions), operator table, recent reports, active alerts.
3. **Operators**: onboard a company — name, tagline, type, province, area, colour, year started, demo rating, description, optional **starter network** (Polokwane Metro local or Limpopo Coaches intercity; or start from scratch). The starter network clones demo routes, stops, trips and drivers so the company appears live immediately; it never copies passes, wallets, alerts or analytics. The new company gets a generated access code. If its province is not live yet it is created but hidden until Regions makes the province live. Suspend (hides the company and its routes/buses from riders and blocks all its logins; idempotent), activate, or rotate the company access code.
4. **Regions**: 9 provinces; Limpopo live; make a province live or set it back to coming soon (with confirmation; hiding a province hides its operators from riders until switched back).
5. **Ads**: create/pause/activate/delete home-banner ads with advertiser, title, body, CTA label/link and optional schedule; clicks are counted; only active, in-schedule ads appear in the Sponsored section.
6. **Reports**: all operators' reports, filter open/resolved/all, resolve with a note.

### 4.7 Auth and session lifecycle (staff)

- Login returns an opaque token (32 random bytes, hex), stored in a `sessions` table and sent as `Authorization: Bearer <token>`; driver/operator/admin sessions last **7 days**.
- **Logout** deletes the session. Suspending an operator deletes its session and its drivers' sessions; deactivating a driver deletes their sessions; rotating an operator code deletes the operator's sessions; rotating a driver code deletes that driver's sessions. Tokens are validated on every staff API call; wrong role → 403; expired/invalid → 401 and the UI returns to sign-in.
- The browser keeps tokens in `localStorage` (`th_admin_token`, `th_operator_token`, `th_driver_token`); passenger wallets remain device-bound (`X-Device-Id`) with no login.

---

## 5. Roles, access and the auth model

| Role | How they sign in | What they see | What they can do | Guardrails / limits |
|---|---|---|---|---|
| **Passenger** | No login; anonymous device wallet + PIN | Active operators/routes/buses only (live regions); public profiles; own wallet/passes | Browse, map, buy/cancel passes, top up demo credits, set PIN, report a concern, click sponsored CTAs | Wallet tied to one device; reports rate-limited 5/device/hour; reporter identity never exposed |
| **Driver** | 6-digit driver code (per driver, rotatable) | Only trips assigned to them; their own public profile data | Manifest, board/alight, walk-ups, crowding, incidents, start/end/resume | Must be active and their operator active; `403 NOT_YOUR_TRIP` for other trips; no access to operator/admin APIs |
| **Operator** | Company access code (`PM-7K4Q2X`, `LC-9T2M8V` demo) | Only their own company's overview, fleet, routes, drivers, reports and alerts | Manage own drivers/assignments/codes, resolve own reports, publish/resolve own alerts | No switcher, no `operator_id` parameter; another company's report/alert is 404; suspended company cannot log in or be seen |
| **Platform owner (admin)** | Owner code: `TH_ADMIN_CODE` env, or generated at startup to `backend/data/admin-code.txt` (local demo) | All operators (active + suspended), all reports, all ads, all regions, platform KPIs | Onboard/suspend/activate/rotate operators, CRUD ads, toggle regions, resolve any report | Single owner code; never printed in UI; never commit a real code; no 2FA/rate limit in v0.2 |

**How roles are enforced:** the API derives the operator/driver from the bearer token — not from a query parameter or the request body. Suspended or not-live operators are filtered out of every public read and blocked from booking; driver endpoints check the trip assignment; operator reports/alerts are scoped to the token owner. The UI hides what a role cannot do, but the server is the control.

### 5.1 Staff auth risks and pilot blockers

| Risk | Why it matters | v0.2 stance / before a real launch |
|---|---|---|
| **Shared access codes** | One code per company, one code per driver. Everyone at the company shares it; there are no individual staff accounts, roles within a company or audit trail. | Accepted pilot auth. Before launch: named accounts, per-user permissions and an audit log; rotate codes after any staff departure/leak. |
| **No 2FA or login rate limiting** | A single factor — code or owner code — protects the owner console and company data; brute-force/lockout protection is not built. | Accepted for the pilot. Add rate limiting/lockout, 2FA for owner/operator accounts and alerting before real data or scale. |
| **Admin code handling** | The owner code is powerful. If `TH_ADMIN_CODE` is unset, a random code is generated at startup, written to `backend/data/admin-code.txt` and printed to stderr. | Never commit a real admin code or `admin-code.txt`; set `TH_ADMIN_CODE` in any hosted environment; restrict access to the file on the demo laptop. No owner-code rotation UI yet — changing the env/restarting is the rotation path. |
| **Demo codes are public** | Operator and driver codes are listed in the README (and optionally in a collapsible demo hint in the sign-in screens). Anyone reading the repo can sign in as the demo companies/drivers. | Demo only. **Rotate every operator and driver code before any real launch** (Admin → Operators → Rotate code; Operator → Drivers → Rotate code). Driver codes are unique 6-digit values; operator codes are generated `XX-XXXXXX`. |
| **Tokens in the browser** | Staff tokens live in `localStorage` for 7 days; an XSS bug or a shared browser would expose a session. No refresh tokens, no device management. | Pilot trade-off. HTTPS only, CSP/security headers, shorter sessions and httpOnly cookies or a BFF before real use; sign out on shared machines; revoke via suspend/deactivate/rotate. |
| **Session revocation gaps** | Suspend/deactivate/rotate delete sessions, but a logged-in browser may still hold a stale token until its next API call returns 401/403. | UI clears the token and returns to sign-in on auth errors; the API is the source of truth. |
| **No operator staff self-service** | Companies cannot onboard themselves, reset their own codes, or manage multiple users; the owner does it in `/admin`. | Deliberate for the launch pilot; the owner console is the onboarding path. |

---

## 6. Public profiles, rider reports, ads and regions

### 6.1 Public profiles — what riders see

- **Driver card** (when a bus is selected on the live map): name, years driving, languages, **demo rating**, short bio (≤160 chars). No phone number, email, home area or contact details are collected or shown.
- **Operator card**: name, tagline, "since" year, operating area, **demo rating**, link to `/operators/:operatorId`.
- **Operator profile page**: hero with brand colour, name, tagline, rating, since year, province/area, description; stats (routes, live buses, drivers); its routes; its drivers; a note that profiles, ratings and driver experience are demo data; CTAs to the live map and Report a concern. Unknown or suspended operator → friendly 404.
- **Honesty:** every rating and bio is seeded fictional demo data, not real passenger feedback. Ratings are **not** computed from reviews; they are not a safety score. "Since" years, experience and languages are fictional. Do not present a driver's profile as a verified background check.
- **No contact details:** riders cannot phone or message a driver through TransitHub; emergencies are 10111 / 10177.

### 6.2 Reports and privacy

- Categories: **Reckless driving**, **Rude behaviour**, **Unsafe vehicle**, **Missed my stop**, **Other**. Message 10–500 characters; optional pass reference; a report is attached to a trip (deriving driver/operator/bus/route), a driver, or an operator.
- A report snapshots the operator, driver, trip, bus and route names so it stays meaningful after data changes. The reporter is anonymous to operators and admins: **no device ID, name, phone or account is exposed**. The device ID is stored only for rate limiting; a missing device header is allowed in the demo.
- **Rate limit:** max 5 reports per device per rolling hour → `429 TOO_MANY_REPORTS`.
- **Resolution:** operator or owner marks it resolved with an optional note; `409 ALREADY_RESOLVED` if already resolved. Resolved reports remain visible in the Resolved filter. No reopen, no reply to the reporter.
- **Limits:** reports are user-submitted and may be false, abusive or contain personal data. There is no moderation queue beyond the owner/operator view, no automatic triage, and no SLA. Before real use: a published reports policy, moderation/abuse handling, retention period, escalation path and POPIA review; riders must be told how to reach emergency services (10111 / 10177), not to use the app for emergencies.
- **POPIA:** the report message can contain personal information if a rider types it. Operators/owner see it; keep access restricted, define retention and deletion, and do not use reports for marketing. Reporter device ID is pseudonymous data and should be disclosed in a privacy notice.

### 6.3 Sponsored ads

- Place on Home: a clearly labelled **Sponsored · Demo sponsor** section; each card shows advertiser, title, body and a CTA. External links open in a new tab with `rel="noopener noreferrer"` and count a click; in-app paths route normally.
- Only ads that are **active** and within their schedule (`starts_at`/`ends_at`) render; no active ads → the section is hidden. Admin can create, edit, pause/activate, schedule and delete ads; clicks are counted (demo, fire-and-forget).
- **v0.2 demo ads are fictional** ("Baobab Mobile", "Sunrise Bakery Polokwane"); there is no ad billing, targeting, images or performance reporting. Ads must never be disguised as operator information, route alerts or emergency notices.
- **Commercial hypothesis (to validate):** sponsored placements could be a second revenue line alongside an operator subscription; pricing, sales, disclosure rules and ad policy are not decided (§12).

### 6.4 Regions and rollout

- 9 provinces seeded in order: **Limpopo (live)**, Gauteng, Western Cape, KwaZulu-Natal, Eastern Cape, Free State, Mpumalanga, North West, Northern Cape (all coming soon). Home shows a **Where we're live** strip; the admin Regions view controls the state.
- **Visibility rule:** public reads expose only **active operators whose province is live**. A suspended operator, or one in a coming-soon province, disappears from `/api/operators`, routes, live map, alerts and new bookings; its existing active passes stay readable and refundable; its staff cannot sign in while suspended; drivers of a suspended operator cannot sign in.
- **Rollout order:** Limpopo → Gauteng → Western Cape → other provinces. Making a province live without operators shows an empty network — `Admin` warns when there are no active operators. Each new province should bring its own operators/routes (real data), support and local content; do not turn regions on just to look bigger.
- **Demo onboarding:** to show a new company immediately, onboard it into Limpopo with a starter network, or onboard into a coming-soon province and then make that province live in Regions. Starter networks clone demo routes/drivers — a demo-only shortcut that must be replaced with a real network before launch.

---

## 7. Credits, PIN and the device wallet (unchanged in v0.2)

> **Demo model only. No real money is loaded, moved, refunded or paid out.** The passenger model is unchanged from v0.1; only the network and coin amounts are Limpopo.

| Element | v0.2 behaviour | Why |
|---|---|---|
| Identity | Anonymous wallet bound to a random `device_id` (UUID) in `localStorage`; sent as `X-Device-Id`. **No login.** | Keep the rider experience frictionless; staff auth must not leak into the passenger journey. |
| Profile | The wallet **is** the rider's profile: editable display name, credits, PIN, pass history, transactions. No account, email or phone number. | "PIN can pay and links payment to a profile" — without accounts. |
| Credits | 1 credit = R1; integer credits only; shown as credits ("≈ R" alongside). LP1 15, LP2 12, LP3 16; long-distance LC1 380, LC2 220, LC3 260 (info only). | Familiar mental model — "R10 = 10 credits". |
| Welcome balance | 120 welcome credits on first contact, recorded as a `welcome` transaction. | Enough to try the demo without friction. |
| Top-up | Demo top-ups of +20 / +50 / +100 credits — no payment instrument, no charge. | Lets a tester continue; demonstrates the future interaction. |
| PIN | 4 digits; stored only as a salted PBKDF2-HMAC-SHA256 hash; never returned; required to pay; set in the pay flow or wallet. | "Your PIN protects payments on this device. It's not a login." |
| Pass | Fare × passengers (1–6), debited atomically; unique 4-digit boarding code, `TH-…` reference, status, 60-minute informational validity. The driver sees code/group/stops — no name or phone. | The code is the handshake; minimises personal data. |
| Cancellation | An `active` (not boarded) pass can be cancelled for a full credits refund; cancelled passes cannot be reused. | Fairness before boarding. |
| Paying for others | One payer, up to six passengers on one pass; the group boards and alights together. | "The driver sees two people boarding." |

**Risks unchanged from v0.1:** lost/stolen device and no recovery; low-entropy 4-digit PIN with no rate limiting/lockout or biometrics; shared-device exposure; boarding-code screenshots; refunds only before boarding; no PSP/PCI scope; free demo credits; offline/network failure; virtual-currency optics. Biometrics (fingerprint / Face ID), real top-ups, recovery and real payments remain **Phase 2** — none are in v0.2.

---

## 8. Accessibility and inclusion

Accessibility is a product requirement for older riders and people with disabilities — not polish. v0.2 keeps the v0.1 baseline and adds new surfaces (login screens, Report a concern, operator profile, driver/operator/reports views, Admin console).

**Design requirements carried into v0.2**
- **Larger text** setting keeps scaling the passenger UI; layouts are mobile-first (reference 390×844, usable from 360px) for passenger/driver; operator and owner consoles are desktop-first (1440/1280/1024) and must remain usable at 768–900 without horizontal overflow.
- **Semantic, keyboard-usable controls; labels on inputs and icon buttons; visible focus; errors announced inline** — including the new sign-in forms, report categories, message counter and admin/operator dialogs.
- **Plain English on the rider side** ("getting off at", not "alighting"); report categories are words, not icons only. Status (live/coming soon, open/resolved, active/suspended) is always words + colour, never colour alone.
- **Map list equivalents** remain: the live-map bus list and route stop timeline carry the same information as the map; the selected-bus sheet includes driver/operator cards.
- **Touch targets** ≥48px for primary actions; dark driver console; high-contrast tokens (v0.1's QA contrast fixes carried into v0.2, including the darker LP2 orange). Contrast on new surfaces is part of QA.
- **Pay for someone without a phone** stays a first-class path; **Report a concern** is reachable from the map, pass and profile, and the note explains that identity is not shared.
- **Honest labels:** demo ratings ("Demo rating"), demo sponsors ("Sponsored · Demo sponsor"), simulated buses, demo credits, fictional operators/ads/data.
- **No contact details** for drivers; emergencies 10111 / 10177 in the guide.

**What v0.2 does not do (and must not be claimed)**
- No formal WCAG 2.2 AA certification, screen-reader session (NVDA/TalkBack/VoiceOver) or real-device audit; the [QA-REPORT.md](QA-REPORT.md) records what was tested (automated + manual) and what remains untested.
- **English only.** Limpopo's everyday languages include Sepedi, Xitsonga, Tshivenda, Afrikaans and English; the app does not localise yet. Driver profile languages are demo data, not UI languages. Language priority is an open question (§12).
- No audio/voice guidance, sign-language content or passenger dark mode; no reliable step-free/boarding-assistance data per stop or vehicle; no offline data or feature-phone/USSD access.

---

## 9. Local vs long-distance, alerts, crowding and the live database

### 9.1 Local vs long-distance (Limpopo)

| | Local — Polokwane Metro (LP1, LP2, LP3) | Long-distance — Limpopo Coaches (LC1, LC2, LC3) |
|---|---|---|
| Routes | LP1 Polokwane – Seshego – Mankweng; LP2 Polokwane – Bendor – Mall of the North; LP3 Polokwane – Chuniespoort – Lebowakgomo | LC1 Polokwane – Pretoria – Johannesburg; LC2 Polokwane – Tzaneen – Giyani; LC3 Polokwane – Makhado – Musina |
| Fare (credits) | 12–16 | 220–380 |
| Frequency / schedule | Every 12–25 min; day-time service roughly 05:30–21:30 depending on route (days differ) | 3 departures daily; journey time 3–5.5 hours |
| Booking in v0.2 | **Bookable** — boarding pass for a chosen bus, any stop pair in route order | **Not bookable** — info and alerts only; "Seat reservations open in Phase 2 — buy at the counter for now." |
| Seat model | Boarding pass, **not a reserved seat**; standing allowed where the operator permits | Seat reservations/inventory are Phase 2 |
| Live view | Simulated buses on the map; next-bus ETA; crowding; driver/operator cards | Simulated coach on the map; alerts and schedule info |

**Rule:** if a route has `booking_enabled = false`, the UI offers no pay button and the API rejects bookings. Never imply long-distance seat inventory exists.

### 9.2 Alerts and crowding — honesty rules

- **Alerts are human-reported.** Operators publish company/route alerts; drivers report incidents on their trip. Types: delay, diversion, breakdown, accident, info. Breakdown, accident and diversion suspend the bus on the map; delay does not. Driver alerts expire after 2 hours; operator alerts have a configurable expiry (default 60 minutes) and can be resolved early. Alerts are attributed ("Operator update" / "Driver report").
- **Alert surfaces:** active alerts appear on the **Home alert strip**, the **relevant route page** and **`/alerts`**; the live map does not list alert messages — a selected suspended bus shows "Service paused" and a link to alerts. Suspended operators' alerts are hidden from riders.
- **Crowding is driver-reported**, not sensed: *Seats available*, *Standing only*, *Full*; "Almost full" = standing and occupancy ≥ 80%.
- **"People on board" is an estimate:** boarded pass passengers + driver-counted walk-ups − walk-up alightings, over seat capacity. Walk-ups are only as accurate as the driver's taps.
- **The map is a simulation.** Buses move on a fast demo clock (LP1 420 s, LP2 360 s, LP3 390 s; LC1 900 s, LC2 840 s, LC3 780 s per lap) and loop at the destination. Real-world schedules (frequency, operating hours, journey duration) are static demo copy, not derived from the simulation.
- **No claim of sensors, GPS/AVL, automatic passenger counting, demand forecasting, real reviews or computed on-time performance.** `on_time_percent` and the boardings-by-hour curve for "today" are seeded demo analytics; the operator/owner dashboards say demo data.

### 9.3 Live database and deployment

- **SQLite** remains the default for local development and tests (`backend/data/transithub.db`, `TH_DB_PATH`, `TH_RESET=1`).
- **PostgreSQL/Supabase is supported via `DATABASE_URL`** (verified locally 18 Dec 2026). When `DATABASE_URL` is set it wins over `TH_DB_PATH`: startup creates the schema if missing (`schema_version` in `meta`), seeds only an empty database, and the same endpoints run on Postgres. The adapter is `backend/app/db_pg.py` (`?`→`%s`, `BEGIN`, dict rows); `passes.py` takes `SELECT … FOR UPDATE` row locks on the wallet (and pass) so concurrent purchases/cancels cannot double-spend, and `pass_idempotency` is unique. Reference DDL: `backend/supabase/schema.sql`; cutover guide: `backend/supabase/README.md`. Verified against a local PostgreSQL: `tests/test_postgres.py` (6 passed, incl. concurrent double-spend + idempotent retry + restart persistence) and `scripts/qa-api-v02.py` 78/78 on a Postgres-backed server. **Not yet done:** the hosted Supabase project/cutover (needs founder credentials); SQLite stays the default. The backend uses the direct/service database connection; **database credentials must never reach the frontend**.
- **Cloud provisioning is pending founder credentials.** The SQLite deploy path (Dockerfile, render.yaml), reference schema and [DEPLOYMENT.md](DEPLOYMENT.md) are ready; there is no provisioned Supabase project or public URL yet. Do not describe the app as hosted or production-ready.
- **Google One 5 TB (Google AI Pro) is not an app database or bucket.** It is consumer storage for Gmail, Drive and Photos. Firebase Storage / Google Cloud Storage are separate Google Cloud products and require Blaze billing; Supabase is the recommended primary database (and future Storage for images/brand assets); Google Drive is for design files, marketing and backups only. [DEPLOYMENT.md](DEPLOYMENT.md) compares options, with sources and setup steps.

---

## 10. South African and Limpopo context

- **Limpopo-first:** Polokwane is the home city; routes connect the CBD with Seshego, Mankweng, Bendor, Mall of the North, Chuniespoort and Lebowakgomo, and intercity coaches link to Pretoria, Johannesburg, Tzaneen, Giyani, Makhado and Musina. Place names and coordinates are real-ish; the operators, drivers, ratings, routes, schedules and ads are fictional.
- **Credits, not cents:** 1 credit = R1; fares read like "15 credits ≈ R15". The mental model stays close to a taxi fare.
- **Taxis are the benchmark, not the enemy.** The guide acknowledges taxis are easy because you go to a rank; the app teaches the bus equivalent — route, stop, sign, fare, "get off at".
- **Cash and no-smartphone riders are real.** Walk-ups are counted by the driver; the app does not pretend they are in the app. A future cash/USSD/feature-phone plan is acknowledged.
- **Languages:** English only in v0.2, while Limpopo riders speak Sepedi, Xitsonga, Tshivenda, Afrikaans and English (and more). Driver profile languages are demo data. The founder must prioritise UI languages and decide whether localisation is a launch condition in each province.
- **Rollout reality:** each province needs operators, routes, drivers, support and local content before it goes live; the Regions toggle is a control, not a substitute for an operation. Limpopo → Gauteng → Western Cape → other provinces.
- **Operating environment:** scheduled loadshedding, variable connectivity, cash preference and trust in unfamiliar apps are real; the pilot should test them rather than assume them away.
- **Continuity:** TransitHub started on **27 April 2024** as an early C++ route-master prototype; that code is replaced in place by the 2026 rebuild in the public `Ratshili9/TransitHub` repository. The start date and repo history frame this as a long-running project reaching its Limpopo launch, not a brand-new app.

---

## 11. Commercial model (hypotheses — to validate)

Two revenue ideas are on the table; **neither is billed or decided in v0.2**.

1. **Operator subscription (from the Oct 2026 production plan):** about **R1,000 per operator per month plus R150 per active bus per month**. Still a hypothesis. Who pays: most likely the operator (B2B SaaS), because the fleet, drivers, reports, alerts and dashboard are the operator-side value. Alternative: per-trip commission. No invoicing, billing or settlement exists in v0.2.
2. **Sponsored placements (new in v0.2):** clearly labelled home-banner ads sold to local advertisers (e.g. mobile data, bakery). v0.2 renders demo ads and counts clicks, but there is no ad billing, targeting or reporting. Pricing, sales, disclosure policy and whether ads are a real revenue line are open questions.

**What must be validated first:** willingness to pay at R1,000 + R150/bus; subscription vs per-trip vs ad-funded; who owns the rider relationship; whether operators accept sponsored content in their riders' app; who bears payment fees; how cash and long-distance revenue reconcile. **Not in v0.2:** invoicing, subscriptions, ad sales/billing, settlement, revenue share, operator contracts, or any real payments.

---

## 12. Roadmap and open questions

### Phases (indicative; the founder sets timing)

| Phase | Goal | Scope (indicative) | Exit criteria (indicative) |
|---|---|---|---|
| **0 — Pilot demo (v0.1)** | Prove the loop to an operator | Johannesburg demo data; credits + PIN; simulated buses; driver console; operator dashboard | Demo runs end to end; QA sign-off (done: GO WITH CAVEATS, 0 open defects) |
| **1 — Limpopo launch (v0.2, now)** | First province + real roles + platform owner | Limpopo (Polokwane) network; passenger profile/report/ads/regions; operator & driver logins and scoping; Admin console; Postgres/Supabase path; "Sunrise Route" icon; public repo rebuilt | This repo: build + tests green; QA v0.2 report; demo walkthrough; cloud provisioning and real operator data before a public launch |
| **2 — Province expansion** | Gauteng, then Western Cape, then other provinces | Real operator/routes/drivers data per province; replace starter networks; local content/languages; support; regional fleet ops; individual staff accounts/2FA | Province live with at least one real operator, support and localisation decision |
| **3 — Real payments, reservations & billing** | Take real money and sell long-distance seats | PSP integration (card/EFT/wallet; tokenised); fingerprint/Face ID convenience unlock; PIN/account recovery; refunds policy; long-distance seat inventory and reservations; operator billing; ad billing if validated | Successful real payments/refunds; reconciled settlement; reservations live; billing live |
| **4 — Public release / scale** | Multi-province consumer launch | App-store distribution; more languages; offline/USSD and cash channels; accessibility audit/certification; support operations; scale-ready backend (PostgreSQL/PostGIS), monitoring, backups | Launch readiness review; accessibility/POPIA sign-off; support and incident processes live |

### Open questions for the founder

1. **Limpopo launch partner:** which real operator and routes open Limpopo first? When do the fictional Polokwane Metro / Limpopo Coaches demo data get replaced, and what is the real launch date?
2. **Cloud & credentials:** who provisions the Supabase/Postgres project and hosting, and who holds the owner code and database credentials? Is Supabase the chosen provider, and which hosting target (Render/Railway/Fly/VPS)?
3. **Admin code custody:** who may hold the owner code, how is it rotated and stored, and should Admin get multiple named admin accounts + 2FA before real data?
4. **Rollout criteria:** what must be true before Gauteng, then Western Cape, go live (operators, routes, support, languages, data)? Who decides and how is a province switched back?
5. **Starter networks:** when onboarding a real company, should starter-network cloning be disabled so no demo routes/drivers leak into a real operation?
6. **Pricing & credits:** what should one credit be worth, should top-ups be R10/R20/R50/R100, and should pilot fares vary by distance? Does 1 credit = R1 hold?
7. **PIN recovery & cash:** how does a rider recover credits on a new phone — phone OTP, ID verification, operator counter, or accept the loss? Will operators accept cash, and how are walk-ups reconciled?
8. **Languages:** which languages first in Limpopo (Sepedi, Xitsonga, Tshivenda, Afrikaans, English), and is localisation a launch condition?
9. **Driver profiles:** what consent, verification and data-protection rules apply before showing real drivers' names, experience, languages and ratings? Should real riders ever rate drivers, and how are ratings moderated?
10. **Reports policy:** what is the SLA for responding to rider reports, who moderates abuse/false reports, how long are reports kept, can a rider be replied to, and what is the escalation path (not emergency services)?
11. **Ads policy:** will TransitHub sell sponsored placements, at what price, with what content restrictions and disclosure? Who sells them, and is there a risk of undermining trust in a transit app?
12. **Commercial model:** operator subscription (R1,000/operator + R150/active bus per month), per-trip fee, ad-funded, or a mix? Who pays payment fees? Is there a pilot price?
13. **POPIA & data:** who is the responsible party/data controller for rider device IDs, report messages, driver profiles and ad clicks; what retention/consent/privacy notice applies before real riders use it?
14. **Accessibility standard:** is a formal WCAG 2.2 AA audit and assistive-tech testing a launch gate, and which older-rider/disability organisations should review it?
15. **Native driver app & devices:** does the pilot need an Expo/React Native driver app (offline, push, camera) and who pays for drivers' devices/data?
16. **Brand, repo & licence:** is "TransitHub" / "Buses, made easy." final? Is the public GitHub repo to remain proprietary/all-rights-reserved, or should it carry an open-source licence? Who manages the repo and the 2024 history?
17. **Success metrics:** what must v0.2/the Limpopo pilot prove — first-time riders paying unaided, driver manifest use, operator weekly use, report resolution time, ad performance, province rollout readiness? What would make the founder stop or pivot?
18. **Long-distance:** is Phase 3 seat reservation (inventory, holds, payments, refunds) still the right next big bet, or should local frequency/crowding and province expansion be proven first?

---

## 13. Glossary

| Term | Meaning |
|---|---|
| **Credits** | Demo currency, 1 credit = R1; integer only; no cash value. |
| **Pass** | A purchased boarding entitlement for one bus and one stop pair, covering 1–6 passengers; holds the 4-digit boarding code. |
| **Boarding code** | The 4-digit number the passenger shows the driver to have the pass boarded. |
| **Manifest** | The driver's per-trip list of passes to board and expected alightings by stop. |
| **Walk-up** | A passenger without the app (cash/no phone), counted by the driver as boarding/alighting. |
| **Crowding** | Driver-reported state: seats, standing or full. "Almost full" = standing and occupancy ≥ 80%. |
| **Region** | A province with a rollout state: `live` or `coming_soon`. Public content only shows active operators in live regions. |
| **Platform owner / admin** | TransitHub's owner role; signs in to `/admin` with the owner code (`TH_ADMIN_CODE` or local `admin-code.txt`). |
| **Operator access code** | The shared company sign-in code for `/operator` (demo: `PM-7K4Q2X`, `LC-9T2M8V`); rotatable from Admin. |
| **Driver code** | A unique 6-digit sign-in code for `/driver`; rotatable from the operator's Drivers view. |
| **Session / token** | Opaque bearer token (32 random bytes, hex) stored in the `sessions` table; 7-day expiry; revoked by logout/suspend/deactivate/rotate. |
| **Operator profile** | Public page `/operators/:operatorId`: company story, stats, routes and drivers. |
| **Rider report** | A concern submitted by a rider (5 categories), reference `RPT-…`; visible to the operator and platform owner; reporter identity not shared. |
| **Sponsored ad** | A home-banner ad managed by the owner in Admin, rendered as "Sponsored · Demo sponsor"; click-counted; no billing in v0.2. |
| **Starter network** | Demo-only cloning of Polokwane Metro or Limpopo Coaches routes/trips/drivers for a newly onboarded operator; replace with real data before launch. |
| **Suspended** | An operator state that hides its routes/buses/alerts from riders and blocks its logins; reversible from Admin. |
| **Live region** | A province whose status is `live`; operators in other provinces are hidden from riders. |
| **AVL** | Automatic vehicle location — real GPS tracking, not present in v0.2 (buses are simulated). |
| **Supabase / PostgreSQL** | Recommended live database path; supported via `DATABASE_URL` (adapter implemented & verified locally; hosted Supabase project pending founder credentials). SQLite is the default for the laptop demo/single-host pilot. |
