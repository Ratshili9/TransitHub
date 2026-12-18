# TransitHub API v0.2 — Limpopo Launch, Roles & Admin, Profiles, Reports, Ads

> **Status:** frozen for the v0.2 build. Extends [API.md](API.md) (v0.1). Everything in v0.1 still applies unless changed here.
> **Theme:** Limpopo-first network; platform-owner Admin console; separate operator & driver logins scoped to their company; public operator/driver profiles; rider reports; ads; regional rollout; live-database (PostgreSQL/Supabase) support.
> Demo only: fictional operators, drivers, routes, ads; simulated buses; demo credits.

## 1. Auth model (v0.2)

Three staff roles + anonymous passengers. Tokens are opaque random strings (32 bytes hex) stored in a `sessions` table, sent as `Authorization: Bearer <token>`, valid 7 days. Passenger wallet stays device-bound (`X-Device-Id`) with no login.

| Role | Login | Can do |
|---|---|---|
| **Platform owner / admin** | `POST /api/admin/login {code}` — code from env `TH_ADMIN_CODE` (or generated at startup into `backend/data/admin-code.txt` if env missing) | Admin console: platform overview, onboard/suspend/activate operators, rotate operator codes, manage ads, regions, reports |
| **Operator (bus company)** | `POST /api/operator/login {code}` — company `access_code` (e.g. `PM-7K4Q2X`) | Own dashboard only: overview, fleet, routes, drivers, reports, alerts. Suspended operators cannot log in. |
| **Driver** | `POST /api/driver/login {code}` — driver `access_code` (6 digits) | Driver console for trips assigned to them only; must be active and their operator active |
| **Passenger** | none (device wallet) | Browse, map, buy passes, report a concern |

- **Auth failures:** missing/invalid/expired token → `401 {"error":{"code":"AUTH_REQUIRED","message":"..."}}` (or `INVALID_TOKEN`); wrong role → `403 FORBIDDEN`; suspended operator → `403 OPERATOR_SUSPENDED`; inactive driver → `403 DRIVER_INACTIVE`; driver accessing a trip not assigned to them → `403 NOT_YOUR_TRIP`.
- **Login errors:** `401 INVALID_ADMIN_CODE`, `401 INVALID_OPERATOR_CODE`, `403 OPERATOR_SUSPENDED`, `401 INVALID_DRIVER_CODE`, `403 DRIVER_INACTIVE`, `403 OPERATOR_SUSPENDED`.
- **Token lifecycle:** `POST /api/auth/logout` (any bearer) deletes the session → `200 {"ok": true}`. Suspending an operator or deactivating a driver deletes their sessions immediately (operator + its drivers). Tokens expire after 7 days (expired sessions rejected and cleaned up on access/tick).
- **Admin code:** read `TH_ADMIN_CODE` env. If unset at startup, generate a random 12-char code, write `backend/data/admin-code.txt` (never committed; gitignored) and print it to stderr. Compare with `hmac.compare_digest`. `.env.example` documents `TH_ADMIN_CODE=change-me-before-going-live`.
- **Session endpoints:** `GET /api/admin/session` → `{"role":"admin","expires_at"}`; `GET /api/operator/session` → `{"role":"operator","operator": Operator}`; `GET /api/driver/session` → `{"role":"driver","driver": DriverPublic,"operator": Operator}`. (Useful for page-load auth checks; same auth errors as above.)
- **Pilot-grade note:** shared company/driver access codes (rotatable) are the pilot auth. Not production SSO. Documented as a pilot blocker; rate-limit login attempts is future work.

## 2. Changed & new data shapes

### 2.1 Operator (extended)
```ts
interface Operator {
  id: string;               // "polokwane-metro"
  name: string;             // "Polokwane Metro"
  short_name: string;
  tagline: string;          // "Your everyday Polokwane city bus"
  color: string;            // "#0E6B4F"
  kind: "local" | "long_distance" | "mixed";
  description: string;
  operating_area: string;   // "Polokwane & Capricorn"
  province: string;         // "Limpopo" — must match a regions.name
  since: number;            // 2018 (year the operator started — fictional demo data)
  rating: number;           // 4.8 — seeded demo rating (label "Demo rating" in UI)
  status: "active" | "suspended";  // public endpoints only ever expose active operators; admin sees both
}
```
`access_code` is **never** in public operator objects. Admin/operator login responses include it only where specified (`OperatorAdmin`, login response).

### 2.2 Driver public profile + LiveTrip additions
```ts
interface DriverPublic {
  id: string;               // "drv-tebogo"
  name: string;             // "Tebogo Mokoena"
  experience_years: number; // 9
  rating: number;           // 4.8 — seeded demo rating
  bio: string;              // short first-person-free bio, <=160 chars
  languages: string[];      // ["Sepedi","English"]
}
```
- **`LiveTrip` gains:** `driver: DriverPublic` and `operator: Operator` (full public operator). All existing fields stay (including `driver_name`, `operator_name`, etc.).
- **`DriverTrip`** (driver endpoint) extends `LiveTrip` + its existing fields.
- **`RouteDetail`, `RouteSummary`, `ServiceAlert`, passes** unchanged in shape; operator fields extended as above.

