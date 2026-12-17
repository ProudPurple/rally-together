# Progress

Current state: **M0 to M8 done** (2026-12-12). The core checkpoint is reached. Next: M9 (stretch features) and M10 (packaging and competition prep).

Test status: `pytest` 152 passed (the browser selector test runs when Edge, Chrome or Chromium is installed and is skipped otherwise), `npm test` 60 passed (including jest-axe on all 16 routes), `ruff check`, `ruff format --check`, `npm run lint`, `prettier --check` and `npm run build` clean. Both end-to-end journeys run as backend integration tests (`tests/backend/test_journeys.py`). A real PyWebview window was opened on a fresh demo database: the tour starts on first launch, every M5 to M8 screen loads, the report chart draws, and there were no JavaScript errors.

## M0. Scaffold and tooling

Built: repo layout, `main.py` (dev and built modes), Vite + React + strict TS + Tailwind v4, `Api.ping`, `scripts/dev.py`, Ruff, ESLint, Prettier, pytest, Vitest, GitHub Actions workflow, README.

Notes: Tailwind v4 is configured in CSS, so there is no `tailwind.config.ts`. The dev machine runs Python 3.14; the project targets 3.12+ and CI runs 3.12. CI has not run yet because the repo is not on GitHub.

## M1. Data layer and demo data

Built: every table in plan section 4 plus a `goals` table and `sources.last_error`, `signups.cancelled_at`, `hours_entries.corrects_id`, `opportunities.event_id`. `UTCDateTime` column type. `Database` with WAL and foreign keys. First Alembic migration (`0001_initial_schema.py`), run on startup. Repositories. Deterministic `seed_demo.py`: 3 fictional nonprofits, 12 events, 60 shifts, 40 volunteers with varied reliability, a volunteer with 23 verified hours toward a 40-hour goal, ledger-chained hours, slot alerts. `load_demo_data` and `reset_demo_data`.

Done-when: tests create, seed and count; reset restores the same seed; data survives a restart; WAL is on.

Left for M8: copying the database before a migration.

## M2. Bridge, shell and navigation

Built: envelope with optional `details`, rule-code errors, typed `client.ts` (a Proxy over the bridge), full `types.ts`, a mock backend in `mock.ts` with the same demo story, `events.ts` with `window.__rallyEmit`, `EventBus` (observer), sidebar with mode switch, skip link, every route (stubs for Reports and Kiosk), breadcrumbs, toasts in an `aria-live` region, i18n, theme provider (light, dark, high contrast, text size, reduced motion), keyboard shortcuts (`g d`, `g f`, `g c`, `g h`, `/`, and `?` for help; there is no shortcuts screen).

Done-when: every route renders demo data through the real bridge (checked in a scripted PyWebview window) and the mock (tests); sidebar is keyboard reachable; errors from Python show as toasts; a pushed test event shows a toast (Settings → Diagnostics).

## M3. Connectors and sync

Built: `Connector` base and registry, CSV import with suggested column mapping and a mapping UI, iCal feed (URL or file), Google Forms (`FB_PUBLIC_LOAD_DATA_`), SignUpGenius page connector (Playwright in the worker; selectors in JSON), SignUpGenius API connector (key check only, see ARCHITECTURE.md), polite fetcher (robots.txt, 3 s per host), scraper worker process with timeout, sync pipeline with snapshots and hash skip, removed-not-deleted shifts, slot alerts and notifications, backoff 30 s / 2 min / 8 min, `needs_repair` status, APScheduler jobs (interval from Settings), connector self-tests at startup, `scripts/make_fixture.py`, Sources screen.

Done-when: every connector passes fixture tests offline; a fixture sync creates shifts; a second sync with one reopened slot emits `slot.opened`; a failing connector backs off and shows `failing`; a hung worker is killed and the database is unchanged.

Known gaps:
- SignUpGenius selectors are not yet checked against a live page (see ARCHITECTURE.md).
- The SignUpGenius API connector cannot import slots until SignUpGenius publishes those endpoints.
- iCal recurring events (RRULE) are not expanded; only single events are read.
- Terms-of-use review for each web connector is still a team task (table in ARCHITECTURE.md).

## M4. Volunteer core

