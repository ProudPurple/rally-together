# Rally build plan

FBLA 2026-27 Coding & Programming. Topic: "Serving the Community: Nonprofit Volunteer Management".

This is the complete plan for building Rally. It keeps the design the team already chose (PyWebview + React + Python, SQLite for memory, Playwright for scraping, one pluggable module per signup site) and grows it into a two-sided volunteer hub that covers every part of the prompt and every line of the rating sheet.

Build in milestone order. Milestones 0 to 8 are the Core app, which must run with no errors at competition. Milestone 9 is the Stretch set that makes the presentation stand out. Milestone 10 is packaging and competition prep. Roadmap items at the end are for slides and Q&A only.

---

## 1. Product summary

**Problem.** Volunteers juggle SignUpGenius, SignUp.com, Google Forms and club spreadsheets, and track their hours by hand. Nonprofits can't see who is reliable and find out a shift is short the night before.

**Solution.** One desktop app with two modes.

- **Volunteer mode:** every opening from every connected site in one feed and calendar, conflict checks, slot alerts, recommendations, an hours log with verification, goal tracking and reports.
- **Organizer mode:** events and shifts, a volunteer roster, import of existing signup sheets, kiosk check-in, an understaffing forecast, volunteer matching and customizable reports.

**How it maps to the prompt.**

| Prompt verb | Where Rally does it |
| --- | --- |
| Recruit | Discover feed, recommendations, slot alerts, volunteer matching, opportunity publishing |
| Organize | Events and shifts builder, calendar, conflict detection, imports from existing sheets |
| Manage | Roster, check-in, hours verification, forecasts, record-keeping, participation reports |

The in-app help center must include an article titled "How Rally serves nonprofits" that explains this mapping in plain words. The rating sheet's top band for prompt coverage asks for the correlation to be explained in the instructions.

---

## 2. Repository layout

This extends the folder structure from the original design (`backend/api.py`, `scraper` modules behind `scrapers/base.py`, `db`, `scheduler.py`, `main.py`).

```
rally/
  main.py                      # starts PyWebview, wires Api, picks dev or built UI
  CONTRIBUTING.md              # project rules for everyone working on the code
  README.md
  LICENSES.md                  # every library and its license (required deliverable)
  pyproject.toml               # Ruff, pytest, project deps
  requirements.txt
  .env.example
  backend/
    __init__.py
    api.py                     # the Api class React calls (the contract)
    config.py                  # paths, app data dir, feature flags
    events.py                  # push events from Python to the window (observer)
    errors.py                  # AppError types and error codes
    db/
      session.py               # engine, WAL pragma, session factory
      models.py                # SQLAlchemy models
      repositories.py          # query functions per table (repository pattern)
      seed_demo.py             # fictional demo nonprofit + volunteer
      migrations/              # Alembic
    scrapers/
      base.py                  # Connector interface + RawSnapshot + ShiftRecord
      registry.py              # maps source type -> connector class
      signupgenius_api.py      # official API, Premium key
      signupgenius_web.py      # Playwright reader for public signup pages
      googleforms.py           # requests + FB_PUBLIC_LOAD_DATA_ parsing
      signupcom.py             # Stretch: second JavaScript site
      ical_feed.py             # any .ics URL or file
      csv_import.py            # spreadsheet exports
      selectors/
        signupgenius.json
        signupcom.json
      fixtures/                # saved HTML/JSON for tests, no live calls
    worker/
      scraper_process.py       # Playwright runs here, in its own process
    services/
      sync.py                  # fetch -> snapshot -> normalize -> dedupe -> upsert -> diff
      opportunities.py         # feed queries and filters
      signups.py
      hours.py
      ledger.py                # hash-chained hours ledger
      goals.py
      events_admin.py          # organizer events and shifts
      roster.py
      checkin.py
      reports.py
      exports.py               # CSV, PDF, ICS
      validation.py
      recommend.py
      nlsearch.py
      dedupe.py
      forecast.py
      matching.py
      help_assistant.py
      notifications.py
      secrets.py               # keyring wrapper
      backup.py
      health.py                # connector health checks
    scheduler.py               # APScheduler jobs
  frontend/
    index.html
    package.json
    vite.config.ts
    tailwind.config.ts
    src/
      main.tsx
      App.tsx
      api/
        client.ts              # wraps window.pywebview.api, unwraps the envelope
        types.ts               # TypeScript mirror of the contract
        mock.ts                # in-browser fake backend for UI work
        events.ts              # subscribes to pushed events
      routes/                  # one folder per screen
      components/
      hooks/
      i18n/en.json
      i18n/es.json
      help/articles/*.md
      styles/
  tests/
    backend/...
  scripts/
    dev.py
    build.py
    make_fixture.py            # saves a public page as a fixture for tests
  docs/
    BUILD_PLAN.md
    ARCHITECTURE.md
    PROGRESS.md
    RUBRIC_CHECKLIST.md
  .github/workflows/ci.yml
```

