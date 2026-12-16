# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

(A React UI running inside a PyWebview desktop window on Windows; it is also viewable in a browser with a mock backend.)

## Users

- **Primary audience for the UI: FBLA judges** at the 2026-27 Coding & Programming event, watching a live 7-minute demo, often on a projector or a shared laptop screen. They score user experience (journey, accessibility, intuitive UI, navigation and help, input validation), functionality and code quality. The interface has to read at a glance from across a table or a room.
- **Users inside the story:** high school volunteers who track shifts and verified service hours, and nonprofit organizers who run events, rosters and check-in.

## Product Purpose

Rally Together pulls volunteer openings from outside signup sites (SignUpGenius, SignUp.com, Google Forms, calendar feeds, CSV) into one place, and gives nonprofit organizers tools to recruit, organize and manage volunteers. Event topic: "Serving the Community: Nonprofit Volunteer Management". Success means a judge sees the whole volunteer and organizer journey working, offline, with no errors.

## Positioning

One desktop app that merges every signup site a student already uses, with a tamper-evident verified-hours ledger and organizer tools (fill forecasting, matching, a check-in kiosk with per-event QR codes) on the same data.

## Operating Context

- Demo at a competition venue where internet is unreliable: everything runs offline from the local database and fictional demo data.
- Two modes in one app: Volunteer (Home, Discover, Calendar, Hours Log, Reports, Sources) and Organizer (Dashboard, Events and Shifts, Volunteer Roster, Check-In Kiosk, Reports, Sources), plus Help and Settings.
- A mobile view toggle switches the desktop window to a phone layout.

## Capabilities and Constraints

- Keep the current screen set and features; overhauls are visual and interaction work, not new features.
- All interface text goes through `frontend/src/i18n/`; no hard-coded strings.
- No emoji or non-ASCII symbols in the UI. No em-dashes in UI copy.
- Volunteers see only "Verified" and "Self" hour badges. No interest-match labels, no keyboard-shortcut overlay ("?" opens Help), no sync buttons, month-only calendar with no export, no personal QR codes.
- Settings keeps theme choice (light, dark, high contrast), text size, reduce motion, easier-to-read font and always-show-focus options.
- Stack is fixed: React 19, Vite, TypeScript strict, Tailwind v4, Radix Dialog, TanStack Query, Recharts, Phosphor icons, Motion. Ask before adding other dependencies.

## Brand Commitments

- Name "Rally Together" and the two-linked-rings logo mark stay unchanged.
- The mobile view stays as a feature.
- Standing visual preference (chosen 2026-12-16 over two bolder directions): the category-standard clean dashboard, executed at full craft. Quality bar: Stripe Dashboard and Google Calendar / Classroom.

## Evidence on Hand

- Fictional demo data only (three fictional nonprofits, fictional people). Never use real names, emails or phone numbers.
- Screenshots in `docs/screenshots/`; rubric evidence in `docs/RUBRIC_CHECKLIST.md`.

## Product Principles

1. Legible at demo distance: the important number or action on each screen is obvious in two seconds.
2. Works offline and never shows a raw error; every failure has a next step.
3. Volunteer and organizer views feel like one product.
4. Accessibility is part of the score: keyboard-only use, visible focus, screen-reader labels.

## Accessibility & Inclusion

WCAG 2.1 AA contrast in every theme, every screen usable by keyboard alone with visible focus, labels for screen readers, reduced-motion support.