### 2.3 New public types
```ts
type RegionStatus = "live" | "coming_soon";
interface Region { id: string; name: string; status: RegionStatus; sort_order: number; } // e.g. {id:"limpopo",name:"Limpopo",status:"live",sort_order:1}

interface Ad {
  id: string; advertiser: string; title: string; body: string;
  cta_label: string; cta_url: string;   // external https URL or in-app path starting "/"
  placement: "home_banner";
  status: "active" | "paused";
  starts_at: string | null; ends_at: string | null;
  click_count: number;
  created_at: string; updated_at: string;
}

interface Report {
  id: string; reference: string;        // "RPT-7K4Q2X"
  category: "reckless_driving" | "rude_behaviour" | "unsafe_vehicle" | "missed_stop" | "other";
  message: string;
  status: "open" | "resolved";
  created_at: string; resolved_at: string | null; resolution_note: string | null;
  operator_id: string; operator_name: string;
  driver_id: string | null; driver_name: string | null;
  trip_id: string | null; bus_label: string | null;
  route_id: string | null; route_code: string | null; route_name: string | null;
  // Never expose the reporter's device id to operators/admins; store only internally for rate limiting.
}

interface OperatorProfile {
  operator: Operator;
  stats: { routes: number; live_buses: number; drivers: number; passengers_today: number };
  routes: RouteSummary[];
  drivers: DriverPublic[];
}
```
Category labels for UI: reckless_driving → "Reckless driving", rude_behaviour → "Rude behaviour", unsafe_vehicle → "Unsafe vehicle", missed_stop → "Missed my stop", other → "Other".

## 3. Public / passenger endpoints (changed + new)

### Changes to existing reads
All public read endpoints only expose **active operators whose province is a live region** (`operators.status='active'` AND `regions.status='live'`):
- `GET /api/operators`, `GET /api/routes`, `GET /api/routes/{id}`, `GET /api/live`, `GET /api/alerts`, `GET /api/passes/{id}` (trip may be null if hidden), `POST /api/passes/quote`, `POST /api/passes` → exclude/deny suspended operators or non-live regions.
  - `POST /api/passes` on a trip of a suspended operator/non-live region → `409 {"error":{"code":"OPERATOR_UNAVAILABLE","message":"This operator is temporarily unavailable on TransitHub."}}`.
  - `GET /api/routes/{id}` / `GET /api/operators/{id}` for hidden operators → `404` (`ROUTE_NOT_FOUND` / `OPERATOR_NOT_FOUND`).
  - Existing active passes still readable/cancellable for refunds; simulation may continue internally but hidden from `/api/live`.
- `Operator` objects everywhere include `province`, `since`, `rating`, `status`.

### New public endpoints
- **`GET /api/regions`** → `{"regions": Region[]}` ordered by `sort_order`. Used by Home coverage strip and admin.
- **`GET /api/ads?placement=home_banner`** → `{"ads": Ad[]}` — only `status="active"`, `starts_at <= now`, `ends_at is null or >= now`, ordered by created_at. (Passenger Home renders them clearly labelled **Sponsored / Demo sponsor**.)
- **`POST /api/ads/{id}/click`** → `{"ok": true}` increments `click_count` (fire-and-forget on CTA click; 404 if not found; no auth). Optional but implemented; admin shows clicks.
- **`GET /api/operators/{operator_id}`** → `OperatorProfile` (active + live region only; 404 otherwise).
- **`POST /api/reports`** (public; `X-Device-Id` header used only for rate limiting; optional) body:
  ```json
  {"category":"reckless_driving","message":"The bus ran a red light near Seshego Circle.","trip_id":"t-lp1-01","pass_reference":null}
  ```
  - `category` in the 5 values; `message` trimmed 10–500 chars; `trip_id` or `driver_id` or `operator_id` required (at least one). If `trip_id` given → derive driver/operator/trip/route/bus from it (works even for a hidden operator? yes, so a rider can report a bus they boarded; but unknown trip → `404 TARGET_NOT_FOUND`). If only `driver_id` → derive operator. If only `operator_id` → operator-level report. `pass_reference` optional (if provided must match an existing pass; else 400). Ignore client-sent operator/driver ids when `trip_id` is present (derive from trip).
  - Rate limit: max **5 reports per device per rolling hour** (when device id header present; missing header still limited by IP-less demo counter? simplest: if no header, allow but no per-device limit; tests send device id) → `429 {"error":{"code":"TOO_MANY_REPORTS",...}}`.
  - Creates report with reference `RPT-XXXXXX` (unambiguous alphabet), status `open`, snapshots operator/driver/trip names. Returns `201 {"report": Report}`.
  - Never returns reporter device id.
- `POST /api/ads/{id}/click` above.

## 4. Operator endpoints (now authenticated; scoped to the token's operator)

**All `/api/operator/*` except `POST /api/operator/login` require `Authorization: Bearer <operator token>`.** Operator is derived from the token — endpoints no longer take `operator_id`:
- `GET /api/operator/overview` — same `OperatorOverview` shape (v0.1), no `operator_id` query param. Scoped to token operator. Includes only that operator's routes/fleet/alerts. (A suspended operator can't log in.)
- `POST /api/operator/alerts` — body `{route_id?: string|null, type, title, message, expires_in_minutes?}` (no `operator_id`; route must belong to operator → 400 VALIDATION). Same response.
- `POST /api/operator/alerts/{alert_id}/resolve` — only own operator's alert (404 otherwise).
- **`GET /api/operator/drivers`** → `{"drivers": DriverAdmin[]}`:
  ```ts
  interface DriverAdmin extends DriverPublic {
    operator_id: string;
    access_code: string;     // 6 digits, unique
    status: "active" | "inactive";
    trip: { trip_id: string; bus_label: string; route_id: string; route_code: string; route_name: string } | null; // first trip assigned (or null)
    trips: { trip_id: string; bus_label: string; route_id: string; route_code: string; route_name: string }[]; // all assigned
    created_at: string;
  }
  ```
