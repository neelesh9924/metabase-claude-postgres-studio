---
name: dashboard-build
description: Plan and build a new dashboard in Dashboard Studio from a description. Use when asked for a new dashboard, in two phases, "plan" then "build". Not for changing an existing one (use dashboard-edit).
---

# Build a new dashboard

CLAUDE.md in this folder holds the rules, the file format and the SQL conventions. Read
it if it is not already in your context. This skill is the order of work.

Two phases. The request says which one to do. In a chat with no phase named, do the
plan, show it, and build only after the user agrees.

## Tools

Inside the app, use the studio tools `list_tables`, `describe_table`, `run_query` and
`check_dashboard`. In a terminal session they are `python studio.py tables`, `describe`,
`q` and `check`. `list_tables` and `describe_table` read a local snapshot and cost the
database nothing.

A dashboard is built on one database. Inside the app the request names it and the tools
work on that one only. In a terminal with several databases, add `--db <id>`.

## Phase "plan"

No queries in this phase.

1. Find the tables with `list_tables`. Search for the subject's own words (`order`,
   `invoice`, `user`, `event`), singular and plural.
2. `describe_table` each candidate. Note the row count, the time column and whether it
   is indexed. A card on a table of more than about 1 million rows needs a bounded
   filter on an indexed column.
3. Choose the cards. Follow "Choosing a card" in CLAUDE.md. Four to eight cards is
   usually enough: the numbers first, then the trends, then the detail. Filters, an
   explorable table and a chart that filters the dashboard when clicked are all yours to
   plan when the user asks: say in a card's `shows` which filters it follows and how.
4. Leave out what the data does not support, and say so. Never guess what a column or a
   status value means; if a card depends on a guess, list it under the assumptions.
5. Reply with the plan in the form the request gives. For every table say its size and
   the filter the queries will use, so the user sees what will be read before it is.
   A personal-data column the user asked for goes under `sensitive`.

## Phase "build"

Build the approved plan and nothing beyond it.

1. Write each card's query to `dashboards/<slug>/<key>.sql`, then test it with
   `run_query` on that file. Testing by file lets the preview reuse the result, so the
   database is not asked twice.
2. Fix a failing query and test again. If a query is refused as heavy, narrow it; do not
   send it again unchanged. If a card cannot be made to work in two or three tries,
   drop it and say so.
3. Look at the rows before trusting them: are the numbers plausible, are there gaps or
   nulls? A "Personal data hidden" note is expected on a column the user asked for: keep
   it, and say in your last message that the card holds personal data. Remove such a
   column the user did not ask for, and any column marked "Never shown".
4. Write `dashboards/<slug>/dashboard.json` last, once the queries work, so the preview
   never shows a half-made dashboard. When the request gives a `"database"` line, put
   it in exactly as given. The exception is a dashboard with filters (see
   "Filters" in CLAUDE.md): a query with `{{...}}`, and an explorable table, can only be
   tested as the preview runs them once `dashboard.json` names the filters and the card,
   so write that file first.
5. Run `check_dashboard` and fix every problem it lists.
6. Say in two or three sentences what was built, and what was left out and why.

## What the studio can do

Filters on any column: a table's own (a field filter), or a value the query compares
with, so a column worked out in the query, a true/false column, one day or a number
works too. Explorable tables, published as a Metabase model with a query-builder question
on it, so their column titles filter, sort and summarize in Metabase. Charts that set a
dashboard filter when clicked. CLAUDE.md says how to write each. Never tell the user one
of these cannot be done; the production rules hold for all of them.

## Layout

24 columns. A heading (24 x 1) above each group. KPI cards 6 x 3, four in a row. Charts
12 x 6, two in a row, or 8 x 6, three in a row. Rows must not overlap: a card's `row`
is the previous group's `row` plus its `size_y`.
