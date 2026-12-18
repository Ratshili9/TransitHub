# Scripts

| Script | What it does |
|---|---|
| `start-demo.ps1` | Build `frontend/` (unless `-NoBuild`) and serve the whole demo on `http://127.0.0.1:8000` via FastAPI. `-Reset` recreates + reseeds the demo DB; `-Port` changes the port. |
| `dev.ps1` | Dev mode: FastAPI on `:8000` + Vite on `:5173` (proxy `/api`). |
| `make_icons.py` | Regenerates the PWA icons in `frontend/public/icons/` from the brand mark (Pillow). Run once if the mark changes. |
| `qa-smoke.mjs` | Opens the 14 main routes (passenger, consoles' login screens, book) in headless Chrome and prints titles/first text/console errors. |
| `qa-api-v02.py` | Lead's v0.2 API verification: 78 checks against an isolated fresh server on `:8021` with a temp DB (`TH_RESET=1`, `TH_ADMIN_CODE=TH-OWNER-4821`). Start that temp server first; expected result `TOTAL 78 PASS 78 FAIL 0`. Not part of the app. |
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