- **`POST /api/operator/drivers`** body `{name (2–60), experience_years (int 0–50), bio? (0–160), languages? (string[] 1–5, each 2–20), trip_id?: string|null}` → `201 {"driver": DriverAdmin}`. Generates unique 6-digit access code; status active; if `trip_id` given, must be operator's trip and becomes assigned driver (replacing existing driver on that trip; old driver stays active, unassigned).
- **`PATCH /api/operator/drivers/{driver_id}`** body `{name?, experience_years?, bio?, languages?, status? ("active"|"inactive")}` → `{"driver": DriverAdmin}`. Setting `inactive` **unassigns all their trips** (trip.driver_id=NULL, driver_name="Unassigned") and deletes their sessions. Scoped to operator.
- **`POST /api/operator/drivers/{driver_id}/rotate-code`** → `{"driver": DriverAdmin}` with a new unique 6-digit code (old sessions removed).
- **`POST /api/operator/trips/{trip_id}/assign-driver`** body `{"driver_id": "drv-..." | null}` (driver must be operator's, active; trip must be operator's) → `{"trip": DriverTrip, "driver": DriverAdmin | null}`. Assigning replaces the trip's driver. `null` unassigns (driver_name → "Unassigned").
- **`GET /api/operator/reports?status=open|resolved|all`** (default `all`) → `{"reports": Report[]}` for own operator, newest first. (Report shape §2.3; operator/admin never see reporter device.)
- **`POST /api/operator/reports/{report_id}/resolve`** body `{"note"?: string (0–300)}` → `{"report": Report}` — status resolved, resolved_at now, resolution_note. Only own operator. `409 ALREADY_RESOLVED` if already resolved (or allow idempotent? return 409). Reopen not needed.
- `GET /api/operator/session` (above).

## 5. Driver endpoints (now authenticated; scoped to the driver's assigned trips)

**All `/api/driver/*` except `POST /api/driver/login` require `Authorization: Bearer <driver token>`.**
- `GET /api/driver/trips` → `{"trips": DriverTrip[]}` only trips where `trips.driver_id` = token driver. (If driver has no trip: `[]`.)
- `GET /api/driver/trips/{trip_id}/manifest`, `POST start`, `POST end`, `POST resume`, `POST passes/{pass_id}/board|alight`, `POST walkups`, `POST crowding`, `POST incidents`: same shapes/behaviour as v0.1, BUT trip must be assigned to token driver → else `403 NOT_YOUR_TRIP`. Suspended-operator tokens are invalid.
- Incidents/trips manifest `trip` includes driver + operator; pass creation by passengers still only on running trips.
- `GET /api/driver/session` (above).

## 6. Admin endpoints (require admin token)

### 6.1 Login
`POST /api/admin/login` body `{"code":"..."}` → `200 {"token": "...", "role":"admin", "expires_at": "ISO"}`. Invalid → `401 INVALID_ADMIN_CODE`.

### 6.2 Overview
`GET /api/admin/overview` →
```ts
interface AdminOperatorSummary extends Operator {
  access_code: string;
  routes_count: number; buses_count: number; drivers_count: number;
  passengers_today: number; passes_sold_today: number; credits_redeemed_today: number;
  open_reports: number; active_alerts: number;
  live: boolean;   // operator active AND province region live
}
interface AdminOverview {
  generated_at: string;
  kpis: { operators_total: number; operators_active: number; routes: number; buses: number; active_trips: number;
          passengers_today: number; passes_sold_today: number; credits_redeemed_today: number;
          open_reports: number; active_alerts: number; active_ads: number; live_regions: number; };
  operators: AdminOperatorSummary[];   // all operators (active + suspended), sorted: active first then name
  regions: Region[];
  ads: Ad[];
  recent_reports: Report[];            // newest 8 across all operators
  active_alerts: ServiceAlert[];       // newest 10 across all active operators
}
```
`passengers_today` etc. = sum over all operators (seeded + live activity).

### 6.3 Operators
- `GET /api/admin/operators` → `{"operators": AdminOperatorSummary[]}`.
- `POST /api/admin/operators` body:
  ```json
  {"name":"Kalahari Coaches","tagline":"Comfort on every road","kind":"long_distance","province":"Gauteng",
   "operating_area":"Gauteng & North West","color":"#7C3AED","description":"A fictional demo operator joining through the Admin console.",
   "since":2024,"rating":4.6,"starter_network":"limpopo-coaches"}
  ```
  - `name` 2–60, `tagline` 2–80, `kind` local|long_distance, `province` must match a region name (400 VALIDATION), `operating_area` 2–60, `color` hex `#RRGGBB` (default `#0E6B4F`), `description` 10–300, `since` int 1990–current year (default current year), `rating` 0–5 (default 4.8), `starter_network`: `"polokwane-metro"` | `"limpopo-coaches"` | `null` (default null).
  - `id` = unique slug from name (lowercase, hyphens; suffix `-2` etc. on clash). `access_code` = generated like `KM-8F3Q2Z` (2 letters from name + 6 unambiguous alnum). Status active. `short_name` = name.
  - **Starter network cloning** (for fast onboarding demo): when `starter_network` is set, clone that template operator's routes (with new ids `<new-op>-r1..` and new codes: initials prefix + number, e.g. `KA1`, `KA2`…), stop sequences, and trips (new ids `<new-op>-t1..`, bus labels `Bus 201…`, registrations `DEMO 0x L`, new driver per trip cloned from template driver name/bio/experience/rating/languages with a fresh access code, running from now at progress 0, crowding seats, no walkups/passes). New operator's colour is applied to cloned route colours only where the template route colour equals the template operator colour; other route colours stay. Cloning never copies passes/wallets/alerts/analytics. If template missing → 400 VALIDATION.
  - If the new operator's province is currently `coming_soon`, they are created but hidden from passenger app until the region is switched live (admin overview shows `live: false`).
  → `201 {"operator": AdminOperatorSummary}`.
- `POST /api/admin/operators/{id}/suspend` → `{"operator": AdminOperatorSummary}`: sets status suspended, deletes operator + driver sessions. Passenger app hides operator/routes/live buses/alerts immediately; login blocked. Idempotent on already-suspended (200).
- `POST /api/admin/operators/{id}/activate` → `{"operator": AdminOperatorSummary}`: status active. Idempotent.
- `POST /api/admin/operators/{id}/rotate-code` → `{"operator": AdminOperatorSummary}` with new `access_code`; deletes operator sessions.
- 404 `OPERATOR_NOT_FOUND` for unknown ids.

