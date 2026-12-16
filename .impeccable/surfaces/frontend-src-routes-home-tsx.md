---
version: 1
slug: "frontend-src-routes-home-tsx"
primary_target: "frontend/src/routes/Home.tsx"
related_targets: ["frontend/src/routes/org/OrgDashboard.tsx"]
---

# Surface brief: Rally Together app (all screens)

Scope: every screen of the frontend (volunteer and organizer modes, Help, Settings, Setup, Kiosk, CheckIn) plus the mobile shell.
Mode: Operate.
Audience: FBLA judges watching a live demo (projector or shared laptop); inside the story, student volunteers and nonprofit organizers.
Job: show that every signup site lands in one place, that hours become verified, and that organizers can run events.
Constraints: PRODUCT.md (screen set, i18n, no emoji, AA contrast in light, dark and high contrast, mobile view kept, logo kept).

## Direction contract

THESIS: The category standard, done at Stripe Dashboard and Google Calendar craft. Refuses novelty for its own sake; the one idea it owns is Google-Calendar-style source color coding, so every signup site keeps its own color everywhere it appears.

OWN-WORLD: White surfaces on a cool near-white page, a light second-neutral sidebar, slate ink, one blue accent for actions and selection only, hairline borders with a soft offset shadow, 8px corners, one sans family (Segoe UI Variable) on a 1.125 to 1.2 scale with tabular figures, and a fixed set of source colors (SignUpGenius, SignUp.com, Google Forms, iCal, CSV, added by hand) used as calendar chips and row dots.

STORY: A judge sees the greeting and four key numbers, then the next shifts each tagged with the color of the site it came from, opens Discover and Calendar to see the same colors merged into one list and one month grid, and switches to Organizer to see the same calm system carry events, risk and check-in.

FIRST VIEWPORT: Home at 1280 by 820: left sidebar (logo, mode switch, nav), header row with "Welcome back, Jamie Rivera" and Log hours / Find an opening on the right, a row of four stat cards (verified hours, goal progress, upcoming shifts, connected sources), then a two-thirds "Your next shifts" list with source color dots and a one-third alerts card; suggestions follow below the fold.

FORM: canon (category standard), chosen by the user on the decision page; seed:f83f71e0101c7345.

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
