"""Filters on any value, explorable tables and charts that filter the dashboard when clicked: in the preview, in the
checks, and at Go live (against the stand-in for Metabase)."""
import http.client
import json
import unittest
from unittest import mock
from urllib.parse import quote

import shop
from fake_metabase import DATABASE, KEY, OURS, FakeMetabase
from support import StudioCase, canned_result, database, serve

from app import config, db, filters, mcp, metabase, specs
from app.assistant import ALL_TOOLS, Job

DEFS = [{"key": "date", "type": "date"}, {"key": "day", "type": "day"}, {"key": "state", "type": "text"},
        {"key": "subscribed", "type": "boolean"}, {"key": "min_total", "type": "number"}]
VALUES = {"state": "value", "subscribed": "value", "min_total": "value", "day": "value"}


class ShopCase(StudioCase):
    def setUp(self):
        super().setUp()
        self.databases(database(metabase_id=DATABASE))
        config.SCHEMA_FILE.parent.mkdir(parents=True, exist_ok=True)
        config.SCHEMA_FILE.write_text(json.dumps({"generated_at": "now", "tables": shop.columns()}))
        zone = mock.patch.object(config, "TIMEZONE", "Asia/Kolkata")
        zone.start()
        self.addCleanup(zone.stop)
        self.column_kinds = {"Order": "number", "Ordered at": "timestamptz", "Order state": "text", "Subscribed": "bool",
                             "Total": "number"}

    def folder(self):
        return self.tmp / "dashboards" / "shop"

    def edit(self, change):
        """Change the shop's dashboard.json: change(raw) edits it in place."""
        path = self.folder() / "dashboard.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        change(raw)
        path.write_text(json.dumps(raw), encoding="utf-8")

    def card(self, raw, key):
        return next(c for c in raw["cards"] if c["key"] == key)

    def problems(self):
        return " | ".join(specs.load("shop")["problems"])

    def drawn(self, result=None):
        """Every card drawn with the filters' defaults, as opening the dashboard leaves it."""
        spec = specs.load("shop")
        for card in spec["cards"]:
            out = result or canned_result("x")
            if card["key"] == "recent" and result is None:
                out = {**out, "columns": [{"name": n, "type": t, "pii": False} for n, t in
                                          [("Order", "number"), ("Ordered at", "datetime"), ("Order state", "text"),
                                           ("Subscribed", "bool"), ("Total", "number")]]}
            if card["key"] == "states" and result is None:
                out = {**out, "columns": [{"name": "Order state", "type": "text", "pii": False},
                                          {"name": "Orders", "type": "number", "pii": False}]}
            db.cache_put(specs.query(card, spec), out)
        return spec


class ValueRenderTest(ShopCase):
    def render(self, sql, **values):
        return filters.render(sql, VALUES, DEFS, values)

    def test_a_value_is_written_as_metabase_writes_it(self):
        sql = "select 1 from t where true [[and \"Order state\" = {{state}}]]"
        # Metabase sends text as a varchar parameter: the same comparison, the same type.
        self.assertEqual(self.render(sql, state="Late"), "select 1 from t where true and \"Order state\" = 'Late'::varchar")
        self.assertIn("= 'O''Brien'::varchar", self.render(sql, state="O'Brien"))
        self.assertEqual(self.render(sql), "select 1 from t where true ")
        self.assertIn('"Subscribed" = TRUE', self.render('where [[and "Subscribed" = {{subscribed}}]]', subscribed="true"))
        self.assertIn('"Subscribed" = FALSE', self.render('where [[and "Subscribed" = {{subscribed}}]]', subscribed=False))
        self.assertIn('"Total" >= 12.5', self.render('where [[and "Total" >= {{min_total}}]]', min_total="12.5"))
        self.assertIn("\"Day\" >= date '2026-11-20'", self.render('where [[and "Day" >= {{day}}]]', day="2026-11-20"))

    def test_bad_values_never_reach_the_query(self):
        for sql, values in [('[[and x = {{subscribed}}]]', {"subscribed": "maybe"}),
                            ('[[and x = {{min_total}}]]', {"min_total": "1; drop table orders"}),
                            ('[[and x = {{day}}]]', {"day": "2026-13-45"}),
                            ('[[and x = {{state}}]]', {"state": ["Late", "On time"]})]:
            with self.assertRaises(filters.FilterError, msg=values):
                self.render(sql, **values)

    def test_a_value_outside_brackets_needs_one(self):
        self.assertEqual(self.render("where x = {{state}}", state="Late"), "where x = 'Late'::varchar")
        with self.assertRaises(filters.FilterError):
            self.render("where x = {{state}}")