### 6.4 Ads
- `GET /api/admin/ads` → `{"ads": Ad[]}` (all, newest first; includes click_count/status/schedule).
- `POST /api/admin/ads` body:
  ```json
  {"advertiser":"Baobab Mobile","title":"Data that goes the distance","body":"Grab a 5GB bundle for the ride — from R49. Demo sponsor.",
   "cta_label":"See bundles","cta_url":"https://example.com/baobab-mobile","starts_at":null,"ends_at":null}
  ```
  Validation: advertiser 2–50, title 2–60, body 5–160, cta_label 1–24, cta_url valid http(s) URL or path starting `/` (max 200); starts_at/ends_at optional ISO (if both, ends > starts). `placement` fixed `home_banner`; status `active`; click_count 0. → `201 {"ad": Ad}`.
- `PATCH /api/admin/ads/{id}` body any of `{advertiser?, title?, body?, cta_label?, cta_url?, status?: "active"|"paused", starts_at?, ends_at?}` → `{"ad": Ad}`. Validation as above.
- `DELETE /api/admin/ads/{id}` → `{"ok": true}` (hard delete; click_count gone; acceptable for pilot).
- `404 AD_NOT_FOUND`.

### 6.5 Regions
- `GET /api/admin/regions` → `{"regions": Region[]}`.
- `PATCH /api/admin/regions/{id}` body `{"status":"live"|"coming_soon"}` → `{"region": Region}`. (Making a region live without operators simply shows none; fine.) 404 `REGION_NOT_FOUND`.

### 6.6 Reports
- `GET /api/admin/reports?status=open|resolved|all` → `{"reports": Report[]}` all operators, newest first.
- `POST /api/admin/reports/{report_id}/resolve` body `{"note"?: string (0–300)}` → `{"report": Report}`. 409 ALREADY_RESOLVED if resolved.

## 7. Seed data — Limpopo launch (replaces the Johannesburg seed)

> Everything is fictional demo data. Real place names/coordinates are approximate. Two operators, 20 stops, 6 routes, 8 buses/drivers/trips.

### 7.1 Regions (all 9 provinces; order)
`limpopo` "Limpopo" **live**, `gauteng` "Gauteng" coming_soon, `western-cape` "Western Cape" coming_soon, `kwazulu-natal` "KwaZulu-Natal" coming_soon, `eastern-cape` "Eastern Cape" coming_soon, `free-state` "Free State" coming_soon, `mpumalanga` "Mpumalanga" coming_soon, `north-west` "North West" coming_soon, `northern-cape` "Northern Cape" coming_soon. (`sort_order` 1..9 in that order.)

### 7.2 Operators
| id | name | color | kind | province | operating_area | since | rating | tagline |
|---|---|---|---|---|---|---|---|---|
| `polokwane-metro` | Polokwane Metro | `#0E6B4F` | local | Limpopo | Polokwane & Capricorn | 2018 | 4.8 | Your everyday Polokwane city bus |
| `limpopo-coaches` | Limpopo Coaches | `#4B3FC2` | long_distance | Limpopo | Limpopo & Gauteng | 2014 | 4.7 | Connecting Limpopo to Gauteng and beyond |
Access codes: `polokwane-metro` → **`PM-7K4Q2X`**, `limpopo-coaches` → **`LC-9T2M8V`**. Descriptions: 1–2 friendly sentences (e.g. PM: "Polokwane's community bus company, running reliable local routes across the city and surrounding communities since 2018."; LC: "Intercity coaches linking Polokwane with Pretoria, Johannesburg and towns across Limpopo since 2014."). On-time: PM 92, LC 88.

### 7.3 Stops (id, name, area, lat, lng)
| id | name | area | lat | lng |
|---|---|---|---|---|
| polokwane-cbd | Polokwane CBD | Polokwane Central | -23.9045 | 29.4689 |
| flora-park | Flora Park | Flora Park | -23.8950 | 29.4450 |
| seshego | Seshego Circle | Seshego | -23.8360 | 29.3960 |
| mankweng-hospital | Mankweng Hospital | Mankweng | -23.8800 | 29.6850 |
| university-of-limpopo | University of Limpopo | Mankweng (Turfloop) | -23.8870 | 29.7380 |
| bendor-park | Bendor Park | Bendor | -23.8885 | 29.4665 |
| thornhill | Thornhill Estate | Thornhill | -23.8780 | 29.4870 |
| mall-of-the-north | Mall of the North | Bendor Ext 11 | -23.8672 | 29.5015 |
| savannah-mall | Savannah Mall | Polokwane South | -23.9170 | 29.4560 |
| chuniespoort | Chuniespoort | Chuniespoort | -24.2700 | 29.5100 |
| lebowakgomo | Lebowakgomo | Lebowakgomo | -24.3060 | 29.5820 |
| mokopane | Mokopane | Mokopane | -24.1940 | 29.0100 |
| bela-bela | Bela-Bela | Bela-Bela | -24.8850 | 28.2930 |
| pretoria-station | Pretoria Station | Pretoria CBD | -25.7480 | 28.1880 |
| park-station | Johannesburg Park Station | Johannesburg CBD | -26.1970 | 28.0415 |
| haenertsburg | Haenertsburg | Magoebaskloof | -23.9400 | 29.9400 |
| tzaneen | Tzaneen | Tzaneen | -23.8330 | 30.1630 |
| giyani | Giyani | Giyani | -23.3020 | 30.7180 |
| makhado | Makhado (Louis Trichardt) | Makhado | -23.0460 | 29.9040 |
| musina | Musina | Musina | -22.3480 | 29.9990 |

