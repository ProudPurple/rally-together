# Architecture

See `BUILD_PLAN.md` section 3 for the layered design. This file records decisions as they are made.

## Layers as built (M0 to M9)

- `main.py` builds the services and opens the PyWebview window. It subscribes to the `EventBus` and forwards every event to the window with `window.__rallyEmit(...)`.
- `backend/api.py` is the bridge contract. Every public method is wrapped by `bridge_method`, so it always returns `{ok, data}` or `{ok, error: {code, message, field, details?}}`. State lives in underscore attributes because pywebview exposes public attributes to JavaScript.
- `backend/services/*` are plain modules that take a SQLAlchemy `Session`. Data access goes through `backend/db/repositories.py` (repository pattern).
- `backend/scrapers/*` are connectors behind `Connector` (strategy pattern), registered in `registry.py`. `polite.py` enforces robots.txt and a 3-second gap per host. CSS selectors live in `scrapers/selectors/*.json`.
- `backend/worker/scraper_process.py` runs browser connectors in a spawned child process with a timeout. The child never touches the database, so killing it cannot leave the database half-written.
- `backend/services/sync.py` is the pipeline: fetch, snapshot with hash, normalize, upsert, mark missing shifts removed, emit events, back off on failure.
- Settings (mode, theme, text size) are kept in `settings.json` next to the database so they work before setup.
- The frontend uses hash routing so the built `index.html` works when loaded from disk.
- Organizer services: `events_admin.py` (events, shifts, attendance, verify; every change audited) and `kiosk.py` (name search within 12 hours, check-in, undo).
- `reports.py` runs report specs; each report type is a `ReportType` strategy (group-bys, metrics, collect, measure). `exports.py` writes CSV and ReportLab PDFs.
- `help_assistant.py` is a pure-Python TF-IDF index over `frontend/src/help/articles/*.md`, the same files the UI bundles. `config.help_articles_dir()` finds them in a PyInstaller build too (`scripts/build.py` bundles the folder).
- `backup.py` encrypts the database and settings into one file. `db/session.py` makes consistent snapshots with SQLite's backup API, saves a pre-migration copy and swaps a restored file in.
- M9 services:
  - `dedupe.py` merges the same shift listed by two sources (same day, starts within 15 minutes, and a fuzzy title match of 85+ with RapidFuzz or locations within 1 km). The newer copy points at the older one through `merged_into_id` and is hidden everywhere; the kept shift lists the other sites in `also_on`. Copies are released when the original goes away.
  - `forecast.py` builds fill curves per organization from signup and cancel times (share of final signups present N hours before start) and projects each shift in the next 72 hours. Under 80% projected is at risk. A scheduler job runs every 30 minutes and emits `forecast.at_risk` once per shift.
  - `matching.py` scores roster people for a shift (interest 0.35, availability 0.25, distance 0.2, history 0.1, urgency 0.1), excluding people already on it, busy then, or under age. Assigning is allowed only on Rally-run or demo shifts and is audited.
  - `notifications.py` is an observer on the event bus that turns `slot.opened` (volunteer mode) and `forecast.at_risk` (organizer mode) into desktop notifications with desktop-notifier, on a background thread, behind the `desktop_alerts` setting.
  - `kiosk.py` makes one QR code per event with a shift within 12 hours (qrcode, as an SVG image). It holds `rallytogether://checkin?event=<id>`. `deeplink.py` registers that link type for the current Windows user at startup (HKCU, no admin) and turns a link passed to `main.py` into the `/checkin/<id>` screen; only that exact form is accepted. The screen checks the local volunteer in for their shift at that event. Personal codes from the first M9 pass were removed (migration `0003` drops `users.checkin_code`; `0002` still adds it for older databases on the way up).
  - `health.py` runs every connector's self-test against its saved fixture at startup. A failing reader marks its sources needs-repair; the UI shows a banner and a repair panel that tells "site changed" from "reader broken". Sync also marks a source needs-repair when required fields come back empty.
