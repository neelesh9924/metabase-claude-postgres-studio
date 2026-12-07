"""Run the studio with stand-ins for the database, Claude and Metabase, in a temporary folder.

For working on the page and for screenshots. Nothing here reaches a real database,
Claude or Metabase: cards are drawn from made-up results, and Go live talks to the
in-memory Metabase from the tests.

Usage: python dev/demo_server.py [port]        (default 8790)
       DEMO_SETUP=1          start as a new install, on the setup page
       DEMO_TWO=1            two databases, "Shop" and "Marketing", with a dashboard on each
       DEMO_PERSONAL=1       a "Customers" dashboard whose card has phone numbers and emails
       DEMO_PERSONAL=secret  the same, with a one-time code as well, which is never shown
       DEMO_EMPTY=1          start with no dashboards
       DEMO_NO_COLLECTION=1  make Go live fail the way a missing permission does
"""
import json
import math
import os
import random
import re
import shutil
import sys
import tempfile
from collections import Counter, namedtuple
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
TMP = Path(tempfile.mkdtemp(prefix="studio-demo-"))
os.environ["STUDIO_DATA_DIR"] = str(TMP / "data")

from app import checks, config, db, schema, server, settings  # noqa: E402
from app.claude import ClaudeRunner  # noqa: E402
from fake_metabase import DATABASE, KEY, OURS, FakeMetabase  # noqa: E402

TOKEN = "demo"
TABLES = {"orders": 1840000, "order_items": 5210000, "customers": 96000, "products": 1200, "cake_orders": 48000}
MARKETING = "marketing"   # the second database's id, as the studio makes it from the name
MARKETING_TABLES = {"leads": 420000, "campaigns": 310, "ad_spend": 88000}


class DemoRunner(ClaudeRunner):
    """Tells the stand-in which kind of request it is answering."""

    def run(self, req, cancel=None, on_event=None):
        os.environ["FAKE_MODE"] = req.kind
        return super().run(req, cancel=cancel, on_event=on_event)


def _column(name, kind):
    return {"name": name, "type": kind, "pii": False}


Found = namedtuple("Found", "name type_code")   # a result column as the database driver describes it
CUSTOMERS = [("Asha Rao", "555-0101", "asha@example.com", "481516", 14), ("Ben Okafor", "555-0102", "ben@example.com", "234208", 11),
             ("Chen Wei", "555-0103", "chen@example.com", "159265", 9), ("Dalia Haddad", "555-0104", "dalia@example.com", "358979", 7),
             ("Emil Novak", "555-0105", "emil@example.com", "323846", 6)]