---

## 3. Architecture

### Layers

1. **Desktop shell.** `main.py` creates the PyWebview window. In dev it loads `http://localhost:5173`. In a build it loads `frontend/dist/index.html`.
2. **Bridge.** `backend/api.py` defines `class Api`, passed as `js_api`. React calls `window.pywebview.api.method(...)`. Python pushes events to React with `window.evaluate_js("window.__rallyEmit(<json>)")` from `backend/events.py`.
3. **Services.** Plain Python modules with no UI code. `Api` methods are thin: validate input, call one service, wrap the result in the envelope.
4. **Connectors.** One class per source behind `scrapers/base.py` (strategy pattern). Adding a site never touches the rest of the app.
5. **Scraper worker.** Playwright runs in a separate process through `multiprocessing`, with a timeout, so a stuck page never freezes the window.
6. **Scheduler.** APScheduler runs sync jobs, forecasts and reminders in a background thread.
7. **Storage.** SQLite file in the user's app data folder, WAL mode, Alembic migrations, raw snapshots kept for change detection.

### Bridge envelope

```python
# backend/api.py
def _ok(data):
    return {"ok": True, "data": data}


def _err(code: str, message: str, field: str | None = None):
    return {"ok": False, "error": {"code": code, "message": message, "field": field}}
```

Every `Api` method catches `AppError` and returns `_err`. Unknown exceptions are logged and returned as `INTERNAL`.

### Api contract (first version)

Group methods by area. Names are snake_case in Python and the same in `types.ts`.

| Area | Methods |
| --- | --- |
| App | `get_app_state()`, `set_mode(mode)`, `get_settings()`, `update_settings(patch)`, `load_demo_data()`, `reset_demo_data()` |
| Profile | `get_profile()`, `save_profile(profile)`, `complete_setup(wizard_data)` |
| Sources | `list_sources()`, `add_source(type, config)`, `remove_source(id)`, `sync_source(id)`, `sync_all()`, `get_source_health(id)` |
| Feed | `search_opportunities(filters)`, `natural_search(text)`, `get_opportunity(id)`, `get_recommendations(limit)` |
| Signups | `list_my_signups(range)`, `record_signup(shift_id)`, `cancel_signup(id)`, `check_conflicts(shift_id)`, `export_calendar(range)` |
| Hours | `list_hours(filters)`, `add_manual_hours(entry)`, `verify_ledger()`, `get_goals()`, `save_goal(goal)`, `export_service_letter(filters)` |
| Organizer | `list_events()`, `save_event(event)`, `save_shift(shift)`, `delete_shift(id)`, `import_sheet(source_id)`, `get_org_dashboard()`, `list_roster(filters)`, `get_volunteer(id)`, `verify_hours(entry_id)`, `suggest_volunteers(shift_id)`, `get_forecast(event_id)` |
| Check-in | `start_kiosk(event_id)`, `check_in(code_or_id)`, `end_kiosk()` |
| Reports | `list_report_types()`, `run_report(spec)`, `list_presets()`, `save_preset(preset)`, `delete_preset(id)`, `export_report(spec, format)` |
| Help | `search_help(text)`, `ask_help(question)` |
| Backup | `export_backup(path, password)`, `import_backup(path, password)` |

`record_signup` only records that the user signed up (or marks a shift they already joined on the source site). Rally never submits signups on outside sites.

### Pushed events

`sync.started`, `sync.finished`, `sync.failed`, `slot.opened`, `shift.changed`, `shift.removed`, `forecast.at_risk`, `checkin.recorded`. The UI shows a toast and refetches the affected TanStack Query keys.

### Sync pipeline (`services/sync.py`)

