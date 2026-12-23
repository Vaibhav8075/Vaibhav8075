"""Draw the README's charts and colour key, each in a dark and a light version.

    python scripts/figures.py

  class-key.svg     the colour key under the header (the header itself is scripts/street3d.py)
  indian-roads.svg  per-class IoU on Indian roads, before and after training on them
  bearing-tests.svg one network's score under four increasingly strict tests

Text is drawn as outlines so it looks the same on every device. That needs
Bahnschrift, which ships with Windows, so run this locally: CI does not.
"""
import pathlib
from html import escape

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
FONT = "C:/Windows/Fonts/bahnschrift.ttf"
W = 1200

# The six class colours, as set in the road segmentation project's config.py.
CLASSES = {
    "Road": "#804080", "Vehicle": "#00008e", "Pedestrian": "#dc143c",
    "Sidewalk": "#f423e8", "Traffic sign": "#dcdc00", "Background": "#464646",
}
THEMES = {
    "dark": {"page": "#0d1117", "ink": "#f0f6fc", "line": "#8b949e", "muted": "#9198a1", "grid": "#30363d", "mark": "#c07fc0"},
    "light": {"page": "#ffffff", "ink": "#1f2328", "line": "#59636e", "muted": "#59636e", "grid": "#d1d9e0", "mark": "#804080"},
}


class Lettering:
    """Bahnschrift at one weight and width, set as SVG outlines."""

    KERN = {"Va": -70, "av": -14}   # thousandths of an em

    def __init__(self, weight, width=100):
        font = instantiateVariableFont(TTFont(FONT), {"wght": weight, "wdth": width})
        self.glyphs, self.cmap = font.getGlyphSet(), font.getBestCmap()
        self.em = font["head"].unitsPerEm

    def _advance(self, s, i):
        kern = self.KERN.get(s[i:i + 2], 0) * self.em / 1000
        return self.glyphs[self.cmap[ord(s[i])]].width + kern

    def width(self, s, size):
        return sum(self._advance(s, i) for i in range(len(s))) * size / self.em

    def path(self, s, x, y, size, anchor="start"):
        k = size / self.em
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * self.width(s, size)
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for i, ch in enumerate(s):
            self.glyphs[self.cmap[ord(ch)]].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            x += self._advance(s, i) * k
        return pen.getCommands()

    def text(self, s, x, y, size, fill, anchor="start"):
        return f'<path fill="{fill}" d="{self.path(s, x, y, size, anchor)}"/>'


def svg(height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img">'
            f"<title>{escape(title)}</title>\n{body}\n</svg>\n")


def class_key(t):
    """The colours of the header's class map."""
    regular = Lettering(400)
    key, x = [], 0
    for label, colour in CLASSES.items():
        key.append((f'<rect x="{x + 1}" y="5" width="26" height="26" fill="{colour}" stroke="{t["line"]}" stroke-width="1.5"/>'
                    + regular.text(label, x + 38, 27, 26, t["muted"])))
        x += 38 + regular.width(label, 26) + 42
    spare = (W - (x - 42)) / (len(CLASSES) - 1)   # spread out so the key ends flush with the right edge
    body = "\n".join(f'<g transform="translate({i * spare:.1f} 0)">{item}</g>' for i, item in enumerate(key))
    return svg(38, "Class colours: " + ", ".join(CLASSES), body)


# --- Results ----------------------------------------------------------------

# Per-class IoU (%) on the IDD test images, means of three training runs:
# trained on Cityscapes only, then on Cityscapes and IDD together.
INDIAN_ROADS = [
    ("Sidewalk", 29.3, 78.7), ("Traffic sign", 48.0, 71.5), ("Pedestrian", 63.0, 81.4),
    ("Vehicle", 80.5, 92.5), ("Background", 92.6, 97.8), ("Road", 95.5, 98.4),
]

