---
name: Rally Together
description: Every volunteer signup site in one calm desktop dashboard, with verified hours and organizer tools.
colors:
  page: "#f6f8fa"
  surface: "#ffffff"
  sunken: "#f3f5f8"
  ink: "#1a1f36"
  muted: "#525c6e"
  line: "#e3e8ee"
  field: "#8a94a6"
  accent: "#2563eb"
  accent-strong: "#1d4ed8"
  accent-ink: "#ffffff"
  accent-soft: "#eaf1fe"
  ok: "#1b6b3a"
  ok-soft: "#e3f5e9"
  warn: "#8a4b08"
  warn-soft: "#fdf0d8"
  danger: "#b42318"
  danger-soft: "#fdecea"
  focus: "#2563eb"
  side: "#f1f4f8"
  side-ink: "#3e4a5e"
  side-strong: "#1a1f36"
  side-sunken: "#e6ebf2"
  src-signupgenius: "#c2410c"
  src-signupcom: "#0f766e"
  src-googleforms: "#7e22ce"
  src-ical: "#0369a1"
  src-csv: "#a21caf"
  src-rally: "#475569"
typography:
  display:
    fontFamily: "Segoe UI Variable Display, Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 650
    lineHeight: 1.25
    letterSpacing: "-0.015em"
  stat:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "2rem"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.025em"
    fontFeature: "tnum"
  headline:
    fontFamily: "Segoe UI Variable Display, Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 600
    lineHeight: 1.375
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  small:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.43
  label:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.33
rounded:
  sm: "4px"
  md: "6px"
  lg: "8px"
  2xl: "12px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "20px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.accent-ink}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
  button-primary-hover:
    backgroundColor: "{colors.accent-strong}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
  button-secondary-hover:
    backgroundColor: "{colors.sunken}"
  button-ghost:
    textColor: "{colors.accent}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
  button-danger:
    textColor: "{colors.danger}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.lg}"
    padding: "20px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "10px 16px"
  badge:
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "2px 10px"
  source-badge:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "2px 8px"
  nav-link:
    textColor: "{colors.side-ink}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  nav-link-active:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.accent-strong}"
---

# Design System: Rally Together

## Overview

**Creative North Star: "The Merged Calendar"**

Rally Together is the category-standard dashboard, built to the craft of Stripe's dashboard and Google Calendar. It does not chase novelty. White cards sit on a cool near-white page. A light sidebar sits one step cooler. Slate ink carries the text, and one blue carries every action and selection.

The one idea the system owns is source color. Each signup site keeps one color everywhere it appears: as a dot on a badge, a dot in a list row, and a filled chip in the month grid. A judge can follow one site from Home to Discover to Calendar by color alone, but the site name always sits beside the dot.

Everything else stays quiet so that idea and the key numbers read from across a room. The system ships in three themes (light, dark, high contrast) and every text pair meets WCAG 2.1 AA.

**Key Characteristics:**
- Cool near-white page, white cards, hairline borders, a soft two-layer shadow.
- One blue accent, used only for actions, links, selection and progress.
- Fixed source colors per signup site, always paired with the site's name.
- One sans family (Segoe UI Variable), weight for hierarchy, tabular figures for numbers.
- Small corners: 6px controls, 8px cards and dialogs, 12px mobile sheets.
- Motion only shows a change of state.

## Colors

A calm slate-and-white palette with one blue, plus a fixed set of saturated source colors that act as data, not decoration.

