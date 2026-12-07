"""Take the README's two dashboard pictures from the demo (dev/demo_server.py), on its made-up data.

The demo runs with stand-ins for the database, Claude and Metabase in a temporary folder, and refuses any
database connection; nothing here reaches a real Metabase or database. Chrome or Edge, headless on a
throwaway profile, is driven over DevTools (tests/cdp.py).

- dashboard-light.png: the made-up cake shop beside Ask Claude.
- filters.png: its Store filter set by a click on a store's bar, Yes for club members, and its
  explorable table filtered from the Cake column's title, with Ask Claude hidden.

The page starts light from a light system (its theme left on auto), so the charts read the light theme's
colours. A picture is refused while the page shows this PC's user name, home folder or temp folder.

Run from the project root:  python dev/shots.py [out-folder]     (default docs/img)
"""
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import cdp  # noqa: E402  (after the path tweak)
from launch import find_browser  # noqa: E402

WIDTH, HEIGHT = 1422, 748
# Time-driven motion finished (a sticker at rest); motion the reader's scroll drives is left alone.
SETTLE = """(() => { for (const a of document.getAnimations()) { const t = a.effect && a.effect.getComputedTiming();
  if (a.timeline === document.timeline && t && t.iterations !== Infinity) a.finish(); } })()"""
# The cake shop drawn: its eight cards, none waiting or dimmed, its charts painted, its stickers loaded.
DRAWN = """(() => { const cards = [...document.querySelectorAll('.grid > .card')];
  return cards.length === 8 && !document.querySelector('.grid .placeholder, .grid .dim, .grid .problem')
    && cards.filter((c) => c.querySelector('.chart')).every((c) => c.querySelector('.chart canvas, .chart svg'))
    && [...document.querySelectorAll('img.sticker')].every((i) => i.complete); })()"""
CARD = "[...document.querySelectorAll('.grid > .card')].find((c) => (c.querySelector('.card-title') || {}).textContent === %s)"


def private_words():
    """This PC's user name and folders, as the page could show them."""
    return sorted({getpass.getuser(), str(Path.home()), str(Path(tempfile.gettempdir()))}, key=len, reverse=True)


def shot(page, path):
    """Capture the window, unless the page shows any of this PC's details."""
    for word in private_words():
        seen = page.evaluate("(() => { const n = %s.toLowerCase(); const texts = [document.body.innerText];"
                             " for (const el of document.querySelectorAll('input, textarea, select')) texts.push(el.value || '', el.placeholder || '');"
                             " for (const el of document.querySelectorAll('[title], [aria-label]')) texts.push(el.title || '', el.getAttribute('aria-label') || '');"
                             " return texts.join('\\n').toLowerCase().includes(n); })()" % json.dumps(word))
        if seen:
            raise SystemExit(f"Refused {path.name}: the page shows this PC's details.")
    path.write_bytes(page.screenshot())
    print(f"  wrote {path}")


def settle(page):
    if not page.wait(DRAWN, timeout=30, after=0.8):
        raise SystemExit("The cake shop did not finish drawing.")
    page.evaluate(SETTLE)
    page.pump(0.4)