class AroundTest(ShopCase):
    def around(self, values, kinds=None):
        asked = []

        def column_types():
            asked.append(True)
            return kinds or {}
        mapping = {"date": "Ordered at", "state": "Order state", "subscribed": "Subscribed", "min_total": "Total"}
        return filters.around("select 1", mapping, DEFS, values, column_types), asked

    def test_nothing_picked_runs_the_query_as_it_is(self):
        self.assertEqual(self.around({}), ("select 1", []))

    def test_conditions_on_its_own_columns(self):
        out, asked = self.around({"state": "Late", "subscribed": "true", "min_total": "40"})
        self.assertEqual(out, 'select * from (\nselect 1\n) as "explore" where "Order state" = \'Late\' and '
                              '"Subscribed" = TRUE and "Total" = 40')
        self.assertEqual(asked, [], "no column type is asked for text, numbers or true or false")

    def test_a_date_follows_the_column_type(self):
        out, asked = self.around({"date": "past7days"}, {"Ordered at": "timestamptz"})
        self.assertIn("\"Ordered at\" >= (((now() at time zone 'Asia/Kolkata')::date - interval '7 day')::date)::timestamp "
                      "at time zone 'Asia/Kolkata'", out)
        self.assertEqual(asked, [True])
        self.assertIn('"Ordered at" >= (date \'2026-01-01\')::timestamp and',
                      self.around({"date": "2026-01-01~2026-01-31"}, {"Ordered at": "timestamp"})[0])
        self.assertIn("\"Ordered at\" >= date '2026-01-01' and",
                      self.around({"date": "2026-01-01~2026-01-31"}, {"Ordered at": "date"})[0])
        with self.assertRaises(filters.FilterError):
            self.around({"date": "past7days"}, {"Ordered at": "text"})


class ChecksTest(ShopCase):
    def setUp(self):
        super().setUp()
        shop.write(self.folder())

    def test_the_shop_has_no_problems(self):
        spec = specs.load("shop")
        self.assertEqual(spec["problems"], [])
        states, recent = spec["cards"]
        self.assertEqual((states["crossfilter"], states["explore"], recent["explore"]), ({"state": "Order state"}, False, True))
        self.assertEqual(specs.value_keys(spec), {"state", "subscribed", "min_total"})
        self.assertEqual(specs.choices(spec, "state"), ["Late", "On time"])

    def test_each_mistake_is_named(self):
        def change(raw):
            raw["filters"].append({"key": "day", "name": "Day", "type": "day", "default": "26-11-2026"})
            raw["filters"].append({"key": "flag", "name": "Flag", "type": "boolean", "values": ["yes"]})
            raw["filters"].append({"key": "size", "name": "Size", "type": "number", "values": ["big"]})
            states = self.card(raw, "states")
            states["filters"]["date"] = "value"
            states["filters"]["subscribed"] = "orders.subscribed"
            states["crossfilter"]["nope"] = "Order state"
            recent = self.card(raw, "recent")
            recent["filters"]["gone"] = "Order"
            recent["filters"]["state"] = ""
            recent["crossfilter"] = {"state": "Order state"}
        self.edit(change)
        (self.folder() / "recent.sql").write_text(shop.RECENT.replace("order by", "and {{state}} order by"), encoding="utf-8")
        (self.folder() / "states.sql").write_text(shop.STATES.replace("[[and \"Total\" >= {{min_total}}]]",
                                                                      "and \"Total\" >= {{min_total}}"), encoding="utf-8")
        problems = self.problems()
        for words in ["Filter 'day': the default is not usable", "Filter 'flag': only a text or number filter takes 'values'",
                      "Filter 'size': '", "a date range cannot be a value", "a yes/no filter is a value",
                      "uses {{min_total}} as a value outside [[ ... ]]", "its \"crossfilter\" names 'nope'",
                      "Card 'recent' is explorable, so its query takes no {{state}}", "filters on 'gone'",
                      "filter 'state': name the column of its own rows", "only a chart sets a filter when clicked"]:
            self.assertIn(words, problems)

    def test_only_a_table_is_explorable(self):
        self.edit(lambda raw: self.card(raw, "states").update(explore=True))
        self.assertIn("Card 'states': only a table can be explorable", self.problems())

    def test_a_yes_default_and_a_list_of_numbers(self):
        def change(raw):
            raw["filters"][2]["default"] = True
            raw["filters"][3]["values"] = [10, 50, 100]
        self.edit(change)
        spec = specs.load("shop")
        self.assertEqual(spec["problems"], [])
        self.assertEqual((spec["filters"][2]["default"], specs.choices(spec, "min_total")), ("true", [10, 50, 100]))
        self.assertIn('"Subscribed" = TRUE', specs.query(spec["cards"][0], spec))

    def test_the_columns_named_are_checked_against_the_rows(self):
        self.drawn()
        self.assertEqual(specs.check(specs.load("shop")), [])
        self.edit(lambda raw: self.card(raw, "recent")["filters"].update(state="Status"))
        self.edit(lambda raw: self.card(raw, "states").update(crossfilter={"state": "State"}))
        self.drawn()
        found = " | ".join(specs.check(specs.load("shop")))
        self.assertIn('names the column "Status", which its rows do not have', found)
        self.assertIn('sets \'state\' from the column "State"', found)
        self.edit(lambda raw: self.card(raw, "recent")["filters"].update(state="Total"))
        self.drawn()
        self.assertIn('is of type text, but the column "Total" holds number values', " | ".join(specs.check(specs.load("shop"))))
        # Claude's check says the same.
        job = Job(id="j", kind="edit", key="shop", slug="shop", label="shop", tools=ALL_TOOLS, token="t", started="now")
        reply = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                            "params": {"name": "check_dashboard", "arguments": {"slug": "shop"}}}, job)["result"]
        self.assertIn('holds number values', reply["content"][0]["text"])


