"""Join the Blender passes of the street into the README header.

    python scripts/compose_street.py --font                                       # once, before Blender
    blender -b -P scripts/street3d.py -- --mode day   --frames 150 --width 1280   # and night, class
    python scripts/compose_street.py

A divider sweeps across the street. Left of it is the lit render, right of it the class map of the
same frame. The light theme gets the day render, the dark theme the night one. Writes
assets/<theme>/street.webp (the loop) and street-still.webp (for people who prefer reduced motion).
"""
import argparse
import math
import pathlib
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
PASSES = ROOT / "build" / "street"
FRAME_MS = 67          # 150 frames make a 10 second loop
LEAN = 0.16            # sideways lean of the divider, as a share of the height
QUALITY = 72


def bold_font():
    """Bahnschrift is a variable font and Blender only sees its regular weight, so cut a bold one."""
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    out = ROOT / "build" / "bahnschrift-bold.ttf"
    out.parent.mkdir(exist_ok=True)
    instantiateVariableFont(TTFont("C:/Windows/Fonts/bahnschrift.ttf"), {"wght": 700, "wdth": 100}).save(out)
    print(f"Saved {out}")


def lens(image, strength):
    """The soft glow a real lens puts around bright lights."""
    w = image.width
    bright = image.point(lambda v: max(0, v - 175) * 3)
    glow = Image.blend(bright.filter(ImageFilter.GaussianBlur(w / 160)), bright.filter(ImageFilter.GaussianBlur(w / 32)), 0.6)
    return ImageChops.screen(image, glow.point(lambda v: int(v * strength)))


GLOW = {"night": 0.5, "day": 0.12}


def join(lit, classes, t):
    """The frame at loop time t. The divider goes right and comes back, easing at both ends."""
    w, h = lit.size
    x = w * (0.5 + 0.40 * math.sin(math.tau * t))
    top, bottom = x + LEAN * h / 2, x - LEAN * h / 2
    big = 4                                # drawn large and scaled down for a smooth edge
    mask = Image.new("L", (w * big, h * big), 0)
    ImageDraw.Draw(mask).polygon([(top * big, 0), (w * big * 2, 0), (w * big * 2, h * big), (bottom * big, h * big)], fill=255)
    out = Image.composite(classes, lit, mask.resize((w, h), Image.Resampling.BOX))
    line = Image.new("L", (w * big, h * big), 0)
    ImageDraw.Draw(line).line([(top * big, 0), (bottom * big, h * big)], fill=255, width=4 * big)
    out.paste((255, 255, 255), mask=line.resize((w, h), Image.Resampling.BOX))
    return out


def build(job):
    theme, lit = job
    frames = sorted((PASSES / lit).glob("[0-9]*.png"))
    n = len(frames)
    images = []
    for i, path in enumerate(frames):
        images.append(join(lens(Image.open(path).convert("RGB"), GLOW[lit]), Image.open(PASSES / "class" / path.name).convert("RGB"), i / n))
    folder = ROOT / "assets" / theme
    images[0].save(folder / "street-still.webp", quality=88, method=6)
    out = folder / "street.webp"
    images[0].save(out, save_all=True, append_images=images[1:], duration=FRAME_MS, loop=0, quality=QUALITY, method=4)
    return f"Saved {out.relative_to(ROOT)} ({n} frames, {images[0].size[0]}x{images[0].size[1]}, {out.stat().st_size / 1e6:.1f} MB)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", action="store_true", help="only cut the bold font that Blender uses")
    if ap.parse_args().font:
        bold_font()
        return
    counts = {name: len(list((PASSES / name).glob("[0-9]*.png"))) for name in ("day", "night", "class")}
    if len(set(counts.values())) != 1 or not counts["day"]:
        raise SystemExit(f"The passes do not have the same number of frames: {counts}")
    with ProcessPoolExecutor(2) as pool:
        for line in pool.map(build, [("light", "day"), ("dark", "night")]):
            print(line)


if __name__ == "__main__":
    main()
