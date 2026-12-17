# Scripts

| Script | What it does |
|---|---|
| `start-demo.ps1` | Build `frontend/` (unless `-NoBuild`) and serve the whole demo on `http://127.0.0.1:8000` via FastAPI. `-Reset` recreates + reseeds the demo DB; `-Port` changes the port. |
| `dev.ps1` | Dev mode: FastAPI on `:8000` + Vite on `:5173` (proxy `/api`). |
| `make_icons.py` | Regenerates the PWA icons in `frontend/public/icons/` from the brand mark (Pillow). Run once if the mark changes. |
| `qa-smoke.mjs` | Opens every route in headless Chrome against the running app and prints page titles, first text and any console/page errors. |
| `qa-shots.mjs` | Drives the full demo story in a fresh browser context (new anonymous wallet) and writes the 9 README screenshots to `docs/screenshots/` (`01-home.png` … `09-wallet.png`). Requires a freshly seeded server: `.\scripts\start-demo.ps1 -Reset` first. |

## QA tooling setup (not needed to run the app)

The two `.mjs` QA scripts are dev-only and use **Playwright Core** with the system Chrome — they are not part of the app and are not needed for the demo.

```powershell
# from the repo root, once:
New-Item -ItemType Directory -Force -Path .tools | Out-Null
Set-Content .tools\package.json '{ "name": "transithub-tools", "private": true, "type": "module" }'
Push-Location .tools; npm install playwright-core; Pop-Location

# with the demo running (start-demo.ps1 or dev.ps1):
node scripts\qa-smoke.mjs http://127.0.0.1:8000
node scripts\qa-shots.mjs            # writes docs/screenshots/*.png
```

`.tools/` is git-ignored. If Chrome is installed elsewhere, set `CHROME_PATH`; for a non-default server set `BASE_URL`. The Playwright browser download is not required — the scripts point at `C:/Program Files/Google/Chrome/Application/chrome.exe` by default.

`docs/QA-REPORT.md` records the QA pass over the pilot build.
