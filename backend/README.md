# TransitHub — backend (pilot demo v0.1)

FastAPI + stdlib `sqlite3` backend for the TransitHub pilot demo: live (simulated) buses,
routes/stops/schedules, an anonymous device wallet with demo credits and a 4-digit PIN,
boarding passes, a driver console, and operator analytics + alerts.

**Demo only:** operators, buses, schedules and passengers are fictional; bus positions are a
simulation; credits are not money. Driver and operator endpoints are open (no auth) by design
for the pilot and must not be exposed publicly.

Contract: [docs/API.md](../docs/API.md). Base URL: `/api`. Every error is
`{"error": {"code": "...", "message": "..."}}`.

## Run

```powershell
cd backend
python -m pip install -r requirements.txt   # fastapi, uvicorn, pydantic, pytest, httpx
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Serves the API at `http://127.0.0.1:8000/api` and, if `frontend/dist` exists, the built SPA
  at `/` (non-`/api` GET paths fall back to `index.html`; `/assets/*` are served as files).
  If `frontend/dist` is absent only the API is served (`/` → JSON 404). Checked at request
  time, so a frontend build made after startup is picked up without a restart.
- OpenAPI docs: `http://127.0.0.1:8000/docs`.
- First startup creates and seeds the DB automatically. No external services are used.

### Database, env vars, reset

| Env var | Meaning |
|---|---|
| `TH_DB_PATH` | SQLite file path. Default: `backend/data/transithub.db`. |
| `TH_RESET=1` | Delete + recreate + reseed the DB at startup (demo reset). |
| `TH_SCHEMA_VERSION` (internal) | Bumped when schema/seed changes; older DB files are rebuilt automatically. |

```powershell
# Fresh demo state (from backend/):
$env:TH_RESET = "1"; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# or simply delete backend/data/transithub.db* while the server is stopped.
```

The DB uses WAL mode; one connection per request; writes use `BEGIN IMMEDIATE` so wallet
debits and pass creation are atomic. A background `asyncio` task ticks every second:
it persists progress for running trips and expires alerts. Reads derive positions from
`started_at` (or `frozen_progress` when suspended) so they are correct even if the ticker is
behind. Runtime files (DB, `__pycache__`, `.pytest_cache`, `.venv`) are gitignored.

## Tests

```powershell
cd backend
python -m pytest -q          # 77 tests, fresh temp DB per test (TH_DB_PATH + TH_RESET=1)
```

`tests/conftest.py` gives every test its own seeded temp DB and a `TestClient` entered as a
context manager (required for FastAPI lifespan: seeding + ticker). Coverage follows
docs/API.md §8: public reads, wallet/welcome/top-up/PIN (hashed, never returned), quote,
purchase + atomic deduction + idempotency, insufficient credits, stop-order / long-distance
rejection, cancel + refund, pass detail, driver board/alight/walk-ups/crowding, incidents
(suspend + alert visible), start/end/resume, operator overview (both operators) + alert
create/resolve, simulator progress/frozen/loop/ETA formulas, ticker + alert expiry, SPA
fallback, and a full end-to-end demo loop.

## Module map

| File | Responsibility |
|---|---|
| `app/main.py` | FastAPI app, CORS (`*`), lifespan (init DB + ticker), error handlers, API router wiring, SPA fallback. |
| `app/core.py` | UTC/SAST time helpers (`...Z` timestamps), `ApiError`, rounding, IDs/references, validation helpers. |
| `app/db.py` | Schema DDL, `connect`, `init_db` (seed/reset/version), per-request `get_db`, `write_tx`. |
| `app/seed_data.py` | Static fictional seed data: operators, stops, routes/paths, buses, walk-ups, seeded passes, top-ups, alerts. |
| `app/seed.py` | Seeding logic: path/stop fractions, relative timestamps, walk-up/boarding-log curve, seed passes/alerts. |
| `app/sim.py` | Fast sim clock: progress, position/bearing, stop state + ETA formulas, live-trip/alert serialisers, ticker. |
| `app/catalog.py` | Read models: operators, `RouteSummary`, `RouteDetail`, live trips. |
| `app/public.py` | `GET /api/health`, `/operators`, `/routes`, `/routes/{id}`, `/live`, `/alerts`. |
| `app/schemas.py` | Pydantic request-body models (validated by hand → `400 VALIDATION`, never 422). |
| `app/wallet_logic.py` | Wallet auto-create + welcome credits, PBKDF2 PIN hashing, pass/wallet serialisation. |
| `app/wallet.py` | `GET/PATCH /api/wallet`, `POST /api/wallet/topup`, `POST /api/wallet/pin`, `GET /api/wallet/pin/status`. |
| `app/passes.py` | `POST /api/passes/quote`, `POST /api/passes`, `POST /api/passes/{id}/cancel`, `GET /api/passes/{id}`. |
| `app/driver.py` | `/api/driver/trips` (+ manifest, start, end, resume, board, alight, walkups, crowding, incidents). |
| `app/operator.py` | `GET /api/operator/overview`, `POST /api/operator/alerts`, `POST /api/operator/alerts/{id}/resolve`. |

## Implementation notes (interpretations of docs/API.md)

- **Quote & long-distance:** `POST /api/passes/quote` returns `409 ROUTE_NOT_BOOKABLE` (message =
  booking note) for long-distance trips, per §3 validation ("route booking enabled"). So a
  successful quote always has `booking_enabled: true`, `message: null`. Create behaves the same.
  Long-distance routes advertise `booking_enabled: false` on `GET /api/routes/{id}`; check that
  before quoting.
