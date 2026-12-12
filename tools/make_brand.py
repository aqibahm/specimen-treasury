"""Draw the app's brand assets: the ST monogram (favicon, collapsed sidebar) and the wordmark for the dark sidebar.

Usage:  python3 tools/make_brand.py
Needs:  pip install cairocffi, and Libertinus Serif Display installed as a system font
        (docs/paper/fonts/LibertinusSerifDisplay-Regular.otf).
"""
import math
from pathlib import Path

import cairocffi as cairo

OUT = Path(__file__).resolve().parent.parent / "static" / "brand"
NAVY = (0x1F / 255, 0x4E / 255, 0x79 / 255)
SAND = (0xC8 / 255, 0xA9 / 255, 0x6A / 255)
FONT = "Libertinus Serif Display"
MONOGRAM, NAME = "ST", "Specimen Treasury"


def mark(ctx, cx, cy, r):
    ctx.set_source_rgb(*SAND); ctx.new_path(); ctx.arc(cx, cy, r, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(*NAVY); ctx.new_path(); ctx.arc(cx, cy, r * 0.86, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(1, 1, 1); ctx.select_font_face(FONT); ctx.set_font_size(r * 0.98)
    xb, yb, tw, th, _, _ = ctx.text_extents(MONOGRAM)
    ctx.move_to(cx - tw / 2 - xb, cy - th / 2 - yb); ctx.text_path(MONOGRAM); ctx.fill()


def main():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 256, 256)
    mark(cairo.Context(s), 128, 128, 124)
    s.write_to_png(str(OUT / "mark.png"))

    h, size = 96, 52                                   # 3x of a 32 px logo height
    probe = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 10, 10))
    probe.select_font_face(FONT); probe.set_font_size(size)
    xb, yb, tw, th, _, _ = probe.text_extents(NAME)
    w = int(h + 24 + tw + 6)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(s)
    mark(c, h / 2, h / 2, h / 2 - 2)
    c.select_font_face(FONT); c.set_font_size(size); c.set_source_rgb(0.96, 0.97, 0.98)
    c.move_to(h + 24 - xb, h / 2 - th / 2 - yb); c.text_path(NAME); c.fill()
    s.write_to_png(str(OUT / "wordmark.png"))
    print("wrote", OUT / "mark.png", "and", OUT / "wordmark.png", f"({w}x{h})")


if __name__ == "__main__":
    main()
