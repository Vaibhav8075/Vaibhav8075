"""Draw the README's three images, each in a dark and a light version.

    python scripts/figures.py

  street.svg        the header: a street scene, half line drawing, half class map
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


def svg(height, title, body, css=""):
    style = f"<style>{css}</style>" if css else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img">'
            f"<title>{escape(title)}</title>{style}\n{body}\n</svg>\n")


# --- Street scene -----------------------------------------------------------
# Each object has an outline per class (its silhouette in the class map) and
# details that only the line drawing shows. (0, 0) is where it meets the ground.

def circle(x, y, r):
    return f"M{x - r} {y}a{r} {r} 0 1 0 {2 * r} 0a{r} {r} 0 1 0 {-2 * r} 0z"


def box(x, y, w, h):
    return f"M{x} {y}h{w}v{h}h{-w}z"


def wheels(r, *xs):
    return [circle(x, -r, r) for x in xs], "".join(circle(x, -r, r * 0.45) for x in xs)


def rickshaw():
    # Three-wheeler: canvas hood, open sides, one small wheel under a narrow nose.
    tyres, hubs = wheels(18, 44, 172)
    body = "M6 -34L10 -112Q12 -158 40 -162H118Q136 -162 144 -146L160 -96Q186 -90 190 -62L194 -40Q194 -32 184 -32H150L142 -26H12Q6 -26 6 -34Z"
    detail = ("M56 -162V-112L66 -58H128L146 -100 M10 -112H56 M34 -161V-112 M66 -58V-26 M128 -58L134 -26"
              " M70 -84H92V-58 M70 -84L64 -112 M124 -160L148 -98H160 M132 -84L148 -90 M8 -58H66"
              " M154 -32Q156 -50 172 -50Q188 -50 192 -40") + circle(182, -72, 7) + hubs
    return [("Vehicle", [body, *tyres])], detail


def bus():
    tyres, hubs = wheels(25, 62, 212)
    body = "M4 -30V-188Q4 -204 20 -204H304Q318 -204 321 -190L326 -96V-30Q326 -24 320 -24H10Q4 -24 4 -30Z"
    windows = "".join(box(18 + 46 * i, -178, 38, 48) for i in range(5))
    detail = windows + box(254, -178, 30, 148) + "M294 -178H312L317 -112H294Z M4 -112H254 M4 -98H254 M269 -178V-30" + circle(316, -56, 7) + hubs
    return [("Vehicle", [body, *tyres])], detail


def car():
    tyres, hubs = wheels(21, 52, 176)
    body = "M6 -26L4 -56Q8 -66 44 -70L74 -104Q80 -110 92 -110H146Q158 -110 176 -74L214 -64Q226 -58 224 -28Q224 -24 218 -24H10Q6 -24 6 -26Z"
    detail = "M58 -72L82 -100H108V-72Z M118 -72V-100H144Q152 -98 164 -72Z M113 -72V-26 M122 -60H134 M4 -48H20 M206 -52H222" + hubs
    return [("Vehicle", [body, *tyres])], detail


def scooter():
    tyres, hubs = wheels(16, 20, 104)
    body = "M4 -34Q4 -54 18 -56H62L68 -28H82L88 -84L80 -90L84 -96L100 -88L96 -78L110 -34L100 -30L90 -16H28L14 -30Z"
    rider = ("M40 -56L42 -108Q50 -120 64 -114L70 -98L94 -92L92 -82L64 -86L62 -68L84 -62Q88 -60 86 -54L82 -20H70L72 -48L46 -50Z")
    helmet = "M42 -132A16 16 0 0 1 74 -132L72 -122Q58 -114 44 -122Z"
    return [("Vehicle", [body, *tyres]), ("Pedestrian", [rider, helmet])], "M58 -134H74" + hubs


def walker(kind):
    head = circle(0, -108, 11)
    legs = "M-11 -50L-18 0H-7L1 -38L9 0H20L12 -50Z"
    torso = "M-13 -84Q-12 -94 0 -94Q12 -94 13 -84L15 -46H-14Z"
    if kind == "sari":
        return [("Pedestrian", [head, "M-12 -84Q-10 -94 0 -94Q10 -94 12 -84L13 -60L22 0H-20L-13 -60Z"])], "M-11 -88L13 -58L4 0 M-13 -60H13"
    if kind == "bag":
        return [("Pedestrian", [head, legs, torso, "M-14 -86H-25Q-29 -84 -29 -56H-14Z"])], "M-25 -70H-15 M4 -84L8 -56"
    return [("Pedestrian", [head, legs, torso])], "M2 -84L7 -54"


def sign(kind):
    # Only the plate is a traffic sign; the pole counts as background.
    pole = "M0 0V-134"
    if kind == "warning":
        return [("Traffic sign", ["M0 -198L36 -136H-36Z"])], "M0 -178V-158M0 -150V-147" + pole
    if kind == "round":
        return [("Traffic sign", [circle(0, -164, 31)])], circle(0, -164, 23) + "M-16 -148L16 -180" + pole
    return [("Traffic sign", [box(-32, -196, 64, 60)])], "M-12 -146V-186H4Q14 -184 14 -174Q14 -164 4 -163H-12" + pole


KERB, WALK, GROUND, FLOOR = 440, 474, 552, 584   # y of building line, sidewalk edge, tyres, bottom
SPLIT = 600                                       # x where the drawing becomes the class map
SCENE = [  # drawn back to front
    (sign("parking"), 356, WALK - 4), (walker("sari"), 70, WALK - 6), (walker("bag"), 426, WALK - 8),
    (walker("plain"), 474, WALK - 4), (sign("warning"), 548, WALK - 4),
    (walker("sari"), 728, WALK - 8), (sign("round"), 772, WALK - 4),
    (walker("bag"), 1160, WALK - 6),
    (car(), 24, GROUND), (scooter(), 330, GROUND - 6), (rickshaw(), 488, GROUND), (bus(), 806, GROUND),
]


def buildings():
    out = []
    for x, top, w, cols, rows in [(-10, 262, 150, 3, 3), (150, 300, 120, 2, 2), (280, 236, 130, 3, 4), (420, 286, 200, 4, 3),
                                   (630, 250, 110, 2, 4), (750, 304, 160, 3, 2), (920, 240, 140, 3, 4), (1070, 280, 140, 3, 3)]:
        out.append(box(x, top, w, KERB - top))
        gap = w / cols
        out += [box(round(x + gap * c + gap * 0.28), top + 20 + 38 * r, round(gap * 0.44), 20) for c in range(cols) for r in range(rows)]
    out.append("M176 300V276H214V300 M182 276V268H208V276 M300 236V214 M292 214H308")   # water tank, aerial
    return "".join(out)


def street(t):
    bold, regular = Lettering(700, 100), Lettering(400)
    drawn, mapped = [], []
    drawn.append(f'<path class="d" d="{buildings()}"/>')
    drawn.append(f'<path class="d" d="{box(-5, KERB, W + 10, WALK - KERB)}"/>')
    drawn.append(f'<path class="d" d="{"".join(f"M{x} {KERB}l-14 {WALK - KERB}" for x in range(30, W + 20, 60))}"/>')
    mapped.append(f'<path fill="{CLASSES["Background"]}" d="{box(0, 0, W, FLOOR)}"/>')
    mapped.append(f'<path fill="{CLASSES["Sidewalk"]}" d="{box(0, KERB, W, WALK - KERB)}"/>')
    road_drawn = f'<path class="d" d="{box(-5, WALK, W + 10, FLOOR - WALK + 5)}{"".join(box(x, 566, 64, 6) for x in range(20, W, 130))}"/>'
    road_mapped = f'<path fill="{CLASSES["Road"]}" d="{box(0, WALK, W, FLOOR - WALK)}"/>'
    on_road = False
    for (parts, detail), x, y in SCENE:
        if y > WALK and not on_road:
            drawn.append(road_drawn)
            mapped.append(road_mapped)
            on_road = True
        outline = "".join(f'<path class="d" d="{d}"/>' for _, shapes in parts for d in shapes)
        drawn.append(f'<g transform="translate({x} {y})">{outline}<path class="n" d="{detail}"/></g>')
        fills = "".join(f'<path class="m" fill="{CLASSES[c]}" d="{d}"/>' for c, shapes in parts for d in shapes)
        mapped.append(f'<g transform="translate({x} {y})">{fills}</g>')

    size = 196
    size *= (W - 40) / bold.width("Vaibhav Goel", size)
    name = bold.path("Vaibhav Goel", 14, 176, size)

    key, x = [], 0
    for label, colour in CLASSES.items():
        key.append(f'<rect x="{x + 1}" y="607" width="26" height="26" fill="{colour}" stroke="{t["line"]}" stroke-width="1.5"/>')
        key.append(regular.text(label, x + 38, 629, 26, t["muted"]))
        x += 38 + regular.width(label, 26) + 42
    # Spread the key so it ends flush with the right edge.
    spare = (W - (x - 42)) / (len(CLASSES) - 1)
    key = "".join(f'<g transform="translate({i * spare:.1f} 0)">{key[2 * i]}{key[2 * i + 1]}</g>' for i in range(len(CLASSES)))

    # The map sweeps in once from the right and stops halfway. Without animation support it is simply there.
    css = (f'.d{{fill:{t["page"]};stroke:{t["line"]};stroke-width:2;stroke-linejoin:round}}'
           f'.n{{fill:none;stroke:{t["line"]};stroke-width:2;stroke-linejoin:round;stroke-linecap:round}}'
           f'.m{{stroke:#f0f6fc;stroke-width:1.5;stroke-linejoin:round}}'
           f'@keyframes sweep{{from{{transform:translateX({W - SPLIT}px)}}to{{transform:none}}}}'
           f'.sweep{{animation:sweep 2.4s cubic-bezier(.6,0,.2,1) .5s backwards}}'
           f'@media (prefers-reduced-motion:reduce){{.sweep{{animation:none}}}}')
    body = f"""<defs><clipPath id="frame"><rect width="{W}" height="{FLOOR}"/></clipPath><clipPath id="map"><rect class="sweep" x="{SPLIT}" width="{W}" height="{FLOOR}"/></clipPath></defs>
<g clip-path="url(#frame)">
<path fill="{t["page"]}" d="{box(0, 0, W, FLOOR)}"/>
{"".join(drawn)}
<path fill="{t["ink"]}" d="{name}"/>
<g clip-path="url(#map)">{"".join(mapped)}<path fill="#ffffff" d="{name}"/></g>
<rect class="sweep" x="{SPLIT - 2}" width="4" height="{FLOOR}" fill="{t["ink"]}"/>
</g>
{key}"""
    return svg(636, "Vaibhav Goel. A street scene, half line drawing and half segmentation map.", body, css)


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
        for name, draw in (("street", street), ("indian-roads", indian_roads), ("bearing-tests", bearing_tests)):
            path = ASSETS / theme / f"{name}.svg"
            path.write_text(draw(t), encoding="utf-8", newline="\n")
            print(path.relative_to(ASSETS.parent), f"{path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
