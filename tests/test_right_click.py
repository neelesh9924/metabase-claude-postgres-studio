"""Right-click options on the page, in Chrome or Edge (headless, over DevTools: cdp.py), on the real server with the
tests' stand-ins and made-up dashboards in a temporary folder: no database, Claude or Metabase is reached, and the test
fails if Metabase, a database check or the table list's reading is asked for.

A dashboard in the sidebar lists Open, Dashboard settings and, after a line, Remove from the studio… in red, which asks as
the gear's Remove does and moves the dashboard to the Trash. A card lists its own tools, in their words and order, and they
do what the tools do. Claude's reply lists Copy; a file attached to the next request lists Remove, which takes it off; a
draft lists Open and Remove this draft…; a version in Dashboard settings lists Go back to this; a Trash entry lists Put
back and Delete forever…, which asks and then deletes it from this PC; a database in Settings lists Edit and Remove
(asked, and kept here), and once open its form's buttons. The sidebar's tabs keep the browser's own menu. Skipped when
no Chrome or Edge is found.

STUDIO_SHOTS=<folder> saves a picture of each list, open."""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

import cdp
from support import StudioCase, database, serve

from app import checks, config, history, metabase, schema, specs
from launch import find_browser

BROWSER = find_browser("")
DRAFT = "draft-0123456789ab"
WEEKLY = [{"key": "today", "name": "Orders today", "display": "scalar", "row": 0, "col": 0, "size_x": 6, "size_y": 3},
          {"key": "list", "name": "Order list", "display": "table", "row": 0, "col": 6, "size_x": 12, "size_y": 6}]
# The open list, read from the page: each option's words, "!" before one in red (a danger), "-" for the line.
OPTIONS = """[...document.querySelectorAll('.ctx-menu > *')].map((el) => el.tagName === 'HR' ? '-'
  : (el.classList.contains('danger') ? '!' : '') + el.textContent)"""


