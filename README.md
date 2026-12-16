# Rally Together

FBLA 2026-27 Coding & Programming entry for "Serving the Community: Nonprofit Volunteer Management".
Rally Together is a desktop app that pulls volunteer openings from outside signup sites into one place and gives
nonprofit organizers tools to recruit, organize and manage volunteers.

See `docs/BUILD_PLAN.md` for the full plan and `CONTRIBUTING.md` for project rules.

## Download (teammates start here)

**[Download Rally Together for Windows](https://github.com/ProudPurple/rally-together/releases/latest/download/RallyTogether-windows.zip)** (about 85 MB)

1. Click the link above. The zip downloads straight away; you don't need a GitHub account.
2. Right-click the zip, choose **Extract All**, and extract it anywhere, for example the Desktop.
3. Open the `RallyTogether` folder and double-click `RallyTogether.exe`.
4. On the last setup step choose **Explore with demo data instead** to see the app filled in.

To work on the code instead, see [Run from source](#run-from-source). To get the code as a zip with no git, use
the green **Code** button on GitHub, then **Download ZIP**.

## Install the built app (no Python needed)

1. Copy `RallyTogether-windows.zip` to the computer and unzip it anywhere, for example to the Desktop.
2. Open the `RallyTogether` folder and double-click `RallyTogether.exe`.
3. If Windows SmartScreen says "Windows protected your PC", choose **More info**, then **Run anyway**. The app
   isn't code-signed, which is normal for a student project.

The built app needs Windows 10 or 11 with the Microsoft Edge WebView2 runtime. Windows 11 already has it. On
Windows 10, install the "Evergreen Standalone Installer" from Microsoft's WebView2 page before the event.
Nothing else is needed: Python, Node.js and the UI are all inside the folder, and the app works with no internet.

## Demo mode

On first launch Rally Together opens the setup wizard. On the last step choose **Explore with demo data instead**.
This loads three fictional nonprofits with shifts, signups and hours history, and turns on a "Demo mode" banner.
In Settings you can switch **Use demo data** off, or use **Reset demo data** to go back to the starting state before a run.

Everything in demo mode comes from the local database, so the venue's internet doesn't matter.

## Run from source

Requirements: Python 3.12 or newer, Node.js 20 or newer, and Windows 10/11 (WebView2) or macOS.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cd frontend
npm install
```

| What | Command |
| --- | --- |
| Desktop app with hot reload | `python scripts/dev.py` |
| UI only in a browser, mock backend | `cd frontend; npm run dev` then open http://localhost:5173 |
| Desktop app from the built UI | `cd frontend; npm run build` then `python main.py` |

In a plain browser (`npm run dev`) the UI uses a built-in mock backend and shows a banner saying so.

## Build the app

```powershell
python scripts/build.py
```

This builds the UI, draws the app icon, runs PyInstaller and writes:

- `dist/RallyTogether/RallyTogether.exe` with everything it needs beside it (a one-folder build, which is more
  reliable with Playwright than a one-file build)
- `dist/RallyTogether-windows.zip`, the same folder zipped for a USB stick

Options: `--skip-ui` reuses `frontend/dist`, `--no-zip` skips the zip, and `--bundle-chromium` adds Playwright's
Chromium (about 150 MB more) for computers with neither Edge nor Chrome. Without it, the app reads SignUpGenius and
SignUp.com pages with the Edge or Chrome already installed.

Before the event, test the zip on a computer that has never had Python installed, with Wi-Fi turned off.

## Test and lint

```powershell
pytest
ruff check .; ruff format --check .
cd frontend; npm test; npm run lint
```

## Troubleshooting

| Problem | Fix |
| --- | --- |
| The window is blank or closes at once | Install the WebView2 runtime (see above), then start the app again. |
| "Windows protected your PC" | Choose **More info**, then **Run anyway**. |
| The app starts on the setup wizard again | It's using a new data folder. Data lives in `%APPDATA%\Rally`. |
| Want a clean start before the presentation | In Settings choose **Reset demo data**, or close the app and delete `%APPDATA%\Rally`. |
| A signup site shows "Needs repair" | The site changed its layout. Open the source and follow the repair steps, or use the site's CSV export instead. |
| SignUpGenius pages don't load when running from source | Install Edge or Chrome, or run `playwright install chromium` once. |
| A scanned check-in QR code doesn't open the app | Start Rally Together once on that computer so Windows learns the `rallytogether://` link. |
| Something else goes wrong | Settings > **Copy diagnostics** copies versions, database health and recent log lines (keys and passwords hidden) to paste into a bug report. The full log is `%APPDATA%\Rally\logs\rally.log`. |

## Layout

- `main.py` opens the PyWebview window.
- `backend/api.py` is the bridge contract React calls; every method returns `{ok, data}` or `{ok, error}`.
- `frontend/src/api/client.ts` is the only place React talks to Python.
- `backend/services/` holds the logic, `backend/scrapers/` the connectors, `backend/db/` models, migrations and demo seed.
- `frontend/src/help/articles/` holds the help center articles (read by the UI and by the Python help assistant).
- `scripts/build.py` makes the packaged app; `docs/screenshots/` has every screen in light, dark and high-contrast themes.
- `docs/PROGRESS.md` says what is built and what is left; `docs/ARCHITECTURE.md` records decisions;
  `docs/RUBRIC_CHECKLIST.md` maps every rating-sheet line to evidence.

## Data and logs

Rally Together stores its database, settings, logs (`logs/rally.log`) and safety copies (`pre-migration/`,
`pre-restore/`) in `%APPDATA%\Rally` on Windows (set `RALLY_DATA_DIR` to use another folder). Settings has Backup
and restore (one password-protected file), Copy diagnostics, and the demo-mode switch.
