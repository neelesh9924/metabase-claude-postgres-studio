# Metabase Claude Studio for Postgres

Describe a dashboard in plain words. Claude Code drafts it on your PostgreSQL database,
you look at it with real data on your own PC, and one click publishes it to Metabase as
a native dashboard.

It is for Metabase installs that do not have Metabase's own AI or MCP features, such as
the open-source edition. All it needs from Metabase is an API key.

Runs only on your machine. Not affiliated with Metabase, Anthropic or PostgreSQL.

![A dashboard beside the Ask Claude panel](docs/img/dashboard-light.png)

The numbers in these pictures are made up.

## What you need

- Windows 10 or 11, with Chrome or Edge.
- Python 3.11 or newer.
- [Claude Code](https://code.claude.com/docs/en/setup), installed and signed in (`claude`
  works in a terminal).
- One or more PostgreSQL databases. A user that can only read is the safe choice.
- For publishing: Metabase 0.55 or newer, with an API key. Checked on 0.55 and 0.65. A
  yes/no filter that a query uses as a value needs 0.56 or newer.

## Start

1. Clone this repository.
2. Double-click `Launch Metabase Claude Studio.vbs`. The first start builds `.venv` in a
   console window (once, needs the internet), then opens the app in its own window.
3. The app opens on its setup page:
   - **Databases:** give the first one a name, fill it in, press "Test connection",
     "Add", then "Read the table list". More can be added later.
   - **Metabase:** the address and an API key, "Check", then pick the collection for new
     dashboards and the Metabase database that matches yours. This can wait until you
     want to go live.
   - **Claude:** it finds Claude Code by itself. "Check the sign-in" sends one short
     request.

![The settings page](docs/img/settings.png)

For a desktop shortcut and a taskbar pin, see [docs/SHORTCUT.md](docs/SHORTCUT.md).
From a terminal instead: `python studio.py` prints a link and opens it in a browser tab.

Closing the window stops everything. Starting it again while it runs opens a second
window onto the same app.

## Use

**A new dashboard.** Press "New dashboard". It opens its own screen: describe the
dashboard there. Claude first answers with a plan: the cards, and the tables it will read
with the filter it will use. Nothing is read from the database until you press "Build
this dashboard". When it is built, the dashboard opens with the Ask Claude panel beside
it for changes.

**Drafts.** From your first message the conversation is a draft, listed in the sidebar.
It is kept until you build it or remove it yourself, across reloads and restarts, and
you can have several. Building a draft turns it into the dashboard, with the
conversation attached.

![Two drafts in the sidebar, one being planned](docs/img/drafts.png)

![Claude's plan, waiting for the Build button](docs/img/plan.png)

**A change.** Open a dashboard and type the change. Changes run directly.

**Attachments.** Give Claude any file with your message: the paperclip, a drop onto the
panel, or a paste. A CSV, an Excel or Word file, a PDF or a picture of the dashboard you
want: Claude reads it for that message and the later ones of the same conversation (an
Excel workbook as one block of CSV rows per sheet). Up to 12 files and 70 MB a message,
25 MB a file. They are kept in `attachments/`, a folder per conversation, and a run can
read only its own conversation's. A sent file's chip opens a picture or a PDF and
downloads anything else.

**Several databases.** Add more under Settings > Databases, each with its own
connection, schemas and table list. With more than one, the New dashboard screen asks
which database the dashboard is for. A dashboard stays on that database: Claude sees
and queries only that one, the preview reads only that one, and Go live publishes it on
the Metabase database you matched to it. A database cannot be removed while a dashboard
is on it, and one query cannot read two databases.

![Choosing the database for a new dashboard](docs/img/databases.png)

**Filters.** Ask for "a date filter and a status filter" and the dashboard gets a filter
row: a date range with presets, one day, dropdowns, text and number boxes, and Yes/No.
They filter the preview and become native Metabase filters at Go live. A filter can work
on any column: a table's own, one the query works out (a status from a `case`), or a
true/false one; on a worked-out column Claude filters after the query has made it. A
dropdown's choices are a fixed list, or taken as they were when you last opened the
dashboard here, so opening the list in Metabase runs nothing. Metabase counts days in its
own report time zone. Go live warns when it differs from the studio's, so that a date
filter means the same days in both.

**Explorable tables.** Ask for a table you can filter and sort by its columns, and Claude
makes it explorable. Go live publishes its query as a Metabase model, in the same
collection, with the card as a query-builder question on it. In Metabase a click on one
of its values filters by it (is, is not), and opened from its title the table's column
titles have the full menu: filter by this column, sort, distribution, summarize. From
Metabase 0.65 its column titles also sort it right on the dashboard. The dashboard's
filters apply to its own columns, worked-out and true/false ones too. In the preview its
column titles sort and filter the rows it has loaded.

**Click to filter.** A chart can filter the dashboard: click a bar, point or slice and the
dashboard's filter takes its value; click it again to clear it. It works the same in the
preview and, as the card's click behaviour, in Metabase.

![A dashboard filtered by a click on a store's bar and by Yes for club members, its explorable table filtered from the Cake column's title](docs/img/filters.png)

**Personal data.** Columns that look like personal data (phone, email, national id) come
back hidden as `***`. Ask for such a column and Claude includes it; the card then offers
"Show", which asks you before the values appear, and "Hide" takes them back. Go live
lists the personal data a dashboard would publish and waits for your tick. Passwords,
one-time codes, tokens, PINs and API keys are never shown and never published.

![The question before personal data is shown](docs/img/personal-data.png)

While Claude works the panel lists each step ("Still on this step" when one takes a
while), and Stop ends it at once. A request that stopped or failed offers **Try again**
(the same words), **Carry on** (from where it stopped, when it had already changed the
dashboard) or **Build again**. The window's title starts with "● Working" during a run;
one that ends while you are in another window leaves "✓ Ready" or "! Needs you" there
until you come back. Each card has Table, SQL and Refresh tools (move the mouse over the
card). The SQL view has Copy, and so has each of Claude's replies and plans; the square
button beside Open in Metabase copies the dashboard's Metabase link. Times read as "Just
now", "5:43 pm", "Yesterday, 5:43 pm" or "27 Oct, 5:28 pm" (with the year when it is not
this one); the pointer on one shows the full date. A card whose query failed or looks heavy
offers **Ask Claude to fix**: it adds a request naming the card and its error (or asking for
a lighter query) after the words already in Ask Claude's box, and waits for you to send it.