# PAC-1DCNN, clean macro-F1 (%).
BEARING_TESTS = [
    ("Bearings it has seen, at a new load", "CWRU", 99.9, None),
    ("Defect sizes it has never seen", "CWRU", 44.8, None),
    ("Bearings it has never seen", "Paderborn", 39.9, 33.3),
    ("Trained on artificial damage, tested on real", "Paderborn", 35.1, None),
]


def indian_roads(t):
    bold, regular = Lettering(600), Lettering(400)
    left, right, top, step = 216, 1130, 104, 58
    at = lambda v: left + (right - left) * v / 100
    out, x = [], left
    for filled, label in ((False, "Trained on Cityscapes only"), (True, "Trained on Cityscapes and Indian roads")):
        out.append(f'<circle cx="{x + 10}" cy="25" r="9" fill="{t["mark"] if filled else t["page"]}" stroke="{t["mark"]}" stroke-width="3"/>')
        out.append(regular.text(label, x + 30, 34, 26, t["ink"]))
        x += 30 + regular.width(label, 26) + 44
    bottom = top + step * (len(INDIAN_ROADS) - 1) + 34
    for v in range(0, 101, 25):
        out.append(f'<path stroke="{t["grid"]}" stroke-width="1.5" d="M{at(v):.1f} {top - 34}V{bottom}"/>')
        out.append(regular.text(f"{v}%" if v == 100 else str(v), at(v), bottom + 32, 24, t["muted"], "middle"))
    for i, (label, before, after) in enumerate(INDIAN_ROADS):
        y = top + step * i
        out.append(regular.text(label, left - 26, y + 10, 28, t["ink"], "end"))
        out.append(f'<path stroke="{t["mark"]}" stroke-width="4" d="M{at(before):.1f} {y}H{at(after):.1f}"/>')
        out.append(f'<circle cx="{at(before):.1f}" cy="{y}" r="9" fill="{t["page"]}" stroke="{t["mark"]}" stroke-width="3"/>')
        out.append(f'<circle cx="{at(after):.1f}" cy="{y}" r="11" fill="{t["mark"]}" stroke="{t["page"]}" stroke-width="2"/>')
        out.append(regular.text(f"{before:.1f}", at(before) - 20, y + 9, 26, t["muted"], "end"))
        out.append(bold.text(f"{after:.1f}", at(after) + 22, y + 10, 28, t["ink"]))
    return svg(bottom + 44, "IoU per class on Indian roads, before and after training on them", "\n".join(out))


def bearing_tests(t):
    bold, regular = Lettering(600), Lettering(400)
    top, step, right = 0, 92, 1080
    at = lambda v: right * v / 100
    out = []
    for i, (label, dataset, value, chance) in enumerate(BEARING_TESTS):
        y = top + step * i
        out.append(regular.text(label, 0, y + 28, 28, t["ink"]))
        out.append(regular.text(dataset, regular.width(label, 28) + 16, y + 28, 24, t["muted"]))
        end = at(value)
        out.append(f'<path fill="{t["mark"]}" d="M0 {y + 42}H{end - 4:.1f}q4 0 4 4V{y + 60}q0 4 -4 4H0z"/>')
        out.append(bold.text(f"{value:.1f}", end + 14, y + 64, 30, t["ink"]))
        if chance:
            out.append(f'<path stroke="{t["ink"]}" stroke-width="3" d="M{at(chance):.1f} {y + 36}V{y + 70}"/>')
            out.append(regular.text(f"The black line is random guessing, {chance}" if t["page"] == "#ffffff" else f"The white line is random guessing, {chance}",
                                    end + 100, y + 62, 24, t["muted"]))
    return svg(step * len(BEARING_TESTS) - 18, "Macro-F1 of the same network under four tests", "\n".join(out))


def main():
    for theme, t in THEMES.items():
        for name, draw in (("class-key", class_key), ("indian-roads", indian_roads), ("bearing-tests", bearing_tests)):
            path = ASSETS / theme / f"{name}.svg"
            path.write_text(draw(t), encoding="utf-8", newline="\n")
            print(path.relative_to(ASSETS.parent), f"{path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
