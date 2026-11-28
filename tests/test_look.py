"""The studios' shared look on the studio's page (static/brand.css, static/brand.js, docs/the-look.md), read from its files
and asked of its server: the page names its studio and loads the shared look first, with its own narrow layouts; the
colours the charts read are plain hex, light and dark, and the page's own styles leave them to the shared look; every
sticker the page asks for is in static/art, and every one there is used; the server sends the stickers and the fonts as
what they are; and no decorative motion runs on past five seconds (WCAG 2.2.2): only the busy pulse, a status, runs as
long as its work, and motion the reader drives with the scroll is the reader's own."""
import http.client
import re
import unittest
from pathlib import Path

from support import StudioCase, serve

from app import config

STATIC = Path(__file__).resolve().parent.parent / "static"
# What app.js's readTheme() gives ECharts: the charts' ink, its soft ink, the grid, the axes and the ground.
CHART_INKS = ("--text", "--text-3", "--line", "--line-2", "--surface")
HEX = re.compile(r"#[0-9a-f]{6}")


def tokens(css, selector):
    """The custom properties set by every rule with exactly this selector."""
    found = {}
    for body in re.findall(r"(?m)^" + re.escape(selector) + r"\s*\{([^}]*)\}", css):
        found.update((name, value.strip()) for name, value in re.findall(r"(--[\w-]+):\s*([^;]+);", body))
    return found


def top_level_parts(value):
    """An animation shorthand's comma-separated animations (commas inside cubic-bezier(...) are not separators)."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(value):
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            parts.append(value[start:i])
            start = i + 1
    return parts + [value[start:]]


def seconds(token):
    return float(token[:-2]) / 1000 if token.endswith("ms") else float(token[:-1])


class LookFilesTest(unittest.TestCase):
    def test_the_page_names_its_studio_and_loads_the_shared_look_first(self):
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="en" data-studio="metabase">', page)
        self.assertLess(page.index('href="/static/brand.css"'), page.index('href="/static/app.css"'))
        # its own laptop and phone layouts, not the shared look's pull-out menu or its panes that scroll
        self.assertEqual([word for word in ("data-narrow", "data-scroll") if word in page], [])

    def test_the_colours_the_charts_read_are_plain_hex_in_both_themes(self):
        brand = (STATIC / "brand.css").read_text(encoding="utf-8")
        for selector in (':root[data-studio="metabase"]', ':root[data-theme="dark"][data-studio="metabase"]'):
            found = tokens(brand, selector)
            self.assertEqual({name: found.get(name) for name in CHART_INKS if not HEX.fullmatch(found.get(name) or "")}, {}, selector)
        # ...and no stylesheet of the page's own sets one of them over the shared look's
        own = {p.name: p.read_text(encoding="utf-8") for p in STATIC.glob("*.css") if p.name != "brand.css"}
        self.assertEqual({name: [ink for ink in CHART_INKS if re.search(re.escape(ink) + r"\s*:", css)] for name, css in own.items()},
                         {name: [] for name in own})

    def test_every_sticker_asked_for_is_there_and_every_one_there_is_used(self):
        scripts = "".join(p.read_text(encoding="utf-8") for p in STATIC.glob("*.js"))
        asked = set(re.findall(r"\bart\(\"([a-z]+)\"", scripts))
        here = {p.stem for p in (STATIC / "art").glob("*.webp")}
        self.assertEqual(sorted(asked - here), [], "asked for, but not in static/art")
        self.assertEqual(sorted(name for name in here if f'"{name}"' not in scripts), [], "in static/art, but never shown")
        self.assertGreaterEqual(len(here), 10)

    def test_no_decorative_motion_runs_on_past_five_seconds(self):
        too_long = []
        for path in sorted(STATIC.glob("*.css")):
            css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
            for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
                if "animation-timeline" in body:
                    continue   # driven by the reader's scroll
                for value in re.findall(r"(?<![-\w])animation:\s*([^;]+)", body):
                    for part in top_level_parts(value.replace("!important", "")):
                        words = re.sub(r"\w[\w-]*\([^)]*\)", "", part).split()
                        if not words or words == ["none"]:
                            continue
                        times = [seconds(w) for w in words if re.fullmatch(r"[\d.]+m?s", w)]
                        counts = [w for w in words if w == "infinite" or re.fullmatch(r"\d+(\.\d+)?", w)]
                        name = next((w for w in words if w not in counts and not re.fullmatch(r"[\d.]+m?s", w)
                                     and w not in ("linear", "ease", "ease-in", "ease-out", "ease-in-out", "both", "forwards", "backwards",
                                                   "alternate", "reverse", "normal", "running", "paused")), "")
                        if name == "pulse":
                            continue   # the busy status, which runs as long as its work
                        if "infinite" in counts:
                            too_long.append(f"{path.name}: {selector.strip()}: {name} endless")
                            continue
                        duration, delay = (times + [0, 0])[:2]
                        total = delay + duration * (float(counts[0]) if counts else 1)
                        if total > 5:
                            too_long.append(f"{path.name}: {selector.strip()}: {name} {total:g} s")
        self.assertEqual(too_long, [])


    def test_a_sticker_keeps_to_its_band_and_takes_no_pointer(self):
        """A sticker never covers anything (docs/the-look.md): the shared look's sticker takes no pointer and a page top's art
        hangs nothing past its band; the studio's own places for a sticker or the bar's stamp sit inside their band (no
        negative offset or margin), above the edge's layer (brand.css draws the edge at z-index 3), the sticker fitting its
        place whole, so it shrinks with the band rather than reaching its edge."""
        def rules(css, wanted):
            css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
            return [(selector.strip(), body) for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css) if wanted(selector.strip())]

        brand = (STATIC / "brand.css").read_text(encoding="utf-8")
        app = (STATIC / "app.css").read_text(encoding="utf-8")
        self.assertIn("pointer-events: none", dict(rules(brand, lambda s: s == ".sticker"))[".sticker"])
        self.assertNotRegex(dict(rules(brand, lambda s: s == ".flood-art"))[".flood-art"], r"margin[^;]*-\d")
        placed = rules(app, lambda s: re.search(r"top-art|top-stamp|assist-mark|head-art|emptyMark", s))
        self.assertEqual([s for s, body in placed if re.search(r"(?<![-\w])(bottom|margin|margin-bottom)\s*:[^;]*-\d", body)], [])
        place = dict(rules(app, lambda s: s == ".top-art"))[".top-art"]
        self.assertGreaterEqual(int(re.search(r"z-index:\s*(\d+)", place).group(1)), 4)
        self.assertRegex(place, r"(?<![-\w])top:\s*\d")
        self.assertRegex(place, r"(?<![-\w])bottom:\s*\d")
        self.assertIn("max-height: 100%", dict(rules(app, lambda s: s == ".top-art .sticker"))[".top-art .sticker"])


class LookServedTest(StudioCase):
    def setUp(self):
        super().setUp()
        serve(self, token="look-token")

    def get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", config.PORT, timeout=10)
        conn.request("GET", path, headers={"Host": f"127.0.0.1:{config.PORT}"})
        response = conn.getresponse()
        response.read()
        conn.close()
        return response.status, response.getheader("Content-Type")

    def test_the_server_sends_the_stickers_and_the_fonts_as_what_they_are(self):
        self.assertEqual([self.get("/static/art/dashboard.webp"), self.get("/static/fonts/bricolage-grotesque-latin-wght-normal.woff2")],
                         [(200, "image/webp"), (200, "font/woff2")])


if __name__ == "__main__":
    unittest.main()