@unittest.skipUnless(BROWSER, "needs Chrome or Edge")
class RightClickTest(StudioCase):
    def setUp(self):
        super().setUp()
        self.databases(database())
        self.tables("main", ["orders"])
        # Two versions of it: the first is one to go back to.
        self.dashboard("weekly", "Weekly orders", WEEKLY)
        history.record("weekly", "outside", "")
        self.dashboard("weekly", "Weekly orders", WEEKLY, description="Made up for the right-click test.")
        history.record("weekly", "claude", "Added a description")
        self.dashboard("stores", "Store hours", [
            {"key": "open", "name": "Stores open", "display": "scalar", "row": 0, "col": 0, "size_x": 6, "size_y": 3}])
        # Nothing here may reach Metabase, a database or the PC's own Claude: each of these fails, and is counted.
        never = {"Metabase": mock.patch.object(metabase, "_call"), "a database check": mock.patch.object(checks, "database"),
                 "a Metabase check": mock.patch.object(checks, "metabase_side"), "the table list": mock.patch.object(schema, "snapshot"),
                 "a browser window": mock.patch("webbrowser.open")}
        self.never = {}
        for what, patch in never.items():
            self.never[what] = patch.start()
            self.never[what].side_effect = AssertionError(f"{what} must not be reached")
            self.addCleanup(patch.stop)
        claude = mock.patch.object(checks, "claude", return_value={"ok": True, "path": "claude", "version": "0 (stand-in)"})
        claude.start()
        self.addCleanup(claude.stop)
        assistant = serve(self).studio.assistant
        assistant._add("weekly", "claude", "I added a card of today's orders.")
        assistant._add(DRAFT, "user", "Cakes sold per store each morning")
        self.browser = cdp.Browser(BROWSER)
        self.browser.start()
        self.addCleanup(self.browser.close)
        self.page = self.browser.page()
        self.page.call("Runtime.enable")
        self.page.navigate(f"http://127.0.0.1:{config.PORT}/auth?token=test-token")
        self.until("document.querySelector('#list .nav-item')")
        self.page.navigate(f"http://127.0.0.1:{config.PORT}/#weekly")
        self.until("document.querySelectorAll('#list .nav-item').length === 2 && document.querySelector('.msg.claude')"
                   " && document.querySelectorAll('#grid .card .tool:not([aria-disabled=\"true\"])').length === 5")

    def dashboard(self, slug, name, cards, description=""):
        folder = config.DASHBOARDS_DIR / slug
        folder.mkdir(exist_ok=True)
        for card in cards:
            (folder / f"{card['key']}.sql").write_text(f'select count(*) as "{card["name"]}" from orders', encoding="utf-8")
        (folder / "dashboard.json").write_text(json.dumps({"name": name, "description": description, "cards": cards}), encoding="utf-8")

    def until(self, condition, timeout=15):
        if not self.page.wait(condition, timeout=timeout):
            self.fail(f"the page never showed: {condition}")

    def mouse(self, x, y, button="left"):
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.page.call("Input.dispatchMouseEvent", {
                "type": kind, "x": x, "y": y, "button": "none" if kind == "mouseMoved" else button,
                "buttons": {"left": 1, "right": 2}[button] if kind == "mousePressed" else 0, "clickCount": 0 if kind == "mouseMoved" else 1})

    def at(self, script):
        """The middle of the element the script finds, or (dx, dy) from its corner when given."""
        box = self.page.evaluate(f"(() => {{ const el = {script}; if (!el) return null; el.scrollIntoView({{ block: 'nearest' }});"
                                 " const r = el.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })()")
        self.assertIsNotNone(box, script)
        return box

    def right_click(self, selector, corner=False, shot=None):
        """Right-clicks the thing as a mouse does; returns the list that opens ([] when none does)."""
        x, y, w, h = self.at(f"document.querySelector({json.dumps(selector)})")
        self.mouse(x + 14 if corner else x + w / 2, y + 14 if corner else y + h / 2, "right")
        self.page.wait("document.querySelector('.ctx-menu')", timeout=2)
        if shot and os.environ.get("STUDIO_SHOTS"):
            self.page.pump(0.4)   # the list's own rise in
            Path(os.environ["STUDIO_SHOTS"], f"{shot}.png").write_bytes(self.page.screenshot())
        return self.page.evaluate(OPTIONS)

    def choose(self, label):
        x, y, w, h = self.at(f"[...document.querySelectorAll('.ctx-menu .ctx-item')].find((b) => b.textContent === {json.dumps(label)})")
        self.mouse(x + w / 2, y + h / 2)

    def press(self, selector):
        x, y, w, h = self.at(f"document.querySelector({json.dumps(selector)})")
        self.mouse(x + w / 2, y + h / 2)

    def escape(self):
        self.page.key("Escape", key_code=27)

    def test_each_thing_lists_its_own_actions_and_deletes_go_the_studios_way(self):
        # The sidebar's tabs keep the browser's own menu.
        self.assertEqual(self.right_click("#openTrash"), [])

        # A dashboard in the sidebar.
        self.assertEqual(self.right_click('#list .nav-item[data-key="weekly"]', shot="dashboard"),
                         ["Open", "Dashboard settings", "-", "!Remove from the studio…"])
        self.escape()
        self.until("!document.querySelector('.ctx-menu')")

        # A card: its own tools, and they do what the tools do.
        self.assertEqual(self.right_click('.card[data-key="today"]', shot="card"), ["Table", "SQL", "Refresh"])
        self.choose("SQL")
        self.until("document.querySelector('.card[data-key=\"today\"] .sql-view')")
        self.assertEqual(self.right_click('.card[data-key="today"] .card-body', corner=True), ["Table", "SQL", "Refresh", "Copy"])
        self.escape()
        self.assertEqual(self.right_click('.card[data-key="list"]'), ["SQL", "Refresh"])
        self.escape()

        # Claude's reply; a file attached to the next request (pasted, as a copied file is), which Remove takes off as its ×
        # does; and a draft.
        self.assertEqual(self.right_click(".msg.claude", shot="reply"), ["Copy"])
        self.escape()
        self.page.evaluate("""(() => { const files = new DataTransfer(); files.items.add(new File(['North,120'], 'targets.csv'));
          document.getElementById('askForm').dispatchEvent(new ClipboardEvent('paste', { clipboardData: files, cancelable: true })); })()""")
        self.until("document.querySelectorAll('#askFiles .att-chip').length === 1")
        self.assertEqual(self.right_click("#askFiles .att-chip", shot="file"), ["!Remove"])
        self.choose("Remove")
        self.until("!document.querySelector('#askFiles .att-chip')")
        self.assertEqual(self.right_click(f'#drafts .nav-item[data-key="{DRAFT}"]', shot="draft"), ["Open", "-", "!Remove this draft…"])
        self.escape()

        # Dashboard settings from the sidebar: an earlier version lists Go back to this, inside the dialog.
        self.right_click('#list .nav-item[data-key="weekly"]')
        self.choose("Dashboard settings")
        self.until("document.querySelectorAll('#liveDialog .version').length === 2")
        self.assertEqual(self.right_click("#liveDialog .version:has(button)", shot="version"), ["Go back to this"])
        self.assertTrue(self.page.evaluate("document.querySelector('.ctx-menu').parentElement.id === 'liveDialog'"))
        self.escape()
        self.until("!document.querySelector('.ctx-menu')")
        self.page.evaluate("document.getElementById('liveDialog').close()")

        # Remove from the studio…: the gear's question, then the dashboard is in the Trash on this PC.
        self.right_click('#list .nav-item[data-key="stores"]')
        self.choose("Remove from the studio…")
        self.until("document.querySelector('#liveDialog[open] h2') && document.querySelector('#liveDialog h2').textContent === 'Remove Store hours?'")
        self.assertEqual(specs.slugs(), ["stores", "weekly"], "nothing goes before the question is answered")
        self.press("#liveDialog .btn.danger")
        self.until("document.querySelectorAll('#list .nav-item').length === 1")
        self.assertEqual(specs.slugs(), ["weekly"])
        [trashed] = specs.trash_dir().iterdir()
        self.assertTrue(trashed.name.startswith("stores-") and (trashed / "dashboard.json").is_file())

        # The Trash: Put back, then Delete forever…, which asks and then deletes it from this PC.
        self.press("#openTrash")
        self.until("document.querySelector('.trash-row')")
        self.assertEqual(self.right_click(".trash-row", shot="trash"), ["Put back", "-", "!Delete forever…"])
        self.choose("Delete forever…")
        self.until("document.querySelector('#liveDialog[open] h2') && document.querySelector('#liveDialog h2').textContent === 'Delete “Store hours” forever?'")
        self.assertTrue(trashed.exists(), "nothing goes before the question is answered")
        self.press("#liveDialog .btn.danger")
        self.until("document.querySelector('.trash-empty')")
        self.assertEqual(list(specs.trash_dir().iterdir()), [])

        # A database in Settings: Edit and Remove, which asks as its own Remove does; once open, its form's buttons.
        self.press("#openSettings")
        self.until("document.querySelector('.db[data-db]')")
        self.assertEqual(self.right_click(".db[data-db]", corner=True, shot="database"), ["Edit", "-", "!Remove"])
        self.choose("Remove")
        self.until("document.querySelector('#liveDialog[open] h2') && document.querySelector('#liveDialog h2').textContent === 'Remove “Warehouse”?'")
        self.press("#liveDialog .btn:not(.danger)")   # Keep it
        self.until("!document.getElementById('liveDialog').open")
        self.assertEqual([d["id"] for d in config.DATABASES], ["main"])
        self.right_click(".db[data-db]", corner=True)
        self.choose("Edit")
        self.until("document.querySelector('.db[data-db] form')")
        self.assertEqual(self.right_click(".db[data-db]", corner=True),
                         ["Close", "Read the table list", "Test connection", "Save", "-", "!Remove"])
        self.escape()

        thrown = [e["params"]["exceptionDetails"] for e in self.page.events if e.get("method") == "Runtime.exceptionThrown"]
        self.assertEqual(thrown, [])
        self.assertEqual({what: mocked.call_count for what, mocked in self.never.items() if mocked.call_count}, {})


if __name__ == "__main__":
    unittest.main()