def canned(sql, limit=None, allow_heavy=False, source="cli", database=None, reveal=()):
    """Made-up rows shaped like the sample dashboard's queries."""
    text = " ".join(sql.split())
    today = date.today()
    days = [today - timedelta(days=n) for n in range(29, -1, -1)]
    if "from customers" in text:
        # Hidden and shown by the app's own code, so the demo behaves as the real thing does.
        found = [Found("Customer", 25), Found("Phone", 25), Found("Email", 25), Found("otp", 25), Found("Orders", 23)]
        keep = [i for i, column in enumerate(found) if column.name != "otp" or " otp," in text]
        columns, rows, _ = db._shape([found[i] for i in keep], [tuple(row[i] for i in keep) for row in CUSTOMERS], 2000, reveal)
        return {"columns": columns, "rows": rows, "row_count": len(rows), "truncated": False, "ms": 11, "cost": 42.0,
                "ran_at": datetime.now().isoformat(timespec="seconds")}
    if database == MARKETING:
        if '"Day"' in text:
            columns = [_column("Day", "date"), _column("Leads", "number")]
            rows = [[d.isoformat(), int(140 + 45 * math.sin(d.toordinal() / 3) + 6 * d.weekday())] for d in days]
        elif '"Campaign"' in text:
            columns = [_column("Campaign", "text"), _column("Leads", "number")]
            rows = [["Spring sale", 1210], ["Referral", 940], ["Search ads", 760], ["Newsletter", 430], ["Partners", 215]]
        else:
            columns, rows = [_column("Leads today", "number")], [[164]]
        return {"columns": columns, "rows": rows, "row_count": len(rows), "truncated": False, "ms": 9, "cost": 3.0,
                "ran_at": datetime.now().isoformat(timespec="seconds")}
    if "from cake_orders" in text:
        return canned_cakes(text, today)
    if "from orders" in text:
        return canned_orders(text, today)
    # examples/sample: its queries make their own numbers, and these follow the same sums
    if '"Day"' in text and '"Store"' in text:
        columns = [_column("Day", "date"), _column("Store", "text"), _column("Orders", "number")]
        rows = [[d.isoformat(), name, round(base + 9 * math.sin(d.timetuple().tm_yday / 2 + shift))] for d in days[-14:]
                for name, base, shift in (("Hillside", 52, 1.5), ("Market Street", 33, 4.5), ("Old Town", 64, 0), ("Riverside", 41, 3))]
    elif '"Day"' in text and '"Revenue"' in text:
        columns, rows = [_column("Day", "date"), _column("Revenue", "number")], [[d.isoformat(), 9200 + 380 * (d.day % 7)] for d in days[-7:]]
    elif '"Day"' in text and '"Cakes sold"' in text:
        columns, rows = [_column("Day", "date"), _column("Cakes sold", "number")], [[d.isoformat(), 268 - 6 * (d.day % 5)] for d in days[-7:]]
    elif '"Day"' in text:
        columns = [_column("Day", "date"), _column("Orders", "number")]
        rows = [[d.isoformat(), round(190 + 36 * math.sin(d.timetuple().tm_yday / 3) + 6 * (d.isoweekday() % 7))] for d in days]
    elif '"Cake"' in text:
        columns = [_column("Cake", "text"), _column("Orders", "number")]
        rows = [["Chocolate fudge", 1840], ["Red velvet", 1120], ["Lemon drizzle", 990], ["Carrot", 870], ["Cheesecake", 760], ["Black forest", 610]]
    elif '"Payment"' in text:
        columns, rows = [_column("Payment", "text"), _column("Orders", "number")], [["Card", 3900], ["Cash", 1700], ["Online", 1250]]
    elif '"Opened"' in text:
        columns = [_column("Store", "text"), _column("Opened", "date"), _column("Orders", "number"), _column("Revenue", "number")]
        rows = [[name, opened, orders, round(orders * 42.5)] for name, opened, orders in (
            ("Old Town", "2016-03-12", 1920), ("Hillside", "2018-09-01", 1530), ("Riverside", "2020-05-23", 1240),
            ("Market Street", "2021-11-06", 960), ("Lakeside", "2023-02-18", 720), ("Park Lane", "2024-08-30", 480))]
    elif '"Club members"' in text:
        columns, rows = [_column("Club members", "number")], [[1936]]
    else:
        columns, rows = [_column("Orders today", "number")], [[214]]
    return {"columns": columns, "rows": rows, "row_count": len(rows), "truncated": False, "ms": 12, "cost": 4.0,
            "ran_at": datetime.now().isoformat(timespec="seconds")}


STATUSES = {"new": 0.5, "paid": 1.0, "shipped": 0.8, "returned": 0.12}


def canned_orders(text, today):
    """Made-up rows for the filtered demo dashboard; the filters picked change them."""
    span = re.search(r"interval '(\d+) (day|month|year)'", text)
    count = min(int(span.group(1)) * {"day": 1, "month": 30, "year": 365}[span.group(2)], 365) if span else (1 if "created_at" in text else 120)
    picked = re.search(r"\"status\" = '(\w+)'", text)
    scale = STATUSES.get(picked.group(1), 1.0) if picked else sum(STATUSES.values())
    days = [today - timedelta(days=n) for n in range(count, 0, -1)]
    per_day = [int(scale * (310 + 70 * math.sin(d.toordinal() / 4) + 9 * d.weekday())) for d in days]
    if "select distinct status" in text:
        columns, rows = [_column("status", "text")], [[s] for s in STATUSES]
    elif '"Day"' in text:
        columns, rows = [_column("Day", "date"), _column("Orders", "number")], [[d.isoformat(), n] for d, n in zip(days, per_day)]
    elif '"Status"' in text:
        columns = [_column("Status", "text"), _column("Orders", "number")]
        rows = [[s, int(sum(per_day) * share / scale)] for s, share in STATUSES.items() if not picked or s == picked.group(1)]
    elif '"Revenue"' in text:
        columns, rows = [_column("Revenue", "number")], [[sum(per_day) * 742]]
    else:
        columns, rows = [_column("Orders", "number")], [[sum(per_day)]]
    return {"columns": columns, "rows": rows, "row_count": len(rows), "truncated": False, "ms": 14, "cost": 310.0,
            "ran_at": datetime.now().isoformat(timespec="seconds")}


