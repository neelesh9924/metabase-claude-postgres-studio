"""Dashboard filters: Metabase's {{tag}} and [[optional]] syntax, turned into plain SQL for the preview.

A card's query is written the way Metabase wants it, so the same file is what gets
published. A card uses a filter in one of three ways, and the preview writes what
Metabase would:

- On a column of a table (a field filter): {{tag}} is a whole condition on that column,
  a date range counted in the studio's time zone, or an equality.
- As a value (a plain variable): {{tag}} is the value picked, so it works on any column,
  one worked out in the query too. Text goes as a varchar, as Metabase sends it; numbers
  and true or false are written in; a day is a date.
- On an explorable table's own columns: the card's query becomes a subquery and each
  condition names one of its columns, as Metabase does on a model.

A field filter with no value becomes TRUE, and an [[optional part]] whose tag has no
value is left out.

Values never reach the query as they were typed: dates and numbers are parsed, text
is quoted, and column names are looked up in the table list.
"""
import re
from datetime import date

from . import config, schema

TYPES = ("date", "day", "text", "number", "boolean")
# The dashboard filter Metabase shows for each: (parameter type, section).
WIDGETS = {"date": ("date/all-options", "date"), "day": ("date/single", "date"), "text": ("string/=", "string"),
           "number": ("number/=", "number"), "boolean": ("boolean/=", "boolean")}
# A filter used as a value is a plain variable of this type in Metabase. A date range has none: it needs a column.
VARIABLES = {"day": "date", "text": "text", "number": "number", "boolean": "boolean"}
VALUE = "value"   # a card's "filters" entry for a filter its query uses as a value
_PIECE = re.compile(r"\[\[(.*?)\]\]|\{\{\s*([A-Za-z0-9_]+)\s*\}\}", re.S)
_TAG = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")
_TRUTH = {"true": True, "false": False}
_DAY = r"\d{4}-\d{2}-\d{2}"
_RELATIVE = re.compile(r"^past(\d{1,4})(day|week|month|year)s(~?)$")
_THIS = {"thisday": "day", "thisweek": "week", "thismonth": "month", "thisyear": "year"}


class FilterError(ValueError):
    pass


class _NoValue(Exception):
    pass


def tags(sql):
    """The filter keys a query uses."""
    return sorted(set(_TAG.findall(sql or "")))


def bare(sql):
    """The filter keys a query uses outside any [[optional part]]."""
    return sorted({m.group(2) for m in _PIECE.finditer(sql or "") if m.group(2)})


def defaults(definitions):
    return {d["key"]: d.get("default") for d in definitions if d.get("default") not in (None, "")}


def _day(text):
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise FilterError(f"'{text}' is not a date.") from None


def _range(value):
    """(first day, day after the last) as SQL date expressions; either may be None."""
    value = str(value).strip()
    today = f"(now() at time zone '{config.TIMEZONE}')::date"
    if value in _THIS:
        unit = _THIS[value]
        start = today if unit == "day" else f"date_trunc('{unit}', {today})::date"
        return start, f"({start} + interval '1 {unit}')::date"
    relative = _RELATIVE.match(value)
    if relative:
        count, unit, current = int(relative.group(1)), relative.group(2), relative.group(3)
        base = today if unit == "day" else f"date_trunc('{unit}', {today})::date"
        end = f"({base} + interval '1 {unit}')::date" if current else base
        return f"({base} - interval '{count} {unit}')::date", end
    if re.fullmatch(_DAY, value):
        return f"date '{_day(value)}'", f"(date '{_day(value)}' + 1)"
    between = re.fullmatch(f"({_DAY})?~({_DAY})?", value)
    if between and (between.group(1) or between.group(2)):
        return (f"date '{_day(between.group(1))}'" if between.group(1) else None,
                f"(date '{_day(between.group(2))}' + 1)" if between.group(2) else None)
    raise FilterError(f"'{value}' is not a date range the preview understands.")


def column(reference, database=None):
    """Look a 'table.column' up in a database's table list: (quoted name, type, (schema, table, column))."""
    parts = str(reference or "").split(".")
    if len(parts) not in (2, 3) or not all(parts):
        raise FilterError(f"'{reference}' must be written as table.column.")
    table_name, name = ".".join(parts[:-1]), parts[-1]
    try:
        tables = schema.load(database)["tables"]
    except schema.SchemaMissing as exc:
        raise FilterError(str(exc)) from None
    table = tables.get(table_name)
    found = next((c for c in (table or {}).get("columns", []) if c["name"] == name), None)
    if found is None:
        raise FilterError(f"The table list has no column {reference}.")
    path = (table.get("schema", "public"), table_name.split(".")[-1], name)
    return ".".join('"' + p.replace('"', '""') + '"' for p in path), found["type"], path


def _text(value):
    return "'" + str(value).replace("'", "''") + "'"


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise FilterError(f"'{value}' is not a number.") from None
    if number != number or number in (float("inf"), float("-inf")):
        raise FilterError(f"'{value}' is not a number.")
    return repr(int(number)) if number == int(number) else repr(number)


