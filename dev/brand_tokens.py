"""The studios' colour tokens for static/brand.css, one definition for all six studios (docs/the-look.md): each made from
a studio's three colours (--brand, its accent words, --accent-dark, --ground) as CSS's color-mix(in oklab, a p%, b) would
make it, and written as plain hex, because code reads them (a chart's colours, a contrast check; the rollout of 27 Nov
2026 found color-mix() values broke both). Every pair that carries words is checked at WCAG AA, for all six studios in
light and dark. Prints the rows to paste into brand.css's colours, then any pair under AA (none, as written).

Usage: python dev/brand_tokens.py
"""
import math

STUDIOS = {   # brand (drawn things), accent (words and buttons on a light page), accent-dark (the same on a dark one), ground
    "website": ("#e0367a", "#c0215f", "#ff8ab8", "#4a0e2a"),
    "job": ("#0e9f6e", "#087a52", "#4fd9a0", "#0a3a2b"),
    "linkedin": ("#2563eb", "#1d4fd7", "#8aadff", "#0f2358"),
    "metabase": ("#7c3aed", "#6b2bd6", "#bba3ff", "#2a1162"),
    "reverse": ("#f59e0b", "#a8520a", "#fbbf4d", "#432a08"),
    "cloud": ("#06b6d4", "#0b7189", "#5dd9ee", "#08354a"),
}
DEFAULT = ("#3355e0", "#3355e0", "#8ea2ff", "#172150")


