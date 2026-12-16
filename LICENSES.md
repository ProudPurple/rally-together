# Third-party licenses

Every library Rally uses, with its license. Update this file whenever a dependency is added.

## Python

| Library | Used for | License |
| --- | --- | --- |
| pywebview | Desktop window and JS bridge | BSD-3-Clause |
| SQLAlchemy | Database access | MIT |
| Alembic | Database migrations | MIT |
| requests | HTTP for feeds and Google Forms | Apache-2.0 |
| icalendar | Reading feeds and writing .ics exports | BSD-2-Clause |
| APScheduler | Background sync jobs | MIT |
| Playwright | Reading JavaScript-rendered signup pages | Apache-2.0 |
| keyring | OS keychain for API keys | MIT |
| ReportLab | Report and service letter PDFs with charts | BSD-3-Clause |
| Pillow (via ReportLab) | Image support for ReportLab | MIT-CMU (HPND) |
| cryptography | Encrypted backups (Fernet, scrypt) | Apache-2.0 or BSD-3-Clause |
| RapidFuzz | Fuzzy title matching for duplicate merging | MIT |
| qrcode | The kiosk's event check-in QR codes (SVG) | BSD-3-Clause |
| desktop-notifier | Windows and macOS desktop alerts | MIT |
| winrt-* (via desktop-notifier, Windows) | Windows notification API bindings | MIT |
| pytest (dev) | Backend tests | MIT |
| Ruff (dev) | Lint and format | MIT |
| PyInstaller (build) | Packaging the desktop app (`scripts/build.py`) | GPL-2.0-or-later with the bootloader exception (built apps may use any license) |
| pyinstaller-hooks-contrib, altgraph, pefile (build, via PyInstaller) | Packaging helpers | Apache-2.0 / GPL-2.0 (hooks), MIT, MIT |

### Bundled inside the built app (pulled in by the libraries above)

| Library | Pulled in by | License |
| --- | --- | --- |
| Python runtime | PyInstaller | PSF-2.0 |
| pythonnet, clr_loader | pywebview (Windows WebView2 window) | MIT |
| bottle, proxy_tools | pywebview | MIT |
| Mako, MarkupSafe | Alembic | MIT, BSD-3-Clause |
| greenlet | Playwright | MIT AND PSF-2.0 |
| Node.js (in Playwright's driver) | Playwright | MIT |
| tzlocal, tzdata | APScheduler | MIT, Apache-2.0 |
| python-dateutil | icalendar | BSD-3-Clause |
| urllib3, idna, charset-normalizer, certifi | requests | MIT, BSD-3-Clause, MIT, MPL-2.0 |
| cffi, pycparser | cryptography | MIT-0, BSD-3-Clause |
| jaraco.classes, jaraco.context, jaraco.functools, more-itertools, pywin32-ctypes | keyring | MIT, MIT, MIT, MIT, BSD-3-Clause |
| bidict, immutabledict | desktop-notifier | MPL-2.0, MIT |
| typing_extensions | several | PSF-2.0 |

### Not bundled

- The Microsoft Edge WebView2 runtime draws the window. It comes with Windows 11 and is not shipped
  with Rally Together.
- Reading signup pages uses the Edge or Chrome already installed. Only a build made with
  `python scripts/build.py --bundle-chromium` ships Playwright's Chromium (BSD-3-Clause, with
  third-party notices inside the `ms-playwright` folder).

## Frontend

| Library | Used for | License |
| --- | --- | --- |
| react, react-dom | UI | MIT |
| react-router-dom | Navigation | MIT |
| @tanstack/react-query | Data fetching and cache | MIT |
| @radix-ui/react-dialog | Accessible dialogs | MIT |
| recharts | Report chart preview | MIT |
| @phosphor-icons/react | Line icons (behind `components/Icon.tsx`) | MIT |
| motion (with framer-motion, motion-dom, motion-utils) | Tile entrances, sliding nav highlight, More sheet; off when Reduce motion is on | MIT |
| i18next, react-i18next | Interface text and translations | MIT |
| tailwindcss, @tailwindcss/vite | Styling | MIT |
| vite, @vitejs/plugin-react | Build and dev server | MIT |
| typescript | Type checking | Apache-2.0 |
| vitest, @testing-library/*, jsdom (dev) | Frontend tests | MIT |
| jest-axe (dev) | Accessibility tests | MIT |
| axe-core (dev, via jest-axe) | Accessibility rules engine | MPL-2.0 |
| eslint, typescript-eslint, eslint-plugin-react-hooks, eslint-plugin-react-refresh, prettier (dev) | Lint and format | MIT |
