# TransitHub v0.2 — Live Database & Deployment Guide

> **TL;DR (17 Dec 2026)** — The v0.2 pilot runs on **SQLite** and is ready to deploy as a **single HTTPS host** today: one FastAPI process serves the PWA + API, with the SQLite file on a persistent disk. A `Dockerfile` + `render.yaml` are included; budget ~30 minutes for a first deploy. **Nothing is publicly hosted yet** — no hosting account or cloud credentials exist in the build environment, so the live URL step is yours (or send me the host + Supabase credentials and I'll finish it).
>
> **Live database:** **Supabase (PostgreSQL)** is the recommended next step and the right long-term home for TransitHub's data + file buckets. The reference schema (`backend/supabase/schema.sql`, 18 tables) and migration plan (`backend/supabase/README.md`) are ready, but the `DATABASE_URL` adapter is **not wired into the app yet** — that is the first task of the live-DB sprint (~1–2 days with a Supabase project + credentials). v0.2 does not read `DATABASE_URL`.
>
> **Google AI Pro 5 TB is not an app database or bucket.** It is Google One consumer storage for Gmail, Google Drive and Google Photos. Use it for design files, pitch videos and backups. Firebase/Google Cloud Storage *can* hold files, but are a separate Google Cloud product with Blaze billing; Supabase is the recommended home for the database and (later) files. Details in §5.

---

## 1. Architecture

**Today (v0.2, SQLite — works):**

```
Passenger PWA · Driver console · Operator dashboard · Admin console
        (React build → frontend/dist, served by FastAPI, installable PWA)
                              │  HTTPS /api/*
                              ▼
              FastAPI app (uvicorn app.main:app)  ──  one process, one origin
              • serves the built frontend + API + /api/health
              • sessions/tokens stored in the DB (7-day, revocable)
              • in-process simulation ticker (fake bus positions)
                              │
                              ▼
             SQLite file on a persistent disk   (TH_DB_PATH=/data/transithub.db)
             • 1 instance, zero extra services, trivial backups (copy the file)
```

**Next (live DB — planned, schema ready):**

```
FastAPI app  ──DATABASE_URL──►  Supabase PostgreSQL (managed, backups, multi-instance)
FastAPI app  ──HTTPS────────►  Supabase Storage bucket (ad images, operator logos, driver docs)
```

- **One process** serves UI + `/api`; CORS only matters for other clients (set `TH_CORS_ORIGINS` to your origins).
- **Sessions are DB-backed**, so multi-instance is possible once the DB is shared.
- **Storage buckets are optional**: v0.2 ads are text-only and icons ship in the bundle. Add Supabase Storage when images/logo uploads arrive.

---

## 2. Database

### 2.1 Current status

| Mode | Supported in v0.2? | How |
|---|---|---|
| SQLite | ✅ Yes — default; the demo + 121 pytest tests run on it | `TH_DB_PATH` (default `backend/data/transithub.db`); `TH_RESET=1` wipes & reseeds (demo only) |
| PostgreSQL / Supabase | ❌ Not wired yet — **schema + plan ready** | `backend/supabase/schema.sql` + `backend/supabase/README.md`; `DATABASE_URL` is ignored by the app today |

**Is SQLite okay for the January Limpopo pilot?** For one FastAPI process, a pilot audience and a persistent disk with scheduled backups — yes. It is simple, fast, and already end-to-end verified. Move to Supabase when you need managed backups/PITR, multiple instances or real concurrent operator write volume (and before you add file uploads).

### 2.2 Supabase / PostgreSQL migration (next sprint, ~1–2 days)

Full plan in [`backend/supabase/README.md`](../backend/supabase/README.md). Short version:

1. Create the Supabase project (region closest to South Africa; strong DB password).
2. Run `backend/supabase/schema.sql` in the SQL Editor (or `psql "$DATABASE_URL" -f …`) — or let the app create tables once the adapter lands.
3. Add `psycopg[binary]`; implement the `DATABASE_URL` adapter (same `conn.execute(...)` API; `?`→`%s`; `write_tx` atomic with `SELECT … FOR UPDATE` on wallet rows for double-spend safety; `init_db` seeds when empty; `TH_RESET=1` only for demo resets).
4. Copy the **Session pooler** connection string (port 5432) into `DATABASE_URL`; if using the transaction pooler (6543), disable prepared statements. Keep `sslmode=require`.
5. Add `backend/tests/test_postgres.py` (skippable without `TEST_DATABASE_URL`), run the smoke list in §6 against the hosted app, then retire SQLite for production.
6. Seed note: `seed.py` inserts the **fictional Limpopo demo network**; for a real launch, onboard real operators in `/admin` and remove/suspend the demo ones (or replace `seed_data.py`).
7. Backfill from SQLite only if needed (demo credits/wallets aren't worth migrating; a fresh DB + real onboarding is cleaner).
8. For local Postgres testing on Windows without Docker: `pip install pgserver` (bundled Postgres) → start on a spare port → point `TEST_DATABASE_URL` at it.

### 2.3 Using Supabase Storage (when needed)

Supabase Dashboard → Storage → create a bucket (e.g. `media`), upload ad images / operator logos, and serve via the project's public URL (or signed URLs for private documents such as driver licences). Keep the DB credentials server-side only. Everything in v0.2 works without buckets.

---

## 3. Deploy the v0.2 app (SQLite, single host)

Pick any always-on host that can run a Docker image (Render, Railway, Fly.io, a R5–R10 VPS) — or run natively with Python 3.10+ / Node 20.19+.

### 3.1 Docker (recommended)

```powershell
# Local build + run (persistent named volume for the SQLite DB):
docker build -t transithub .
docker run -p 8000:8000 -v transithub-data:/data `
  -e TH_ADMIN_CODE="<long-random-owner-code>" transithub
```

- The image builds the PWA (`npm ci && npm run build`) and runs `uvicorn app.main:app` on `0.0.0.0:8000` serving UI + API.
- **Mount a persistent disk at `/data`** — the DB path defaults to `/data/transithub.db` inside the image. Without a volume, data resets on redeploy.
- Files: [`Dockerfile`](../Dockerfile), [`.dockerignore`](../.dockerignore), [`render.yaml`](../render.yaml) (Render Blueprint: Docker web service + 1 GB disk mounted at `/data`; Starter plan; set `TH_ADMIN_CODE` in the dashboard, `sync: false`).

### 3.2 Native / other hosts

- Build frontend: `cd frontend && npm ci && npm run build` → `frontend/dist` (FastAPI serves it at `/`).
- Install backend deps: `cd backend && pip install -r requirements.txt`.
- Start: `cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000` (use the host's `$PORT` if it sets one).
- Set `TH_DB_PATH` to a persistent path on the host (e.g. `/var/data/transithub.db` or `D:\transithub\data\transithub.db`). Keep one uvicorn worker for the pilot (the simulation ticker runs in-process).
- **HTTPS is required** for PWA install and service worker; Render/Railway/Fly give you an HTTPS URL, or put Caddy/nginx in front of a VPS and add a domain.

### 3.3 Environment variables

| Variable | When | Value |
|---|---|---|
| `TH_DB_PATH` | Host with disk | Path to the SQLite file (default `backend/data/transithub.db`; Docker image uses `/data/transithub.db`) |
| `TH_ADMIN_CODE` | **Always on a live/pitch host** | Long random owner-console code (24–32 chars from a password manager). If unset locally, the server generates one into `backend/data/admin-code.txt` on first boot — never commit that file; set the env on hosts with ephemeral disks. |
| `TH_CORS_ORIGINS` | Recommended | Comma-separated origins, e.g. `https://app.yourdomain.co.za`. Default `*` is fine for the local demo only. |
| `TH_RESET` | Demo only | `1` once to wipe + reseed; **remove afterwards** (never set on production data). |
| `DATABASE_URL` | Not used in v0.2 | Reserved for the Postgres migration (§2.2). Leave unset. |

See [`.env.example`](../.env.example) for a template (never commit a real `.env`).

### 3.4 Deploy checklist

1. Deploy the image with a persistent disk + env vars above.
2. Open `https://<your-host>/api/health` → `{"status":"ok","version":"0.2.0"}`.
3. Run the smoke list in §6.
4. **Rotate the demo codes** (§4) and replace/suspend the fictional demo operators before real riders use it.
5. Take a first backup (copy `transithub.db` / snapshot the disk); schedule daily backups.

---

## 4. Security & go-live checklist

**Must do before anyone outside the team uses it:**

- [ ] **Set a strong `TH_ADMIN_CODE`** in the host env (24+ random chars). Never use the auto-generated file code on a live host; never commit it or print it in the app.
- [ ] **Rotate every demo credential.** Operator codes `PM-7K4Q2X` / `LC-9T2M8V` and the eight 6-digit driver codes in the README are public in this repo. In `/admin` → Operators use **Rotate code** for each real operator; in `/operator` → Drivers use **Rotate code** for each driver. Demo codes are for the pitch only.
- [ ] **Replace or suspend the fictional demo operators** (Polokwane Metro, Limpopo Coaches) before launch unless they are explicitly your pilot partners.
- [ ] `TH_RESET` is **not** set on production.
- [ ] Secrets (`TH_ADMIN_CODE`, any future `DATABASE_URL`) live only in the host's env panel — not in the repo, frontend bundle or chat. `.env` is git-ignored.
- [ ] `TH_CORS_ORIGINS` restricted to real origins; HTTPS + custom domain; PWA installs from HTTPS.
- [ ] **Backups:** copy `transithub.db` at least daily (and before every update); keep a copy off the host (e.g. Google Drive). Restore = stop app, replace the DB file, start app.
- [ ] **POPIA / legal:** privacy notice, operator terms, a process for rider reports and data-subject requests. The pilot stores anonymous device IDs + reports; real operations need a review.
- [ ] **Before public scale (pilot blockers):** individual staff accounts + 2FA + login rate limiting (today: shared rotatable access codes), PIN/account recovery for riders, real payment provider + refund policy (today: demo credits only), real AVL/GPS (today: simulated), formal accessibility audit, PostgreSQL migration.

**Pilot-grade controls already in v0.2:** separate admin / operator / driver tokens (7-day, DB-backed, revoked on suspend/deactivate/rotate); operator dashboard scoped to the token's company; drivers see only assigned trips; suspended operators disappear from the passenger app and can't sign in; rider reports anonymous to operators/admins; PINs stored PBKDF2-hashed; admin code never shipped to the frontend.

**Map tiles:** the demo uses Esri World Street Map tiles (free, no key) with OpenStreetMap fallback — fine for a pilot, **not** a production tile contract. For public launch use your own licensed tile provider/key (MapTiler, Mapbox, Stadia, self-hosted) and update `frontend/src/components/TransitMap.tsx`. OSM's public tile servers rate-limit busy demo IPs; that is why OSM is only the fallback.

---

## 5. Google 5 TB vs Firebase vs Supabase — the straight answer

### 5.1 Your Google AI Pro 5 TB

The 5 TB included with **Google AI Pro is Google One consumer storage** — pooled across **Gmail, Google Drive and Google Photos** for one person ([Google AI plans](https://gemini.google/subscriptions/)). It is **not** a database, **not** a public app bucket, and cannot host TransitHub's live data or images for your users:

- No database engine / SQL / transactions; the Drive API is file storage for one account, not a multi-tenant app backend.
- No anonymous/public download URLs suitable for app assets at scale; sharing and quotas are tied to your personal Google account.
- Acceptable-use terms are for personal Google One services, not serving an app's users.

**Use it for:** icon/brand source files, pitch deck/videos, screenshots, contracts, and **database backups** (copy the SQLite file or a `pg_dump` to Drive). Do not architect the app around it.

### 5.2 Firebase / Google Cloud Storage buckets

- **Firebase** = Google's app platform: Firestore/Realtime Database (NoSQL), Auth, Cloud Storage (GCS buckets), Hosting, Cloud Functions. **Cloud Storage for Firebase runs on Google Cloud Storage**, so buckets are easy from the SDK or `gsutil` — but since **February 2026** buckets require the **Blaze pay-as-you-go** plan (Spark no longer covers Cloud Storage; ~5 GB free on a new bucket in 3 US regions, then per-GB) ([Firebase pricing](https://firebase.google.com/pricing), [Firebase Storage FAQ](https://firebase.google.com/docs/storage/faqs)).
- **Cost:** usage-based — Firestore reads/writes/deletes + storage + egress. A tiny pilot is cheap, but costs scale with usage and are less predictable than a flat plan. Firebase has no SQL; TransitHub's data is relational and the backend is already SQL.
- **Raw Google Cloud Storage buckets:** cheapest per GB (~$0.02/GB-month standard, region-dependent) and excellent for large files/video/backups — **storage only**; you still need a database + API + auth. Good as a later archive/media bucket, not the app's database.
- **"Is Google cheaper than Firebase?"** GCS is cheaper than Firebase Storage for pure bytes (Firebase Storage is GCS + Firebase SDK/billing wrapper); Google Cloud still charges for egress and operations and you build more yourself. Neither gives you the relational database + auth + buckets in one place the way Supabase does.
- **"Is it easier?"** For buckets alone, yes. For this app, no — you'd still build auth, a relational DB, migrations and the API. Supabase gives all of that in one project.

### 5.3 Recommended: Supabase

- **What you get:** managed **PostgreSQL** (SQL, transactions, relations — matches TransitHub), built-in **Storage buckets** (dashboard + upload API), Auth, Realtime, Edge Functions, backups on paid plans. One dashboard for DB + buckets.
- **Pricing (checked Dec 2026 — re-check before committing):** Free plan to start; **Pro from $25/month** with 8 GB DB disk per project (then $0.125/GB), 100 GB file storage (then ~$0.0213/GB), 250 GB egress included, $10 compute credit (Micro instance), unlimited API requests. Free projects pause after inactivity — don't use Free for a public pilot. See <https://supabase.com/pricing>.
- **Why it fits:** the backend is already SQL; the schema is ready; Supabase Storage covers future ad images/operator logos/driver documents; no NoSQL rewrite.
- **Rough monthly budget for January:** Supabase Pro **$25** + small host **~$5–15** + domain **~$200/year** (optional) + payment fees later ≈ **$35–45/month** before payment fees. A free host tier + Supabase Free works for the pitch if you accept cold starts/pauses.

### 5.4 What to do with the 5 TB

Keep Google Drive for brand/icon sources, pitch deck/videos, screenshots, contracts and **weekly database backups** (copy `transithub.db`, later `pg_dump`). When you need public image hosting later, add a **Supabase Storage** bucket (same project); use Google Cloud Storage only if media volume grows into many GB and you want the cheapest raw bytes.

> Sources: [Supabase pricing](https://supabase.com/pricing) · [Firebase pricing](https://firebase.google.com/pricing) · [Google AI Pro / Google One 5 TB](https://gemini.google/subscriptions/) · [Firebase Storage FAQ](https://firebase.google.com/docs/storage/faqs). Pricing changes — confirm on the provider pages before paying.

---

## 6. Post-deploy smoke test (10 minutes)

Against the hosted HTTPS URL, in a fresh browser profile (demo wallet starts with 120 credits):

1. `GET /api/health` → `version: "0.2.0"`; `/api/regions` → Limpopo live, 8 coming soon; `/api/routes` → LP1–LP3 + LC1–LC3; `/api/live` → 8 trips.
2. `/` → Home shows **Polokwane, Limpopo**, Sponsored cards, Limpopo route cards; `/map` shows moving LP1–LP3 + LC1–LC3 (tiles load) and a bus sheet with driver + operator + **Report a concern**; `/operators/polokwane-metro` loads.
3. Buy an LP1 pass for 2 (PIN set in-app) → pass page shows code → `/driver` sign in with that bus's driver code (`/operator` → Drivers lists codes; rotate first if needed) → manifest shows the pass → Board → `/operator` KPIs update.
4. `/admin` (owner code) → Overview loads; Operators → suspend a test operator → `/api/operators` hides it & operator/driver sign-in is blocked → Activate; create an ad → appears on Home → pause; toggle a region; resolve a report.
5. Sign out everywhere; restart the service → data still present (disk/volume persisted).
6. PWA: install from HTTPS; offline reload shows the app shell (API data needs network).

---

## 7. Rollback / troubleshooting

| Symptom | Fix |
|---|---|
| Data lost after redeploy | No persistent disk/volume mounted at `/data` (or `TH_DB_PATH` not on a persistent path) — attach a disk and restore the backup |
| Admin locked out | Set `TH_ADMIN_CODE` in host env and restart; owner console has no username |
| Operator/driver code lost | `/admin` → Operators → rotate (operator); `/operator` → Drivers → rotate (driver) |
| Old UI after deploy | Rebuild the image/bundle; bump `CACHE` in `frontend/public/sw.js` if the shell changed; hard-refresh / clear SW |
| Map tiles blank | Demo tiles use Esri; if the network blocks Esri it falls back to OSM (which may rate-limit) — route lines/buses still draw; for production configure your own tile provider |
| `TH_RESET` wiped demo data on prod | Remove `TH_RESET` from the host env; restore backup / re-onboard |
| Host health check fails | Check `/api/health`, container logs, disk write permission for the DB file |
| Supabase migration starts | Follow §2.2 + `backend/supabase/README.md`; keep a SQLite backup and a rollback path |

---

*Last updated: 17 December 2026 · TransitHub v0.2 (Limpopo launch) · This is a working pilot deployment plan, not a substitute for a security review before public launch.*
