# Scripts

| Script | What it does |
|---|---|
| `start-demo.ps1` | Build `frontend/` (unless `-NoBuild`) and serve the whole demo on `http://127.0.0.1:8000` via FastAPI. `-Reset` recreates + reseeds the demo DB; `-Port` changes the port. |
| `dev.ps1` | Dev mode: FastAPI on `:8000` + Vite on `:5173` (proxy `/api`). |
| `make_icons.py` | Regenerates the PWA icons in `frontend/public/icons/` from the brand mark (Pillow). Run once if the mark changes. |
| `qa-smoke.mjs` | Opens the 14 main routes (passenger, consoles' login screens, book) in headless Chrome and prints titles/first text/console errors. |
| `qa-api-v02.py` (accepts `QA_BASE_URL`; default `http://127.0.0.1:8021`) | Lead's v0.2 API verification: 78 checks against an isolated fresh server on `:8021` with a temp DB (`TH_RESET=1`, `TH_ADMIN_CODE=TH-OWNER-4821`). Start that temp server first; expected result `TOTAL 78 PASS 78 FAIL 0`. Not part of the app. |
| `qa-shots.mjs` | v0.2: drives the full Limpopo demo story in fresh browser contexts (new wallet → LP1 pass → boarding pass; driver login `412806`; operator login `PM-7K4Q2X`; owner login via `QA_ADMIN_CODE`) and writes the 17 README screenshots (`01-home.png` … `17-wallet.png`) to `docs/screenshots/`. Requires a freshly seeded server + `TH_ADMIN_CODE` set: `.\scripts\start-demo.ps1 -Reset` first. |

## QA tooling setup (not needed to run the app)

The two `.mjs` QA scripts are dev-only and use **Playwright Core** with the system Chrome — they are not part of the app and are not needed for the demo.

```powershell
# from the repo root, once:
New-Item -ItemType Directory -Force -Path .tools | Out-Null
Set-Content .tools\package.json '{ "name": "transithub-tools", "private": true, "type": "module" }'
Push-Location .tools; npm install playwright-core; Pop-Location

# with the demo running (start-demo.ps1 or dev.ps1):
node scripts\qa-smoke.mjs http://127.0.0.1:8000
node scripts\qa-shots.mjs            # writes docs/screenshots/*.png (set QA_ADMIN_CODE; default local demo TH-OWNER-4821)
# API verification (separate fresh temp server on :8021; see docs/QA-REPORT.md Part A):
#   cd backend; $env:TH_DB_PATH="$env:TEMP\th-verify.db"; $env:TH_RESET="1"; $env:TH_ADMIN_CODE="TH-OWNER-4821"; python -m uvicorn app.main:app --port 8021
#   python scripts\qa-api-v02.py
```

`.tools/` is git-ignored. If Chrome is installed elsewhere, set `CHROME_PATH`; for a non-default server set `BASE_URL`. The Playwright browser download is not required — the scripts point at `C:/Program Files/Google/Chrome/Application/chrome.exe` by default.

`docs/QA-REPORT.md` records the QA pass over the pilot build.

## PostgreSQL integration tests (optional)

```powershell
cd backend
.\.venv\Scripts\python -m pip install -r requirements-dev.txt   # adds psycopg[binary] + pgserver (bundled Postgres)
# Terminal A — disposable local Postgres; prints postgresql://postgres:@127.0.0.1:<port>/postgres
python -c "import pgserver, pathlib, time; s=pgserver.get_server(pathlib.Path('data/pgdata').resolve(), cleanup_mode=None); print(s.get_uri(), flush=True); time.sleep(36000)"
# Terminal B — run the 6 Postgres tests (skipped automatically when TEST_DATABASE_URL is unset)
$env:TEST_DATABASE_URL = "postgresql://postgres:@127.0.0.1:<port>/postgres"
python -m pytest tests/test_postgres.py -q
# Run the whole API on Postgres + the 78-check suite:
$env:DATABASE_URL = $env:TEST_DATABASE_URL; $env:TH_RESET = "1"; $env:TH_ADMIN_CODE = "TH-OWNER-4821"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8022
# from repo root: $env:QA_BASE_URL = "http://127.0.0.1:8022"; python scripts\qa-api-v02.py
```

See `backend/supabase/README.md` for hosted Supabase cutover steps and evidence.