1. Scheduler or user starts a sync for one source.
2. Connector `fetch()` returns a `RawSnapshot` (bytes or JSON plus fetched time).
3. Save the snapshot with a SHA-256 of its content. If the hash matches the last one, stop.
4. Connector `normalize(snapshot)` returns a list of `ShiftRecord`.
5. `dedupe.fingerprint()` each record and merge duplicates across sources.
6. Upsert shifts by `(source_id, external_id)`. Shifts missing from this snapshot are marked `removed_at`, never deleted.
7. Diff against the previous state and emit events (slot opened, time moved, removed).
8. Update `sources.last_sync_at` and health. On failure, retry with exponential backoff (30 s, 2 min, 8 min, then stop until the next schedule) and emit `sync.failed`.

### Connector interface (`scrapers/base.py`)

```python
class Connector(ABC):
    """Strategy interface: one subclass per signup source."""

    source_type: ClassVar[str]
    requires_browser: ClassVar[bool] = False

    def __init__(self, config: dict, secrets: SecretStore): ...

    @abstractmethod
    def fetch(self) -> RawSnapshot: ...

    @abstractmethod
    def normalize(self, snapshot: RawSnapshot) -> list[ShiftRecord]: ...

    def self_test(self) -> HealthResult:
        """Run normalize() on the saved fixture and check required fields."""
```

`ShiftRecord` fields: `external_id, source_url, org_name, title, description, category, location_text, starts_at, ends_at, capacity, filled, min_age, tags`. `capacity` and `filled` may be `None` when a source does not expose them.

### Connector specifics

| Connector | Tier | Fetch method | Notes |
| --- | --- | --- | --- |
| CSV import | Core | Read file the user picks | Column mapping step in the UI, saved per source |
| iCal feed | Core | `requests` + `icalendar` | URL or file. Good for any site with a calendar export |
| SignUpGenius web | Core | Playwright in worker, public signup URL | Selectors in `selectors/signupgenius.json`. Respect robots.txt and rate limit |
| SignUpGenius API | Core if a key is available | Official API with the user's Premium key from keychain | Implement only endpoints in the official docs at developer.signupgenius.com. Skip cleanly with no key |
| Google Forms | Core | `requests` + parse `FB_PUBLIC_LOAD_DATA_` | Gives form structure only, not responses or remaining spots. For forms the club owns, the Forms or Sheets API is the cleaner route (roadmap). Treat array indices as brittle and cover them with fixture tests |
| SignUp.com | Stretch | Playwright | Proves the plugin design handles a second JavaScript site |

Before shipping any web connector, a teammate reads that site's terms of use and notes the result in `docs/ARCHITECTURE.md`.

---

## 4. Data model (SQLAlchemy)

All tables have `id` (integer primary key), `created_at`, `updated_at`. Times are stored in UTC and shown in local time.

| Table | Columns | Notes |
| --- | --- | --- |
| users | role (`volunteer`/`organizer`), display_name, email, birth_year, goal_hours, interests (JSON list), availability (JSON), home_lat, home_lng, settings (JSON) | Single local profile per install, plus roster people for organizers |
| organizations | name, contact_email, website, verified (bool) | |
| sources | type, label, config (JSON), keychain_ref, last_sync_at, last_success_at, status (`ok`/`failing`/`needs_repair`), fail_count | |
| opportunities | org_id, title, description, category, location_text, lat, lng, min_age, tags (JSON) | |
| shifts | opportunity_id, source_id, external_id, source_url, starts_at, ends_at, capacity, filled, fingerprint, merged_into_id, removed_at | Unique on (source_id, external_id) |
| signups | user_id, shift_id, status (`planned`/`confirmed`/`attended`/`no_show`/`cancelled`), checked_in_at | |
| hours_entries | user_id, shift_id (nullable), org_id, date, hours, note, verified_by, verification_method (`checkin`/`organizer`/`self`), prev_hash, hash | Hash chain, see Ledger |
| snapshots | source_id, fetched_at, content_hash, payload (blob) | Keep the last 20 per source |
| events_org | org_id, title, description, location_text, starts_on, ends_on | Organizer events |
| roles | event_id, name, required_skills (JSON) | |
| report_presets | owner_id, name, spec (JSON) | |
| notifications | kind, payload (JSON), read_at | |
| audit_log | actor, action, target_type, target_id, details (JSON), at | Who changed what |

In Python, rows load into typed dataclasses and lists that live only inside the service that uses them. Call this out on the data storage slide.