STORES = {"Old Town": 34, "Hillside": 27, "Riverside": 22, "Market Street": 17}   # each one's share of the orders
CAKES = {"Chocolate fudge": (42, 30), "Red velvet": (46, 18), "Lemon drizzle": (28, 16), "Carrot": (34, 14),
         "Cheesecake": (38, 12), "Black forest": (44, 10)}   # each cake's price and share


def cake_orders(today):
    """A made-up bakery's orders of the 30 days before today, newest first, the same on every call of a day:
    [ordered at, store, cake, order state, club member, total]."""
    pick = random.Random(today.toordinal())
    orders = []
    for back in range(30, 0, -1):
        day = today - timedelta(days=back)
        for _ in range(int(38 + 9 * math.sin(day.toordinal() / 3) + (8 if day.weekday() >= 5 else 0))):
            store = pick.choices(list(STORES), weights=list(STORES.values()))[0]
            cake = pick.choices(list(CAKES), weights=[share for _, share in CAKES.values()])[0]
            at = datetime.combine(day, time(8)) + timedelta(minutes=pick.randrange(12 * 60))
            late = pick.random() < (0.14 if store == "Market Street" else 0.06)
            orders.append([at.isoformat(timespec="seconds"), store, cake, "Late" if late else "On time", pick.random() < 0.38,
                           CAKES[cake][0] * (2 if pick.random() < 0.12 else 1)])
    return sorted(orders, reverse=True)


def canned_cakes(text, today):
    """Made-up rows for the cake shop's cards. The store, the order state and club members picked narrow every card
    the way the query asks: on the table's store column, as values, or on the explorable table's own columns."""
    store = re.search(r"\"store\" = '([^']+)'", text, re.I)
    state = re.search(r"\"Order state\" = '([^']+)'", text)
    club = re.search(r"\"Club member\" = (TRUE|FALSE)", text)
    rows = [o for o in cake_orders(today) if (not store or o[1] == store.group(1)) and (not state or o[3] == state.group(1))
            and (not club or o[4] == (club.group(1) == "TRUE"))]
    if '"Ordered at"' in text:
        columns = [_column("Store", "text"), _column("Cake", "text"), _column("Order state", "text"),
                   _column("Club member", "bool"), _column("Total", "number"), _column("Ordered at", "datetime")]
        data = [o[1:] + o[:1] for o in rows]
    elif '"Day"' in text:
        columns, data = [_column("Day", "date"), _column("Orders", "number")], sorted(map(list, Counter(o[0][:10] for o in rows).items()))
    elif 'as "Store"' in text:
        columns, data = [_column("Store", "text"), _column("Orders", "number")], list(map(list, Counter(o[1] for o in rows).most_common()))
    elif 'as "Cake"' in text:
        columns, data = [_column("Cake", "text"), _column("Orders", "number")], list(map(list, Counter(o[2] for o in rows).most_common()))
    elif '"Revenue"' in text:
        columns, data = [_column("Revenue", "number")], [[sum(o[5] for o in rows)]]
    elif '"Average order"' in text:
        columns, data = [_column("Average order", "number")], [[round(sum(o[5] for o in rows) / len(rows), 2) if rows else None]]
    elif '"Late orders"' in text:
        columns, data = [_column("Late orders", "number")], [[sum(o[3] == "Late" for o in rows)]]
    else:
        columns, data = [_column("Orders", "number")], [[len(rows)]]
    return {"columns": columns, "rows": data, "row_count": len(data), "truncated": False, "ms": 16, "cost": 120.0,
            "ran_at": datetime.now().isoformat(timespec="seconds")}


