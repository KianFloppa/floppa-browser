#!/usr/bin/env python3
"""Draws the Floppa Browser icons in every size Chromium 159 uses (see floppa/apply.py for where they go).
Run: python3 floppa/make_icons.py  (needs cairocffi and Pillow). Output: floppa/branding/."""
import math, os, sys
import cairocffi as cairo
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "branding")
GREEN = (0, 220/255, 90/255)
DARK = (0x1a/255, 0x1d/255, 0x21/255)


def shield(c, cx, cy, s):
    top = cy - 380*s
    c.move_to(cx, top)
    c.curve_to(cx+150*s, top+70*s, cx+260*s, top+80*s, cx+330*s, top+80*s)
    c.curve_to(cx+330*s, top+430*s, cx+250*s, top+640*s, cx, top+760*s)
    c.curve_to(cx-250*s, top+640*s, cx-330*s, top+430*s, cx-330*s, top+80*s)
    c.curve_to(cx-260*s, top+80*s, cx-150*s, top+70*s, cx, top)
    c.close_path()


def draw(size, mono=False):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surf)
    c.scale(size/1024, size/1024)
    fg = (1, 1, 1) if mono else GREEN
    # green ring
    c.arc(512, 512, 500, 0, 2*math.pi); c.set_source_rgb(*fg); c.fill()
    if not mono:
        c.arc(512, 512, 410, 0, 2*math.pi); c.set_source_rgb(*DARK); c.fill()
        # speed lines on the left, the shield on the right
        shield(c, 560, 540, 0.62); c.set_source_rgb(*GREEN); c.fill()
        c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(46)
        for y, x0 in ((420, 200), (520, 160), (620, 200)):
            c.move_to(x0, y); c.line_to(x0+130, y)
        c.stroke()
    else:
        c.set_operator(cairo.OPERATOR_CLEAR)
        c.arc(512, 512, 410, 0, 2*math.pi); c.fill()
        c.set_operator(cairo.OPERATOR_OVER)
        shield(c, 512, 540, 0.62); c.set_source_rgb(*fg); c.fill()
    return Image.frombuffer("RGBA", (size, size), bytes(surf.get_data()), "raw", "BGRA", 0, 1).copy()


def name_logo(white):
    w, h = 97, 22
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(surf)
    icon = draw(64)
    small = icon.resize((20, 20), Image.LANCZOS)
    c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(14)
    c.set_source_rgb(*((1, 1, 1) if white else (0.2, 0.2, 0.2)))
    c.move_to(24, 16); c.show_text("Floppa")
    img = Image.frombuffer("RGBA", (w, h), bytes(surf.get_data()), "raw", "BGRA", 0, 1).copy()
    img.alpha_composite(small, (1, 1))
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    big = draw(1024)
    big.save(os.path.join(OUT, "floppa_browser_1024.png"))
    for s in (16, 24, 32, 48, 64, 128, 256):
        draw(s).save(os.path.join(OUT, f"product_logo_{s}.png"))
    draw(22, mono=True).save(os.path.join(OUT, "product_logo_22_mono.png"))
    big.save(os.path.join(OUT, "chromium.ico"), sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    # Windows start menu tiles: logo centered on transparent background like Chromium's
    for name, s, inner in (("Logo.png", 600, 300), ("SmallLogo.png", 176, 100)):
        t = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        t.alpha_composite(draw(inner), ((s-inner)//2, (s-inner)//2))
        t.save(os.path.join(OUT, name))
    name_logo(False).save(os.path.join(OUT, "product_logo_name_22.png"))
    name_logo(True).save(os.path.join(OUT, "product_logo_name_22_white.png"))
    print("icons written to", OUT)


if __name__ == "__main__":
    sys.exit(main())