### Demo data (`db/seed_demo.py`)

Fictional only. Three nonprofits (for example Maple Street Food Bank, Riverbend Animal Rescue, Lakeside Literacy Project), 12 events across the next 6 weeks and the past 3 months, about 60 shifts, 40 fictional volunteers with varied reliability, a volunteer profile with 23 verified hours toward a 40-hour goal, and enough history for the forecast and reports to look real. Demo mode is the backup plan the rules require.

---

## 5. Screens

| Screen | Mode | Contents | Key actions |
| --- | --- | --- | --- |
| Setup wizard | Both | Role, connect sources, interests, availability, hour goals | Validated per step, skippable, replayable from Settings |
| Home dashboard | Volunteer | Next shifts, goal progress rings, top 3 recommendations, recent slot alerts | Jump to shift, run a report |
| Discover | Volunteer | Opportunity cards with source badge, filters panel, natural language search box | Filter, save, mark as signed up, open on source site |
| Opportunity detail | Volunteer | Shifts table with open spots, requirements, "why recommended", source link | Conflict check, add to calendar |
| My calendar | Volunteer | Week and month views, conflict highlights | Export .ics |
| Hours log | Volunteer | Entries with verification badges, ledger status | Add manual hours, download service letter |
| Org dashboard | Organizer | Fill rate, open spots, at-risk shifts, no-show rate | Drill into event |
| Events and shifts | Organizer | Event list, shift editor with roles, capacity, age minimum | Create, duplicate, import existing sheet |
| Volunteer roster | Organizer | Searchable table with hours and reliability | View person, verify hours, invite to shift |
| Check-in kiosk | Organizer | Full screen, big type, QR scanner and name search | Check in, undo last |
| Reports | Both | Report builder, chart preview, presets list | Run, save preset, export CSV or PDF |
| Sources | Both | Connected sources with health | Add, sync now, repair, remove |
| Help center | Both | Search, articles, help assistant, replay tour | Ask a question |
| Settings | Both | Profile, accessibility, language, backup, demo mode | Change theme, text size, restore backup |

Navigation: left sidebar with a Volunteer and Organizer mode switch at the top, breadcrumbs on detail pages, a help button on every screen, and keyboard shortcuts (`g d` dashboard, `g f` feed, `/` search, `?` shortcut list).

---

## 6. Validation rules (`services/validation.py`)

Every rule has an error code and a message in `i18n`. The UI runs the format checks live and the backend runs both levels again.

**Format checks.** Required fields present, email format, URL format and allowed scheme (`https`), date and time parse, numbers in range (hours 0.25 to 24, capacity 1 to 500), text length limits, CSV columns mapped.

**Meaning checks.**

- A shift ends after it starts and lasts no more than 24 hours.
- Manual hours are not in the future and are not longer than the linked shift.
- A volunteer can't be signed up for two overlapping shifts without confirming the conflict.
- A volunteer's age meets the shift's minimum age.
- Shift capacity is not lower than the number already signed up.
- A source URL matches its connector type (a SignUpGenius connector only accepts signupgenius.com links).
- A goal date is in the future and the goal is above hours already earned.
- A report's date range has its start before its end.

---

## 7. Reports (`services/reports.py`)

A report spec is JSON: `{type, filters: {date_from, date_to, org_ids, categories, people}, group_by, metric, chart}`.

| Report type | Mode | Group by options | Metrics |
| --- | --- | --- | --- |
| Hours summary | Both | month, organization, category, person | total hours, verified hours, entries |
| Participation | Organizer | event, shift, person | signups, attended, no-shows, attendance rate |
| Fill rate | Organizer | event, weekday, time of day | capacity, filled, fill rate |
| Volunteer reliability | Organizer | person | signups, attended, reliability score |
| Opportunity sources | Volunteer | source, category | openings found, signed up |

Charts: bar, line, pie, or table only. Presets save the whole spec. Export to CSV and to a formatted PDF (ReportLab) with the chart image, filters used and generated time.

---

## 8. Algorithms for the ambitious features

Write each as its own module with docstrings and unit tests. Judges will ask "how does that work", so keep each one explainable in two sentences.

