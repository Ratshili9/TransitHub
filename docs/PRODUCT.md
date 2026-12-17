# TransitHub — Product Brief (v0.1 Pilot Demo)

> **Status:** v0.1 pilot demo for a founder pitch to South African bus operators.
> **Owner:** Lead (product/architecture), with docs — see [TEAM.md](TEAM.md).
> **Tagline:** *Buses, made easy.*
> **Read with:** [API.md](API.md) (technical contract), [DESIGN.md](DESIGN.md) (UX brief), [README.md](../README.md) (how to run and demo).

TransitHub is a bus-transit app for South Africa. It starts with the people most likely to be put off by buses — first-time and occasional riders who reach for a taxi because a taxi rank is easy to understand — and gives them a calm, Uber-like way to see the bus, know the fare, buy a pass and know where to get off. The same trip shows up in a driver console (who is boarding, where they are getting off, how full the bus is) and an operator dashboard (buses, passengers, credits, alerts). The working title and all operator, route, bus and passenger data in v0.1 are fictional.

**This document separates decisions from hypotheses.** A *decision* is what we are building for v0.1. A *hypothesis* is a belief we are testing with the demo and the operator pilot; it is not a promise. Where the founder has not decided, the open question is listed in §11.

---

## 1. The problem

- **For riders:** buses are legible to people who already use them. For everyone else, the questions pile up — which route, where do I get on, what does it cost, when does it run, how often, how do I know I'm on the right bus, where do I get off? Taxis feel easier because the rank and the route are visible and familiar. A first-time rider has no easy way to build that confidence.
- **For drivers:** drivers are the only source of truth about who is getting on and off, and where. Today that lives in someone's head, not in a system the rider can see.
- **For operators:** operators have schedules and buses, but little real-time visibility of demand, crowding, delays and incidents, and no direct channel to tell passengers what is happening.

The founder's brief: an Uber-like live map (see real-time buses, routes and all stops), a no-login passenger experience with credits instead of money and a PIN that pays and links payment to a profile, fares and schedules that a first-timer can understand, and a way to pay for someone without a smartphone so the driver sees two people boarding.

## 2. What v0.1 is — and what it is not

**v0.1 is a pilot demo** — an installable, mobile-first web app (PWA) and a FastAPI backend, runnable on one laptop with no external services. It is built to show the product end to end to a bus operator, not to carry real passengers.

| v0.1 includes | v0.1 explicitly excludes |
|---|---|
| Passenger web app: home, route browse/search, route detail, live map, how-to-ride guide, alerts, wallet, buy pass, boarding pass, profile | Logins, accounts, passwords, social sign-in |
| Credits wallet bound to the device, 4-digit PIN, demo top-ups, cancel-and-refund before boarding | Real money, card/EFT/wallet payments, PSP integration, payouts to operators |
| Pay for yourself + up to 5 friends (1–6 passengers on one pass) | Seat selection, reserved seats, seat inventory |
| Driver console: trip start/end, boarding manifest by stop, alight, walk-up/cash counts, crowding, incidents | Real GPS/AVL hardware, automatic passenger counters, real driver identity or shifts |
| Operator dashboard: KPIs, fleet, routes, alerts (create/resolve), recent activity; two operators | Operator billing/subscriptions, multi-user roles, staff permissions |
| Local routes bookable with a boarding pass; long-distance routes shown for information only | Long-distance bookings and reservations (Phase 2) |
| Service alerts from operators and drivers; crowding reported by the driver | Timetable integration, live traffic, arrival prediction beyond the demo simulation |
| Two fictional operators, five fictional routes, seven simulated buses | Real operators, real schedules, real fares |
| English only; larger-text setting; keyboard/screen-reader-minded markup; map list equivalents | Full language localisation (isiZulu, Sesotho, Afrikaans are planned), certified WCAG audit |
| Mobile-first passenger UI; dark, one-thumb driver console; desktop operator dashboard | Native iOS/Android apps (native driver app is a pilot-phase item) |

