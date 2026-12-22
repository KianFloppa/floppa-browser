#!/usr/bin/env python3
"""Draws the Floppa Browser icons in every size Chromium 159 uses (see floppa/apply.py for where they go).
Run: python3 floppa/make_icons.py  (needs cairocffi and Pillow). Output: floppa/branding/."""
import math, os, sys
import cairocffi as cairo
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "branding")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import icon_options  # noqa: E402


def draw(size, mono=False):
    """the planet, option 5A of icon_options.py, picked 2026-12-22"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surf)
    c.scale(size/256, size/256)
    if mono:
        c.set_source_rgb(1, 1, 1)
        c.arc(128, 128, 70, 0, 2*math.pi); c.fill()
        c.set_operator(cairo.OPERATOR_CLEAR)
        icon_options.ell(c, 128, 128, 112, 30, -.38); c.set_line_width(44); c.stroke()
        c.set_operator(cairo.OPERATOR_OVER); c.set_source_rgb(1, 1, 1)
        icon_options.ell(c, 128, 128, 112, 30, -.38); c.set_line_width(20); c.stroke()
    else:
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        icon_options.rrect(c, 8, 8, 240, 240, 52); icon_options.fill(c, icon_options.DARK)
        icon_options.p_a(c)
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
    draw(256).save(os.path.join(OUT, "chromium.ico"), sizes=[(16, 16), (32, 32), (48, 48), (256, 256)],
                   append_images=[draw(16), draw(32), draw(48)])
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