ORDERS = {
    "dashboard.json": {
        "name": "Orders",
        "description": "A made-up shop. Pick a date range and a status; the cards that use them follow.",
        "filters": [{"key": "date", "name": "Date", "type": "date", "default": "past30days"},
                    {"key": "status", "name": "Status", "type": "text", "values": "status_list"}],
        "cards": [
            {"key": "orders", "name": "Orders", "display": "scalar", "filters": {"date": "orders.created_at", "status": "orders.status"},
             "row": 0, "col": 0, "size_x": 6, "size_y": 3},
            {"key": "revenue", "name": "Revenue", "display": "scalar", "filters": {"date": "orders.created_at", "status": "orders.status"},
             "viz": {"column_settings": {"[\"name\",\"Revenue\"]": {"number_style": "currency", "currency": "USD", "decimals": 0}}},
             "row": 0, "col": 6, "size_x": 6, "size_y": 3},
            {"key": "by_status", "name": "Orders by status", "display": "row", "filters": {"date": "orders.created_at"},
             "viz": {"graph.dimensions": ["Status"], "graph.metrics": ["Orders"]}, "row": 0, "col": 12, "size_x": 12, "size_y": 9},
            {"key": "per_day", "name": "Orders per day", "display": "line", "filters": {"date": "orders.created_at", "status": "orders.status"},
             "viz": {"graph.dimensions": ["Day"], "graph.metrics": ["Orders"]}, "row": 3, "col": 0, "size_x": 12, "size_y": 6},
        ],
    },
    "orders.sql": 'select count(*) as "Orders"\nfrom orders\nwhere {{date}} [[and {{status}}]]',
    "revenue.sql": 'select sum(amount) as "Revenue"\nfrom orders\nwhere {{date}} [[and {{status}}]]',
    "by_status.sql": 'select status as "Status", count(*) as "Orders"\nfrom orders\nwhere {{date}}\ngroup by 1\norder by 2 desc',
    "per_day.sql": 'select created_at::date as "Day", count(*) as "Orders"\nfrom orders\nwhere {{date}} [[and {{status}}]]\ngroup by 1\norder by 1',
    "status_list.sql": "select distinct status\nfrom orders\norder by 1",
}


def cake_card(select, worked="", store=True, tail=""):
    """A cake shop card's query: an order's state is worked out and club membership kept in a CTE, and both filter what
    it made, as values; the store filters the table's own column."""
    return ("with t as (\n"
            f"  select {worked}case when ready_at > promised_at then 'Late' else 'On time' end as \"Order state\",\n"
            "         club_member as \"Club member\"\n"
            "  from cake_orders\n"
            "  where ordered_at >= now() - interval '30 day'" + (" [[and {{store}}]]" if store else "") + "\n"
            ")\n"
            f"select {select}\n"
            "from t\n"
            "where true [[and \"Order state\" = {{state}}]] [[and \"Club member\" = {{club}}]]" + tail)


USD = {"number_style": "currency", "currency": "USD", "decimals": 0}
CAKE_FILTERS = {"store": "cake_orders.store", "state": "value", "club": "value"}
CAKE_SHOP = {
    "dashboard.json": {
        "name": "Cake shop",
        "description": "A made-up bakery's last 30 days, in four stores.",
        "filters": [{"key": "store", "name": "Store", "type": "text", "values": sorted(STORES)},
                    {"key": "state", "name": "Order state", "type": "text", "values": ["Late", "On time"]},
                    {"key": "club", "name": "Club member", "type": "boolean"}],
        "cards": [
            {"key": "orders", "name": "Orders", "display": "scalar", "filters": CAKE_FILTERS, "row": 0, "col": 0, "size_x": 6, "size_y": 3},
            {"key": "revenue", "name": "Revenue", "display": "scalar", "filters": CAKE_FILTERS,
             "viz": {"column_settings": {'["name","Revenue"]': USD}}, "row": 0, "col": 6, "size_x": 6, "size_y": 3},
            {"key": "average", "name": "Average order", "display": "scalar", "filters": CAKE_FILTERS,
             "viz": {"column_settings": {'["name","Average order"]': {**USD, "decimals": 2}}}, "row": 0, "col": 12, "size_x": 6, "size_y": 3},
            {"key": "late", "name": "Late orders", "display": "scalar", "filters": CAKE_FILTERS, "row": 0, "col": 18, "size_x": 6, "size_y": 3},
            {"key": "by_store", "name": "Orders by store", "display": "row", "filters": {"state": "value", "club": "value"},
             "crossfilter": {"store": "Store"}, "viz": {"graph.dimensions": ["Store"], "graph.metrics": ["Orders"]},
             "row": 3, "col": 0, "size_x": 8, "size_y": 6},
            {"key": "recent", "name": "Recent orders", "display": "table", "explore": True,
             "filters": {"store": "Store", "state": "Order state", "club": "Club member"},
             "viz": {"column_settings": {'["name","Total"]': USD}}, "row": 3, "col": 8, "size_x": 16, "size_y": 6},
            {"key": "per_day", "name": "Orders per day", "display": "line", "filters": CAKE_FILTERS,
             "viz": {"graph.dimensions": ["Day"], "graph.metrics": ["Orders"]}, "row": 9, "col": 0, "size_x": 14, "size_y": 6},
            {"key": "by_cake", "name": "Orders by cake", "display": "pie", "filters": CAKE_FILTERS,
             "viz": {"pie.dimension": "Cake", "pie.metric": "Orders"}, "row": 9, "col": 14, "size_x": 10, "size_y": 6},
        ],
    },
    "orders.sql": cake_card('count(*) as "Orders"'),
    "revenue.sql": cake_card('sum(total) as "Revenue"', worked="total, "),
    "average.sql": cake_card('round(avg(total), 2) as "Average order"', worked="total, "),
    "late.sql": cake_card('count(*) filter (where late) as "Late orders"', worked="ready_at > promised_at as late, "),
    "by_store.sql": cake_card('"Store", count(*) as "Orders"', worked='store as "Store", ', store=False, tail="\ngroup by 1\norder by 2 desc"),
    "per_day.sql": cake_card('"Day", count(*) as "Orders"', worked="(ordered_at at time zone 'Asia/Kolkata')::date as \"Day\", ",
                             tail="\ngroup by 1\norder by 1"),
    "by_cake.sql": cake_card('"Cake", count(*) as "Orders"', worked='cake as "Cake", ', tail="\ngroup by 1\norder by 2 desc"),
    "recent.sql": 'select store as "Store", cake as "Cake",\n'
                  "       case when ready_at > promised_at then 'Late' else 'On time' end as \"Order state\",\n"
                  '       club_member as "Club member", total as "Total", ordered_at as "Ordered at"\nfrom cake_orders\n'
                  "where ordered_at >= now() - interval '30 day'\norder by ordered_at desc",
}


