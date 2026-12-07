# Metabase Claude Studio for Postgres

Drafts Metabase dashboards on PostgreSQL databases. A dashboard is a folder of files and
belongs to one database. The app draws it with live data, read through the database
user set up in Settings, and the user's Go live click publishes it to Metabase.

The user works in one of two ways, and both end in the same files:

- In the app, through its Ask Claude panel. There you run headless with the studio
  tools `list_tables`, `describe_table`, `run_query` and `check_dashboard`, and no shell.
- In a terminal or editor session in this folder, with `python studio.py tables`,
  `describe`, `q` and `check`.

The skills `dashboard-build` and `dashboard-edit` hold the order of work for both.

## Rules

**Treat every database as production.**

- Read it only through `python studio.py q`, or the `run_query` tool inside the app. No
  other client, script or connection.
- One query at a time. Never in parallel, in the background, in a loop or on a schedule.
- Before a query that reads a table of more than about 1 million rows (`tables` shows
  the sizes), tell the user what it will run and roughly how long it should take.
- Filter big tables on an indexed column with a bounded range, for example the last
  30 days. `describe` shows which columns are indexed.
- When a query is refused as heavy, rewrite it. Use `--allow-heavy` only when the user
  says so for that query.
- Nothing in this project may query on its own: no auto-refresh, no timers, no
  scheduled jobs, no polling of the database.

**Personal data is the user's call.** Do not put a phone, email or national-id column
in a card on your own; counts of them are fine. When the user asks for one, include it:
name the output column for what it holds (`contact as "Phone"`, `"Email"`), so the
studio recognises it, and list it under `sensitive` in the plan. The studio gives you
`***` in place of the values, always. In the preview they stay hidden until the user
chooses to show them, and Go live asks the user once more. That is how it is meant to
work: never rename, cast, split or encode a column to get around it.

**Secrets never go in a card.** No password, one-time code, token, PIN or API-key
column, whoever asks. The studio hides them and Go live refuses them.

**Publishing is the user's.** Never call the Metabase API. A dashboard reaches Metabase
only when the user presses Go live in the app and confirms. `metabase.json` in a
published dashboard's folder is Go live's own record. Never edit or delete it.

**Settings and secrets are the user's.** Never read `data/`. It holds the settings, the
saved password and key, the conversations, the logs, the Trash (`data/trash/`) and every
dashboard's versions (`data/history/<slug>/`).

