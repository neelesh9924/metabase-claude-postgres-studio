"""Publish a dashboard to Metabase, and report what the API key can reach.

Writes go to one collection, chosen in Settings, and use the Metabase database chosen
there for the dashboard's own database. A dashboard's folder gets its own metabase.json
recording what it was published as, so the next Go live updates it. Before any write, every recorded id is
checked to really sit in that collection, so a wrong record cannot reach other work.

Nothing here runs a query, apart from doctor's two SHOW statements.

What is published: a SQL question per card, its filters as field filters (a table's column) or
plain variables (a value); an explorable table as a model of its SQL in the collection plus a
query-builder question on it, its filters mapped onto the model's columns; and a chart's
crossfilter as its click behaviour. Go live first reads Metabase's version and refuses, before
any write, a dashboard with a piece that Metabase is too old for.
"""
import hashlib
import json
import re
import threading
import time
import uuid
import urllib.error
import urllib.request
from datetime import datetime

from . import config, db, filters, settings, specs

_lock = threading.Lock()
GRANT_HINT = "In Metabase, open the collection, choose … > Edit permissions, and give the key's group Curate."


class MetabaseError(Exception):
    """Something the user can read and act on."""


class ApiError(MetabaseError):
    def __init__(self, status, method, path, detail):
        if status == 401:
            text = "Metabase did not accept the API key."
        elif status == 403:
            text = f"The key is not allowed to do this in Metabase ({method} {path})."
        else:
            text = f"Metabase answered {status} to {method} {path}: {detail[:200]}"
        super().__init__(text)
        self.status = status


