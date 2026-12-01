"""A made-up shop dashboard that uses every kind of filter: on a table's column, as a value (a status worked out in
the query, a true/false column, a day, a number), on an explorable table's own columns, and set by a chart's click.
The tests and the stand-in for Claude write it the same way."""
import json

STATES = """with t as (
  select case when shipped_at is null then 'Late' else 'On time' end as "Order state",
         subscribed as "Subscribed", total as "Total"
  from orders
  where {{date}}
)
select "Order state", count(*) as "Orders"
from t
where true [[and "Order state" = {{state}}]] [[and "Subscribed" = {{subscribed}}]] [[and "Total" >= {{min_total}}]]
group by 1
order by 1"""

RECENT = """select id as "Order", created_at as "Ordered at",
       case when shipped_at is null then 'Late' else 'On time' end as "Order state",
       subscribed as "Subscribed", total as "Total"
from orders
where created_at >= now() - interval '30 day'
order by created_at desc"""

FILTERS = [
    {"key": "date", "name": "Date", "type": "date", "default": "past30days"},
    {"key": "state", "name": "Order state", "type": "text", "values": ["Late", "On time"]},
    {"key": "subscribed", "name": "Subscribed", "type": "boolean"},
    {"key": "min_total", "name": "Smallest total", "type": "number"},
]

CARDS = [
    {"key": "states", "name": "Orders by state", "display": "bar",
     "viz": {"graph.dimensions": ["Order state"], "graph.metrics": ["Orders"]},
     "filters": {"date": "orders.created_at", "state": "value", "subscribed": "value", "min_total": "value"},
     "crossfilter": {"state": "Order state"}, "row": 0, "col": 0, "size_x": 12, "size_y": 6},
    {"key": "recent", "name": "Recent orders", "display": "table", "explore": True,
     "filters": {"date": "Ordered at", "state": "Order state", "subscribed": "Subscribed", "min_total": "Total"},
     "row": 6, "col": 0, "size_x": 24, "size_y": 8},
]


def write(folder, name="Shop", database=None):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "states.sql").write_text(STATES, encoding="utf-8")
    (folder / "recent.sql").write_text(RECENT, encoding="utf-8")
    raw = {"name": name, **({"database": database} if database else {}), "filters": FILTERS, "cards": CARDS}
    (folder / "dashboard.json").write_text(json.dumps(raw, indent=2), encoding="utf-8")
    return raw


def columns(types=None):
    """The table list the shop's filters look up: an orders table with the columns its queries name."""
    names = {"id": "bigint", "created_at": "timestamp with time zone", "shipped_at": "timestamp with time zone",
             "subscribed": "boolean", "total": "numeric(10,2)", "status": "text", **(types or {})}
    return {"orders": {"schema": "public", "kind": "table", "rows": 20000, "size_bytes": 1, "comment": None, "indexes": [],
                       "foreign_keys": [], "columns": [{"name": n, "type": t, "nullable": True} for n, t in names.items()]}}