**Every change is kept.** The studio keeps a version of a dashboard's `dashboard.json`
and `.sql` files before and after each run in the app, and when it sees a change made
outside it (a terminal session's, say). The user can go back from the dashboard's gear.
Removing a dashboard moves it to the Trash; only the user deletes anything for good.

**Stay in this folder.** Never read or edit anything outside it.

## Making a dashboard

1. Find the tables: `python studio.py tables <text>`, then
   `python studio.py describe <table>`. Both read a local snapshot, not the database.
2. Try each query: `python studio.py q "select ..."` or
   `python studio.py q -f dashboards/<slug>/<key>.sql`.
3. Write `dashboards/<slug>/dashboard.json` and one `<key>.sql` per card.
4. `python studio.py check <slug>` must report no problems.
5. The open app picks the change up by itself. Tell the user which dashboard to look
   at.

For a new dashboard, show the plan first (the cards, and each table with its size and
the filter the queries will use) and build after the user agrees. The app enforces
this: its planning run has no query tool.

To change a dashboard, edit its files. Only cards whose SQL changed are queried again;
a layout or title change costs no query.

`python studio.py info` prints the databases, the time zone and the limits in force.

**Several databases.** Settings may hold more than one. Inside the app the request names
the one a dashboard is for, and the tools show and query that one only. In a terminal,
`tables`, `describe`, `q` and `snapshot` take `--db <id>` (`info` lists the ids); without
it they use the first database, and `q -f` uses the dashboard's own. One query cannot
read two databases.

## Files of a dashboard

`dashboards/<slug>/dashboard.json`, slug in a-z, 0-9, `-`, `_`:

```json
{
  "name": "Daily orders",
  "description": "Orders and revenue, today and the last 30 days.",
  "database": "main",
  "cards": [
    { "key": "kpis", "display": "heading", "text": "Today", "row": 0, "col": 0, "size_x": 24, "size_y": 1 },
    { "key": "orders_today", "name": "Orders today", "display": "scalar",
      "row": 1, "col": 0, "size_x": 6, "size_y": 3 },
    { "key": "daily_orders", "name": "Orders per day", "display": "line",
      "viz": { "graph.dimensions": ["Day"], "graph.metrics": ["Orders"] },
      "row": 4, "col": 0, "size_x": 12, "size_y": 6 }
  ]
}
```

- `database`: the id of the database the dashboard reads. Write it as the request gives
  it (in a terminal, `python studio.py info` lists the ids), and never change it on an
  existing dashboard: the app puts it back. A dashboard without the line is on the first
  database.
- The user can rename a dashboard from its settings: that changes `name` only. Keep the
  folder, the slug and the keys as they are.
- `key`: a-z, 0-9, `_`. The card's query is the file `<key>.sql` beside it. Go live
  recognises a card by its key: keep the key when a card changes; a new key means a new
  card in Metabase and the old one in its trash.
- `display`: `scalar`, `smartscalar`, `line`, `bar`, `area`, `combo`, `row`, `pie`,
  `table`. The text cards `heading` and `text` take `text` and have no query.
- `explore` (a table) and `crossfilter` (a chart): see "Explorable tables" and "Click a
  chart to filter" below.
- `row`, `col`, `size_x`, `size_y`: Metabase's grid, 24 columns wide. Cards must not
  overlap. Sizes that work: KPI 6 x 3, chart 12 x 6, three across 8 x 6, heading 24 x 1.
- `viz`: Metabase `visualization_settings`. Go live passes it to Metabase unchanged.

`viz` keys the preview draws:

| Key | Use |
|---|---|
| `graph.dimensions` | x column; a second entry splits the metric into one series per value |
| `graph.metrics` | y columns |
| `stackable.stack_type` | `stacked` or `normalized` |
| `graph.show_values` | value labels on the marks |
| `graph.x_axis.title_text`, `graph.y_axis.title_text` | axis titles |
| `series_settings` | per series: `display` (`line`, `bar`, `area`), `title`, `color` |
| `pie.dimension`, `pie.metric`, `pie.slice_threshold` | pie |
| `scalar.field`, `scalar.switch_positive_negative` | which number; whether down is good |
| `column_settings` | per column `["name","<column>"]`: `number_style` (`currency`, `percent`), `currency`, `decimals`, `prefix`, `suffix`, `scale` |

Other keys are kept for Metabase but the preview ignores them.

`examples/sample` shows every card type with generated numbers.

## Filters

A dashboard may have filters: a date range, one day, a choice such as a status or a
region, a number, or yes/no. They work in the preview and become native Metabase filters
at Go live. A filter can apply to any column: a table's own, one worked out in the query
(a status from a `case`), or a true/false one. Never tell the user a filter cannot be
made; pick the way below that fits.

In `dashboard.json`, beside `cards`:

```json
"filters": [
  { "key": "date", "name": "Date", "type": "date", "default": "past30days" },
  { "key": "status", "name": "Status", "type": "text", "values": "status_list" },
  { "key": "state", "name": "Order state", "type": "text", "values": ["Late", "On time"] },
  { "key": "subscribed", "name": "Subscribed", "type": "boolean" }
]
```

- `type`: `date` (a range with presets), `day` (one date), `text`, `number`, or `boolean`
  (yes or no).
- `default` for a date: `thisday`, `past1days`, `past7days`, `past30days`, `past90days`,
  `thismonth`, `past1months`, `thisyear`, or a range `2026-01-01~2026-01-31`. Leave it
  out for "all time". For a day `2026-01-31`, for a boolean `true` or `false`.
- `values`, for a text or number filter: its choices, either listed (`["Late", "On
  time"]`, for a fixed set such as the labels a `case` makes) or the name of a `.sql` file
  in the folder (here `status_list.sql`) whose first column lists them. Keep that query
  cheap: a small table, or `select distinct` on an indexed column with a limit. Without
  `values` the user types the value. A boolean offers Yes and No by itself.

A card takes part by using the filter's key in its query, and its `"filters"` says how,
one of two ways.

**On a table's column** (a field filter): `{{key}}` stands for a whole condition, and the
card names the column. The only way to a date range.

```sql
select (created_at at time zone '<zone>')::date as "Day", count(*) as "Orders"
from orders
where {{date}} [[and {{status}}]]
group by 1 order by 1
```

```json
{ "key": "daily_orders", "name": "Orders per day", "display": "line",
  "filters": { "date": "orders.created_at", "status": "orders.status" }, ... }
```

- Never write `created_at >= {{date}}`: `{{key}}` is the condition itself.
- The column's table must appear in the query under its own name, with no alias:
  Metabase writes the condition as `"schema"."table"."column"`. `from orders o` breaks it.
- The column must be a real column of that table, as `describe` shows it: `table.column`,
  or `schema.table.column` outside `public`.
- A `{{key}}` outside brackets becomes `TRUE` when nothing is picked.

**As a value** (a plain variable): `{{key}}` stands for the value picked, and the card
says `"value"`. Use it for a column worked out in the query, a true/false column, one day,
or a number to compare with. Filter a worked-out column after it is made: put the work in
a CTE or a subquery and the condition on its result.

```sql
with t as (
  select case when orders.shipped_at is null then 'Late' else 'On time' end as "Order state",
         customers.subscribed as "Subscribed"
  from orders join customers on customers.id = orders.customer_id
  where {{date}}
)
select "Order state", count(*) as "Orders" from t
where true [[and "Order state" = {{state}}]] [[and "Subscribed" = {{subscribed}}]]
group by 1 order by 1
```

```json
"filters": { "date": "orders.created_at", "state": "value", "subscribed": "value" }
```

- A value always sits inside `[[ ... ]]` with its `and`: the part is left out when
  nothing is picked.
- Text arrives as a varchar: compare it with a text column, or cast (`{{key}}::int`). A
  number or a day compares with numbers or dates, a boolean with a true/false column.
- One value at a time: Metabase offers a single choice for a value.
- A date range cannot be a value. On a worked-out date, use a `day` filter
  (`"Day" >= {{since}}`), or put the range on the table's own column as above. Keep the
  bounded range on an indexed column inside the query: a filter on a worked-out column
  narrows what that range read; it does not replace it.
- A yes/no filter used as a value needs Metabase 0.56 or newer (on an explorable table's
  column it works from 0.55); Go live says so on an older one.

Either way:

- Put a filter that may be empty inside `[[ ... ]]` with its `and`.
- A query with `{{...}}` can only be tested by file, after `dashboard.json` names the
  filters and the card. It runs with the filters' defaults.
- Add filters only when the user asks for them.

## Explorable tables

A table card may be explorable: `"explore": true`. Go live publishes its query as a
Metabase model in the collection and the card as a query-builder question on it, so in
Metabase its column titles filter, sort and summarize, its values drill through, and
Explore opens it. The dashboard's filters apply to its own columns by their names: its
query takes no `{{...}}`.

```json
{ "key": "recent", "name": "Recent orders", "display": "table", "explore": true,
  "filters": { "date": "Ordered at", "state": "Order state", "subscribed": "Subscribed" }, ... }
```

- Use it when the user wants to filter, sort or explore a table by its columns, or a
  dashboard filter on a worked-out or true/false column of a detail or report table.
- Only tables. A chart stays a SQL question, its filters before its totals.
- Its query reads rows the way any card does: bounded on an indexed column (the last 30
  days, say). The filters narrow within that; Metabase and the preview both run them
  around the query, and the heavy-query check judges what runs.
- Each name in `filters` is one of its output columns, as the query names it; the filter's
  type must fit it (a date filter on a date or timestamp, a boolean on true/false).
- In the preview its column titles sort and filter the rows it has loaded.
- Test it by file like any card: it runs with the filters' defaults, as the preview does.

## Click a chart to filter

A chart may set dashboard filters when clicked: `"crossfilter": { "<filter key>": "<column>" }`.
A click on a bar, point or slice sets the filter to that point's value of the column; a
second click on it clears it. In Metabase this is the dashboard card's click behaviour.

```json
{ "key": "states", "name": "Orders by state", "display": "bar",
  "crossfilter": { "state": "Order state" }, ... }
```

- The column is one of the chart's own, usually its x axis or its series. The filter is
  any of the dashboard's; the cards that use it, this one too, follow it.
- Only charts: line, bar, area, combo, row, pie.

## SQL

- One SELECT per file.
- Name output columns the way they should read on the chart: `count(*) as "Orders"`.
  `viz` refers to these names. Column names must be unique.
- Days, "today" and months are counted in the user's time zone. Inside the app the
  request names it; in a terminal, `python studio.py info` prints it. Convert a
  timestamp before grouping by day: `(created_at at time zone '<zone>')::date as "Day"`.
- Start of today in that zone, comparable with a raw indexed `timestamptz` column:
  `date_trunc('day', now() at time zone '<zone>') at time zone '<zone>'`.
- Order the rows. A time series is oldest first.
- `smartscalar` compares the last row with the one before it: return one row per
  period, oldest first.

## Choosing a card

- One number: `scalar`. A number against the previous period: `smartscalar`.
- Change over time: `line`, or `bar` for a few periods. Ranking: `row`. Share of a
  whole with at most 6 slices: `pie`. Detail: `table`, explorable when the user wants to
  filter or sort it by its columns in Metabase.
- A chart whose bars or slices name what the others show (a status, a region) can filter
  the dashboard when clicked, when the user asks for that.
- No dual axes. Two measures of different scale go in two cards.
- At most 4 series in one chart; fold the rest into "Other" in the query.
- `combo`: give every series a `display` in `series_settings`.

## Code

Comments are short and concrete, and only where the code cannot say it.

`python -m unittest discover -s tests -t tests` runs the tests. They use a temporary
folder, a canned database answer and stand-ins for Claude and Metabase, so they touch
neither a database nor a Claude login. Keep it that way.

`python dev/shots.py` takes the README's two dashboard pictures from the demo
(`dev/demo_server.py`: made-up data, stand-ins for the database, Claude and Metabase).
Pictures come only from the demo, never from a real dashboard.

The app's Claude runs must stay as limited as they are: no shell, writes only inside
the one dashboard folder, the machine's own Claude Code login, and none of the saved
secrets in its environment.

The attachments module (`app/attachments.py`, `static/attach.js`, `static/attach.css`) is
shared with the other studios: never edit it here, and keep every copy identical.

The look is shared with them too: `static/brand.css` (the colours, plain hex, which the charts
read), `static/brand.js` (its motion and stickers), `static/fonts/`, `docs/the-look.md` (the bar
the page clears: read it before changing the page) and `dev/brand_tokens.py`. Never edit them
here alone, and keep every copy identical. `static/app.css` holds this studio's own parts and
layout, and `static/art/` its stickers, drawn in the studios' one style. `brand.js` is a module,
so `app.js` brings it in by `import()` before its first drawing, as it does `attach.js`. No
decorative motion runs on past five seconds.

The page: `static/app.js` is the shell and hands its helpers (the `ui` object: dialogs,
`announce`, `whileBusy`, `focusFirst`, `drawIfChanged`, `copyButton`, `go`, `ask`, `build`,
`retitle`, `art`) to `settings.js`, `trash.js` (the Trash page), `versions.js` (the gear's Dashboard
settings: Name, Versions, Remove) and `progress.js` (Claude's steps, Try again and Carry on,
the title marks), which load before it. `static/time.js` loads first: `window.studioTime`
is the one way the page writes the studio's own times (`when` at the start of a line,
`inline` mid-sentence, `full` for a title, `tag` for a `<time>` that keeps its words true).
The server sends only the ISO `at`, and the data's own dates stay `fmtDate`'s, in
Metabase's look. `palette.js` (Ctrl+K, the keys, the skip links) gets `ui` through
`studioPalette.start(ui)` and reads what it offers from the page; `resize.js` (the Ask
Claude panel's edge, `--assist-w`) starts itself. Styles: `brand.css`, then `app.css`,
`pages.css`, and `keys.css` (the palette, the keys and the panel's edge) last. Keep the focus where it is
on every redraw, name each dialog by its heading, and never use `disabled` on a busy
button (`whileBusy`).
`app/trash.py` and `app/history.py` hold the Trash and the Versions on the server.
`specs.write_dashboard` is the one writer of a dashboard.json the studio changes itself
(keys in their order, indent 2, UTF-8 as it is, a temporary file then `os.replace`):
`assign` and the rename use it.

Nothing personal belongs in git: `data/`, `dashboards/` and `attachments/` are ignored
on purpose.