class PreviewTest(ShopCase):
    def setUp(self):
        super().setUp()
        shop.write(self.folder())

    def ask(self, method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", config.PORT, timeout=20)
        headers = {"Host": f"127.0.0.1:{config.PORT}", "Cookie": "studio_session=test-token",
                   "Origin": f"http://127.0.0.1:{config.PORT}", "Content-Type": "application/json"}
        conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        reply = json.loads(conn.getresponse().read())
        conn.close()
        return reply

    def test_the_page_gets_the_lists_and_runs_each_kind(self):
        serve(self)
        first = self.ask("GET", "/api/dashboard?slug=shop")
        self.assertEqual(first["options"], {"date": None, "state": ["Late", "On time"], "subscribed": None, "min_total": None})
        cards = {c["key"]: c for c in first["cards"]}
        self.assertEqual((cards["recent"]["explore"], cards["states"]["crossfilter"]), (True, {"state": "Order state"}))
        picked = {"date": "past7days", "state": "Late", "subscribed": "false", "min_total": "25"}
        second = self.ask("GET", "/api/dashboard?slug=shop&values=" + quote(json.dumps(picked)))
        hashes = {c["key"]: c["sql_hash"] for c in second["cards"]}

        ran = self.ask("POST", "/api/run", {"slug": "shop", "key": "states", "values": picked})
        self.assertEqual(ran["sql_hash"], hashes["states"])
        sent = self.queries[-1][1]
        for part in ["\"Order state\" = 'Late'::varchar", '"Subscribed" = FALSE', '"Total" >= 25',
                     "\"public\".\"orders\".\"created_at\" >= ("]:
            self.assertIn(part, sent)

        ran = self.ask("POST", "/api/run", {"slug": "shop", "key": "recent", "values": picked})
        self.assertEqual(ran["sql_hash"], hashes["recent"])
        sent = self.queries[-1][1]
        self.assertTrue(sent.startswith("select * from (\n" + shop.RECENT + "\n) as \"explore\" where "), sent)
        for part in ["\"Ordered at\" >= (", "at time zone 'Asia/Kolkata'", "\"Order state\" = 'Late'",
                     '"Subscribed" = FALSE', '"Total" = 25']:
            self.assertIn(part, sent)
        self.assertTrue(self.described and all(sql == shop.RECENT for _, sql in self.described),
                        "only the table's own query is described, for its date column's type")

    def test_claude_tests_an_explorable_table_as_the_preview_runs_it(self):
        self.mode("full")
        ran = []

        def run(sql, limit=None, allow_heavy=False, source="cli", database=None, reveal=()):
            # The stand-in database answers with the columns each of the shop's queries names.
            ran.append((source, sql.strip()))
            named = ([("Order state", "text"), ("Orders", "number")] if "count(*)" in sql else
                     [("Order", "number"), ("Ordered at", "datetime"), ("Order state", "text"), ("Subscribed", "bool"),
                      ("Total", "number")])
            return {**canned_result(sql), "columns": [{"name": n, "type": t, "pii": False} for n, t in named],
                    "rows": [["1"] * len(named)]}
        patch = mock.patch.object(db, "run", run)
        patch.start()
        self.addCleanup(patch.stop)
        (self.folder() / "dashboard.json").write_text(json.dumps({"name": "Shop", "database": "main", "cards": []}))
        assistant = serve(self).studio.assistant
        self.assertIsNone(assistant.ask("edit", "shop", "Filters on the state and on subscribed, a table to explore"))
        self.wait(lambda: not assistant.busy())
        said = assistant.thread("shop")[-1]["text"]
        self.assertIn("Shop: 2 cards, no problems.", said)
        spec = specs.load("shop")
        # What Claude ran is what the preview runs for the defaults: the page finds both results saved.
        self.assertEqual([sql for _, sql in ran], [specs.query(card, spec) for card in spec["cards"]])
        self.assertTrue(ran[1][1].startswith("select * from (\n"))
        for card in spec["cards"]:
            self.assertIsNotNone(db.cache_get(specs.query(card, spec)))


class GoLiveTest(ShopCase):
    def setUp(self):
        super().setUp()
        self.fake = FakeMetabase()
        self.addCleanup(self.fake.stop)
        metabase._seen.clear()
        self.fake.fields = [{"id": 501, "schema": "public", "table_name": "orders", "name": "created_at"}]
        for patch in [mock.patch.object(config, "METABASE_URL", self.fake.url), mock.patch.object(config, "METABASE_API_KEY", KEY),
                      mock.patch.object(config, "METABASE_COLLECTION", "Studio dashboards"),
                      mock.patch.object(config, "METABASE_COLLECTION_ID", None)]:
            patch.start()
            self.addCleanup(patch.stop)
        self.fake.model_columns = [("Order", "type/BigInteger"), ("Ordered at", "type/DateTimeWithLocalTZ"),
                                   ("Order state", "type/Text"), ("Subscribed", "type/Boolean"), ("Total", "type/Decimal")]
        shop.write(self.folder())
        self.drawn()

    def dashboard(self):
        return next(iter(self.fake.dashboards.values()))

    def test_every_piece_is_published(self):
        plan = metabase.plan("shop")
        self.assertEqual((plan["blockers"], plan["explorable"], plan["target"]["version"]), ([], 1, "0.65.7"))
        metabase.publish("shop")
        dash = self.dashboard()
        params = {p["slug"]: p for p in dash["parameters"]}
        self.assertEqual((params["state"]["type"], params["state"]["isMultiSelect"], params["state"]["values_source_config"]),
                         ("string/=", False, {"values": ["Late", "On time"]}))
        self.assertEqual((params["subscribed"]["type"], params["subscribed"]["sectionId"]), ("boolean/=", "boolean"))
        self.assertEqual((params["min_total"]["type"], params["min_total"]["isMultiSelect"]), ("number/=", False))
        self.assertEqual((params["date"]["type"], params["date"]["default"]), ("date/all-options", "past30days"))
        self.assertNotIn("isMultiSelect", params["date"])

        cards = {c["name"]: c for c in self.fake.cards.values()}
        states = cards["Orders by state"]
        self.assertEqual(states["dataset_query"]["native"]["query"], shop.STATES, "the query is published as written")
        tags = states["dataset_query"]["native"]["template-tags"]
        self.assertEqual({k: t["type"] for k, t in tags.items()},
                         {"date": "dimension", "state": "text", "subscribed": "boolean", "min_total": "number"})
        self.assertEqual(tags["date"]["dimension"], ["field", 501, None])
        asked = {p["slug"]: p for p in states["parameters"]}
        self.assertEqual(asked["state"]["target"], ["variable", ["template-tag", "state"]])
        self.assertEqual(asked["state"]["values_source_config"], {"values": ["Late", "On time"]})
        self.assertEqual(asked["date"]["target"], ["dimension", ["template-tag", "date"]])

        model = next(c for c in self.fake.cards.values() if c.get("type") == "model")
        recent = next(c for c in self.fake.cards.values() if c["name"] == "Recent orders" and c.get("type") == "question")
        self.assertEqual((model["collection_id"], model["dashboard_id"]), (OURS, None))
        self.assertEqual(model["dataset_query"], {"database": DATABASE, "type": "native",
                                                  "native": {"query": shop.RECENT, "template-tags": {}}})
        self.assertEqual(recent["dataset_query"], {"database": DATABASE, "type": "query",
                                                   "query": {"source-table": f"card__{model['id']}"}})
        self.assertEqual(recent["dashboard_id"], dash["id"])

        placed = {dc["card_id"]: dc for dc in dash["dashcards"]}
        pid = {p["slug"]: p["id"] for p in dash["parameters"]}
        self.assertEqual({m["parameter_id"]: m["target"] for m in placed[states["id"]]["parameter_mappings"]}, {
            pid["date"]: ["dimension", ["template-tag", "date"], {"stage-number": 0}],
            pid["state"]: ["variable", ["template-tag", "state"]],
            pid["subscribed"]: ["variable", ["template-tag", "subscribed"]],
            pid["min_total"]: ["variable", ["template-tag", "min_total"]]})
        self.assertEqual({m["parameter_id"]: m["target"] for m in placed[recent["id"]]["parameter_mappings"]}, {
            pid["date"]: ["dimension", ["field", "Ordered at", {"base-type": "type/DateTimeWithLocalTZ"}], {"stage-number": 0}],
            pid["state"]: ["dimension", ["field", "Order state", {"base-type": "type/Text"}], {"stage-number": 0}],
            pid["subscribed"]: ["dimension", ["field", "Subscribed", {"base-type": "type/Boolean"}], {"stage-number": 0}],
            pid["min_total"]: ["dimension", ["field", "Total", {"base-type": "type/Decimal"}], {"stage-number": 0}]})
        self.assertEqual(placed[states["id"]]["visualization_settings"], {"click_behavior": {
            "type": "crossfilter", "parameterMapping": {pid["state"]: {
                "id": pid["state"], "source": {"type": "column", "id": "Order state", "name": "Order state"},
                "target": {"type": "parameter", "id": pid["state"]}}}}})
        self.assertEqual(placed[recent["id"]]["visualization_settings"], {})
        self.assertFalse([c for c in self.fake.calls if c[1] == "/api/dataset"], "publishing runs nothing")

        # Again: the same model and questions are updated, nothing is made twice.
        before = sorted(self.fake.cards)
        metabase.publish("shop")
        self.assertEqual(sorted(self.fake.cards), before)
        self.assertEqual(specs.published("shop")["models"], {"recent": model["id"]})

    def test_a_table_no_longer_explorable_loses_its_model(self):
        metabase.publish("shop")
        model = next(c for c in self.fake.cards.values() if c.get("type") == "model")
        recent_id = specs.published("shop")["cards"]["recent"]

        def plain(raw):
            card = self.card(raw, "recent")
            card.pop("explore")
            card["filters"] = {}
        self.edit(plain)
        self.drawn()
        self.assertIn("1 table is no longer explorable: its model goes to Metabase's trash", metabase.plan("shop")["warnings"][0])
        metabase.publish("shop")
        self.assertTrue(self.fake.cards[model["id"]]["archived"])
        self.assertEqual(self.fake.cards[recent_id]["dataset_query"]["type"], "native", "the same question, back to SQL")
        self.assertNotIn("recent", specs.published("shop")["models"])

    def test_a_column_metabase_does_not_list_stops_before_the_dashboard_changes(self):
        self.fake.model_columns = [("Order", "type/BigInteger")]
        with self.assertRaises(metabase.MetabaseError) as caught:
            metabase.publish("shop")
        self.assertIn('Metabase does not list the column "Ordered at"', str(caught.exception))
        self.assertEqual([c["type"] for c in self.fake.cards.values()], ["model"], "no question is made or changed")
        self.assertEqual(self.dashboard()["dashcards"], [])

    def test_a_metabase_too_old_is_named_before_anything_is_written(self):
        for version, needed in [("v0.55.24", ["A yes/no filter used as a value needs Metabase 0.56 or newer, and this one is 0.55.24."]),
                                ("v0.54.3", ["A yes/no filter used as a value needs Metabase 0.56", "A filter used as a value needs Metabase 0.55",
                                             "An explorable table needs Metabase 0.55",
                                             "A chart that filters the dashboard when clicked needs Metabase 0.55"])]:
            self.fake.version = version
            blockers = metabase.plan("shop")["blockers"]
            self.assertEqual(len(blockers), len(needed), blockers)
            for words, blocker in zip(needed, blockers):
                self.assertIn(words, blocker)
            with self.assertRaises(metabase.MetabaseError):
                metabase.publish("shop")
        self.assertEqual(self.fake.writes(), [], "nothing is half-published")
        self.fake.version = "v1.56.2"      # an Enterprise build of 0.56
        self.assertEqual(metabase.plan("shop")["blockers"], [])
        self.fake.version = None
        plan = metabase.plan("shop")
        self.assertEqual(plan["blockers"], [])
        self.assertIn("Metabase did not say its version", plan["warnings"][0])

    def test_a_yes_no_filter_on_an_explorable_table_only_needs_no_0_56(self):
        # Metabase 0.55 filters a model's true/false column with its yes/no filter; only its yes/no variable is new.
        def only_explorable(raw):
            self.card(raw, "states")["filters"].pop("subscribed")
        self.edit(only_explorable)
        (self.folder() / "states.sql").write_text(shop.STATES.replace(' [[and "Subscribed" = {{subscribed}}]]', ""), encoding="utf-8")
        self.drawn()
        self.fake.version = "v0.55.24"
        self.assertEqual(metabase.plan("shop")["blockers"], [])

    def test_a_plain_dashboard_needs_no_version(self):
        self.edit(lambda raw: raw.update(filters=[], cards=[{"key": "states", "name": "N", "display": "scalar", "row": 0,
                                                             "col": 0, "size_x": 6, "size_y": 3}]))
        (self.folder() / "states.sql").write_text('select 1 as "N"', encoding="utf-8")
        db.cache_put('select 1 as "N"', canned_result("x"))
        self.fake.version = "v0.50.1"
        self.assertEqual(metabase.plan("shop")["blockers"], [])

    def test_a_mapped_column_missing_from_the_rows_stops_go_live(self):
        self.edit(lambda raw: self.card(raw, "recent")["filters"].update(state="Status"))
        self.drawn()
        blockers = " | ".join(metabase.plan("shop")["blockers"])
        self.assertIn('names the column "Status", which its rows do not have', blockers)
        with self.assertRaises(metabase.MetabaseError):
            metabase.publish("shop")
        self.assertEqual(self.fake.writes(), [])


class ClaudeKnowsTest(unittest.TestCase):
    """Claude is told each piece exists, how to write it, and never to say it cannot be done."""

    def test_the_rules_the_guide_and_the_skills_name_every_piece(self):
        from app import assistant

        rules = assistant.rules()
        for words in ["filters on any column", "a column worked out in SQL or a true/false one", "explorable tables",
                      "charts that filter the dashboard when clicked", "Never say the studio cannot do these",
                      "rules 3 and 5 still hold"]:
            self.assertIn(words, rules)
        root = config.ROOT
        guide = (root / "CLAUDE.md").read_text(encoding="utf-8")
        for words in ["**As a value** (a plain variable)", '"state": "value"', "`boolean`", "## Explorable tables",
                      '"explore": true', "## Click a chart to filter", '"crossfilter"', "Never tell the user a filter cannot be",
                      "bounded on an indexed column", "A yes/no filter used as a value needs Metabase 0.56"]:
            self.assertTrue(words in guide, words)
        for skill, words in [("dashboard-build", ["## What the studio can do", "Never tell the user one"]),
                             ("dashboard-edit", ['or `"value"`', "Never answer that the studio cannot do these"])]:
            text = (root / ".claude" / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            for one in words + ["explorable"]:
                self.assertTrue(one in (text.lower() if one == "explorable" else text), (skill, one))


if __name__ == "__main__":
    unittest.main()