def _call(method, path, body=None, timeout=40, base=None, key=None):
    base = base or config.METABASE_URL
    key = key or config.METABASE_API_KEY
    if not (base and key):
        raise MetabaseError("Metabase is not set up yet. Open Settings and fill in the Metabase section.")
    request = urllib.request.Request(
        base.rstrip("/") + path,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        method=method,
        headers={"x-api-key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read() or b"null")
    except urllib.error.HTTPError as exc:
        raise ApiError(exc.code, method, path, exc.read().decode("utf-8", "replace")) from None
    except (OSError, ValueError) as exc:
        raise MetabaseError(f"Metabase did not answer: {exc}") from None


# ---- where to publish ----

def _collection():
    name = str(config.METABASE_COLLECTION or "").strip()
    stored = config.METABASE_COLLECTION_ID
    if isinstance(stored, int):
        try:
            found = _call("GET", f"/api/collection/{stored}")
        except ApiError as exc:
            if exc.status not in (403, 404):
                raise
            raise MetabaseError(f'The key can no longer reach the collection "{name}". {GRANT_HINT}') from None
    else:
        if not name:
            raise MetabaseError("No collection is chosen. Pick one in Settings, under Metabase.")
        listed = [c for c in _call("GET", "/api/collection") if isinstance(c, dict)]
        matches = [c for c in listed if str(c.get("name", "")).strip().lower() == name.lower()
                   and not c.get("archived") and isinstance(c.get("id"), int)]
        if not matches:
            raise MetabaseError(f'The key cannot see a collection named "{name}". {GRANT_HINT}')
        if len(matches) > 1:
            raise MetabaseError(f'More than one collection is named "{name}". Pick the right one in Settings.')
        found = matches[0]
    if found.get("archived"):
        raise MetabaseError(f'The collection "{found.get("name")}" is in Metabase\'s trash.')
    if not found.get("can_write"):
        raise MetabaseError(f'The key can see "{found.get("name")}" but cannot write to it. {GRANT_HINT}')
    if not isinstance(stored, int):
        # Remembered by id from now on, so renaming the collection breaks nothing.
        settings.remember("metabase_collection_id", found["id"])
    return found


def target(database=None):
    """Where Go live puts a dashboard of this database: its Metabase database and the one collection. Raises MetabaseError."""
    entry = config.database(database)
    if entry is None:
        raise MetabaseError("This dashboard's database is not in Settings." if database
                            else "No database is set up yet. Open Settings and add one.")
    database_id = entry["metabase_database_id"]
    if not isinstance(database_id, int):
        raise MetabaseError(f'No Metabase database is chosen for "{entry["name"]}". Pick one in Settings, under Databases.')
    databases = (_call("GET", "/api/database") or {}).get("data") or []
    database = next((d for d in databases if d.get("id") == database_id), None)
    if database is None:
        raise MetabaseError(f"The key cannot see the database with id {database_id}.")
    if database.get("native_permissions") != "write":
        raise MetabaseError(f'The key may not save SQL questions on "{database.get("name")}".')
    collection = _collection()
    return {"database_id": database_id, "database": database.get("name"), "studio_database": entry["name"],
            "collection_id": collection["id"], "collection": collection.get("name")}


# ---- what a dashboard was published as ----

def _state_path(slug):
    return config.DASHBOARDS_DIR / slug / specs.PUBLISHED_FILE


def _save_state(slug, state):
    _state_path(slug).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def _live_dashboard(state, where):
    """(dashboard, blocker, warning) for a recorded dashboard id. dashboard is None when it must be made anew."""
    try:
        dashboard = _call("GET", f"/api/dashboard/{state['dashboard_id']}")
    except ApiError as exc:
        if exc.status == 404:
            return None, None, "The dashboard no longer exists in Metabase. A new one will be created."
        if exc.status == 403:
            return None, (f'The dashboard was moved where the key cannot reach it. The studio only writes to '
                          f'"{where["collection"]}". Move it back in Metabase.'), None
        raise
    if dashboard.get("archived"):
        return None, None, "The dashboard is in Metabase's trash. A new one will be created."
    if dashboard.get("collection_id") != where["collection_id"]:
        return None, (f'The dashboard is no longer in "{where["collection"]}". The studio only writes there. '
                      "Move it back in Metabase."), None
    warning = None
    if state.get("dashboard_updated_at") and dashboard.get("updated_at") != state["dashboard_updated_at"]:
        warning = ("The dashboard was changed in Metabase after the last Go live. Going live replaces its layout "
                   "and the cards the studio made.")
    return dashboard, None, warning


def _owned_card(card_id, dashboard_id, where):
    """The card, if it is one the studio made for this dashboard and it is still in place. Else None."""
    try:
        card = _call("GET", f"/api/card/{card_id}")
    except ApiError as exc:
        if exc.status in (403, 404):
            return None
        raise
    if card.get("archived"):
        return None
    if card.get("dashboard_id") == dashboard_id:
        return card
    if card.get("dashboard_id") is None and card.get("collection_id") == where["collection_id"]:
        return card
    return None


# ---- is it still there? ----

_seen = {}  # slug -> (when, state)
STATUS_MAX_AGE = 10


def remembered(slug):
    """The last state status() found, without asking Metabase."""
    return _seen.get(slug, (0, None))[1]


def forget(slug):
    _seen.pop(slug, None)


def status(slug):
    """What became of a published dashboard: live, trashed, gone, moved, or unknown when Metabase cannot say."""
    state = specs.published(slug)
    if not state.get("dashboard_id"):
        _seen.pop(slug, None)
        return None
    when, known = _seen.get(slug, (0, None))
    if known and time.monotonic() - when < STATUS_MAX_AGE:
        return known
    try:
        dashboard = _call("GET", f"/api/dashboard/{state['dashboard_id']}", timeout=8)
        if dashboard.get("archived"):
            found = "trashed"
        elif dashboard.get("collection_id") != state.get("collection_id"):
            found = "moved"
        else:
            found = "live"
    except ApiError as exc:
        found = {404: "gone", 403: "moved"}.get(exc.status, "unknown")
    except MetabaseError:
        found = "unknown"
    if found == "unknown":
        return known or found  # a Metabase that does not answer changes nothing we knew
    _seen[slug] = (time.monotonic(), found)
    return found


# ---- which Metabase ----

# The oldest Metabase the studio's newer pieces are checked on, as its release line (0.55 is 55, and so is 1.55).
LOWEST = 55
BOOLEAN_VARIABLES = 56   # Metabase's yes/no variable came in 0.56; 0.55 saves one but cannot run it


def version_of(properties):
    """(release line, patch) and the tag, from /api/session/properties; (None, "") when Metabase does not say."""
    tag = str(((properties or {}).get("version") or {}).get("tag") or "")
    found = re.match(r"v?\d+\.(\d+)(?:\.(\d+))?", tag)
    return ((int(found.group(1)), int(found.group(2) or 0)) if found else None), tag


def pieces(spec):
    """What in this dashboard needs a recent Metabase: [(what, release line it needs)]."""
    out = []
    values = specs.value_keys(spec)
    if any(f["type"] == "boolean" and f["key"] in values for f in spec["filters"]):
        out.append(("A yes/no filter used as a value", BOOLEAN_VARIABLES))   # on a model's column it works from 0.55
    if values:
        out.append(("A filter used as a value", LOWEST))
    if any(c.get("explore") for c in spec["cards"]):
        out.append(("An explorable table", LOWEST))
    if any(c.get("crossfilter") for c in spec["cards"]):
        out.append(("A chart that filters the dashboard when clicked", LOWEST))
    return out


def _too_old(spec, properties):
    """(blockers, warnings) about this Metabase's version and what the dashboard needs of it."""
    needs = pieces(spec)
    if not needs:
        return [], []
    found, tag = version_of(properties)
    if found is None:
        return [], ["Metabase did not say its version. The studio checks its newer pieces on Metabase 0.55 and later."]
    return [f"{what} needs Metabase 0.{line} or newer, and this one is {tag.lstrip('v')}. Update Metabase, or ask Claude "
            "to do without it." for what, line in needs if found[0] < line], []


# ---- the confirmation ----

def plan(slug):
    """What Go live would do, what stops it and what the user should know first. Writes nothing."""
    spec = specs.load(slug)
    if spec is None:
        raise MetabaseError("No such dashboard.")
    blockers = list(spec["problems"])
    warnings = []
    sensitive = []   # personal data the dashboard would publish: the user confirms it, card by card
    cards = [c for c in spec["cards"] if c["sql"]]
    if not cards:
        blockers.append("The dashboard has no card with a query.")
    kinds = {f["key"]: f["type"] for f in spec["filters"]}
    for card in cards:
        try:
            result = db.cache_get(specs.query(card, spec, ask=False), spec["database"], card["shown"])
        except filters.FilterError as exc:
            blockers.append(f'"{card["name"]}": {exc}')
            continue
        if result is None:
            blockers.append(f'"{card["name"]}" has not drawn yet. Open the dashboard and let every card load.')
            continue
        blockers.extend(specs.problems_with_result(card, result, kinds))
        # Metabase runs the query as it is written: what is hidden here is not hidden there.
        flagged = [c for c in result["columns"] if c.get("pii") or c.get("revealed")]
        secret = [c["name"] for c in flagged if c.get("sensitive") != "personal"]
        personal = [c["name"] for c in flagged if c.get("sensitive") == "personal"]
        if secret:
            blockers.append(f'"{card["name"]}" has a column that is never published ({", ".join(secret)}). Remove that column.')
        if personal:
            sensitive.append({"card": card["name"], "columns": personal})
        if (result.get("cost") or 0) > config.MAX_PLAN_COST:
            warnings.append(f'"{card["name"]}" is a heavy query. Everyone who opens the dashboard in Metabase runs it.')

    for entry in spec["filters"]:
        listing = specs.options_query(spec, entry["key"])
        if listing and db.cache_get(listing, spec["database"]) is None:
            blockers.append(f'The list for the filter "{entry["name"]}" has not loaded yet. Open the dashboard and let it load.')
    state = specs.published(slug)
    where = None
    live = None
    try:
        where = target(spec["database"])
        properties = _call("GET", "/api/session/properties") or {}
        where["version"] = version_of(properties)[1].lstrip("v")
        old, unsure = _too_old(spec, properties)
        blockers.extend(old)
        warnings.extend(unsure)
        if spec["filters"]:
            _field_ids(spec, where)
        if any(f["type"] in ("date", "day") for f in spec["filters"]):
            theirs = properties.get("report-timezone-long")
            if theirs and theirs != config.TIMEZONE:
                warnings.append(f"Metabase counts days in {theirs}, the studio in {config.TIMEZONE}. Around midnight a date "
                                "filter can show a different day there. Set the same time zone in Settings.")
        if state.get("dashboard_id"):
            live, blocker, warning = _live_dashboard(state, where)
            if blocker:
                blockers.append(blocker)
            if warning:
                warnings.append(warning)
    except MetabaseError as exc:
        blockers.append(str(exc))

    recorded = (state.get("cards") or {}) if live else {}
    keys = [c["key"] for c in cards]
    gone = [key for key in recorded if key not in keys]
    if gone:
        warnings.append(f"{len(gone)} {'card' if len(gone) == 1 else 'cards'} removed here will go to Metabase's trash.")
    explored = {c["key"] for c in cards if c["explore"]}
    unmodelled = [key for key in ((state.get("models") or {}) if live else {}) if key not in explored]
    if unmodelled:
        warnings.append(f"{len(unmodelled)} {'table is' if len(unmodelled) == 1 else 'tables are'} no longer explorable: "
                        f"{'its model goes' if len(unmodelled) == 1 else 'their models go'} to Metabase's trash, and "
                        "anything built on it in Metabase stops working.")
    return {
        "slug": slug,
        "name": spec["name"],
        "target": where,
        "mode": "update" if live else "create",
        "cards": {"create": len([k for k in keys if k not in recorded]),
                  "update": len([k for k in keys if k in recorded]), "trash": len(gone)},
        "explorable": len([c for c in cards if c["explore"]]),
        "blockers": blockers,
        "warnings": warnings,
        "sensitive": sensitive,
    }


# ---- the publish ----

def _field_ids(spec, where):
    """Metabase's id for every column a filter points at: {(card key, filter key): id}. Raises MetabaseError."""
    wanted = {}
    for card in spec["cards"]:
        for key in card.get("tags") or []:
            if card["filters"].get(key) == filters.VALUE:
                continue   # a plain variable: no column
            try:
                wanted[(card["key"], key)] = filters.column(card["filters"][key], spec["database"])[2]
            except (KeyError, filters.FilterError) as exc:
                raise MetabaseError(f'"{card["name"]}", filter "{key}": {exc}') from None
    if not wanted:
        return {}
    listed = _call("GET", f"/api/database/{where['database_id']}/fields") or []
    known = {(f.get("schema"), f.get("table_name"), f.get("name")): f.get("id") for f in listed}
    out = {}
    for pair, path in wanted.items():
        if path not in known:
            raise MetabaseError(f"Metabase does not know the column {'.'.join(path)} yet. Let Metabase sync the database, then try again.")
        out[pair] = known[path]
    return out


def _parameter_id(slug, key):
    return hashlib.sha256(f"{slug}:{key}".encode()).hexdigest()[:8]


def _listed(spec, key):
    """A filter's choices for a Metabase dropdown, as they stand here: opening the list in Metabase runs nothing."""
    return [value for value in specs.choices(spec, key) or [] if value is not None]


def _from_list(choices):
    return {"values_query_type": "list", "values_source_type": "static-list", "values_source_config": {"values": choices}}


def _parameters(spec):
    """The dashboard's filter widgets, the way Metabase stores them."""
    singles = specs.value_keys(spec)
    out = []
    for entry in spec["filters"]:
        widget, section = filters.WIDGETS[entry["type"]]
        parameter = {"id": _parameter_id(spec["slug"], entry["key"]), "name": entry["name"], "slug": entry["key"],
                     "type": widget, "sectionId": section}
        if entry["default"] not in (None, ""):
            if entry["type"] in ("date", "day"):
                parameter["default"] = entry["default"]
            elif entry["type"] == "boolean":
                parameter["default"] = [filters.truth(entry["default"])]
            else:
                parameter["default"] = [entry["default"]]
        choices = _listed(spec, entry["key"])
        if choices:
            parameter.update(_from_list(choices))
        if entry["key"] in singles and entry["type"] in ("text", "number"):
            parameter["isMultiSelect"] = False   # the query compares it with one value
        out.append(parameter)
    return out


def _card_body(card, where, spec, fields):
    """A card's SQL question: a filter on a table's column is a field filter, one used as a value a plain variable."""
    names = {f["key"]: f for f in spec["filters"]}
    tags, parameters = {}, []
    for key in card.get("tags") or []:
        entry = names[key]
        tag = {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{spec['slug']}/{card['key']}/{key}")),
               "name": key, "display-name": entry["name"]}
        widget = filters.WIDGETS[entry["type"]][0]
        parameter = {"id": tag["id"], "type": widget, "name": entry["name"], "slug": key}
        if card["filters"][key] == filters.VALUE:
            tag["type"] = filters.VARIABLES[entry["type"]]
            parameter["target"] = ["variable", ["template-tag", key]]
            choices = _listed(spec, key)
            if choices:
                parameter.update(_from_list(choices))   # the question's own dropdown, opened on its own
            if entry["type"] in ("text", "number"):
                parameter["isMultiSelect"] = False
        else:
            tag.update({"type": "dimension", "dimension": ["field", fields[(card["key"], key)], None], "widget-type": widget})
            parameter["target"] = ["dimension", ["template-tag", key]]
        tags[key] = tag
        parameters.append(parameter)
    return {
        "name": card["name"],
        "display": card["display"],
        "type": "question",
        "dataset_query": {"database": where["database_id"], "type": "native",
                          "native": {"query": card["sql"], "template-tags": tags}},
        "parameters": parameters,
        "visualization_settings": card["viz"],
    }


def _model_body(card, where, spec):
    """An explorable table's rows, as a Metabase model of its SQL. It lives in the collection: a model cannot sit in a
    dashboard."""
    return {
        "name": card["name"],
        "type": "model",
        "display": "table",
        "description": f"The rows behind “{card['name']}” on the dashboard “{spec['name']}”. Kept by the "
                       "studio: change it there.",
        "dataset_query": {"database": where["database_id"], "type": "native",
                          "native": {"query": card["sql"], "template-tags": {}}},
        "visualization_settings": {},
    }


def _explore_body(card, where, model_id):
    """The question on an explorable table's model, made in the query builder's terms: Metabase then gives its column
    titles' filter, sort and summarize, drill-through and Explore."""
    return {
        "name": card["name"],
        "display": "table",
        "type": "question",
        "dataset_query": {"database": where["database_id"], "type": "query", "query": {"source-table": f"card__{model_id}"}},
        "parameters": [],
        "visualization_settings": card["viz"],
    }


def _refs(model, card):
    """How Metabase names each of a model's columns, for the filters to point at: {column: field reference}."""
    refs = {}
    for column in model.get("result_metadata") or []:
        if isinstance(column, dict) and column.get("name"):
            refs[column["name"]] = column.get("field_ref") or ["field", column["name"], {"base-type": column.get("base_type")}]
    missing = [name for name in card["filters"].values() if name not in refs]
    if missing:
        raise MetabaseError(f'Metabase does not list the column "{missing[0]}" of "{card["name"]}". Open the model in '
                            "Metabase once, or check the column's name, then Go live again.")
    return refs


def _save_card(state, key, body, dashboard_id, where, slug):
    known = state["cards"].get(key)
    if known and _owned_card(known, dashboard_id, where):
        _call("PUT", f"/api/card/{known}", body)
        return known
    state["cards"][key] = _create_card(body, dashboard_id, where)
    _save_state(slug, state)
    return state["cards"][key]


def _save_model(state, card, where, spec, dashboard_id):
    """Create or update an explorable table's model. Returns it as Metabase has it, with its columns."""
    models = state.setdefault("models", {})
    body = _model_body(card, where, spec)
    known = models.get(card["key"])
    if known and _owned_card(known, dashboard_id, where):
        _call("PUT", f"/api/card/{known}", body)
    else:
        models[card["key"]] = _call("POST", "/api/card", {**body, "collection_id": where["collection_id"]})["id"]
        _save_state(spec["slug"], state)
    return _call("GET", f"/api/card/{models[card['key']]}")


def _create_card(body, dashboard_id, where):
    """Save the question inside the dashboard; on a Metabase that cannot, beside it in the collection."""
    try:
        return _call("POST", "/api/card", {**body, "dashboard_id": dashboard_id})["id"]
    except ApiError as exc:
        if exc.status != 400:
            raise
    return _call("POST", "/api/card", {**body, "collection_id": where["collection_id"]})["id"]


def _mappings(spec, card, card_id, refs=None):
    """Which filter drives what in a card: a template tag of its SQL, or a column of its model."""
    pid = lambda key: _parameter_id(spec["slug"], key)  # noqa: E731
    if card.get("explore"):
        return [{"parameter_id": pid(key), "card_id": card_id, "target": ["dimension", refs[column], {"stage-number": 0}]}
                for key, column in card["filters"].items()]
    out = []
    for key in card.get("tags") or []:
        if card["filters"].get(key) == filters.VALUE:
            target = ["variable", ["template-tag", key]]
        else:
            target = ["dimension", ["template-tag", key], {"stage-number": 0}]
        out.append({"parameter_id": pid(key), "card_id": card_id, "target": target})
    return out


def _clicks(spec, card):
    """A chart's click behaviour: the clicked point's value of a column sets a dashboard filter (Metabase's crossfilter)."""
    if not card.get("crossfilter"):
        return {}
    mapping = {}
    for key, column in card["crossfilter"].items():
        pid = _parameter_id(spec["slug"], key)
        mapping[pid] = {"id": pid, "source": {"type": "column", "id": column, "name": column},
                        "target": {"type": "parameter", "id": pid}}
    return {"click_behavior": {"type": "crossfilter", "parameterMapping": mapping}}


def _dashcards(spec, card_ids, current, refs):
    placed = {dc["card_id"]: dc["id"] for dc in current.get("dashcards") or [] if dc.get("card_id")}
    tabs = current.get("tabs") or []
    out = []
    fresh = -1
    for card in spec["cards"]:
        entry = {"row": card["row"], "col": card["col"], "size_x": card["size_x"], "size_y": card["size_y"],
                 "parameter_mappings": [], "series": []}
        if tabs:
            entry["dashboard_tab_id"] = tabs[0]["id"]
        if card["sql"]:
            card_id = card_ids[card["key"]]
            entry.update(id=placed.get(card_id, fresh), card_id=card_id, visualization_settings=_clicks(spec, card),
                         parameter_mappings=_mappings(spec, card, card_id, refs.get(card["key"])))
        else:
            entry.update(id=fresh, card_id=None, visualization_settings={
                "virtual_card": {"name": None, "display": card["display"], "visualization_settings": {},
                                 "dataset_query": {}, "archived": False},
                "text": card["text"]})
        if entry["id"] == fresh:
            fresh -= 1
        out.append(entry)
    return out


def publish(slug, sensitive_ok=False):
    """Create or update the dashboard in Metabase. Returns its link. Raises MetabaseError.

    A dashboard with personal data is published only when the user confirmed that.
    """
    with _lock:
        check = plan(slug)
        if check["blockers"]:
            raise MetabaseError(check["blockers"][0])
        if check["sensitive"] and not sensitive_ok:
            raise MetabaseError("This dashboard shows personal data. Confirm that in the Go live window first.")
        spec = specs.load(slug)
        where = check["target"]
        state = specs.published(slug) if check["mode"] == "update" else {}

        if not state.get("dashboard_id"):
            made = _call("POST", "/api/dashboard", {"name": spec["name"], "description": spec["description"] or None,
                                                    "collection_id": where["collection_id"]})
            state = {"dashboard_id": made["id"], "collection_id": where["collection_id"],
                     "database_id": where["database_id"], "cards": {}}
            _save_state(slug, state)  # saved after every step, so a retry continues instead of duplicating
        dashboard_id = state["dashboard_id"]

        fields = _field_ids(spec, where) if spec["filters"] else {}
        cards = [c for c in spec["cards"] if c["sql"]]
        # The models first: a column Metabase does not list stops Go live before any question changes.
        refs, models = {}, {}
        for card in [c for c in cards if c["explore"]]:
            model = _save_model(state, card, where, spec, dashboard_id)
            refs[card["key"]], models[card["key"]] = _refs(model, card), model["id"]
        for card in cards:
            body = _explore_body(card, where, models[card["key"]]) if card["explore"] else _card_body(card, where, spec, fields)
            _save_card(state, card["key"], body, dashboard_id, where, slug)

        keep = {c["key"] for c in cards}
        for key in [k for k in state["cards"] if k not in keep]:
            card_id = state["cards"].pop(key)
            if _owned_card(card_id, dashboard_id, where):
                _call("PUT", f"/api/card/{card_id}", {"archived": True})
            _save_state(slug, state)
        explored = {c["key"] for c in cards if c["explore"]}
        for key in [k for k in state.get("models", {}) if k not in explored]:
            model_id = state["models"].pop(key)   # a table removed, or no longer explorable: its model goes to the trash
            if _owned_card(model_id, dashboard_id, where):
                _call("PUT", f"/api/card/{model_id}", {"archived": True})
            _save_state(slug, state)

        current = _call("GET", f"/api/dashboard/{dashboard_id}")
        # Tabs are sent back as they are: leaving them out would delete tabs added in Metabase.
        saved = _call("PUT", f"/api/dashboard/{dashboard_id}", {
            "name": spec["name"], "description": spec["description"] or None,
            "dashcards": _dashcards(spec, state["cards"], current, refs),
            "parameters": _parameters(spec),
            "tabs": [{"id": tab["id"], "name": tab["name"]} for tab in current.get("tabs") or []]})
        state.update({
            "url": f"{config.METABASE_URL.rstrip('/')}/dashboard/{dashboard_id}",
            "published_at": datetime.now().isoformat(timespec="seconds"),
            "dashboard_updated_at": (saved or {}).get("updated_at"),
            "content": specs.content_hash(slug),
            "database_id": where["database_id"],
        })
        _save_state(slug, state)
        _seen[slug] = (time.monotonic(), "live")
        return {"url": state["url"], "mode": check["mode"], "cards": check["cards"], "target": where}


# ---- doctor ----

def doctor(with_queries=True):
    """What the key is and can reach, as lines of text."""
    lines = []
    me = _call("GET", "/api/user/current")
    lines.append(f"Key: accepted. It is the API user \"{me.get('common_name')}\"" + (", an ADMIN." if me.get("is_superuser") else ", not an admin."))
    databases = (_call("GET", "/api/database") or {}).get("data") or []
    lines.append(f"Databases it can query: {len(databases)}")
    for d in databases:
        lines.append(f"  id {d.get('id')}: {d.get('name')}")
    root = _call("GET", "/api/collection/root")
    if root.get("can_write"):
        lines.append('Notice: it can write to "Our analytics" itself. The studio never does.')
    if not config.DATABASES:
        lines.append("Go live is NOT ready: no database is set up yet.")
        return lines
    ready = 0
    for entry in config.DATABASES:
        try:
            where = target(entry["id"])
        except MetabaseError as exc:
            lines.append(f"Go live is NOT ready for \"{entry['name']}\": {exc}")
            continue
        if not ready:
            lines.append(f"Go live writes to the collection \"{where['collection']}\" (id {where['collection_id']}).")
        ready += 1
        lines.append(f"For \"{entry['name']}\", Go live uses the Metabase database \"{where['database']}\" (id {where['database_id']}).")
        if with_queries:
            for statement, expected in (("SHOW statement_timeout", "30s"), ("SHOW default_transaction_read_only", "on")):
                reply = _call("POST", "/api/dataset", {"database": where["database_id"], "type": "native",
                                                       "native": {"query": statement}})
                rows = (reply.get("data") or {}).get("rows") or [[None]]
                value = rows[0][0]
                lines.append(f"  {statement}: {value}" + ("" if value == expected else f"   <-- expected {expected}"))
    if ready == len(config.DATABASES):
        lines.append("Go live is ready.")
    return lines