**Go live** publishes the open dashboard to Metabase. It first shows what will happen,
and nothing is sent until you confirm. A later Go live updates the same dashboard. The
label beside the title says where a dashboard stands: "Not live" (built here, not
published yet), Live, "Changes not live", or what became of it in Metabase (trashed,
deleted, moved).

**Dashboard settings.** The gear beside Go live opens them. **Name** renames the dashboard:
only its title changes, its folder and its address stay, and the rename is kept as a
version, so Go back undoes it. Metabase keeps the old name until the next Go live, which
renames it there too. **Versions** lists the states of the dashboard's files: before and
after each of Claude's changes, and changes made to them outside the studio. **Go back**
returns to one, and is kept as a version itself, so it can be undone; "Live" marks the
version Metabase was last sent. The newest 50 are kept, and the live one. Remove is there
too.

**The Trash**, beside Settings. A removed dashboard (with its conversation, attached files
and versions) or draft, and a cleared conversation ("Clear this conversation" at the top
of Ask Claude), go there. **Put back** returns one as it was; **Delete forever** and
**Empty trash** ask first and name what goes. Metabase is not touched.

![The Trash, with a removed dashboard and a draft](docs/img/trash.png)

**Keyboard and screen readers.** The focus stays where it is while the page updates,
dialogs are named by their heading, and Claude's steps, removals and results are read
out. On a laptop (900 to 1180 px wide) Ask Claude opens as a drawer from its button.
**Ctrl+K**, or the search button beside light and dark, jumps to a dashboard, a draft, a
page or an action. Alt+N starts a new dashboard, Ctrl+/ goes to Ask Claude, Alt+↑ and
Alt+↓ step through the dashboards, and **?** lists every key; the first Tab reaches links
that skip to the dashboard or to Ask Claude. Drag the Ask Claude panel's left edge to make
it wider or narrower, or focus it and use the arrow keys, Home and End; the width is kept.
A right-click (or the menu key, or Shift+F10) on a dashboard or a draft in the sidebar, a
card, Claude's reply, an attached file, a version, a Trash entry or a database in Settings
lists what its own buttons do, Remove or Delete last; each does exactly what its button does.

## How it stays safe

**The database**

- Every query is checked to be one SELECT, then run as a subquery inside a read-only
  transaction, with a time limit (30 s by default) and a row cap. Only one query runs
  at a time, however many databases are set up.
- A query the planner rates as heavy is not run until you press "Run anyway". Claude
  cannot override that.
- Values in columns that look like personal data are hidden, and shown only on your own
  word, card by card. Claude gets `***` in their place either way, and has no way to
  give that word itself. Columns are told by their name, so a personal column with an
  unrelated name is not caught. Values you chose to show are kept in the local result
  cache like any other result, and dropped from it when you hide them again.
- Secrets (passwords, one-time codes, tokens, PINs, API keys) are never shown, and a
  card that has one cannot be published.
- Nothing runs on its own. The database is queried only when a card with a new query is
  shown, when you press Refresh, or when Claude tests a query for a request you made.
  Results are kept on disk, so reopening the app costs no query. An explorable table with a
  date filter is asked once for its columns' types (`LIMIT 0`: no row is read).
- An explorable table's filters run around its query, as they do in Metabase. The query
  keeps its own bounded range on an indexed column, and the heavy-query check judges the
  query as it runs, filters and all.
- Every query is written to `data/logs/queries.log` with its source.

**Claude**