- `logging_setup.py` writes a rotating log in the app data folder; `diagnostics.py` builds the masked "Copy diagnostics" report.

## Packaging (M10)

- `scripts/build.py` makes a PyInstaller one-folder build (`dist/RallyTogether/`) and zips it. One-folder starts faster than one-file and keeps Playwright's Node driver as plain files beside the exe.
- Files the backend opens by path are bundled as data under the same relative paths, so `__file__`-based paths and `sys._MEIPASS` both resolve: the built UI, help articles, Alembic migrations (the `.py` version files are read by Alembic, not imported), scraper selectors and the self-test fixtures. `backend` is collected as submodules because the worker imports connectors by name.
- Browsers: connectors try the installed Edge, then Chrome, then Playwright's Chromium. `--bundle-chromium` ships that Chromium in `ms-playwright/` beside the exe, and `config.use_bundled_browsers()` points `PLAYWRIGHT_BROWSERS_PATH` there at startup (a value the user set wins).
- The window uses the system WebView2 runtime, so no browser engine ships with the app.
- The app icon is drawn from the logo's shapes with Pillow at build time, so the build needs no SVG renderer.

## Decisions

- **QR check-in is per event, not per person.** Rally Together is a desktop app with no website, so the QR holds a `rallytogether://` link that opens the app on whatever device scans it. The check-in then lands in that device's own database. On the shared demo laptop that is the same database; across devices it would need the sync planned in later work. A second link opened while the app is running starts a second window (no single-instance handoff yet).

- **Times.** Stored as naive UTC by `UTCDateTime` and returned as ISO strings with an offset. The UI formats them in local time.
- **Ledger.** A single global hash chain over all hours entries, in id order. Corrections are appended with `corrects_id`; superseded entries are excluded from totals.
- **Validation codes.** Validation errors use rule codes (`HOURS_RANGE`, `SHIFT_CONFLICT`, ...) as the envelope `code`. The UI mirrors the format checks in `frontend/src/lib/validation.ts` with the same messages under `errors.<CODE>` in `en.json`. Backend messages are English for now; adding interpolation values to the envelope is the path to a full Spanish translation (M9).
- **Signups on source sites.** For shifts that come from a source, Rally records the signup but does not change `filled`, because the source owns that count. For Rally-run shifts (no source) Rally keeps the count.
- **Demo sources** have `config.demo = true`; sync skips them.
- **Backups exclude secrets.** API keys stay in the OS keychain and are not put in backup files, so a file that leaves the computer never carries a key. After a restore on another computer, keys are re-entered in Sources.
- **Offline.** Only failures that mean "can't reach the internet" set the offline flag, so a broken page layout or a rejected key doesn't show an offline banner.
- **Pie charts** are offered only for counts and totals (a pie of rates is meaningless), with at most 8 slices; the rest fold into "Other".

## SignUpGenius API

The public docs at developer.signupgenius.com publish only the base URL (`https://api.signupgenius.com/v2/k/`), the `user_key` query parameter and a `user/profile/` sample call. The signup and slot endpoints are not published there (they may be behind the docs sign-in). Following the plan's rule to implement only documented endpoints, `signupgenius_api.py` verifies the key with `user/profile/` and then explains that slots come from the signup page connector. When the team gets the endpoint reference, add the fetch and a fixture.

## SignUpGenius page selectors

`scrapers/selectors/signupgenius.json` was written against a fixture shaped like a signup page, not a live page (`verified_against_live_page: false`). Before the competition, run `python scripts/make_fixture.py signupgenius_web <public signup url> sug_live.json`, fix the selectors if the normalizer fails, replace real names in the saved file with fictional ones, and flip the flag.

## SignUp.com page selectors

`scrapers/selectors/signupcom.json` was written against a fictional fixture (`signupcom_winterdrive.html`), not a live page (`verified_against_live_page: false`). Before the competition, capture a public SignUp.com page with `scripts/make_fixture.py signupcom <url> suc_live.json`, fix the selectors if needed, replace real names with fictional ones, flip the flag, and fill in the SignUp.com row of the terms-of-use review below. Until then the connector should be described as a preview.

