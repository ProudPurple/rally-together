---
title: Connecting SignUpGenius
summary: Add a SignUpGenius sheet by link or with your own API key.
screens: /sources
---

Rally Together can read SignUpGenius sheets in two ways. It only reads; it never signs you up or changes a sheet.

## With a public link

In Sources, choose "Add source", pick "SignUpGenius signup page" and paste the sheet's link. The link must start with https:// and point to signupgenius.com. Rally Together reads the public page, waits at least 3 seconds between requests to the same site, and follows the site's robots.txt rules.

## With your API key

If your group has a SignUpGenius Premium plan, choose "SignUpGenius API (Premium key)" and paste your key. Your key is stored in your computer's secure keychain (Windows Credential Manager or macOS Keychain), never in Rally Together's database.

## SignUp.com pages

SignUp.com works the same way. Choose "SignUp.com page" and paste the link to the public signup page; it must start with https:// and point to signup.com. Rally Together reads each date, time, item and how many spots are filled, and never signs anyone up.

## Keeping it up to date

Rally Together checks your sources when you open the Sources page and on a schedule you can set in Settings. When a full shift gets an open spot, Rally Together sends you an alert. If a source stops working, its card shows the error and Rally Together keeps the last good copy, so you can still see your openings offline.

## The same shift on two sites

Groups often post one shift on more than one site. When two sources list a shift on the same day, starting within 15 minutes, with a matching name or a location within 1 km, Rally Together shows it once. The shift says "Also listed on" and names the other site, and your calendar counts it only once.

## When a source needs repair

Sites change their pages. When a source can no longer be read, a "Needs repair" banner appears at the top of every screen and links to Sources. The source's card says whether Rally Together's own reader still passes its built-in test (so the page probably changed or moved) or failed it (so the problem is on our side and an update will fix it). If the link changed, choose "Fix link", paste the new one and choose "Save and try again". Your saved shifts stay in place the whole time.