### 7.4 Routes
All `via` = intermediate stop names excluding origin/destination. Paths: `[lat,lng]` polyline in travel order; stops must be vertices.

| id | code | name | operator | kind | fare | freq / headway | operates / days | first–last | duration | sim | color | on_time |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lp1 | LP1 | Polokwane – Seshego – Mankweng | polokwane-metro | local | 15 | 15 / "Every 15 min" | "Mon–Sun · 05:30–21:30" / "Monday – Sunday" | 05:30–21:30 | 55 | 420 | `#0E6B4F` | 89 |
| lp2 | LP2 | Polokwane – Bendor – Mall of the North | polokwane-metro | local | 12 | 12 / "Every 12 min" | "Mon–Sun · 05:45–21:00" / "Monday – Sunday" | 05:45–21:00 | 34 | 360 | `#B45309` | 93 |
| lp3 | LP3 | Polokwane – Chuniespoort – Lebowakgomo | polokwane-metro | local | 16 | 25 / "Every 25 min" | "Mon–Fri · 05:45–19:30" / "Monday – Friday" | 05:45–19:30 | 48 | 390 | `#2F6FA8` | 94 |
| lc1 | LC1 | Polokwane – Pretoria – Johannesburg | limpopo-coaches | long_distance | 380 | null / "3 departures daily" | "Daily · 06:00, 09:00, 14:00" / "Monday – Sunday" | 06:00–14:00 | 330 | 900 | `#4B3FC2` | 88 |
| lc2 | LC2 | Polokwane – Tzaneen – Giyani | limpopo-coaches | long_distance | 220 | null / "3 departures daily" | "Daily · 06:30, 10:00, 15:30" / "Monday – Sunday" | 06:30–15:30 | 210 | 840 | `#B0463C` | 86 |
| lc3 | LC3 | Polokwane – Makhado – Musina | limpopo-coaches | long_distance | 260 | null / "3 departures daily" | "Daily · 06:15, 10:30, 15:00" / "Monday – Sunday" | 06:15–15:00 | 180 | 780 | `#0F766E` | 87 |

- Local routes: `booking_enabled=true`, `booking_note=null`. Long-distance: `booking_enabled=false`, `booking_note="Seat reservations open in Phase 2 — buy at the counter for now."`.
- **Stops:**
  - `lp1`: polokwane-cbd, flora-park, seshego, mankweng-hospital, university-of-limpopo
  - `lp2`: polokwane-cbd, bendor-park, thornhill, mall-of-the-north
  - `lp3`: polokwane-cbd, savannah-mall, chuniespoort, lebowakgomo
  - `lc1`: polokwane-cbd, mokopane, bela-bela, pretoria-station, park-station
  - `lc2`: polokwane-cbd, haenertsburg, tzaneen, giyani
  - `lc3`: polokwane-cbd, makhado, musina
- **Paths:**
  - `lp1`: polokwane-cbd → (-23.8995,29.4550) → flora-park → (-23.8800,29.4350) → (-23.8620,29.4150) → (-23.8480,29.4040) → seshego → (-23.8400,29.4400) → (-23.8420,29.4900) → (-23.8500,29.5500) → (-23.8650,29.6200) → mankweng-hospital → (-23.8840,29.7100) → university-of-limpopo
  - `lp2`: polokwane-cbd → (-23.8970,29.4670) → (-23.8920,29.4660) → bendor-park → (-23.8820,29.4770) → thornhill → (-23.8720,29.4900) → mall-of-the-north
  - `lp3`: polokwane-cbd → (-23.9100,29.4640) → savannah-mall → (-23.9400,29.4750) → (-23.9900,29.4900) → (-24.0600,29.4900) → (-24.1400,29.4850) → (-24.2100,29.4950) → chuniespoort → (-24.2920,29.5500) → lebowakgomo
  - `lc1`: polokwane-cbd → (-23.9800,29.3000) → (-24.1000,29.1200) → mokopane → (-24.4000,28.7500) → (-24.6000,28.5500) → bela-bela → (-25.1000,28.2000) → (-25.3500,28.1500) → (-25.5500,28.1600) → pretoria-station → (-25.9000,28.1200) → (-26.0500,28.0600) → park-station
  - `lc2`: polokwane-cbd → (-23.9100,29.6200) → (-23.9200,29.8000) → haenertsburg → (-23.8800,30.0500) → tzaneen → (-23.7000,30.2500) → (-23.5500,30.4500) → (-23.4000,30.6000) → giyani
  - `lc3`: polokwane-cbd → (-23.7500,29.5500) → (-23.5500,29.6500) → (-23.3500,29.7500) → (-23.2000,29.8500) → makhado → (-22.8500,29.9200) → (-22.6500,29.9500) → (-22.5000,29.9800) → musina
- **Descriptions:**
  - lp1: "A busy cross-town link from Polokwane CBD through Seshego to Mankweng and the University of Limpopo. Handy for commuters, students and market days."
  - lp2: "A quick crosstown hop from Polokwane CBD through Bendor and Thornhill to Mall of the North. Good for work, shopping and hospital visits."
  - lp3: "Links Polokwane CBD with the south-eastern communities of Chuniespoort and Lebowakgomo. A reliable option for work and school trips."
  - lc1: "Our flagship intercity coach from Polokwane to Pretoria and Johannesburg. Reserved seats, luggage space and a rest stop on the way — book at the counter for now."
  - lc2: "Travel east through the Magoebaskloof mountains to Tzaneen and on to Giyani. Booking is at the counter for now."
  - lc3: "Follow the N1 north through Makhado to Musina, gateway to the far north. Booking is at the counter for now."