def truth(value):
    """True or False for a yes/no filter's value: true, false, "true" or "false". Raises FilterError."""
    found = value if isinstance(value, bool) else _TRUTH.get(str(value).strip().lower())
    if found is None:
        raise FilterError(f"'{value}' is not true or false.")
    return found


def _edges(column_type, label):
    """For a date filter on a column of this type: how a day becomes a bound comparable with the column."""
    if column_type.startswith("timestamp with time zone") or column_type == "timestamptz":
        return lambda day: f"({day})::timestamp at time zone '{config.TIMEZONE}'"
    if column_type.startswith("timestamp"):
        return lambda day: f"({day})::timestamp"
    if column_type == "date":
        return lambda day: day
    raise FilterError(f"A date filter needs a date or timestamp column; {label} is {column_type or 'not one'}.")


def _compare(kind, name, column_type, value, label):
    """The condition Metabase writes for a filter on one column."""
    if kind in ("date", "day"):
        start, end = _range(value)
        edge = _edges(column_type, label)
        sides = ([f"{name} >= {edge(start)}"] if start else []) + ([f"{name} < {edge(end)}"] if end else [])
        return "(" + " and ".join(sides) + ")"
    if kind == "boolean":
        return f"{name} = {'TRUE' if truth(_one(value)) else 'FALSE'}"
    quote = _number if kind == "number" else _text
    many = value if isinstance(value, list) else [value]
    if len(many) == 1:
        return f"{name} = {quote(many[0])}"
    return f"{name} in ({', '.join(quote(v) for v in many)})"


def _condition(kind, reference, value, database):
    name, column_type, _ = column(reference, database)
    return _compare(kind, name, column_type, value, reference)


def _one(value):
    """The one value of a filter that takes one: a value or a list of one."""
    if isinstance(value, list):
        if len(value) != 1:
            raise FilterError("Pick one value for this filter.")
        return value[0]
    return value


def literal(kind, value):
    """A value as Metabase puts it in a query for a plain variable: text as a varchar parameter, a day as a date,
    numbers and true or false written in."""
    value = _one(value)
    if kind == "number":
        return _number(value)
    if kind == "day":
        return f"date '{_day(str(value))}'"
    if kind == "boolean":
        return "TRUE" if truth(value) else "FALSE"
    if kind == "text":
        return _text(value) + "::varchar"
    raise FilterError("A date range cannot be a value. Use a filter of type day, or a column.")


def render(sql, mapping, definitions, values, database=None):
    """The query as Postgres can run it, for these filter values."""
    kinds = {d["key"]: d["type"] for d in definitions}

    def condition(key):
        if key not in kinds:
            raise FilterError(f"The query uses {{{{{key}}}}}, but the dashboard has no filter with that key.")
        if key not in mapping:
            raise FilterError(f'The query uses {{{{{key}}}}}, but the card\'s "filters" does not say which column it is, '
                              f'or "{VALUE}".')
        value = (values or {}).get(key)
        if value in (None, "", []):
            raise _NoValue
        if mapping[key] == VALUE:
            return literal(kinds[key], value)
        return _condition(kinds[key], mapping[key], value, database)

    def optional(text):
        try:
            return _TAG.sub(lambda tag: condition(tag.group(1)), text)
        except _NoValue:
            return ""

    def piece(match):
        if match.group(1) is not None:
            return optional(match.group(1))
        try:
            return condition(match.group(2))
        except _NoValue:
            if mapping.get(match.group(2)) == VALUE:
                raise FilterError(f"{{{{{match.group(2)}}}}} is a value with nothing picked: put it inside [[ ... ]].") from None
            return "TRUE"

    return _PIECE.sub(piece, sql)


def quoted(name):
    return '"' + str(name).replace('"', '""') + '"'


def around(sql, mapping, definitions, values, column_types):
    """An explorable table's query with the filters picked applied to its own columns, as Metabase applies them to
    a model: the query becomes a subquery and each condition names one of its columns. column_types() gives
    {column: type}, asked only when a date needs it."""
    kinds = {d["key"]: d["type"] for d in definitions}
    conditions = []
    for key, name in mapping.items():
        if key not in kinds:
            raise FilterError(f'The card\'s "filters" names "{key}", but the dashboard has no filter with that key.')
        value = (values or {}).get(key)
        if value in (None, "", []):
            continue
        found = column_types().get(name, "") if kinds[key] in ("date", "day") else ""
        conditions.append(_compare(kinds[key], quoted(name), found, value, f'"{name}"'))
    if not conditions:
        return sql
    # The newlines keep a trailing "-- comment" from swallowing the closing bracket.
    return f'select * from (\n{sql}\n) as "explore" where ' + " and ".join(conditions)


def check_value(kind, value):
    """Raise FilterError when a value picked on the page cannot be used."""
    if value in (None, "", []):
        return
    if kind == "date":
        _range(value)
    elif kind == "day":
        _day(str(_one(value)))
    elif kind == "boolean":
        truth(_one(value))
    elif kind == "number":
        for one in value if isinstance(value, list) else [value]:
            _number(one)