- **Alert scoping:** network-wide operator alerts (`route_id: null`) appear in `GET /api/live`,
  `GET /api/alerts` and `GET /api/alerts?operator_id=...` and in the operator overview. They are
  not attached to a specific route: route detail `alerts`, route `alert_count` and driver
  manifest alerts are strictly route-scoped (`route_id == route`, or `trip_id == trip` for the
  manifest). `GET /api/alerts?route_id=X` returns only alerts with `route_id == X`.
- **Run scoping:** each trip has a `run_id`. `start` increments it, expires `active` passes from
  the previous run and completes `boarded` ones. The driver manifest lists only the current
  run's passes with status `active | boarded | completed`; older runs' passes stay in wallet
  history but are not listed again. `end` expires active passes, completes boarded passes and
  zeroes walk-ups so `summary.onboard == 0`; the manifest then shows the run's completed passes.
- **Resume:** `POST /api/driver/trips/{trip_id}/resume` only works on `suspended` trips (else
  `409 TRIP_NOT_SUSPENDED`) and continues from the frozen progress. `start` on a suspended trip
  restarts the run from progress 0 (new `run_id`).
- **Effects of incidents:** `breakdown`, `accident` and `diversion` suspend the trip (frozen
  position) and create a `critical`/`critical`/`warning` driver alert valid for 2 hours; `delay`
  keeps the trip running and creates a `warning` alert. Incidents are accepted while running or
  suspended; `409 TRIP_NOT_RUNNING` on completed/scheduled trips. Default title: e.g.
  `"Breakdown on JM2"`.
- **Counts:** `DriverTrip.expected_boardings` is the number of active passes;
  `manifest.summary.expected_boardings` is the sum of their passengers;
  `expected_passengers`/`boarded_passengers` are passenger counts. `onboard` is always
  `max(0, boarded pass pax + walk-up boardings − walk-up alightings)` and
  `occupancy_percent = round_half_up(onboard / capacity × 100)` clamped to 0–100.
- **Crowding / nearest bus:** `RouteSummary.crowding` and `next_departure_minutes` both use the
  running trip closest to the origin, i.e. minimal `(0 − progress) mod 1` (the next bus to
  reach/return to the origin). Suspended trips are excluded from ETAs and `live_buses` but stay
  in `/api/live`, route `live_trips`, the fleet list and the map.
- **Top-ups KPI:** `topups_today_credits` sums today's `topup` transactions for the operator
  plus network-wide (device) top-ups (`operator_id IS NULL`), so real demo-device top-ups show
  up on both dashboards. `passengers_today` = today's `boarding_log` passengers (walk-up
  boardings + boarded pass passengers; includes seeded commuter rows). `passes_sold_today` /
  `credits_redeemed_today` exclude cancelled passes. `active_buses` = running only;
  `total_buses` = distinct buses of the operator; `fleet` lists every trip (all statuses).
- **Seeded analytics:** the `hourly_boardings` commuter curve (morning peak 06–08, quieter
  midday, rise 16–18) is seeded across **all** hours 05–22 (not truncated at the current hour)
  so KPIs/charts are plausible and non-zero at any demo start time. `passes_sold_today` and
  `topups_today_credits` are kept "today" even just after midnight. Filler walk-up rows are
  attributed to rotating Jozi routes so route numbers sum to the operator totals.
- **Validation limits:** driver incident `message` 3–240 chars, optional `title` 1–100;
  operator alert `title` 1–100, `message` 3–500, `expires_in_minutes` 5–480 (default 60);
  `display_name` 1–40 trimmed; top-up `amount_credits` ∈ {20, 50, 100}; `passengers` int 1–6.
  `PATCH /api/wallet` returns `{"id", "display_name"}`. `Idempotency-Key` is scoped per wallet
  and returns the original pass (HTTP 201) without charging again.
- **PIN:** 4 digits (`^\d{4}$`), stored only as PBKDF2-HMAC-SHA256 with a random 16-byte salt and
  120 000 iterations (`pin_hash`, `pin_salt`, `pin_iterations`); never returned. Changing an
  existing PIN requires `current_pin` (`400 PIN_REQUIRED` if missing, `403 INVALID_PIN` if
  wrong). Pass purchase uses `401 PIN_NOT_SET` / `401 INVALID_PIN`; `401` vs `403` follows the
  contract.
- **Seeded passes/wallets:** `seed-wallet-01..15` (device ids `seed-device-01..15`) own
  `pass-seed-01..15` / references `TH-SEED01..15`. They are never tied to a real browser device
  and cannot be cancelled or read by a device wallet.
- **Static serving:** unknown `/api/*` GETs (and `/api`) return JSON errors; all other GET paths
  serve `frontend/dist` when built, with SPA fallback to `index.html` (path traversal is
  rejected).
- All timestamps are ISO-8601 UTC with milliseconds and a `Z` suffix. "Today" analytics use the
  SAST (UTC+2) calendar day.

## Open-by-design (pilot blockers, not production)

- No login/authentication: driver and operator endpoints are open; a wallet is just an
  `X-Device-Id` header, so anyone who knows a device id can use that wallet (PIN protects
  spending but the demo has no rate limiting / lockout).
- No real payments, card data or personal data; demo credits and fictional identities only.
- Do not expose this build publicly; add auth, payments, rate limiting and audit logging before
  any real pilot.