### 7.5 Drivers
| id | name | operator | exp yrs | rating | languages | code | bio |
|---|---|---|---|---|---|---|---|
| drv-tebogo | Tebogo Mokoena | polokwane-metro | 9 | 4.8 | Sepedi, English | 412806 | Born in Seshego, Tebogo has driven the Seshego–Mankweng route for nine years and knows every stop by name. |
| drv-masingita | Masingita Mabasa | polokwane-metro | 6 | 4.9 | Xitsonga, English | 430917 | Masingita grew up in Mankweng and enjoys helping first-time riders find their stop. |
| drv-thoriso | Thoriso Baloyi | polokwane-metro | 11 | 4.7 | Sepedi, English | 508221 | Eleven years behind the wheel in Polokwane; Thoriso's route is a favourite with shoppers heading to Mall of the North. |
| drv-rendani | Rendani Munyai | polokwane-metro | 4 | 4.6 | Tshivenda, Sepedi, English | 527640 | Rendani is one of our newer drivers, known for a calm, steady ride through Bendor and Thornhill. |
| drv-ntsako | Ntsako Chauke | polokwane-metro | 8 | 4.8 | Xitsonga, English | 614308 | Ntsako has driven the Lebowakgomo road for eight years and never misses a Chuniespoort pickup. |
| drv-kgaugelo | Kgaugelo Mphahlele | limpopo-coaches | 14 | 4.9 | Sepedi, English, Afrikaans | 620451 | Fourteen years on the N1 between Polokwane, Pretoria and Johannesburg. Ask him about the best biltong stop. |
| drv-mpho | Mpho Ramovha | limpopo-coaches | 7 | 4.7 | Tshivenda, English | 738512 | Mpho loves the mountain route to Tzaneen and Giyani and greets every passenger by name. |
| drv-tshilidzi | Tshilidzi Mudau | limpopo-coaches | 12 | 4.8 | Tshivenda, English | 752903 | Twelve years driving the far-north route to Makhado and Musina; famous for a smooth, punctual trip. |

All drivers: `status="active"`, `operator_id` as above. Trips reference `driver_id`.

### 7.6 Trips (all 8 start running; `started_at = seed_now − progress × sim_duration_seconds`)
| trip_id | route | bus_id | bus_label | registration | driver_id | capacity | progress | crowding |
|---|---|---|---|---|---|---|---|---|
| t-lp1-01 | lp1 | bus-lp-01 | Bus 101 | BF 12 AB L | drv-tebogo | 45 | 0.05 | standing |
| t-lp1-02 | lp1 | bus-lp-02 | Bus 108 | BF 34 CD L | drv-masingita | 45 | 0.55 | seats |
| t-lp2-01 | lp2 | bus-lp-03 | Bus 205 | BJ 56 EF L | drv-thoriso | 40 | 0.20 | seats |
| t-lp2-02 | lp2 | bus-lp-04 | Bus 219 | BJ 78 GH L | drv-rendani | 40 | 0.70 | standing |
| t-lp3-01 | lp3 | bus-lp-05 | Bus 301 | BK 90 JK L | drv-ntsako | 45 | 0.40 | full |
| t-lc1-01 | lc1 | bus-lc-01 | Coach 501 | BM 21 LM L | drv-kgaugelo | 48 | 0.30 | seats |
| t-lc2-01 | lc2 | bus-lc-02 | Coach 507 | BM 43 NP L | drv-mpho | 48 | 0.65 | standing |
| t-lc3-01 | lc3 | bus-lc-03 | Coach 515 | BN 65 QR L | drv-tshilidzi | 48 | 0.45 | seats |

Walk-ups (boardings/alightings) and boarded-pass targets:
- t-lp1-01: 38/5 walkups, 3 boarded pax → onboard 36/45 (80%, standing → "Almost full")
- t-lp1-02: 12/1, 1 boarded → 12/45
- t-lp2-01: 9/2, 2 boarded → 9/40
- t-lp2-02: 26/5, 5 boarded → 26/40 (65%, standing)
- t-lp3-01: 44/2, 3 boarded → 45/45 (full)
- t-lc1-01: 20/0, 8 boarded → 28/48
- t-lc2-01: 30/0, 10 boarded → 40/48 (83%, standing)
- t-lc3-01: 15/2, 4 boarded → 17/48

### 7.7 Seed passes (seed wallets `seed-wallet-01…`; refs `TH-SEED01…`; status active/boarded; created today 20–90 min ago; valid_until = created + 60 min; realistic 4-digit codes)
| ref | trip | board → alight | pax | status | code |
|---|---|---|---|---|---|
| TH-SEED01 | t-lp1-01 | polokwane-cbd → seshego | 3 | boarded | 6042 |
| TH-SEED02 | t-lp1-01 | flora-park → mankweng-hospital | 2 | active | 5937 |
| TH-SEED03 | t-lp1-01 | seshego → university-of-limpopo | 1 | active | 4821 |
| TH-SEED04 | t-lp1-02 | polokwane-cbd → seshego | 1 | boarded | 5521 |
| TH-SEED05 | t-lp1-02 | flora-park → university-of-limpopo | 2 | active | 7310 |
| TH-SEED06 | t-lp2-01 | polokwane-cbd → mall-of-the-north | 2 | boarded | 8842 |
| TH-SEED07 | t-lp2-01 | bendor-park → mall-of-the-north | 1 | active | 2264 |
| TH-SEED08 | t-lp2-02 | polokwane-cbd → mall-of-the-north | 2 | boarded | 8103 |
| TH-SEED09 | t-lp2-02 | thornhill → mall-of-the-north | 3 | boarded | 5529 |
| TH-SEED10 | t-lp2-02 | bendor-park → mall-of-the-north | 2 | active | 3391 |
| TH-SEED11 | t-lp3-01 | polokwane-cbd → lebowakgomo | 3 | boarded | 1174 |
| TH-SEED12 | t-lp3-01 | savannah-mall → lebowakgomo | 1 | active | 6608 |
| TH-SEED13 | t-lc1-01 | polokwane-cbd → park-station | 4 | boarded | 2905 |
| TH-SEED14 | t-lc1-01 | mokopane → park-station | 4 | boarded | 7438 |
| TH-SEED15 | t-lc1-01 | bela-bela → park-station | 2 | active | 5026 |
| TH-SEED16 | t-lc1-01 | pretoria-station → park-station | 1 | active | 9184 |
| TH-SEED17 | t-lc2-01 | polokwane-cbd → giyani | 6 | boarded | 4703 |
| TH-SEED18 | t-lc2-01 | haenertsburg → giyani | 4 | boarded | 8327 |
| TH-SEED19 | t-lc2-01 | tzaneen → giyani | 2 | active | 1559 |
| TH-SEED20 | t-lc2-01 | polokwane-cbd → tzaneen | 1 | active | 6041 |
| TH-SEED21 | t-lc3-01 | polokwane-cbd → musina | 4 | boarded | 9862 |
| TH-SEED22 | t-lc3-01 | makhado → musina | 2 | active | 4118 |
(Pass totals per trip must match the boarded-pax targets in §7.6; active passes are future boardings.)