Built: setup wizard (6 steps, validated per step, optional steps skippable, demo-data option, replayable from Settings), Home (next shifts, goal ring, three suggestions with reasons, slot alerts), Discover (text search, categories, organizations, sources, dates, open spots), Opportunity detail (shifts table, open spots, conflict and age checks, mark as signed up with a conflict confirmation dialog, cancel, add to calendar, open on source site in the system browser), My calendar (month view with conflict highlights; .ics export is on each opportunity page), Hours log (totals, verification badges, ledger status, manual hours with both validation levels, corrections that append), goals with progress. All section 6 validation rules exist in `validation.py` with tests.

Done-when: the volunteer journey runs on demo data in a real window; each invalid case in section 6 is rejected with a clear message (backend tests per rule, frontend tests for the live checks); the ledger test catches a row edited directly in the database file.

Notes:
- Home suggestions use a simple interest and availability match. The weighted recommendation score is M9.
- Kiosk check-in (the last part of the plan's volunteer journey) is M5.
- Spanish text only covers a few strings; full translation is M9.

## M5. Organizer core

Built:
- Org dashboard: the five metrics plus "Shifts that need people" (upcoming shifts in the next 7 days that are under half full), each linking to its event.
- Events and shifts: new event, edit, duplicate (copies every shift to a later date with nobody signed up), and add or edit shifts with role, times, capacity and minimum age. Live format checks in the UI, every rule re-checked in `events_admin.py`.
- "Import existing sheet": the add-source dialog in an import mode. It syncs right away and groups the sheet's shifts under the named event. Shifts from an outside sheet are read-only in Rally because the sheet owns them.
- Event page: each shift lists who is coming, with Attended / No-show buttons once the shift has started.
- Roster rows open a person page: reliability (with how many shifts it's based on), shifts with attendance, and hours showing the method and who verified them, with Verify on self-reported entries.
- Check-in kiosk: large type, name search over shifts within 12 hours, Check in, Undo last check-in, and a full-screen mode.
- Every change is written to the audit log.

Done-when: the organizer journey runs end to end on demo data (integration test); capacity can't drop below current signups (backend and UI tests); verified hours record the organizer's name and method (person page shows "Verified by Jamie Rivera", kiosk entries say "Checked in by <Org> kiosk").

## M6. Reports

Built:
- `services/reports.py` runs JSON report specs. Each report type is a strategy object with its group-bys, metrics and data source:
  - Hours summary (month, organization, category, person)
  - Participation (event, shift, person)
  - Fill rate (event, weekday, time of day)
  - Volunteer reliability (person)
  - Opportunity sources (source, category)
- Filters: dates, organizations, categories, people, and "just mine" or "everyone".
- Presets store the whole validated spec. Saving a name that already exists replaces it. Two journey presets are seeded with the demo data.
- CSV export (UTF-8 with a byte-order mark so Excel reads it) and a formatted PDF made with ReportLab: title, generated time, filters used, a native vector chart (bar, line or pie) and the full table with a total row.
- Service letter PDF from Hours log: hours by organization, verified versus self-reported, and the result of the ledger integrity check.
- The report builder uses a Recharts preview that updates as you choose, with a hover tooltip and the data table always shown under the chart.
  - Pie charts are offered only for counts and totals, not rates.
  - More than 8 slices fold into "Other".
  - Chart colors are a validated colorblind-safe order (see ARCHITECTURE.md).
  - The Reports screen loads on demand so startup stays light.

Done-when (all tested): every type runs with every group-by and every metric; a saved preset reruns with identical rows; the CSV header row opens correctly; the PDF has the chart (or a table only, when chosen) and the filters.

## M7. UX, help and accessibility

Built:
- Help center with the 10 articles from section 9, stored as Markdown in `frontend/src/help/articles/`. The UI bundles them and Python reads the same files.
  - The `?` button (and the `?` key) opens the article for the screen you came from.
  - "Search help" and "Ask a question" run on `services/help_assistant.py`, a pure-Python TF-IDF index (tokens, stop words, light stemming, cosine similarity). It answers with the best paragraph and its article, or says it doesn't know. Fully offline.
- Guided tour (7 steps anchored to real elements with `data-tour`). It starts once after setup, Escape or Skip ends it, it is remembered in settings, and Help replays it.
- New accessibility settings:
  - Easier-to-read font: Verdana with wider letter, word and line spacing.
  - Always show the focus outline, even after mouse clicks.
  - These join the existing high-contrast theme, text size and reduced motion.
- Empty states now offer a next step: Calendar links to Discover, Hours offers Log hours, and Home suggestions link to Sources. Loading uses skeleton blocks.

Done-when: jest-axe passes on every route, including the new event, person, report and help pages; the tour runs start to finish in a test; every list screen has an empty state.

Per the user's earlier decision there is no keyboard-shortcut overlay. The shortcuts still work and are described in the "Using Rally with a keyboard" article.

## M8. Security and reliability

Built:
- Keyring storage: API keys go to the OS keychain; the database keeps only a reference name. A test checks that a saved key appears nowhere in the database file (including the WAL).
- Encrypted backup and restore (`services/backup.py`):
  - The whole database and settings go into one `.rallybackup` file, encrypted with Fernet using a key derived from the password by scrypt.
  - A wrong password or a non-backup file is refused cleanly.
  - Restore keeps a copy of the current database first, checks integrity, swaps the file and migrates it.
  - Keychain secrets are deliberately left out of backups.
- Migration on startup now saves a dated copy of the database to `pre-migration/` before any pending upgrade, keeping the last 3.
- Offline banner: connectors mark failures that mean "no internet" (connection or timeout errors, Playwright `net::ERR_`). Sync sets an offline flag, emits `network.status`, and clears it on the next successful fetch. Everything else keeps working from the database (tested with sockets disabled).
- Logging to a rotating file (`logs/rally.log`, 1 MB x 3). urllib3 is kept quiet so request URLs carrying keys are never logged. "Copy diagnostics" in Settings copies versions, database health, ledger status, source statuses and the last 40 log lines, with key, token and password values masked.
- Demo-mode switch in Settings: on loads the demo data into an empty Rally; off removes it (after a confirmation) and returns to setup. It refuses to touch the user's own data.

Done-when: no secret in the database file; a backup from one install restores into a fresh install with identical record counts and settings; the app runs with the network disabled (all tested).

## M9. Smart features (items 1, 4, 5, 6, 7, 10, 11)

Built:
- **Slot alerts (1):** a spot opening on a full shift, or a new shift that fits the volunteer's interests (tags, category or title words) and free time, raises `slot.opened`. A desktop-notifier observer shows a Windows notification in volunteer mode; organizer mode gets at-risk alerts instead. "Desktop alerts" in Settings turns them off. Not on the first sync of a source, and never for merged copies.
- **Duplicate merging (4):** the same shift from two sources shows once with "Also listed on ...". The demo includes a Community Calendar feed that repeats one Maple Street shift.
- **Understaffing forecast (5):** dashboard metric "At-risk shifts", a "Shifts at risk" list (replaces the thin-shift list), and an "At risk: N% projected" badge on event shift cards. One demo shift is at risk.
- **Volunteer matching (6):** "Find volunteers" on a shift lists the top 10 roster people with their two strongest reasons, reliability and "Add to shift" for Rally-run shifts (emails for outside shifts). Reason lines are shown to organizers only; the volunteer side still has no interest labels.
- **QR check-in (7):** changed on 2026-12-14 at the team's request. No personal codes and no code generator screen: the kiosk shows an automatic QR code for each event happening today. It holds a `rallytogether://checkin?event=ID` link that Rally Together registers with Windows; scanning it opens the app's Check In screen for that event, where "Check me in" checks the local volunteer in and verifies their hours. The webcam scanner and jsQR were removed.
- **Scraper health (10):** startup self-tests, required-field checks during sync, a "Needs repair" banner on every screen, and a repair panel on Sources with "Fix link" (saves the link and tries once). No sync button was added.
- **SignUp.com (11):** a page connector with selectors in JSON and a fictional fixture; links must be https on signup.com.
- Help paragraphs for each item in Getting started, Connecting SignUpGenius, Organizer quick start and Verifying hours.
- Tests: 48 backend tests in `tests/backend/test_m9.py`, journey updates, and 9 frontend tests (matching, kiosk code, camera fallback, code dialog, alerts setting, also-listed, repair banner and fix, at-risk toast), with axe checks on the new dialogs.

New dependencies (all in the build plan): rapidfuzz, qrcode, desktop-notifier.

## Mobile view (2026-12-14)

- A toggle (phone button next to Help, or "Mobile view" in Settings) switches to a phone layout styled after GoWish's phone app: slim top bar with the logo and Help, one-column pages, and a rounded bottom tab bar with a navy pill on the active tab (Home, Discover, Calendar, Hours; organizer: Dashboard, Events, Roster, Kiosk) plus a More sheet (mode switch, Reports, Sources, Settings, back to desktop).
- In the desktop app the window resizes to 430 x 900 so every screen uses its real small-screen layout, and the app reopens at that size. The setting is saved in `settings.json`.
- Same tokens, AA contrast, SVG icons and removed features as the desktop look.
- Fixed while testing at phone width: Hours Log and the volunteer page spilled sideways (grid cards couldn't shrink, and a screen-reader-only table label escaped its scroll box).

## M10. Packaging and competition prep (2026-12-14)

Built:
- `scripts/build.py`: builds the UI, draws the app icon, runs PyInstaller (one-folder, windowed) and zips `dist/RallyTogether/` into `dist/RallyTogether-windows.zip` (about 185 MB unzipped, 82 MB zipped). `--bundle-chromium` adds Playwright's Chromium as a last-resort browser; `config.use_bundled_browsers()` uses it only when it ships with the app.
- Playwright already tries the installed Edge, then Chrome, before its own Chromium (`signupgenius_web.launch_browser`, shared by SignUp.com).
- PyInstaller added to `requirements-dev.txt` (it is in the plan's dependency list).
- `LICENSES.md` now lists the packaging tools, every library bundled inside the built app, and what is not bundled (WebView2, Chromium unless asked for).
- Final README: installing the zip, SmartScreen, WebView2 on Windows 10, demo mode, building, and a troubleshooting table.
- `docs/RUBRIC_CHECKLIST.md`: evidence for every rating-sheet line, a pre-event checklist and the run of show with the screens for each segment.
- `docs/screenshots/`: all 16 screens in light, dark and high-contrast themes, plus 7 mobile-view shots, taken from the packaged app.
- Tests: `tests/backend/test_build.py` (bundled folders, build arguments, icon, bundled-browser switch).

Checked on the packaged app, with a fresh data folder: it starts, runs all three migrations, passes every connector self-test, completes the setup wizard with demo data through the UI, and syncs an iCal source from a file. Every screen opened with no error and no sideways scrolling in all three themes and in mobile view.

Done-when status:
- Build runs offline in demo mode: yes on this computer. **Still to do by the team:** run the zip on a computer that has never had Python, with Wi-Fi off.
- Every rubric line has evidence: yes, in `docs/RUBRIC_CHECKLIST.md`. Three slides are still to draw (architecture diagram, schema, language choice).
- Rehearse the run of show inside 7 minutes: team.

Bug found on the first run against a real database (2026-12-15), fixed:
- The packaged app crashed on startup with "FOREIGN KEY constraint failed" while upgrading an existing database. Dropping `users.checkin_code` makes SQLite rebuild the `users` table, and with foreign keys on it refuses to drop a table that signups and hours point at. The tests had only upgraded databases without such links.
- Python's sqlite3 module also ran the schema statements outside the transaction, so the failed run kept 0002's new column but not the revision number, which would have crashed every later start.
- Fix: `session.run_migrations` now upgrades on its own connection with foreign keys off, inside one real transaction (`migration_engine`), and runs `PRAGMA foreign_key_check` before committing; any broken link undoes the whole upgrade (`MigrationError`). Migration 0002 skips steps already applied, which repairs databases left half-done.
- Tests upgrade a seeded demo database with all its links, finish a half-done one, and check that a failed upgrade changes nothing. They fail on the old code.

Organization Dashboard redesign (2026-12-15), at the team's request so it matches the volunteer Home:
- Moved to `routes/org/OrgDashboard.tsx`. Light-blue welcome panel with the organizer's name, "Manage events" and "Open the kiosk" buttons and a fill-rate ring (the same panel and ring as Home).
- The other four numbers are tiles with icon chips; shifts at risk are date-tile cards with a fill bar, the risk badge and "Find volunteers"; a new "Upcoming events" row shows the next three events with their fill, like "Suggested for you".
- Checked at 1280 wide, in mobile view and in all three themes; axe passes. Screenshots `09-org-dashboard.png` retaken.

UI overhaul, "Slate workspace" (2026-12-15), using the design-taste and 21st UI skills the team supplied:
- Built three static previews of Home (`docs/design-directions/`); the team picked B. The other two were deleted.
- New tokens in `styles/index.css` for all three themes: cool grays, one cobalt accent, sans display font, one corner scale and sidebar colors. Every pair was rechecked for AA (ratios in ARCHITECTURE "Visual design").
- `Layout.tsx`: dark navy sidebar with icons and an active-link bar. `MobileShell.tsx`: cobalt tile on the active tab, square corners to match.
- Home and the Organization Dashboard rebuilt as tile grids with a compact greeting row. Home suggestions are now compact rows (`OpportunityRow`); Discover keeps the picture cards.
- `buttonClass()` (`components/buttonClass.ts`) gives links that act as buttons the same look as `<Button>`; `lib/categoryArt.ts` shares category icons between cards and rows.
- Checked at 1280 wide and in mobile view in all three themes with no sideways scrolling. pytest 213, vitest 71, tsc, ESLint, Prettier and Ruff are clean. The app was rebuilt and every screenshot in `docs/screenshots/` was retaken.

Follow-up the same day:
- The kiosk's QR panel only appeared when an event had a shift within 12 hours, so on a quiet day it vanished with no explanation. Now `kiosk.event_qr_codes` returns the next event's code with `opens_at` when nothing is on today, and the kiosk says when check-in opens and that the code can be printed early (an event's code never changes). Contract change made in `api.py`/`kiosk.py`, `types.ts` and `mockOrganizer.ts` together; two new backend tests.
- Added Phosphor icons and Motion with the team's OK (recorded in BUILD_PLAN section 14 and LICENSES.md). Details in ARCHITECTURE "Visual design".
- pytest 215, vitest 71, tsc, ESLint, Prettier and Ruff clean; app rebuilt and screenshots retaken.

Not checked in the packaged app: reading a live SignUpGenius or SignUp.com page through the worker process (it needs a live site; the browser launch order and worker are covered by tests from source).

## Not done / left for later

- M9 items 2, 3, 8 and 9 were not requested this round.
- The SignUp.com selectors are not yet checked against a live page, and its terms-of-use review is still blank (see ARCHITECTURE.md).
- A real Windows notification, and opening a scanned rallytogether:// link on Windows, need a check on the competition laptop (both are covered by fakes in tests).
- A check-in from a scanned QR code is saved on the device that scanned it. Different devices don't share data yet.
- Spanish covers only part of the interface (M9).
- The main JavaScript bundle is about 530 KB. It loads from disk inside PyWebview, so the Vite warning limit was raised to 800 KB, and Reports (charts) is split out.

## Bugs found and fixed during M5 to M8

- Pie slices after the first drew black: Tailwind drops theme colors it can't see written in full, and the slice colors were built with a template string. They are now listed out.
- The restore method called a bridge method (which returns an envelope) to pick its file. It now uses a shared internal file dialog.
- The help assistant sent "what happens offline" to the wrong article because "happens" was a rare word. Filler words like "happen" and "mean" are now stop words, with tests for eight common questions.

## Bugs found and fixed during M4

- After choosing demo data in the setup wizard, the app went back to step 1, because it navigated before the refreshed setup status arrived. Fixed in `Setup.tsx`; covered by a test.

## UI changes (2026-12-11)

- Restyled after GoWish (see ARCHITECTURE.md, Visual design).
- No emoji or Unicode symbols anywhere in the UI or source; icons are inline SVG (`components/Icon.tsx`). Separators are plain ASCII.
- Help is a round `?` button in the top-right corner; the sidebar entry is called Help; the keyboard shortcuts entry and dialog were removed.
- Calendar is month-only, without an export button.
- Discover card icons fill the picture tile and every icon is mathematically centered in its 24x24 box (checked with getBBox).
- Alignment fixes: help button no longer floats over content, stat tiles line up, table cells are middle-aligned, Settings cards no longer stretch, no focus box on script-focused headings.

## UI changes (2026-12-12)

- Removed interest-match labels ("Matches your interests" badge, reason lines on cards, "Why this fits you" on the opportunity page). Home suggestions are still chosen by interests and availability; the screen just no longer says why.
- Verified hours show one "Verified" badge (no "by check-in" / "by organizer" or kiosk name). Self-reported entries still say "Self-reported".
- The hours ledger is re-checked every time Hours log opens (no "Check again" button). The page shows nothing when it is intact and a red warning only if it is broken.
- Sources syncs every source when the screen opens, at most once a minute (no "Sync all" button). Per-source "Sync now" was removed too; the scheduler and opening the screen handle syncing.
- The "Working" tag is hidden; Sources only shows a status tag when something is wrong ("Failing", "Needs repair").

- Self-reported entries show a short "Self" badge; badges never wrap.
- Demo source names no longer repeat the type ("Maple Street Food Bank", not "... (SignUpGenius)"); the type badge shows it. Existing databases keep the old names until demo data is reset.
- The Home welcome panel is a soft light blue (dark theme: soft navy) instead of high-contrast navy.

## Bugs found and fixed during the UI pass

- The Volunteer/Organizer switch changed the sidebar but stayed on the same page, so you could see organizer links on a volunteer page. It now goes to that mode's home, and organizer pages always show the organizer sidebar.

## Name and logo (2026-12-12)

- The app is now called **Rally Together** everywhere people see it: the window title, sidebar, setup, tour, help articles, messages, PDFs and diagnostics. Code names (`RallyBridge`, module names) are unchanged. The data folder (`%APPDATA%\Rally`) and the keychain service name stay "Rally" so existing data and saved keys still load.
- New logo (`frontend/src/components/Logo.tsx`, same drawing in `frontend/public/favicon.svg`): two linked rings (white and navy) on the bright-blue tile, woven so each passes over the other once. The weave redraws whole rings with a tile-colored gap (the white one clipped to the top half) instead of short arcs, so the crossings have no notches.
- Sidebar and page titles are spelled out in Title Case: My Calendar, Hours Log, Dashboard (renamed from Organization Dashboard on 2026-12-16 so it fits on one line), Events and Shifts, Volunteer Roster, Check-In Kiosk. Help articles use the same names.

## UI overhaul: clean dashboard (2026-12-16)

Made with the impeccable design skill: a product brief (`PRODUCT.md`), a side-by-side page of three directions (team schedule card, transit map, the usual), and the team picked the clean standard dashboard. Details are in ARCHITECTURE.md "Visual design" and `DESIGN.md`.

- New tokens in `index.css`: light sidebar, white cards with soft shadows, slate text, one blue accent, 8px corners.
- Source colors: every signup site has one color, shown as a dot on badges, Home's shift list and the calendar.
- Home and the Organization Dashboard now open with a row of key numbers, then lists. Progress rings were replaced by numbers with a thin bar. The tile fade-in animation was removed.
- Discover cards dropped the large picture tile for a small icon, so more openings fit on screen.
- Hours Log and the volunteer page use the same number cards.
- Fixed: table cells could not be top-aligned (a global rule beat Tailwind's `align-top`), so calendar day numbers floated mid-cell.
- The browser preview's kiosk now shows real, scannable QR codes. `scripts/gen_mock_qr.py` draws them with the same library the app uses and stores them in `frontend/src/api/mockQrData.ts`.

## Fix: downloaded build would not open (2026-12-16)

A zip downloaded from GitHub and unzipped with Explorer gives every file Windows' "downloaded from the internet" mark, and .NET Framework then refused to load `Python.Runtime.dll`, so the window never opened ("Failed to resolve Python.Runtime.Loader.Initialize").

- `backend/unblock.py` removes the mark from the app's own .dll, .exe and .pyd files at startup (packaged Windows build only).
- `scripts/build.py` writes `RallyTogether.exe.config` with `loadFromRemoteSources`, so .NET loads the file even if the folder is read-only.
- Tested by marking every file in an unzipped build: the app cleared 110 marks and opened normally.

## Known bugs

None open.