LEADS = {
    "dashboard.json": {
        "name": "Leads",
        "description": "A made-up marketing database, to show a dashboard on a second database.",
        "database": MARKETING,
        "cards": [
            {"key": "today", "name": "Leads today", "display": "scalar", "row": 0, "col": 0, "size_x": 6, "size_y": 3},
            {"key": "by_campaign", "name": "Leads by campaign", "display": "row",
             "viz": {"graph.dimensions": ["Campaign"], "graph.metrics": ["Leads"]}, "row": 0, "col": 6, "size_x": 18, "size_y": 6},
            {"key": "per_day", "name": "Leads per day", "display": "line",
             "viz": {"graph.dimensions": ["Day"], "graph.metrics": ["Leads"]}, "row": 6, "col": 0, "size_x": 24, "size_y": 6},
        ],
    },
    "today.sql": 'select count(*) as "Leads today"\nfrom leads\nwhere created_at >= current_date',
    "by_campaign.sql": 'select c.name as "Campaign", count(*) as "Leads"\nfrom leads l join campaigns c on c.id = l.campaign_id\n'
                       "where l.created_at >= current_date - 30\ngroup by 1\norder by 2 desc",
    "per_day.sql": 'select created_at::date as "Day", count(*) as "Leads"\nfrom leads\nwhere created_at >= current_date - 30\ngroup by 1\norder by 1',
}


PEOPLE = {
    "dashboard.json": {
        "name": "Customers",
        "description": "Made-up people, to show how personal data is hidden until you choose to show it.",
        "cards": [{"key": "top", "name": "Top customers", "display": "table", "row": 0, "col": 0, "size_x": 16, "size_y": 7}],
    },
    "top.sql": 'select name as "Customer", phone as "Phone", email as "Email", orders as "Orders"\nfrom customers\norder by 4 desc\nlimit 5',
}


def no_database(entry):
    raise db.QueryError("The demo has no database: its cards are drawn from made-up results.")


def write_dashboard(folder, files):
    folder.mkdir(parents=True)
    for name, content in files.items():
        (folder / name).write_text(content if isinstance(content, str) else json.dumps(content, indent=2), encoding="utf-8")