### 7.8 Seed alerts (3)
1. `alert-001`: operator `polokwane-metro`, route `lp1`, type `delay`, severity `warning`, source `operator`, title "N1 northbound delays", message "Heavy traffic near the Seshego turn-off. Bus 101 is running about 8 minutes behind schedule.", expires now+45min.
2. `alert-002`: operator `limpopo-coaches`, route `lc1`, type `info`, severity `info`, source `operator`, title "Johannesburg coach departs from Bay 3", message "Today's 09:00 Polokwane → Johannesburg service leaves from Bay 3 at Polokwane CBD. Please arrive 20 minutes early.", expires now+2h.
3. `alert-003`: operator `polokwane-metro`, route `lp3`, type `diversion`, severity `warning`, source `operator`, title "Roadworks near Chuniespoort", message "The Chuniespoort stop has moved 150 m east along the R37. Follow the yellow signs.", expires now+3h.

### 7.9 Seed ads (2, both active; clearly fictional "Demo sponsor")
1. `ad-001`: advertiser "Baobab Mobile", title "Data that goes the distance", body "Grab a 5GB data bundle for the ride — from R49. Demo sponsor.", cta_label "See bundles", cta_url "https://example.com/baobab-mobile", placement `home_banner`, status active, starts now−1 day, ends now+30 days, click_count 0.
2. `ad-002`: advertiser "Sunrise Bakery Polokwane", title "Fresh from 05:00", body "Grab a breakfast bun before your bus. Two stores on Rissik Street. Demo sponsor.", cta_label "Find a store", cta_url "https://example.com/sunrise-bakery", placement `home_banner`, status active, starts now−1 day, ends now+30 days, click_count 0.

### 7.10 Seed reports (2, to demonstrate the workflow)
1. `RPT-SEED01`: category `reckless_driving`, message "The bus pulled out of Seshego Circle without indicating and braked hard at the next stop.", trip `t-lp1-01`, driver drv-tebogo, operator polokwane-metro, status `open`, created now−35 min.
2. `RPT-SEED02`: category `rude_behaviour`, message "The driver was dismissive when I asked whether this was the right bus for Mall of the North.", trip `t-lp2-01`, driver drv-thoriso, operator polokwane-metro, status `resolved`, created now−3 h, resolved now−2 h, resolution_note "Spoke to the driver and reminded the team about customer-care standards."
(Third optional: `RPT-SEED03` for limpopo-coaches, category `missed_stop`, status open, trip t-lc1-01, created now−1 h — gives the second operator a report too.)

### 7.11 Analytics seed (as v0.1, adapted)
- `boarding_log` rows across 05–22 for `polokwane-metro` and `limpopo-coaches` so hourly chart is plausible & non-zero (Polokwane morning peak 06–08, midday dip, 16–18 rise; totals: PM ≈292 pax / 11 passes / 313 credits / 270 topups; LC ≈68 pax / 4 passes / 8340 credits / 7890 topups — seeded demo numbers; pass/topup seed rows must be consistent with overview KPIs). `on_time_percent` 92 (PM) / 88 (LC).
- Recent activity derived from seeded passes/topups/alerts.

## 8. Database / Postgres / Supabase support (additive — owned by Lead + `db-migrate`)

> **v0.2 DELIVERY NOTE (updated 18 Dec 2026):** PostgreSQL/Supabase support described in this section **is implemented** (`backend/app/db_pg.py`; `DATABASE_URL` selects Postgres, SQLite stays the default). Verified against a local PostgreSQL: `backend/tests/test_postgres.py` → **6 passed** (seed/public/auth/scoping; pass→manifest→board→report→refund; admin onboarding/suspend/rotate/ads/regions/reports; **concurrent double-spend**; **concurrent idempotent retry**; restart persistence) and `scripts/qa-api-v02.py` → **78/78** against a Postgres-backed uvicorn. **Not done:** hosted Supabase project cutover (no credentials in the build environment) — steps in `docs/DEPLOYMENT.md` §2 and `backend/supabase/README.md`. Implementation notes: `?`→`%s`, `BEGIN IMMEDIATE`→`BEGIN`, psycopg autocommit + explicit `BEGIN`/`COMMIT`, `SELECT … FOR UPDATE` wallet/pass row locks in `passes.py`, `prepare_threshold=None` for Supabase's transaction pooler, schema version in `meta.schema_version` (`TH_RESET=1` drops only TransitHub's tables).