def rgb(hexa):
    hexa = hexa.lstrip("#")
    return [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def unlin(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def to_oklab(hexa):
    r, g, b = (lin(c) for c in rgb(hexa))
    l_ = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_ = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_ = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (math.copysign(abs(v) ** (1 / 3), v) for v in (l_, m_, s_))
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def from_oklab(L, a, b):
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bl = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return "#" + "".join(f"{round(min(1, max(0, unlin(min(1, max(0, c))))) * 255):02x}" for c in (r, g, bl))


def mix(a, p, b):
    """color-mix(in oklab, a p%, b)"""
    A, B = to_oklab(a), to_oklab(b)
    t = p / 100
    return from_oklab(*(x * t + y * (1 - t) for x, y in zip(A, B)))


def lum(hexa):
    r, g, b = (lin(c) for c in rgb(hexa))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def light(brand, accent, accent_dark, ground):
    t = {
        "bg": mix(brand, 6, "#f7f7f3"), "surface": "#ffffff", "surface-2": mix(brand, 6, "#f1f2ee"),
        "surface-3": mix(brand, 9, "#e5e7e1"), "line": mix(brand, 9, "#e2e4de"), "line-2": mix(brand, 12, "#cbcfc7"),
        "text": mix(ground, 30, "#111412"), "text-2": mix(ground, 22, "#424a45"), "text-3": mix(ground, 18, "#565f59"),
        "field-border": mix(ground, 18, "#7a837d"), "accent": accent, "accent-hover": mix(accent, 84, "#000000"),
        "on-accent": "#ffffff", "accent-soft": mix(brand, 13, "#ffffff"), "accent-soft-2": mix(brand, 22, "#ffffff"),
        "accent-ink": mix(accent, 80, "#000000"),
        "menu": ground, "menu-2": mix(ground, 80, "#000000"), "on-menu": "#f5f9f7", "on-menu-2": mix("#ffffff", 80, ground),
        "menu-btn": mix(brand, 28, "#ffffff"), "menu-btn-hover": mix(brand, 16, "#ffffff"),
        "toast": mix(ground, 86, "#000000"),
        # the floods: a band of the studio's own colour, words white on it
        "flood": accent, "flood-deep": mix(accent, 72, ground), "on-flood": "#ffffff",
        "seal": "#f7c548", "on-seal": "#2b2000",
    }
    t["menu-current"] = mix(brand, 30, t["menu"])
    t["menu-bar"] = mix(brand, 50, "#ffffff")
    t["on-flood-2"] = mix("#ffffff", 88, t["flood"])
    t["flood-soft"] = mix(brand, 16, "#f7f7f3")   # a second band, pale: the colour without the weight
    return t


def dark(brand, accent, accent_dark, ground):
    t = {
        "bg": mix(brand, 6, "#0b0d0c"), "surface": mix(brand, 6, "#131715"), "surface-2": mix(brand, 7, "#1a1f1c"),
        "surface-3": mix(brand, 10, "#252b28"), "line": mix(brand, 9, "#222825"), "line-2": mix(brand, 12, "#353c38"),
        "text": "#eaf0ec", "text-2": "#b6bfba", "text-3": "#8f9993", "field-border": "#6e7772",
        "accent": accent_dark, "accent-hover": mix(accent_dark, 84, "#ffffff"), "on-accent": mix(ground, 60, "#000000"),
        "accent-soft": mix(brand, 20, "#0b0d0c"), "accent-soft-2": mix(brand, 30, "#0b0d0c"), "accent-ink": mix(accent_dark, 78, "#ffffff"),
        "menu": mix(ground, 62, "#050605"), "menu-2": mix(ground, 40, "#030403"), "on-menu": "#f5f9f7",
        "on-menu-2": mix("#ffffff", 80, ground), "menu-btn": mix(brand, 28, "#ffffff"), "menu-btn-hover": mix(brand, 16, "#ffffff"),
        "toast": mix(ground, 86, "#000000"),
        "flood": mix(brand, 42, ground), "on-flood": "#ffffff",
        "seal": "#f2c04a", "on-seal": "#2b2000",
    }
    t["menu-current"] = mix(brand, 30, t["menu"])
    t["menu-bar"] = mix(brand, 50, "#ffffff")
    t["flood-deep"] = mix(t["flood"], 70, "#000000")
    t["on-flood-2"] = mix("#ffffff", 86, t["flood"])
    t["flood-soft"] = mix(brand, 14, "#0b0d0c")
    return t


# the pairs that carry words, (words, ground): 4.5:1 each; ("3:", …) for large words and marks only
PAIRS = [("text", "bg"), ("text", "surface"), ("text-2", "bg"), ("text-2", "surface-2"), ("text-3", "bg"), ("text-3", "surface"),
         ("text-3", "surface-2"), ("text-3", "accent-soft"), ("text-3", "flood-soft"), ("text", "flood-soft"), ("accent", "bg"), ("accent", "surface"),
         ("accent-ink", "accent-soft"), ("accent-ink", "accent-soft-2"), ("on-accent", "accent"), ("on-menu", "menu"), ("on-menu-2", "menu"),
         ("on-menu", "menu-current"), ("on-menu-2", "menu-2"), ("menu", "menu-btn"), ("menu", "menu-btn-hover"), ("on-menu", "toast"),
         ("on-flood", "flood"), ("on-flood-2", "flood"), ("on-flood", "flood-deep"), ("on-flood-2", "flood-deep"), ("on-seal", "seal"),
         ("accent-ink", "flood-soft")]
LARGE = [("field-border", "bg", 3), ("field-border", "surface", 3), ("seal", "flood", 1.6)]

ORDER = ["bg", "surface", "surface-2", "surface-3", "line", "line-2", "text", "text-2", "text-3", "field-border", "accent", "accent-hover",
         "on-accent", "accent-soft", "accent-soft-2", "accent-ink", "menu", "menu-2", "on-menu", "on-menu-2", "menu-current", "menu-bar",
         "menu-btn", "menu-btn-hover", "toast", "flood", "flood-deep", "on-flood", "on-flood-2", "flood-soft", "seal", "on-seal"]

worst = []
rows = []
for theme, make in (("light", light), ("dark", dark)):
    for name, colours in [("", DEFAULT), *STUDIOS.items()]:
        t = make(*colours)
        if name == "reverse":   # amber's flood: a yellow seal would not stand out on it, so a cream one
            t["seal"] = "#fff1d6" if theme == "light" else "#ffe7b3"
        for a, b in PAIRS:
            r = ratio(t[a], t[b])
            if r < 4.5:
                worst.append(f"{theme} {name or 'default'}: {a} on {b} {r:.2f}")
        for a, b, need in LARGE:
            r = ratio(t[a], t[b])
            if r < need:
                worst.append(f"{theme} {name or 'default'}: {a} on {b} {r:.2f} < {need}")
        sel = (":root" if not name else f':root[data-studio="{name}"]')
        if theme == "dark":
            sel = (':root[data-theme="dark"]' if not name else f':root[data-theme="dark"][data-studio="{name}"]')
        body = " ".join(f"--{k}: {t[k]};" for k in ORDER)
        rows.append(f"{sel} {{ {body} }}")
print("\n".join(rows))
print("\n/* AA problems */" if worst else "\n/* every pair at AA */")
for w in worst:
    print("/*", w, "*/")