### Primary
- **Action Blue** (#2563eb): primary buttons, links, the current-day circle, progress bars, checkbox fill, and the focus ring in light mode. Nothing decorative.
- **Pressed Blue** (#1d4ed8): primary button hover, the active sidebar link text, accent badge text.
- **Blue Tint** (#eaf1fe): ghost button hover, accent badges, text selection, the Education category tile.

### Neutral
- **Cool Page** (#f6f8fa): the app background.
- **Card White** (#ffffff): cards, inputs, dialogs, the mobile tab bar.
- **Sunken** (#f3f5f8): row hover, progress track, neutral badges, outside-month calendar cells, loading skeletons.
- **Slate Ink** (#1a1f36): all primary text and headings.
- **Muted Slate** (#525c6e): secondary lines, labels, timestamps.
- **Hairline** (#e3e8ee): card borders, dividers, calendar grid.
- **Field Gray** (#8a94a6): input borders, card hover border, empty-state dashed border, scrollbar thumb.
- **Sidebar** (#f1f4f8) with **Sidebar Ink** (#3e4a5e), **Sidebar Strong** (#1a1f36) for the logo and hover text, and **Sidebar Sunken** (#e6ebf2) for the mode switch track and link hover.

### Status
- **Ok** (#1b6b3a on #e3f5e9): verified hours, open spots, healthy sources.
- **Warn** (#8a4b08 on #fdf0d8): full shifts, failing sources.
- **Danger** (#b42318 on #fdecea): errors, invalid fields, schedule clashes, danger buttons.

### Source colors
- **SignUpGenius** (#c2410c), **SignUp.com** (#0f766e), **Google Forms** (#7e22ce), **iCal** (#0369a1), **CSV** (#a21caf), **Added by hand** (#475569). White text on each passes AA. These stay the same in light and dark and turn white in high contrast.

### Themes
Dark mode swaps to a near-black page (#0e1117), dark cards (#161b22), light ink (#eef1f6), a lighter blue accent (#7aa7ff) and a yellow focus ring (#ffd166). High contrast uses pure black, white text and borders, a yellow (#ffff00) accent, a cyan (#00ffff) focus ring, no shadows, and black calendar chips with a white edge. All values live in `frontend/src/styles/index.css`.

### Named Rules
**The One Blue Rule.** Blue means "you can act here" or "this is selected". If an element is blue and does nothing, it is wrong.

**The Named Dot Rule.** A source color never appears without the source's name next to it, or a legend on the same screen. Color is never the only cue.

**The Fixed Source Rule.** Each signup site has exactly one color, read through `sourceColor()`. Never pick a source color inline or reuse one for something else.

## Typography

**Display Font:** Segoe UI Variable Display (fallback Segoe UI, system-ui) for h1 to h3, tracked at -0.015em.
**Body Font:** Segoe UI Variable Text (fallback Segoe UI, system-ui, sans-serif). Windows system fonts, so nothing downloads and the app works offline.

Hierarchy comes from weight and a tight 1.125 to 1.2 step, not from size jumps or a second family. Numbers that line up (stats, tables, times, the date block) use tabular figures.

### Hierarchy
- **Display** (650, 1.75rem, 1.25, -0.015em): the page h1 in `PageHeader` and the Home greeting. One per page.
- **Stat** (600, 2rem, 1.25, tight, tabular): the value inside a `StatCard`.
- **Headline** (600, 1.125rem): card and section h2s, opportunity card titles. The calendar month title steps up to 1.25rem.
- **Body** (400, 1rem, 1.5): list titles at 600, form labels at 500, paragraphs at 400.
- **Small** (400 to 600, 0.875rem): secondary lines, stat labels, help text, breadcrumbs.
- **Label** (600, 0.75rem): badge text. Table column headers use this size in uppercase with wide tracking.
- Sidebar links run at 0.9375rem, 600. The date block uses 0.8125rem for weekday and month around a 1.5rem day number.

### Named Rules
**The Weight Not Size Rule.** Separate levels with weight (400, 600, 650) before reaching for a bigger size.

## Layout

A fixed 256px sidebar on the left, then a content column capped at 72rem (max-w-6xl) with 32px side padding and 64px bottom padding. A slim top row holds the mobile-view toggle and the round help button.

Dashboards open with a header row (h1 left, actions right), then a row of four stat cards (two columns below the lg breakpoint, four above), then a two-thirds and one-third split (`lg:grid-cols-[2fr_1fr]`) for the main list and a side card. Grid gaps are 16px. Cards pad 20px. List rows pad 14px vertically and divide with hairlines.

The mobile view replaces the sidebar with a sticky top bar, 16px side padding, and a five-slot bottom tab bar; the remaining pages live in a bottom sheet behind "More". The window itself resizes to phone width so Tailwind breakpoints apply for real.

## Elevation & Depth

Mostly flat with one soft shadow. Cards, secondary and primary buttons, the active sidebar tile, the mode switch pick and the round header buttons all carry the same card shadow over a hairline border. Overlays (dialogs, the mobile More sheet) use a larger shadow over a dimmed scrim.

**Shadow Vocabulary**
- **Card** (`0 1px 1px rgb(26 31 54 / 0.04), 0 2px 6px -1px rgb(26 31 54 / 0.08)`): every resting surface that lifts off the page. Dark: `0 1px 2px rgb(0 0 0 / 0.3), 0 2px 8px -2px rgb(0 0 0 / 0.5)`. High contrast: none.
- **Overlay** (Tailwind shadow-2xl): dialogs and the mobile sheet only.
- **Tab bar** (`0 -4px 20px rgba(20,27,38,0.08)`): the mobile bottom bar, casting upward.

### Named Rules
**The Border Plus Shadow Rule.** A lifted surface always has both the hairline border and the card shadow. Never a shadow alone, never a heavier shadow on a resting card.

## Shapes

Small, consistent corners. Controls (buttons, inputs, badges, nav links, calendar chips, category tiles) use 6px. Cards, panels, empty states, error panels and dialogs use 8px. The mobile More sheet uses 12px on its top corners. Icon buttons, the today circle, source dots, progress bars and the sheet handle are fully round.

Borders are 1px hairlines. An invalid input switches to a 2px danger border. Empty states use a dashed Field Gray border.

## Components

### Buttons
Compact and solid. Four variants share one shape: 6px corners, 600 weight, 8px by 16px padding (4px by 12px and 0.875rem at small size), 8px gap for an icon.
- **Primary:** Action Blue fill, white text, blue border, card shadow. Hover: Pressed Blue.
- **Secondary:** white fill, ink text, hairline border, card shadow. Hover: Sunken.
- **Ghost:** no fill, blue text. Hover: Blue Tint.
- **Danger:** no fill, danger text and border. Hover: danger tint.
- **States:** press moves the button down 1px; disabled drops to 60% opacity with a not-allowed cursor; focus shows the global 3px ring at 2px offset. Router links styled as buttons use the same `buttonClass()`.

### Cards
White, 8px corners, hairline border, card shadow, 20px padding. Opportunity cards add a 40px category tile (soft status tint plus icon) and a source badge in the top row; the whole card is one link, the border darkens to Field Gray on hover and a 3px focus ring wraps the card when its link has focus.

### Stat Card
The dashboard's key-number tile: a small 600 muted label, the value in Stat type, an optional 6px progress bar (blue on Sunken, round), and an optional muted note.

### Badges
Small pills with 6px corners, 0.75rem 600 text, 2px by 10px padding, optional 14px icon. Tones: neutral (Sunken), accent (Blue Tint), ok, warn, danger (tint fill with a matching border). Every badge carries text. Volunteers see only "Verified" and "Self" hour badges.

### Source Badge and Source Dot (signature)
A white badge with a hairline border, a 10px round dot in the source color, and the source's name at 0.8125rem 600. In the month grid the same color becomes a filled chip with white text (6px corners, time in tabular 600); a schedule clash adds a 2px danger outline. Legends repeat dot plus name.

### Date Block
Google Calendar style day label, 48px wide: weekday (0.8125rem, 600, muted, uppercase), day number (1.5rem, 600, tabular, ink), month (0.8125rem, muted). The full date is in screen-reader text.

### Inputs
White fill, Field Gray 1px border, 6px corners, 10px by 16px padding, ink text. Label above at 500 weight; help and error text below at 0.875rem, wired by `aria-describedby`. Error: 2px danger border plus an alert icon and message. Checkboxes use the native control tinted with the accent.

### Navigation
- **Sidebar:** 256px, Sidebar fill with a hairline right edge. Logo and name on top, then a two-option mode switch (Sunken track, white pick with card shadow), then icon plus label links (18px Phosphor icons). Help and Settings sit below a divider at the bottom.
- **Active link:** a white tile with hairline border and card shadow behind the link, Pressed Blue text, and a heavier icon stroke, so the state reads by shape and weight too. The tile slides to the new link in 200ms.
- **Mobile tab bar:** five slots, each a 32px by 56px icon pill over a 0.75rem label; the active pill fills blue and its label goes bold. The pill slides between tabs.

### Feedback
Loading shows three pulsing Sunken bars. Errors show a danger-tint panel with a title, the message and a retry button. Empty states show a dashed panel with what to do next.

## Do's and Don'ts

### Do:
- **Do** use Action Blue (#2563eb) only for actions, links, selection and progress.
- **Do** read source colors through `sourceColor()` and always put the source name next to the dot.
- **Do** give every lifted surface both the hairline border (#e3e8ee) and the card shadow.
- **Do** use tabular figures for stats, tables, times and dates.
- **Do** keep corners at 6px for controls, 8px for cards and dialogs, 12px for sheets.
- **Do** pair every status color with text or an icon.
- **Do** check every new color pair for AA in light, dark and high contrast, and add the token to all three theme blocks.
- **Do** limit motion to showing a change of state, and let Reduce motion turn it off.

### Don't:
- **Don't** add a second accent color or use blue as decoration.
- **Don't** invent a new source color or reuse a source color for anything else.
- **Don't** show color as the only signal for a source, a status or a clash.
- **Don't** add a second font family or download web fonts; the app must work offline.
- **Don't** use emoji, non-ASCII symbols or em-dashes in interface text.
- **Don't** use heavy or hard offset shadows, gradients, or large corner radii on cards.
- **Don't** add small uppercase kicker labels above headings.
- **Don't** hard-code text; every string goes through `frontend/src/i18n/`.