## Terms-of-use review (web connectors)

| Site | Reviewed by | Date | Result |
| --- | --- | --- | --- |
| SignUpGenius | | | |
| Google Forms | | | |
| SignUp.com | | | |

## Visual design

The look is a clean, standard dashboard (chosen 2026-12-16 on a side-by-side page of three directions; the team picked the familiar one on purpose). Its quality bar is Stripe's dashboard and Google Calendar / Classroom. The picked sketch is kept in `.impeccable/mocks/decision/canon.html`, the direction contract in `.impeccable/surfaces/`, and the full design system in `DESIGN.md`. It replaced "Slate workspace" (navy sidebar).

- A light sidebar (`#F1F4F8`), one step cooler than the page, with an icon and label for every link. The current page sits on a raised white tile with blue text and a bolder icon, so it is shown by shape and weight as well as color.
- A cool near-white page (`#F6F8FA`), white cards with a hairline border and a soft offset shadow, slate text (`#1A1F36`), and one accent: blue (`#2563EB`) for primary buttons, links, selection and progress bars only.
- The one signature is source colors, the way Google Calendar colors calendars: SignUpGenius, SignUp.com, Google Forms, iCal and CSV each keep one color (`--color-src-*`, `lib/sourceColor.ts`) as a dot on every badge, list row and calendar entry. A dot always sits next to the source's name, so color is never the only cue.
- Dashboards open with a row of key numbers (`StatCard`: label, large tabular number, optional thin progress bar), then lists. Home lists the next shifts with a calendar-style date block and the source of each; the Organization Dashboard lists shifts at risk as rows next to upcoming events.
- One sans family (Segoe UI Variable, Display for headings), a tight 1.125 to 1.2 type scale, tabular figures for numbers. Windows system fonts, so nothing downloads and the app works offline.
- Corners: 6px controls, 8px cards, 12px sheets and dialogs.
- Motion only shows a change of state: the sidebar and mobile tab highlight slide to the new page in 200ms, and the mobile More sheet slides up. Reduce motion (or the Windows setting) turns both off. The earlier staggered tile fade-in was removed.
- New text keeps the earlier rules: no emoji, no non-ASCII symbols, no em-dashes.

Icons come from Phosphor (`@phosphor-icons/react`) behind `components/Icon.tsx`; animation uses Motion (`motion`). Both were added 2026-12-15 with the team's OK.

Contrast ratios (light theme): ink on page 15.3, on card 16.2, on sunken 14.9; muted text on page 6.3, on card 6.7; button text on blue 5.2; blue links on card 5.2, on page 4.9; blue on its tint 4.6; sidebar text 8.1, current link 6.7; ok 5.8, warn 6.0, danger 5.8 on their tints. White on each source color: 5.2 to 7.6. Dark theme: ink 15.3, muted 7.9, accent 7.3, sidebar text 9.8. High contrast keeps black, white and yellow, and draws every source dot in white. All tokens are in `frontend/src/styles/index.css`.

## Mobile view

`components/MobileShell.tsx` replaces the sidebar layout when `settings.mobile_view` is on; `Banners.tsx` holds the status banners and the view toggle both layouts share. `Api.update_settings` resizes the PyWebview window (`window_size()` in `api.py`) so Tailwind's breakpoints see a phone-width viewport, instead of faking it with a narrow frame inside a wide window.

## Chart colors

Charts use a validated categorical order (`--color-series-1` to `--color-series-8` in `index.css`), with separate steps for the light and dark surfaces.
- It was checked with a palette validator for lightness band, chroma, colorblind separation of adjacent colors (worst protan delta E 11.8) and normal-vision separation.
- Four light-mode slots are under 3:1 against white. To compensate, every chart shows the full data table under it, and pie charts have a legend with labels.
- Single-series bar and line charts use series 1 only and have no legend.
- PDF charts use the same light-mode colors.
