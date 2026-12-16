# Fixtures

Saved content used by tests and connector self-tests. Tests never touch live sites.
Every name, organization and address here is fictional.

- `riverbend_shifts.csv`: a club spreadsheet export.
- `lakeside_calendar.ics`: a calendar feed.
- `googleform_bookdrive.html`: a public Google Form page (only the `FB_PUBLIC_LOAD_DATA_` script matters).
- `signupgenius_winterdrive.json`: what the SignUpGenius extraction script returns (the snapshot format).
- `signupgenius_winterdrive.html`: a page shaped like a SignUpGenius signup, for the optional browser test of the selectors.
- `signupgenius_winterdrive_changed.json`: same signup with one slot reopened, for the slot-alert test.
- `signupcom_winterdrive.json` / `.html`: a SignUp.com page for the same food bank. Its Saturday 9:00 coat sorting slot is the same shift as on the SignUpGenius sheet, for the duplicate-merging test.

Make a fixture from a real public page with `python scripts/make_fixture.py <type> <url> <name>`, then
replace any real names in it with fictional ones before committing.
