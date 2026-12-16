---
title: Importing a spreadsheet
summary: Bring in a club's CSV file and match its columns.
screens: /sources
---

Many clubs keep their volunteer schedule in a spreadsheet. Save it as a CSV file (in Excel or Google Sheets, choose File, then Download or Save As, then CSV).

## Matching columns

In Sources, choose "Add source", then "Spreadsheet (CSV)", and pick your file. Rally Together shows the first rows and guesses which column holds each piece of information, such as the title, date, start and end times, organization and spots. Check each guess and fix any that are wrong. A title, a date, and start and end times (or one column with a time range) are required; Rally Together tells you if one isn't matched. If the sheet has no organization column, type the organization's name instead.

## What Rally Together accepts

Dates like 2026-11-14, 11/14/2026 or Nov 14 all work. Times like 9:00 AM or 09:00 work too. A row with a time range such as "9:00 AM - 12:00 PM" in one column is split for you. Rows Rally Together can't read are reported instead of silently dropped.

Organizers can import a sheet as an event from Events and Shifts, using "Import existing sheet".
