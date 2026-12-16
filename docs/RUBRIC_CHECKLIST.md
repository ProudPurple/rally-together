# Rubric checklist

Every line of the FBLA Coding & Programming rating sheet (`BUILD_PLAN.md` section 13), with where the evidence is
and what is still left for the team. Screenshots are in `docs/screenshots/` (`light/`, `dark/`, `contrast/`,
`mobile/`). They were taken from the packaged app (`dist/RallyTogether/RallyTogether.exe`) on demo data.

| Rating sheet item | Points | Evidence | Status |
| --- | --- | --- | --- |
| Language selection | 5 | Python for scraping, data and PDF libraries (Playwright, SQLAlchemy, ReportLab); React + TypeScript (strict) for an event-driven, accessible UI with type safety; PyWebview for a light desktop app that uses the system WebView2 instead of shipping a browser engine. Separation of concerns: UI, bridge contract (`backend/api.py` = `frontend/src/api/types.ts`), services, connectors. Browser scraping runs in a separate process so the window never freezes. | Ready (slide to write) |
| Comments, naming, formatting | 5 | Docstrings and type hints on every public Python function (Ruff `D` and `ANN` rules enforced); JSDoc on exported components; Ruff, ESLint and Prettier clean. Slide candidate: `backend/scrapers/ical_feed.py` (short, complete connector). | Ready |
| Modular design | 10 | Strategy pattern: connectors (`scrapers/base.py`, `registry.py`) and report types (`services/reports.py`). Observer: `events.py` event bus feeding the UI, desktop alerts and toasts. Repository layer: `db/repositories.py`. Separate worker process: `worker/scraper_process.py`. Layer list in `docs/ARCHITECTURE.md`. | Diagram slide to draw |
| UX design, journey, accessibility | 10 | Both journeys automated in `tests/backend/test_journeys.py`. Two modes (Volunteer / Organizer) with their own navigation. Accessibility settings: high-contrast theme, text size, reduced motion, easier-to-read font, always-visible focus. jest-axe runs on every route (`frontend/src/routes/routes.test.tsx`). AA contrast ratios in ARCHITECTURE.md. Mobile view. Screenshots in three themes. | Ready |
| Intuitive interface and instructions | 5 | Setup wizard (6 steps, demo-data option), 7-step guided tour, an empty state with a next step on every list screen, inline help text on forms. | Ready |
| Navigation and help | 5 | Sidebar with mode switch, breadcrumbs, keyboard shortcuts (article "Using Rally Together with a keyboard"), `?` button opening the help article for the current screen, help center with 10 articles, and the offline help assistant ("Ask a question", TF-IDF in `services/help_assistant.py`), which is the "interactive Q&A" feature in the top band. | Ready |
| Input validation | 5 | `backend/services/validation.py` (format and meaning checks) mirrored in `frontend/src/lib/validation.ts` with the same messages. Live example for the demo: Hours Log > Log hours, enter 30 hours ("Hours must be between 0.25 and 24.", a format check), then pick tomorrow's date ("You can't log hours for a future date.", a meaning check). Signing up for two overlapping shifts shows the shift-conflict check. | Rehearse the live example |
| Addresses the prompt | 10 | Recruit: Discover, slot alerts, volunteer matching, at-risk forecast. Organize: events and shifts builder, imports from SignUpGenius, SignUp.com, Google Forms, iCal and CSV, duplicate merging. Manage: roster with reliability, QR kiosk check-in, verified hours, hash-chained hours ledger. Help article "How Rally Together serves nonprofits". | Ready |
| Report | 10 | Report builder with five report types, group-by and filters, live chart preview, presets, CSV and PDF export, plus the service letter PDF with the ledger check (`services/reports.py`, `services/exports.py`). | Ready |
| Data storage | 5 | SQLite through SQLAlchemy 2 models, WAL mode and foreign keys, Alembic migrations run at startup with a pre-migration copy, dataclasses for report specs and connector results, encrypted backup file, API keys in the OS keychain. | Schema slide to draw |
| Delivery | 30 | Run of show below. Every teammate speaks. | Team to rehearse |
| Protocols | 10 | Up to 3 devices; no clicking links or QR codes on screen (the kiosk QR is only shown, never scanned during judging); no external speakers; nothing left behind. The app works with no internet. | Team to check on the day |

## Before the event

- [ ] Copy `dist/RallyTogether-windows.zip` to the presentation laptop and to a USB stick as a backup.
- [ ] Run it on a computer that has never had Python installed, with Wi-Fi off. Finish setup with demo data and walk
      both journeys.
- [ ] Open a `rallytogether://checkin?event=1` link on that laptop (Win+R, paste, Enter) to confirm Windows opens the
      app on the Check In screen.
- [ ] Trigger one real desktop notification (a slot alert) on that laptop.
- [ ] In Settings choose **Reset demo data** right before presenting.
- [ ] Record the 2-minute screen capture of both journeys as a fallback.
- [ ] Rehearse the run of show inside 7 minutes, with a timer.

## Seven minute run of show

| Time | Segment | Screens |
| --- | --- | --- |
| 0:00 to 0:45 | Problem and the prompt's three verbs | Title slide |
| 0:45 to 2:45 | Volunteer journey | Home, Discover, Opportunity, My Calendar, Hours Log, Check In |
| 2:45 to 4:15 | Organizer journey | Organization Dashboard (at-risk shift), Find volunteers, Check-In Kiosk, Volunteer Roster |
| 4:15 to 5:15 | Reports and data storage | Reports (build, chart, export PDF), schema slide |
| 5:15 to 6:15 | Architecture, language choice, validation | Architecture slide, live validation example |
| 6:15 to 7:00 | Stretch features and close | Mobile view, high-contrast theme, help assistant |
