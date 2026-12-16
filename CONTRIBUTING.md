# Contributing to Rally Together

Project rules for everyone working on the code. Read these before changing anything.

Rally Together (called Rally in code) is our FBLA 2026-27 Coding & Programming entry. It is a desktop app that pulls volunteer signups from outside sites (SignUpGenius, Google Forms, calendar feeds, CSV) into one place, and gives nonprofit organizers tools to recruit, organize and manage volunteers. The full plan is in `docs/BUILD_PLAN.md`. Read it before starting any milestone.

## Event facts that drive every decision

- Topic: "Serving the Community: Nonprofit Volunteer Management". The app must help nonprofits recruit, organize and manage volunteers, for both volunteers and organization leaders.
- The app must run standalone with no programming errors. Venue internet may be unreliable, so everything must work offline from the local database and demo data.
- Judges score code quality (language choice, comments and naming, modular design), UX (journey, accessibility, intuitive UI, navigation and help, input validation), functionality (prompt coverage, customizable reports, data storage) and delivery. See the rubric map in `docs/BUILD_PLAN.md`.

## Stack (do not swap without asking)

- Desktop shell: PyWebview
- Frontend: React + Vite + TypeScript (strict), Tailwind, Radix UI or shadcn/ui primitives for accessible components, React Router, TanStack Query, Recharts
- Backend: Python 3.12, plain Python service modules behind one `Api` class exposed through pywebview `js_api`
- Storage: SQLite through SQLAlchemy 2.x, Alembic migrations, WAL mode
- Scraping: Playwright (Python) for JavaScript-rendered sites, `requests` for static ones like Google Forms
- Scheduling: APScheduler
- Packaging: PyInstaller
- Tests: pytest (backend), Vitest + Testing Library + jest-axe (frontend)
- Formatting and lint: Ruff (lint + format) for Python, ESLint + Prettier for TypeScript

Ask before adding any dependency that is not listed in `docs/BUILD_PLAN.md`.

## Commands

- `python scripts/dev.py` starts the Vite dev server and opens PyWebview pointed at `http://localhost:5173`
- `cd frontend && npm run dev` runs the UI alone in a browser with the mock API (no Python needed)
- `pytest` runs backend tests
- `cd frontend && npm test` runs frontend tests
- `ruff check . && ruff format --check .` and `cd frontend && npm run lint`
- `python scripts/build.py` builds the PyInstaller app

## Code rules

- Every public Python function and class has a docstring and type hints. Every exported TypeScript function and component has a short JSDoc comment. Comments explain why, not what.
- Name the design pattern in the docstring where one is used (strategy for connectors, observer for sync events, repository for data access). Judges score "advanced programming knowledge".
- React never talks to the database or scrapers directly. All calls go through `frontend/src/api/client.ts`, which calls `window.pywebview.api`. The method list in `backend/api.py` is the contract between frontend and backend. Change it only together with `frontend/src/api/types.ts` and `frontend/src/api/mock.ts`.
- Every bridge method returns the envelope `{ok: true, data}` or `{ok: false, error: {code, message, field?}}`. Never let a Python exception reach the UI unhandled.
- All user input is validated twice: format checks and meaning checks (see Validation in the plan). Validation lives in `backend/services/validation.py` and is mirrored in the UI with the same messages.
- All interface text goes through the i18n files in `frontend/src/i18n/`. No hard-coded strings in components.
- Every screen must be usable by keyboard alone, with visible focus, labels for screen readers, and WCAG 2.1 AA contrast.

## Scraping rules

- Order of preference for every source: official API, then exports or feeds (CSV, iCal), then reading public pages.
- Read only public pages or the user's own account. Never submit a form, click a signup button or create anything on an outside site.
- Respect robots.txt, wait at least 3 seconds between requests to the same host, and cache results.
- Keep CSS selectors in `backend/scrapers/selectors/*.json`, not in code.
- Tests never touch live sites. Use saved HTML fixtures in `backend/scrapers/fixtures/`.

## Safety and data rules

- Never commit secrets. Passwords and API keys go in the OS keychain through `keyring`. `.env.example` lists names only.
- Demo data is fictional. Do not use real people's names, emails or phone numbers in seed data or fixtures.
- Do not delete user data in migrations. Write a reversible migration for every schema change.

## How to work

1. Work one milestone at a time from `docs/BUILD_PLAN.md`. Before coding, list the files you will touch.
2. Write or update tests with each change. A change is done only when `pytest`, `npm test` and the linters are clean.
3. Update `docs/PROGRESS.md` at the end of each milestone: what was built, what is left, known bugs.
4. Keep commits small with clear messages.