- The backend must run on **SQLite (default, local/dev/tests)** and **PostgreSQL (Supabase) when `DATABASE_URL` is set** (e.g. `postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require` or the session-pooler 5432 URL; `postgres://` also accepted).
- Env: `DATABASE_URL` (Postgres) / `TH_DB_PATH` (SQLite) / `TH_RESET=1` / `TH_ADMIN_CODE` / `TH_CORS_ORIGINS` (optional comma list; default `*` for pilot). **If `DATABASE_URL` is set, `TH_DB_PATH` is ignored.**
- On startup: connect to Postgres, ensure schema exists (idempotent `CREATE TABLE IF NOT EXISTS` + meta schema_version), seed only when empty or `TH_RESET=1` (reset = drop/recreate tables in dependency order or `DROP SCHEMA public CASCADE; CREATE SCHEMA public;` — careful: only when explicitly set). Add `backend/supabase/schema.sql` (full DDL, RLS note: backend uses the service/direct connection; do not expose DB creds to frontend) and `scripts/db-init` / instructions.
- Connection pooling: keep it simple and safe on Supabase transaction pooler: one connection per request via psycopg (v3) `psycopg.connect(dsn, autocommit=True)` or a small pool; transaction semantics must match `write_tx` (BEGIN/COMMIT/ROLLBACK) and row-level locking used for wallet/pass deduction (e.g. `SELECT ... FOR UPDATE` where needed) so double-spend is impossible under concurrency. All v0.2 tests must pass against SQLite; add a Postgres smoke/integration test path (skippable if no `DATABASE_URL`).
- SQL dialect portability: `?` placeholders → adapt; `INSERT OR IGNORE` → `ON CONFLICT DO NOTHING`; boolean ints okay; `PRAGMA`/`sqlite_master`/`strftime` handled per-dialect; timestamps remain ISO-8601 UTC TEXT; JSON stored as TEXT.
- **Preview/live deployment** (Lead-owned `docs/DEPLOYMENT.md`): Supabase project creation, run `schema.sql`/startup seed, set env on host (Render/Railway/Fly/VPS), build frontend served by FastAPI, set `TH_ADMIN_CODE`, rotate demo codes, backups. Google AI Pro 5 TB (Google One) is consumer Drive/Gmail/Photos storage — **not** an app database/bucket; Firebase Storage/Cloud Storage is a separate Google Cloud product requiring Blaze billing. Supabase is the recommended primary DB + Storage (for future images/brand assets); keep Google Drive for design files/backups/marketing.

## 9. Frontend API client (Lead scaffold) — expected methods

`frontend/src/lib/api.ts` will expose (agents use these; do not hand-roll fetch):
- Auth/tokens: `auth.getToken(role)`, `auth.setToken(role, token)`, `auth.clearToken(role)` where role ∈ `"admin"|"operator"|"driver"`; `request()` auto-attaches the matching bearer token based on path (`/admin/*` → admin unless `/admin/login`; `/operator/*` → operator unless `/operator/login`; `/driver/*` → driver unless `/driver/login`).
- Public: `getRegions()`, `getOperators()`, `getOperatorProfile(id)`, `getAds()`, `clickAd(id)`, `createReport(body)`, existing `getRoutes`, `getRoute`, `getLive`, `getAlerts`, `getWallet`, `topup`, `setPin`, `updateWalletName`, `quote`, `createPass`, `cancelPass`, `getPass`.
- Auth: `adminLogin(code)`, `operatorLogin(code)`, `driverLogin(code)`, `logout()`, `adminSession()`, `operatorSession()`, `driverSession()`.
- Operator (no operator_id arg): `getOperatorOverview()`, `createOperatorAlert(body)`, `resolveOperatorAlert(id)`, `getOperatorDrivers()`, `createDriver(body)`, `updateDriver(id, body)`, `rotateDriverCode(id)`, `assignDriver(tripId, driverId|null)`, `getOperatorReports(status?)`, `resolveReport(id, note?)`.
- Admin: `getAdminOverview()`, `getAdminOperators()`, `createAdminOperator(body)`, `suspendOperator(id)`, `activateOperator(id)`, `rotateOperatorCode(id)`, `getAdminAds()`, `createAdminAd(body)`, `updateAdminAd(id, body)`, `deleteAdminAd(id)`, `getAdminRegions()`, `updateAdminRegion(id, status)`, `getAdminReports(status?)`, `resolveAdminReport(id, note?)`.
- Driver: existing `getDriverTrips()`, `getManifest(tripId)`, `startTrip`, `endTrip`, `resumeTrip`, `boardPass`, `alightPass`, `recordWalkup`, `setCrowding`, `reportIncident` — same names, now token-scoped.

## 10. Acceptance (v0.2 backend)
1. All v0.1 behaviour still works with the new Limpopo seed (routes/stops/trips/drivers/passes/alerts/analytics). Existing tests updated to new IDs; new v0.2 tests cover auth, scoping, admin onboarding/suspend/activate/rotate, starter-network clone, ads CRUD + public filtering + click, regions toggle, reports create/list/resolve + rate limit, operator drivers CRUD/assign/deactivate, operator & driver login/session/logout, suspended operator hidden from all public endpoints & blocked from login, driver cannot access another driver's trip, operator cannot resolve another operator's report/alert, admin code bootstrap.
2. `pytest -q` passes on SQLite (target: all green; update v0.1 tests as needed).
3. `GET /api/live`, `/api/routes`, `/api/operators` reflect Limpopo data; Jozi/Highveld IDs are gone.
4. Postgres: `DATABASE_URL` mode works — implemented & verified against a local PostgreSQL instance (`pytest tests/test_postgres.py -q` → 6 passed incl. concurrent double-spend/idempotency/persistence; `scripts/qa-api-v02.py` → 78/78 on a Postgres-backed server, 18 Dec 2026); `backend/supabase/schema.sql` matches the code. Hosted Supabase cutover pending founder credentials (see DEPLOYMENT.md §2).
5. Static frontend serving unchanged; `/admin` SPA route works.
6. Demo codes documented in README: operators `PM-7K4Q2X` / `LC-9T2M8V`; driver codes as in §7.5; admin code from `TH_ADMIN_CODE` (local default generated file).