- **Conflict detection.** Two shifts conflict when `a.start < b.end + buffer and b.start < a.end + buffer`, with a 30-minute travel buffer by default.
- **Duplicate merging.** Two shifts are the same when start times are within 15 minutes, dates match, and the title similarity (`rapidfuzz.fuzz.token_set_ratio`) is at least 85, or the locations are within 1 km when both have coordinates. The newer copy points `merged_into_id` at the older one.
- **Recommendations.** Score = 0.35 interest match (shared tags over the volunteer's tags) + 0.25 availability fit + 0.2 distance score (1 at 0 km falling to 0 at 25 km) + 0.1 organization history (past attendance with that org) + 0.1 urgency (open spots and start within 7 days). Show the top two contributing reasons on the card.
- **Natural language search.** Parse dates and times with `dateparser`, map words to tags with a keyword table in `nlsearch.py` (for example "outdoors" to `outdoor`, "animals" to `animals`), detect "near <place>" for distance. Show the parsed filters as chips the user can remove.
- **Slot alerts.** During the diff step, a shift whose `filled` dropped below `capacity`, or a new shift matching the volunteer's interests and availability, creates a notification and a desktop alert through `desktop-notifier`.
- **Understaffing forecast.** For each upcoming shift, compare its current fill against the average fill curve of the same organization's past shifts at the same number of hours before start. If the projected fill at start is under 80 percent, flag it at risk 72 hours out.
- **Volunteer matching.** Run the recommendation score from the organizer side across the roster for one shift, exclude people with conflicts or under the minimum age, and return the top 10 with reasons.
- **Hours ledger.** `hash = sha256(prev_hash + canonical_json(user_id, shift_id, org_id, date, hours, verified_by, method))`. `verify_ledger()` walks the chain and reports the first broken link. Editing an entry appends a correction entry instead of changing the old one.
- **Help assistant.** A small TF-IDF written in pure Python over the bundled help articles. Tokenize, remove stop words, weight terms, return the best article and its most relevant paragraph. Works fully offline.
- **Scraper health.** `self_test()` runs each connector against its saved fixture at startup and after a failed live sync. If required fields go missing on the live page, mark the source `needs_repair` and show a banner.
- **Reliability score.** attended divided by (signed up minus cancelled more than 24 hours ahead), shown with the count so small numbers aren't misleading.

---

## 9. UX, help and accessibility

- Guided tour on first launch (step tooltips anchored to real elements), replayable from Help.
- Empty states on every list that say what to do next ("Connect a source to see openings").
- Help center articles: Getting started, Connecting SignUpGenius, Importing a spreadsheet, Understanding recommendations, Verifying hours, Running a report, Organizer quick start, Keyboard shortcuts, Privacy and your data, How Rally serves nonprofits.
- Accessibility settings: high contrast theme, text size (100 to 150 percent), reduced motion, dyslexia-friendly font option, focus outline always visible.
- All components keyboard reachable in a logical order, Radix or shadcn primitives for dialogs and menus, `aria-live` region for toasts and sync status, color never the only signal.
- jest-axe test on every route with zero violations.
- Spanish translation file (Stretch), with a language switch in Settings.

---

## 10. Security and reliability

- Credentials and API keys stored with `keyring` (Windows Credential Manager or macOS Keychain). The database only holds a reference name.
- SQLite `PRAGMA journal_mode=WAL` and `foreign_keys=ON`. Alembic migration on startup with a backup copy made first.
- Encrypted backup: `cryptography` Fernet with a key derived from the user's password by scrypt. One file to move between computers.
- Offline banner when the last sync failed for network reasons. Everything else keeps working from the database.
- Logging to a rotating file in the app data folder. A "Copy diagnostics" button in Settings.

---

## 11. Milestones

Each milestone lists what to build, how to know it is done, and who on the team owns it. Owners: **UI** (interface and UX), **Core** (services and data), **Sync** (connectors, worker, scheduler).

### M0. Scaffold and tooling (Core, everyone reviews)

Build: repo layout above, `main.py` with dev and built modes, Vite + React + TS + Tailwind app showing a placeholder, `Api.ping()`, `scripts/dev.py`, Ruff, ESLint, Prettier, pytest, Vitest, GitHub Actions running lint and tests, README with setup steps, `.env.example`, empty `docs/PROGRESS.md` and `LICENSES.md`.

Done when: `python scripts/dev.py` opens a window that shows "pong" from Python, `npm run dev` alone shows "pong (mock)", CI is green.

### M1. Data layer and demo data (Core)

Build: models, session with WAL, first Alembic migration, repositories, `seed_demo.py`, `load_demo_data` and `reset_demo_data` on the Api.

Done when: tests create a fresh database, seed it, and read back counts. Reset restores the same seed. Restarting the app keeps data.

### M2. Bridge, shell and navigation (UI + Core)

Build: envelope helpers, `AppError` codes, `client.ts` that unwraps envelopes and throws typed errors, `types.ts`, `mock.ts` with the same demo data shape, `events.ts` with `window.__rallyEmit`, sidebar with mode switch, routes for every screen as stubs, breadcrumbs, toast system, i18n setup, theme provider.

Done when: every route renders with real demo data through the bridge, keyboard navigation works across the sidebar, an error from Python shows as a friendly toast, a pushed test event shows a toast.

### M3. Connectors and sync (Sync)

Build: `base.py`, `registry.py`, CSV import with column mapping, iCal feed, Google Forms parser, SignUpGenius web connector in the worker process, SignUpGenius API connector behind a key check, `sync.py` pipeline, snapshots, retry and backoff, APScheduler jobs (every 30 minutes per source, configurable), `health.py`, robots.txt check and per-host rate limit, `scripts/make_fixture.py`.

Done when: every connector passes fixture tests with no network, a sync of a fixture source creates shifts, a second sync with one changed slot emits `slot.opened`, a failing connector backs off and shows `failing` status, killing the worker mid-sync leaves the database consistent.

### M4. Volunteer core (UI + Core)

Build: setup wizard, home dashboard, Discover with filters, opportunity detail, record and cancel signup, conflict detection, calendar views, .ics export, hours log, manual hours with both validation levels, goals, ledger hashing and `verify_ledger`.

Done when: the volunteer journey in section 12 works end to end on demo data, every form rejects each invalid case in section 6 with a clear message, the ledger test catches a tampered row.

### M5. Organizer core (UI + Core)

Build: org dashboard metrics, events and shifts builder, roster with search and reliability, import of an existing SignUpGenius sheet through the connector, verify hours, basic kiosk check-in by name search.

Done when: the organizer journey in section 12 works end to end on demo data, capacity can't drop below current signups, verified hours show the organizer's name and method.

### M6. Reports (Core + UI)

Build: report spec runner, all report types in section 7, builder UI with live chart preview, presets, CSV and PDF export.

Done when: each report type runs with every group-by option, a saved preset reruns identically, exported CSV opens in Excel with correct headers, PDF shows the chart and filters.

### M7. UX, help and accessibility (UI)

Build: guided tour, help center with all articles in section 9, help search, accessibility settings, keyboard shortcuts and the `?` overlay, empty states, loading skeletons, consistent spacing and type scale.

Done when: jest-axe passes on every route, the whole app can be used without a mouse, each screen has an empty state, the tour runs start to finish.

### M8. Security and reliability (Core)

Build: keyring storage, encrypted backup and restore, migration-on-startup with pre-migration copy, offline banner, logging and diagnostics, demo mode toggle in Settings.

Done when: no secret appears in the database file, backup from one profile restores into a fresh install, the app starts and works with the network disabled.

**Core checkpoint.** After M8 the app must run with no errors, offline, on a clean computer. Record a 2-minute screen capture of both journeys as the backup for the presentation.

### M9. Stretch features (all, in this order)

1. Slot alerts with desktop notifications (Sync)
2. Recommendations with reasons (Core + UI)
3. Natural language search with parsed filter chips (Core + UI)
4. Duplicate merging across sources (Sync)
5. Understaffing forecast and at-risk badges (Core + UI)
6. Volunteer matching for short shifts (Core + UI)
7. QR check-in: generate a QR per volunteer with `qrcode`, scan in the kiosk with a browser QR library and the webcam, fall back to typing the code (UI + Core)
8. Service letter PDF with ledger verification code (Core)
9. Help assistant with TF-IDF (Core + UI)
10. Scraper health monitor and repair banner (Sync)
11. SignUp.com connector (Sync)
12. Spanish translation (UI)

Each one ships with tests and a help article paragraph. Stop adding stretch items two weeks before the competition and switch to M10.

### M10. Packaging and competition prep (everyone)

Build: `scripts/build.py` with PyInstaller (one-folder build is more reliable than one-file with Playwright). Point Playwright at an installed Chrome or Edge (`channel="chrome"` or `"msedge"`) and fall back to a bundled Chromium. Test the build on a computer that has never had Python installed. Fill `LICENSES.md` with every library and license. Final README with install, run, demo mode and troubleshooting. Run the rubric checklist below. Take screenshots of every screen in both themes for slides.

Done when: the build runs on a clean machine with no internet in demo mode, every rubric line has evidence, and the team has rehearsed the run of show inside 7 minutes.

---

## 12. End-to-end journeys (acceptance tests)

**Volunteer.** Finish setup and connect a SignUpGenius fixture source and a club CSV. Get a slot alert for a Saturday food bank shift. Open it, see no conflict and the reasons it was recommended, mark as signed up. Check in at the kiosk, hours land as verified. Run "Fall hours by organization" and export a service letter PDF.

**Organizer.** Import the winter drive sheet. See a shift flagged at risk 72 hours out. Open matching and see the top volunteers with reasons. Run kiosk check-in. Build a report of hours and no-show rate by event and export it.

Automate both journeys as backend integration tests against demo data.

---

## 13. Rubric checklist (`docs/RUBRIC_CHECKLIST.md`)

| Rating sheet item | Points | Evidence to prepare |
| --- | --- | --- |
| Language selection | 5 | Slide: Python for scraping and data libraries, React + TypeScript for an event-driven, accessible UI, PyWebview for a lightweight cross-platform desktop app without a bundled browser engine. Use terms like separation of concerns, asynchronous I/O, type safety |
| Comments, naming, formatting | 5 | Docstrings and type hints everywhere, Ruff and Prettier in CI, one connector shown on a slide |
| Modular design | 10 | Connector strategy pattern, observer events, repository layer, separate worker process. Show the architecture diagram |
| UX design, journey, accessibility | 10 | Both journeys, design rationale for two modes, accessibility settings, axe results |
| Intuitive interface and instructions | 5 | Setup wizard, tour, empty states |
| Navigation and help | 5 | Sidebar, breadcrumbs, shortcuts, help center, help assistant (the "intelligent feature such as interactive Q&A" in the top band) |
| Input validation | 5 | Section 6, both levels, shown with one live example |
| Addresses the prompt | 10 | Recruit, organize, manage mapping, plus the "How Rally serves nonprofits" help article |
| Report | 10 | Report builder, presets, charts, CSV and PDF |
| Data storage | 5 | Schema slide, scoped lists and dataclasses, WAL and migrations |
| Delivery | 30 | Run of show below, every teammate speaks |
| Protocols | 10 | Up to 3 devices, no clicking links or QR codes on screen, no external speakers, nothing left behind |

### Seven minute run of show

| Time | Segment |
| --- | --- |
| 0:00 to 0:45 | Problem and the prompt's three verbs |
| 0:45 to 2:45 | Volunteer journey |
| 2:45 to 4:15 | Organizer journey |
| 4:15 to 5:15 | Reports and data storage |
| 5:15 to 6:15 | Architecture, language choice, validation |
| 6:15 to 7:00 | Stretch features and close |

---

## 14. Dependency list

Python: `pywebview`, `sqlalchemy`, `alembic`, `playwright`, `requests`, `apscheduler`, `icalendar`, `dateparser`, `rapidfuzz`, `keyring`, `cryptography`, `reportlab`, `qrcode`, `desktop-notifier`, `pyinstaller`, `pytest`, `ruff`.

Frontend: `react`, `react-dom`, `react-router-dom`, `@tanstack/react-query`, `tailwindcss`, Radix UI or shadcn/ui components, `recharts`, a calendar component (team's pick, must be keyboard accessible), a QR scanner library for the kiosk, `i18next` + `react-i18next`, `@phosphor-icons/react` (icons) and `motion` (animation, both added 2026-12-15 with the team's OK for the UI overhaul), `vitest`, `@testing-library/react`, `jest-axe`, `eslint`, `prettier`.

Check each license and record it in `LICENSES.md`.

---

## 15. Roadmap (slides and Q&A only)

- Map view of openings with offline fallback to the list
- Assisted signup that fills a source site's form and stops for the user to press Submit
- Encrypted database at rest with SQLCipher
- Reminder email drafts sent from the organizer's own email
- Google Forms and Sheets API for forms the club owns, with real response counts
- Optional local AI model for the help assistant