def canned_tables(database=None):
    """Stands in for reading the catalog: writes one database's table list."""
    now = datetime.now().isoformat(timespec="seconds")
    names = MARKETING_TABLES if database == MARKETING else TABLES
    plain = [("id", "bigint"), ("created_at", "timestamp with time zone"), ("status", "text"), ("amount", "numeric(10,2)")]
    cakes = [("id", "bigint"), ("ordered_at", "timestamp with time zone"), ("store", "text"), ("cake", "text"),
             ("promised_at", "timestamp with time zone"), ("ready_at", "timestamp with time zone"), ("club_member", "boolean"),
             ("total", "numeric(10,2)")]
    tables = {name: {"schema": "public", "kind": "table", "rows": rows, "size_bytes": rows * 180, "comment": None,
                     "columns": [{"name": n, "type": t, "nullable": False} for n, t in (cakes if name == "cake_orders" else plain)],
                     "indexes": [{"unique": True, "primary": True, "definition": "btree (id)"},
                                 {"unique": False, "primary": False, "definition": "btree (ordered_at)" if name == "cake_orders" else "btree (created_at)"}],
                     "foreign_keys": []} for name, rows in names.items()}
    path = config.SCHEMA_FILE.with_name(f"schema-{database}.json") if database == MARKETING else config.SCHEMA_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"generated_at": now, "database": "demo", "schemas": ["public"], "tables": tables}), encoding="utf-8")
    return {"tables": tables}


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8790
    (TMP / "dashboards").mkdir()
    if not os.environ.get("DEMO_EMPTY"):
        shutil.copytree(ROOT / "examples" / "sample", TMP / "dashboards" / "sample")
        if not os.environ.get("DEMO_SETUP"):
            write_dashboard(TMP / "dashboards" / "orders", ORDERS)
            write_dashboard(TMP / "dashboards" / "cakes", CAKE_SHOP)
            if os.environ.get("DEMO_TWO"):
                write_dashboard(TMP / "dashboards" / "leads", LEADS)
            if os.environ.get("DEMO_PERSONAL"):
                people = dict(PEOPLE)
                if os.environ["DEMO_PERSONAL"] == "secret":
                    people["top.sql"] = people["top.sql"].replace('email as "Email",', 'email as "Email", otp,')
                write_dashboard(TMP / "dashboards" / "customers", people)
    config.ROOT = TMP
    config.DASHBOARDS_DIR = TMP / "dashboards"
    config.ATTACH_DIR = TMP / "attachments"
    fake = FakeMetabase()
    if os.environ.get("DEMO_NO_COLLECTION"):
        del fake.collections[OURS]
    settings.start()
    values = {"port": port, "timezone": "Asia/Kolkata"}
    if not os.environ.get("DEMO_SETUP"):
        values.update(metabase_url=fake.url, metabase_api_key=KEY, metabase_collection="Studio dashboards")
    settings.save(values)
    if not os.environ.get("DEMO_SETUP"):
        reader = {"host": "db.example.com", "user": "reader", "password": "demo"}
        settings.save_database({**reader, "name": "Shop", "dbname": "shop", "metabase_database_id": DATABASE})
        canned_tables()
        if os.environ.get("DEMO_TWO"):
            settings.save_database({**reader, "name": "Marketing", "dbname": "marketing", "metabase_database_id": 8})
            canned_tables(MARKETING)
    db.run = canned
    db._connect = no_database   # what the stand-ins above don't cover fails here, never reaching for the database
    schema.snapshot = canned_tables
    checks.database = lambda values: {"ok": True, "server": "PostgreSQL 17.2", "user": "reader", "tables": len(TABLES),
                                      "read_only": True, "notes": []}
    checks.claude = lambda run=False: {"ok": True, "path": r"C:\Users\you\.local\bin\claude.exe", "version": "2.1 (Claude Code)",
                                       **({"model": "claude-opus", "answered": True} if run else {})}
    real_metabase_check = checks.metabase_side
    checks.metabase_side = lambda values: real_metabase_check({"metabase_url": fake.url, "metabase_api_key": KEY})
    os.environ.update({"FAKE_ROOT": str(TMP), "FAKE_DELAY": os.environ.get("FAKE_DELAY", "1.2"), "FAKE_PRETTY": "1"})
    httpd = server.make_server(TOKEN, runner=DemoRunner(prefix=[sys.executable, str(ROOT / "tests" / "fake_claude.py")]))
    print(f"Demo studio: http://127.0.0.1:{port}/auth?token={TOKEN}   (folder {TMP})", flush=True)
    print(f"Fake Metabase: {fake.url}   (key {KEY})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        httpd.studio.assistant.shutdown()
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