- Runs headless (`claude -p`) with the sign-in you already use in a terminal.
- Its tools: list tables, describe a table, run a query, check a dashboard, read files
  in this folder, and write inside the one dashboard folder it is working on.
- No shell, no files outside this folder, nothing from `data/`, no Metabase access.
- A plan cannot run queries at all. A build may run at most 40 per request.

**Metabase**

- Go live writes only into the one collection you chose, and uses only the Metabase
  database you matched to the dashboard's own. Before any write, every recorded id is
  checked to sit in that collection. An explorable table's model goes there too.
- It reads Metabase's version first. A piece that version cannot run is named before
  anything is written, so nothing is half-published.
- It runs no query. Metabase runs the cards when someone opens the dashboard there.
- The API key stays with the local server. The page and Claude never get it.

**The local server**

- Listens on 127.0.0.1 only, and answers only the window the launcher opened: every
  request needs that launch's session cookie, and other sites' requests are refused.
- A file named by a request (the page's own files need no cookie) or by Claude is
  checked as text before the disk is touched: a path to another computer
  (`//host/share`) never reaches Windows, which would connect to it and offer your
  Windows sign-in.

## Preparing Metabase

Not required, but it keeps the key's reach small:

1. Give the studio its own collection and its own group. Let the group curate that
   collection and write SQL questions on the databases you will use.
2. Create the API key in that group (Admin > Settings > Authentication > API keys).
3. For the Metabase database connection itself, a read-only database user, and in
   "Additional JDBC connection string options":
   `options=-c%20statement_timeout%3D30000%20-c%20default_transaction_read_only%3Don`

Metabase adds the rights of its "All Users" group to every key. The Metabase "Check"
in Settings tells you when a key can reach more than you meant.

## Where your data lives

| Folder | Holds | In git |
|---|---|---|
| `dashboards/` | Your dashboards: `dashboard.json` and one `.sql` per card | No |
| `attachments/` | The files you attached in Ask Claude, a folder per conversation | No |
| `data/` | Settings, saved secrets, the table list, conversations, cached results, logs, the Trash (`data/trash/`), versions (`data/history/`) | No |
| `examples/sample/` | The example dashboard a new install starts with | Yes |

The database passwords and the Metabase key are stored encrypted for your Windows user
(DPAPI). The settings file is useless on another PC or to another user. On other
systems they are stored as they are, in a file only you may read.

To keep your dashboards under version control, run `git init` inside `dashboards/`.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| Schemas | `public` | Which schemas Claude sees, for each database |
| Time zone | `UTC` | The zone "today" and days are counted in, in every database |
| Query time limit | 30 s | The database stops a query after this long |
| Heavy-query limit | 500,000 | A query the planner rates above this waits for "Run anyway" |
| Rows per card | 2,000 | Most rows fetched for one card |
| Queries per request | 40 | Most queries Claude may run for one request |
| Model | account default | `sonnet` uses less of your Claude limit |
| Appearance | match the system | Light or dark |

## Commands

```
python studio.py                   start the studio in a browser tab
python studio.py tables [text]     list tables (local snapshot)
python studio.py describe <table>  columns, indexes and links of one table
python studio.py q "<select ...>"  run one read-only query
python studio.py check <slug>      check a dashboard's files
python studio.py snapshot          refresh the table list (catalog only)
python studio.py doctor            what the Metabase key can reach
python studio.py info              the databases, time zone and limits in force
```

With several databases, `tables`, `describe`, `q` and `snapshot` take `--db <id or name>`.

The same folder works in a Claude Code terminal session: `CLAUDE.md` and the two skills
in `.claude/skills/` describe the work, and the commands above stand in for the tools.

## Limits of this version

- PostgreSQL only.
- A dashboard reads one database. A query cannot join two, and a dashboard cannot be
  moved to another database later.
- The launcher is for Windows. `python studio.py` may work elsewhere but is untested.
- Checked against Metabase 0.55.24 and 0.65.7.

## Development

```
python -m unittest discover -s tests -t tests    the tests: no database, no Claude, no Metabase
python dev/demo_server.py                        the app with stand-ins for all three
                                                 (DEMO_TWO=1 gives it two databases,
                                                  DEMO_PERSONAL=1 a card with phone numbers)
python dev/shots.py                              the README's two dashboard pictures, from the demo
```

No build step and one dependency (`psycopg2`). The page is plain HTML, CSS and
JavaScript, with Apache ECharts for the charts.

## Troubleshooting

- **Nothing opens.** Look at `data/logs/studio.log`. If the port is taken, another copy
  of the studio is probably still running.
- **"Open the studio from its shortcut".** The page was opened without the launcher's
  link. Start it from the shortcut.
- **Claude does not start.** Run `claude` once in a terminal to check the sign-in, or
  give its path in Settings.
- **Go live says the key cannot see the collection.** In Metabase, open the collection,
  choose `…` > "Edit permissions", and give the key's group Curate.

## Licence

MIT, see [LICENSE](LICENSE). Third-party work and trademarks:
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