**Decisions fixed for v0.1** (from the founder's brief): no login; no real payments; credits + PIN; prioritise UI and backend; start small and avoid overreach; passengers first, then drivers and operators.

**Out of scope by decision, not neglect:** USSD/feature-phone access, offline ticketing, cash top-ups, merchant/operator settlement, and any use of real personal data.

## 3. Users and jobs-to-be-done

### 3.1 Passenger — the first-time or occasional rider (primary)

- **Context:** uses taxis because they are easy; unsure about routes, fares, operating hours, frequency, where to get on and off, and whether the bus is the right one. May be older, may have low data, may be paying for a friend or relative who has no smartphone.
- **Job to be done:** *"Help me get from where I am to where I'm going by bus, without making me feel stupid, and let me pay for myself and the people with me in one go."*
- **v0.1 gives them:** a plain-English home screen; searchable route list and route detail (fare in credits, frequency, hours, journey time, stop-by-stop timeline, next bus ETA); a live map with a list equivalent; a guide that walks a first-timer through riding; a boarding pass with a 4-digit code to show the driver; wallet with balance and pass history; the ability to add friends without the app and tell the driver where they are getting off.
- **Not yet:** accounts across devices, saved favourite routes, real-time seat guarantees, turn-by-turn navigation to the stop, voice, local languages, offline use, native app.

### 3.2 Passenger — friend / group payer

- **Job:** *"I'm paying for my gogo / my friend / my child who doesn't have the app — the driver must know two of us are getting on and where we're getting off."*
- **v0.1 gives them:** a 1–6 passenger stepper on the pay screen with "Me" and "Friends without the app"; one pass covering the group; the driver's manifest shows the group size and alighting stop; the driver boards the group as one pass and counts walk-ups separately.
- **Not yet:** separate tickets per person, transferable passes, group splits or reimbursements.

### 3.3 Driver

- **Context:** driving a busy route through Johannesburg; needs one-thumb controls, high contrast, no typing, and no personal data about passengers.
- **Job:** *"Show me who is getting on at my next stops, where they're getting off, and let me record walk-ups, how full the bus is and incidents without slowing me down."*
- **v0.1 gives them:** dark mobile console; list of trips; start/end trip; manifest grouped by boarding stop with group size, destination, reference and 4-digit boarding code; board/alight buttons; expected alightings by stop; walk-up boardings/alightings; crowding setting (seats / standing / full); report delay, breakdown, accident or diversion (breakdown, accident and diversion suspend the trip and alert passengers; delay keeps the bus moving); resume a suspended trip.
- **Not yet:** driver login, shift/roster management, turn-by-turn driving directions, offline mode, push notifications, in-app chat with the operator.

### 3.4 Operator / dispatcher

- **Context:** runs the fleet from a desktop; wants a pulse on today's operation and a fast way to tell passengers about disruptions.
- **Job:** *"Show me how the network is doing today, which buses are where, and let me publish an alert that passengers will actually see."*
- **v0.1 gives them:** desktop dashboard with operator switcher (Jozi Metro / Highveld Coaches); KPIs (active buses, passengers today, passes sold, credits redeemed, active alerts, on-time %); boardings by hour; route performance; fleet snapshot; alerts list with resolve; compose alert (route or network-wide, type, title, message, expiry); recent activity. Fleet, Routes and Alerts views.
- **Not yet:** real staff accounts/roles, financial settlement or reporting, historical analytics beyond seeded "today", export, bus/route/driver management, multi-operator tenancy.

### 3.5 Future users (acknowledged, not built)

- **Riders without smartphones or data.** In v0.1 they are counted by the driver as walk-ups (the driver's best estimate of cash / no-phone passengers). A cash/feature-phone path is a roadmap item, not a v0.1 feature.
- **Operators' finance/admin staff** — billing and reconciliation in a later phase.
- **Agencies / cities** — no interface or reporting commitment in v0.1.

## 4. Core journeys (v0.1)

### 4.1 Discover and plan (passenger)

1. Open the app at `/` — no sign-up. "Where are you going?" leads to the route finder; "Buses near you" shows live routes with next-bus ETA, fare and crowding; a "New to buses?" card leads to the how-to-ride guide.
2. Browse/filter routes (All / Local / Long-distance; by operator or search), then open a route for fare, frequency, operating hours, journey time, stop timeline with per-stop ETA, the route map and any service alerts. Long-distance routes show a "seat reservations open in Phase 2" note instead of a buy button.
3. Check the live map (`/map`) for moving buses, routes, stops and a list of live buses; select a bus to see its next stop and crowding; jump to its route or buy a pass for it.
4. Read the guide (`/guide`) if unsure how buses work — finding the stop, checking the destination sign, boarding, asking to get off, paying for someone without a phone, what happens when the bus is full.

### 4.2 Buy a pass (passenger)

1. From a local route (or a selected bus), choose **where to get on** and **where to get off** (a later stop), then **who's riding**: 1–6 passengers, including friends without the app.
2. Pick the bus (defaults to the soonest live bus at the boarding stop) and see the total in credits: fare × passengers.
3. Pay from the device wallet with the 4-digit PIN. A first-time payer sets a PIN in the same step; a top-up (+20 / +50 / +100 demo credits) is available on the wallet page if the balance is short.
4. On success the wallet is debited atomically and a **boarding pass** is created with a reference (`TH-…`), a 4-digit boarding code, stop names, bus and passenger count. Any pass that has not yet been boarded can be cancelled for a full refund in credits.
5. A local pass is a **boarding pass for the chosen bus, not a reserved seat**. If the bus is full, standing is allowed where the operator permits it.

### 4.3 Board and alight (driver + passenger)

1. The driver opens `/driver` and the trip console. The manifest lists, per boarding stop, each active pass with group size, destination, reference and boarding code.
2. When the passenger shows the code, the driver taps **Board**. The pass moves to *boarded*; the expected alighting list (e.g. "2 getting off at Park Station") tells the driver and the waiting passengers where people are getting off.
3. The driver can also count **walk-ups** (cash / no-phone passengers) boarding and alighting, and set crowding: *Seats available*, *Standing only* or *Full*. The app turns that into "Almost full" when standing and occupancy is at or above 80%.
4. When the passenger gets off, the driver taps **Alight**. Passes still active when the trip ends expire; boarded passes complete.

### 4.4 Handle disruption (driver → operator → passenger)

- A driver can report a **delay** (bus keeps moving), or a **breakdown / accident / diversion** (alert created, bus suspends on the map, passengers see it in the app). The driver can resume a suspended trip.
- An operator can publish a **network-wide or route-specific alert** (info, delay, diversion, breakdown, accident), set its expiry and resolve it early.
- Passengers see active alerts on **Home**, on the **relevant route page** and on the **alerts page** (`/alerts`); the app polls `/api/live` every ~2 seconds. The **live map does not list alert messages** — when a suspended bus is selected it shows a "Service paused" note and a link to service alerts.

### 4.5 Operate the service (operator)

1. Open `/operator`, pick the operator (Jozi Metro or Highveld Coaches).
2. Read the day: active buses, passengers today, passes sold, credits redeemed, on-time %, boardings by hour, route performance, fleet status, active alerts, recent activity.
3. Go to Fleet for individual buses, Routes for performance, Alerts to compose or resolve a message. Everything refreshes while the dashboard is open.

## 5. Credits, PIN and the device wallet

> **Demo model only. No real money is loaded, moved, refunded or paid out.** Design it as a credible product shape, label it honestly, and do not describe it as a payment system.

| Element | v0.1 behaviour | Why |
|---|---|---|
| Identity | Anonymous wallet bound to a random `device_id` (UUID) generated by the browser and kept in `localStorage`; sent as `X-Device-Id`. **No login.** | The founder's explicit cut: test the experience without building auth. |
| Profile | The wallet **is** the rider's profile: editable display name, credits balance, PIN, pass history and transactions. No account, email or phone number. | "PIN can pay and links payment to a profile" — without building accounts. |
| Credits | 1 credit = R1; integer credits only; shown as credits with "≈ R" alongside. | Simple, familiar mental model — "R10 = 10 credits". |
| Welcome balance | 120 welcome credits on first contact, recorded as a `welcome` transaction. | Enough to try the demo without friction; clearly demo money. |
| Top-up | Demo top-ups of +20 / +50 / +100 credits — no payment instrument, no charge. | Lets a tester continue the demo; demonstrates the future top-up interaction. |
| PIN | 4 digits; stored only as a salted PBKDF2-HMAC-SHA256 hash; never returned; required to pay; can be set in the pay flow or wallet. | "Your PIN protects payments on this device. It's not a login." |
| Pass | Fare × passengers (1–6) debited atomically; pass holds a unique 4-digit **boarding code**, a `TH-…` reference, status, and a 60-minute informational validity. The driver sees the code — not the passenger's name or phone. | The code is the handshake between rider and driver; minimises personal data. |
| Cancellation | An `active` (not yet boarded) pass can be cancelled for a full credits refund; cancelled passes cannot be reused. | Fairness before boarding; the rider changed their mind. |
| Paying for others | One payer, up to six passengers on one pass; the group boards and alights together at the selected stops. | "The driver sees two people boarding." |

**Later (Phase 2), not in v0.1:** device biometrics (fingerprint / Face ID) as a convenient way to unlock or confirm a payment, with the PIN as fallback — still not a login; real top-ups funded through a payment provider; and a recovery path to a new device. Real payments, biometrics, refunds and recovery belong together in Phase 2 because each depends on the others.

### 5.1 Risks and what is deliberately not solved yet

| Risk | Why it matters | v0.1 stance / Phase 2 requirement |
|---|---|---|
| **Lost/stolen device, no recovery** | No login means no way to recover a wallet, balance or PIN on a new phone; clearing browser data loses the wallet. | Accepted for the demo. Phase 2 needs a recovery path (verified phone/ID or account linking) without making login mandatory for casual riders. |
| **PIN security** | A 4-digit PIN is low entropy; there is no rate limiting, lockout, secure element or biometric in v0.1. | Demo only. Phase 2: attempt limits/lockout, optional fingerprint/Face ID on device, server-side abuse controls, and never treat the PIN as identity. |
| **Shared/borrowed device** | Anyone holding the device can spend credits; the boarding code can be screenshotted or shared. | Accept for the demo; note "one wallet per device". Phase 2: device binding, revocation, and visual/rotating codes or QR for boarding. |
| **Refunds and disputes** | Only pre-boarding cancellation is modelled; no partial refunds, no-shows, service-failure refunds or operator settlement. | Out of scope in v0.1. Phase 2 defines a refund policy and operator reconciliation. |
| **Real payments / PCI** | Taking card or EFT data would pull cardholder data into scope. | Not built. Phase 2 integrates a PSP (hosted fields/tokenisation) so card data never touches TransitHub; decide wallet top-ups, payouts to operators and fees with the founder and provider. |
| **POPIA / privacy** | Real riders' data (identity, trip patterns, location) is personal information; staff consoles are unauthenticated in v0.1, and driver/operator endpoints are deliberately open. | v0.1 holds only a random device ID, optional display name, credits and pass records, with fictional data; no location permissions and no names on the driver manifest. Before any real passenger: auth for staff, a POPIA compliance review, retention and consent wording, operator data-processing terms, and a breach/support process. |
| **Fraud / free credits** | Demo top-ups create credits from nothing, and endpoint auth is absent. | Fine for a closed demo; never expose to the public. Phase 2 ties credits to paid top-ups and real operator settlement. |
| **Offline / network failure** | Wallet and pass checks need the server; a rider may lose signal at the stop. | Out of scope in v0.1. Explore offline pass display/caching and driver-side fallback in the pilot phase. |
| **Virtual currency optics** | Credits could look like a stored-value or e-money product, or be redeemed for cash. | Keep "demo credits, no cash value, no refunds to money" explicit; legal review before launch. |

**Not a decision yet:** whether the eventual model is closed-loop prepaid credits, direct payment per trip, or a hybrid, and who bears payment fees. See §11.

## 6. Accessibility and inclusion

Accessibility is a product requirement for older riders and people with disabilities — not a polish item. The brief is explicit: buses already feel confusing; the app must not add barriers.

**What v0.1 does**
- **Larger text** setting (Profile) that scales the whole UI via `rem` and an 18.5px root, persisted on the device.
- **Plain, short English** on the passenger side: "getting off at", not "alighting"; "Buy a pass", not "checkout". Errors say what happened and what to do next.
- **Semantic, keyboard-usable controls**: real buttons/inputs, visible focus, labels on icon buttons, live regions for status changes; `aria` labels on interactive map and stepper controls; dialogs/sheets close on Escape.
- **Touch targets** of at least 48px for primary actions; one-thumb driver controls; responsive down to a 360px-wide screen.
- **Map list equivalents**: every map view carries a structured list of the same buses/routes/stops (live map bus list, route stop timeline) so information is never map-only.
- **High contrast** warm-paper palette with dark text; the driver console is dark with large, high-contrast controls.
- **Pay for someone without a phone** is a first-class path on the pay screen, and the driver manifest shows group size and destination without exposing personal details.
- **"How to ride a bus"** guide covers finding the stop, checking the destination sign, boarding, asking to get off, what to do if the bus is full, and safety (real SA emergency numbers 10111 / 10177).
- **Incident alerts** are text (title + message), not colour-only; severity and type are labelled with icons and words; crowding labels are words ("Seats available", "Almost full", "Full"), not just colour.
- **Honest labelling**: simulated buses and demo payments are stated in the interface.

**QA snapshot (17 December 2026, revised 19:50 after retest).** Independent QA's verdict on the v0.1 build is **GO WITH CAVEATS**: the passenger → driver → operator loop worked end to end; **98 of 98** browser/API checks pass with **no open defects**, and 77 backend tests passed. The one accessibility finding (QA-01) was token-level text contrast (muted helper text, amber/red pills, white on the JM2 orange badge); it was fixed in the final build and independently re-tested by QA at **0 below WCAG AA across 614 sampled text elements** (419 core states + 195 add-on; the Lead's run: 426/0). That is an automated + manual baseline from one QA pass, not a formal audit — see the caveats below and [QA-REPORT.md](QA-REPORT.md).

**What v0.1 does not do (and must not be claimed)**
- No formal WCAG 2.2 AA audit or screen-reader certification was completed for the demo — the QA contrast fix and keyboard/accessible-name checks are a baseline, not certification; treat assistive-tech testing (NVDA/TalkBack/VoiceOver) and real-device testing as a pilot gate.
- English only; isiZulu, Sesotho and Afrikaans are planned (Profile notes they are coming).
- No audio/voice guidance, no sign-language content, no high-contrast/dark theme for passengers, no reduced-motion audit beyond sensible defaults.
- No reliable step-free/boarding-assistance data per stop or vehicle; the guide only tells riders to ask the driver for assistance.
- No offline mode and no feature-phone/USSD access.

## 7. Local vs long-distance rules

| | Local (Jozi Metro: JM1, JM2, JM3) | Long-distance (Highveld Coaches: HC1, HC2) |
|---|---|---|
| Example routes | Soweto – CBD (JM1), Alexandra – Sandton – CBD (JM2), Roodepoort – CBD (JM3) | Johannesburg – Durban (HC1), Johannesburg – Polokwane (HC2) |
| Fare (credits) | 12–15 | 320–450 |
| Frequency / schedule | Every 12–20 min; day-time service, roughly 05:15–22:30 depending on the route (days differ — see each route) | 3 departures daily; journey time approx. 5–6.25 hours |
| Booking in v0.1 | **Bookable** — buy a boarding pass for a chosen bus, any stop pair in route order | **Not bookable** — browsing and info only; note says seat reservations open in Phase 2 and tickets are bought at the counter for now |
| Seat model | Boarding pass, **not a reserved seat**; standing allowed where the operator permits | Seat reservations / inventory are Phase 2 |
| Live view | Simulated buses on the map; next-bus ETA; crowding | Simulated coach on the map; alerts and schedule info |
| Onboarding / guide | Plain-language local-route guidance | Same guide; explains that booking is not yet in the app |

**Rule of thumb for the demo:** if a route has `booking_enabled = false`, the UI must not offer a pay button or reach checkout; the API rejects such bookings. Never imply long-distance seat inventory exists.

## 8. Service alerts and crowding — honesty rules

The product's credibility depends on not pretending to know more than we do.

- **Alerts are human-reported.** Operators publish network or route alerts; drivers report incidents on their trip. Alert types: delay, diversion, breakdown, accident, info. Breakdown, accident and diversion suspend the bus on the map; delay does not. Driver alerts expire after 2 hours; operator alerts have a configurable expiry (default 60 minutes) and can be resolved early. Alerts are clearly attributed ("Operator update" / "Driver report").
- **Alert surfaces.** Active alerts appear on the **Home alert strip**, the **relevant route page** (route-scoped alerts) and the **alerts page** (`/alerts`); network-wide alerts are not tied to one route. The **live map does not list alerts** — a selected suspended bus shows "Service paused" and a link to service alerts. Do not claim alerts appear on the map.
- **Crowding is driver-reported**, not sensed. The driver chooses *Seats available*, *Standing only* or *Full*. "Almost full" is a presentation rule: standing and occupancy ≥ 80%.
- **"People on board" is an estimate, not a measurement.** `onboard` = boarded pass passengers + walk-up boardings − walk-up alightings; occupancy is that estimate over seat capacity. Walk-ups are counted by the driver, so they are only as accurate as the driver's taps.
- **The map is a simulation.** Buses move on a fast demo clock (local routes 360–480 s per lap; long-distance 900 s); they loop at the destination so the map always has motion. Real-world times (frequency, operating hours, journey duration) are static schedule copy, not derived from the simulation. Every bus-position view is labelled "Demo: buses are simulated".
- **No claim of sensors, GPS/AVL, automatic passenger counting, demand forecasting or on-time computation.** `on_time_percent` and the hourly boardings curve for "today" are seeded demo analytics; the operator dashboard says demo data.
- **What would make these honest in a pilot:** real GPS or driver-phone telemetry, driver-entered counts with an audit trail, explicit "estimated" labels in rider-facing copy, and reconciled operator data. Until then, label the estimates in the UI and in every pitch.

## 9. South African context

- **Credits, not cents:** 1 credit = R1; fares read as "15 credits ≈ R15". This keeps the mental model close to the taxi fare a rider already knows while testing a cashless wallet.
- **Taxis are the benchmark, not the enemy.** The guide acknowledges that taxis are easy because you go to a rank; the app teaches the bus equivalent — route, stop, sign, fare, "get off at".
- **Cash and no-smartphone riders are real.** The MVP counts walk-ups in the driver console; it does not pretend they are in the app. A future cash/USSD/feature-phone plan is explicitly acknowledged.
- **Data and devices:** the app is a light web app/PWA rather than a heavy native download; no location permission or account is required. Offline and data-cost design are pilot concerns.
- **Language:** English only in v0.1. isiZulu, Sesotho and Afrikaans are the named next candidates; the founder must confirm priority and whether translations are a pilot gate.
- **Operating environment:** scheduled loadshedding, variable connectivity, cash preference and trust in unfamiliar apps are real; the pilot should test them rather than assume them away.
- **Fictional data:** operators, routes, buses, drivers, passengers, registrations, fares and schedules in v0.1 are invented for the demo using Johannesburg/SA place names and coordinates. No claim of official schedules, routes or partnerships.

## 10. Commercial model (hypothesis — to validate)

The older production plan (Oct 2026) proposed an **operator subscription**: about **R1,000 per operator per month plus R150 per active bus per month**. That remains a **hypothesis**, not a decision, and no billing exists in v0.1.

- **Who pays:** most likely the operator (B2B SaaS), because the dashboard and driver tooling are the operator-side value. A per-trip passenger fee or commission is an alternative to test; the founder has not chosen.
- **What the operator gets for it:** a passenger channel that fills seats and reduces "where do I get off?" friction, a driver manifest, crowding visibility, incident/alert broadcasting, and today's operational dashboard.
- **Why it could work:** low per-bus price relative to a single additional fare-paying rider per day; operators already spend on scheduling and customer communication.
- **What must be validated first:** willingness to pay at R1,000 + R150/bus; whether operators want a monthly subscription vs per-trip commission; who owns passenger support; how long-distance and cash revenue reconcile; whether the operator or TransitHub holds the customer relationship.
- **Not in v0.1:** invoicing, billing, settlement, revenue share, subscription management, operator onboarding contracts, or any real payments. Prior-plan items such as cash + QR payments and long-distance seat inventory are later phases.

## 11. Roadmap and open questions

### Phases (indicative; the founder sets timing)

**Phase 0 is this repo.** Phases 1–2 together make up the operator pilot: Phase 1 proves the operation with one real operator, a native driver app and real tracking; Phase 2 adds real payments, operator billing and long-distance seat reservations. Phase 3 is public release.

| Phase | Goal | Scope (indicative) | Exit criteria (indicative) |
|---|---|---|---|
| **0 — Pilot demo (now, v0.1)** | Prove the story end to end to an operator | This repo: PWA + FastAPI + SQLite; credits + PIN; simulated buses; two fictional operators; driver console; operator dashboard; accessibility basics; guide | Demo script runs cleanly; build + tests pass; feedback captured from founder/testers |
| **1 — Operator pilot** | One real operator, one city, real riders in a controlled pilot | Real routes/fares/stop data; staff auth/roles; native driver app (Expo/React Native, offline-tolerant) or hardened PWA; real bus tracking (AVL or driver-phone telemetry); pilot support; POPIA groundwork; pilot policy for cash/manual fares until payments go live | Pilot with real buses; measurable rider and driver usage; incidents handled; data-protection review passed |
| **2 — Real payments & seat reservations** | Take real money, sell long-distance seats and bill the operator | PSP integration (card/EFT/wallet; tokenised, PCI scope minimised); fingerprint/Face ID convenience unlock; PIN/account recovery; refunds/policy; operator billing (test the R1,000 + R150/bus hypothesis); long-distance seat inventory and reservations; cash/walk-up reconciliation | Successful real payments and refunds; reconciled operator settlement; reservations live for at least one intercity route |
| **3 — Public release** | Multi-operator, multi-city consumer launch | App-store distribution; more languages; offline/USSD and cash channels; accessibility audit/certification; support operations; scale-ready backend (PostgreSQL/PostGIS) | Launch readiness review; accessibility and POPIA sign-off; support and incident processes live |

### Open questions for the founder

1. **Pricing and credits:** what should one credit be worth, and should top-ups be R10/R20/R50/R100? v0.1 charges a flat route fare for any stop pair (e.g. 15 credits on JM1) — should pilot fares vary by distance? Does 1 credit = R1 hold after the pilot?
2. **First operator and city:** which operator and city/route should the pilot start with? Is Jozi Metro's Soweto–CBD corridor the right first story, and which long-distance route matters most?
3. **PIN recovery:** when a rider loses or changes their phone, how do they get their credits back — phone OTP, ID verification, operator counter, or accept the loss in the pilot?
4. **Cash policy:** will operators accept cash on the bus during the pilot, and how do walk-ups get counted and reconciled? Is cash/feature-phone access a pilot requirement or a later phase?
5. **Language priorities:** which languages first (isiZulu, Sesotho, Afrikaans, other), and is localisation required before the operator pilot?
6. **POPIA and payment provider:** who is the responsible party/data controller, what consent and retention rules apply, and which PSP/bank partner should we evaluate for Phase 2?
7. **Commercial model:** does the operator pay R1,000/operator + R150/active bus per month, a per-trip fee, or something else? Who pays payment fees? Is there a pilot price?
8. **Accessibility standard:** is a formal WCAG 2.2 AA audit (and assistive-tech testing) a pilot gate? Which disability organisations or older-rider groups should review it?
9. **Native driver app:** is a native Expo/React Native driver app required for the pilot (offline, camera/QR scanning, push), or does the dark PWA suffice to start?
10. **Brand and naming:** is "TransitHub" the launch name, and is "Buses, made easy." the tagline? Which operators have agreed to be named publicly?
11. **Success metrics:** what must the pilot prove — e.g. first-time riders complete a purchase unaided, driver manifest use, fewer missed-stop queries, alert reach, operator dashboard weekly use? What would make the founder stop or pivot?
12. **Long-distance:** is Phase 2 seat reservation (inventory, holds, payments, refunds) the right next big bet, or should local frequency/crowding be proven first?

---

## 12. Glossary

| Term | Meaning |
|---|---|
| **Credits** | Demo currency, 1 credit = R1; integer only; no cash value. |
| **Pass** | A purchased boarding entitlement for one bus and one stop pair, covering 1–6 passengers; holds the 4-digit boarding code. |
| **Boarding code** | The 4-digit number the passenger shows the driver to have the pass boarded. |
| **Manifest** | The driver's per-trip list of passes to board and expected alightings by stop. |
| **Walk-up** | A passenger without the app (cash/no phone), counted by the driver as boarding/alighting. |
| **Crowding** | Driver-reported state: seats, standing or full. "Almost full" = standing and occupancy ≥ 80%. |
| **Local / long-distance** | City bus (bookable boarding pass) vs intercity coach (info only in v0.1; reservations Phase 2). |
| **AVL** | Automatic vehicle location — real GPS tracking, not present in v0.1 (buses are simulated). |