def take(page, port, out):
    # a light system, so the page starts light by itself and its charts read light colours
    page.call("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": "light"}]})
    page.navigate(f"http://127.0.0.1:{port}/auth?token=demo")
    if not page.wait("document.readyState === 'complete' && document.querySelectorAll('#list .nav-item').length >= 3", timeout=30):
        raise SystemExit("The studio did not open.")
    if page.evaluate("document.documentElement.dataset.theme") != "light":
        raise SystemExit("The page did not start light.")
    page.evaluate("location.hash = 'cakes'")
    settle(page)
    shot(page, out / "dashboard-light.png")

    # a click on Old Town's bar in "Orders by store", as a mouse gives it: the Store filter takes its value
    x, y = page.evaluate("""(() => { const box = (%s).querySelector('.chart'); const chart = echarts.getInstanceByDom(box);
      const option = chart.getOption(); const i = option.yAxis[0].data.indexOf('Old Town'); const value = option.series[0].data[i];
      const [px, py] = chart.convertToPixel({ seriesIndex: 0 }, [(typeof value === 'object' ? value.value : value) / 2, i]);
      const r = box.getBoundingClientRect(); return [r.left + px, r.top + py]; })()""" % (CARD % json.dumps("Orders by store")))
    for kind, button, buttons in (("mouseMoved", "none", 0), ("mousePressed", "left", 1), ("mouseReleased", "left", 0)):
        page.call("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": button, "buttons": buttons, "clickCount": 1})
    if not page.wait("document.querySelector('select[data-key=\"store\"]').value === 'Old Town'", timeout=10):
        raise SystemExit("The click on the bar set no filter.")
    page.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 103, "button": "none", "buttons": 0})   # off the chart
    # club members only, from the Yes/No filter; Ask Claude hidden, for the room
    page.evaluate("(() => { const s = document.querySelector('select[data-key=\"club\"]'); s.value = 'true';"
                  " s.dispatchEvent(new Event('change', { bubbles: true })); })()")
    page.pump(1.0)
    page.evaluate("document.getElementById('hideAssist').click()")
    page.pump(0.8)
    settle(page)
    # the explorable table's Cake column, filtered from its title as someone typing would
    page.evaluate("(%s).querySelector('[data-tool=\"col:1\"]').click()" % (CARD % json.dumps("Recent orders")))
    if not page.wait("!!document.querySelector('.col-menu [data-tool=\"menu:text\"]')", timeout=10):
        raise SystemExit("The Cake column's menu did not open.")
    page.evaluate("(() => { const i = document.querySelector('.col-menu [data-tool=\"menu:text\"]'); i.focus(); i.value = 'choc';"
                  " i.dispatchEvent(new Event('change', { bubbles: true })); })()")
    if not page.wait("!!document.querySelector('.table-note') && !!document.querySelector('.col-menu')", timeout=10):
        raise SystemExit("The Cake column's filter did not apply.")
    page.evaluate("document.querySelector('.col-menu [data-tool=\"menu:text\"]').focus()")
    settle(page)
    shot(page, out / "filters.png")


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    browser = find_browser("")
    if not browser:
        raise SystemExit("Chrome or Edge is needed for the pictures.")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DEMO_", "STUDIO_", "FAKE_"))}
    port = cdp.free_port()
    with tempfile.TemporaryDirectory(prefix="studio-shots-") as scratch:
        log_path = Path(scratch) / "demo.log"
        with log_path.open("w", encoding="utf-8") as log:
            demo = subprocess.Popen([sys.executable, str(ROOT / "dev" / "demo_server.py"), str(port)], cwd=ROOT,
                                    env={**env, "PYTHONUNBUFFERED": "1"}, stdout=log, stderr=subprocess.STDOUT)
            started = ""
            try:
                for _ in range(150):
                    started = next((line for line in log_path.read_text(encoding="utf-8").splitlines() if "Demo studio" in line), "")
                    if started or demo.poll() is not None:
                        break
                    time.sleep(0.2)
                if not started:
                    raise SystemExit("The demo did not start:\n" + log_path.read_text(encoding="utf-8")[-2000:])
                with cdp.Browser(browser, width=WIDTH, height=HEIGHT) as chrome:
                    page = chrome.page()
                    page.call("Page.enable")
                    page.call("Runtime.enable")
                    take(page, port, out)
            finally:
                demo.terminate()   # on Windows the demo's own clean-up does not run: its folder is removed here
                try:
                    demo.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    demo.kill()
                found = re.search(r"\(folder (.+?)\)", started)
                folder = Path(found.group(1)) if found else None
                if folder and folder.name.startswith("studio-demo-") and folder.parent == Path(tempfile.gettempdir()):
                    shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    main()
