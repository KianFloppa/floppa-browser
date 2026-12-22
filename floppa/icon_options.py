#!/usr/bin/env python3
"""Icon candidates for Floppa Browser in the style of Floppa Notepad, Media and Shot (dark tile, paper, orange).
icon_options.py <output folder>"""
import math
import sys

import cairocffi as cairo


def h(s):
    return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4))


ORANGE, PAPER, DARK, INK, SAND, AMBER = map(h, ("E06C4C", "FAF3E6", "24262B", "4A4C55", "E6D9C2", "F5A623"))
PI = math.pi


def rrect(c, x, y, w, hh, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -PI / 2, 0); c.arc(x + w - r, y + hh - r, r, 0, PI / 2)
    c.arc(x + r, y + hh - r, r, PI / 2, PI); c.arc(x + r, y + r, r, PI, 1.5 * PI)
    c.close_path()


def poly(c, pts):
    c.new_sub_path()
    for p in pts:
        c.line_to(*p)
    c.close_path()


def fill(c, col, line=None, w=0):
    c.set_source_rgb(*col)
    if line:
        c.fill_preserve(); c.set_source_rgb(*line); c.set_line_width(w); c.stroke()
    else:
        c.fill()


def ell(c, x, y, rx, ry, a=0, a1=0, a2=2 * PI):
    c.save(); c.translate(x, y); c.rotate(a); c.scale(rx, ry); c.new_sub_path(); c.arc(0, 0, 1, a1, a2); c.restore()


def cursor(c, x, y, k):
    """mouse pointer, tip at x, y, with a dark gap around it like the pencil in Floppa Notepad"""
    pts = [(0, 0), (0, 100), (24, 78), (41, 116), (62, 107), (45, 70), (76, 68)]
    pts = [(x + a * k, y + b * k) for a, b in pts]
    poly(c, pts); c.set_source_rgb(*DARK); c.set_line_width(22); c.stroke()
    poly(c, pts); fill(c, ORANGE, ORANGE, 7)


def globe(c, x, y, r, w, col=DARK):
    c.arc(x, y, r, 0, 2 * PI); fill(c, PAPER)
    c.save(); c.arc(x, y, r, 0, 2 * PI); c.clip()
    c.set_source_rgb(*col); c.set_line_width(w)
    c.move_to(x, y - r); c.line_to(x, y + r); c.move_to(x - r, y); c.line_to(x + r, y); c.stroke()
    ell(c, x, y, r * .5, r); c.stroke()
    for s in (-1, 1):
        ell(c, x, y + s * r * 1.18, r * 1.05, r * .72); c.stroke()
    c.restore()


def window(c, x, y, w, hh, bar=42, body=PAPER):
    rrect(c, x, y, w, hh, 14); fill(c, body)
    c.save(); rrect(c, x, y, w, hh, 14); c.clip(); c.rectangle(x, y, w, bar); fill(c, ORANGE); c.restore()
    for i in range(3):
        c.arc(x + 22 + i * 20, y + bar / 2, 6.5, 0, 2 * PI); fill(c, PAPER)


def a_globe_cursor(c):
    globe(c, 118, 118, 78, 9)
    cursor(c, 134, 122, .86)


def b_window_cursor(c):
    window(c, 36, 52, 184, 146)
    rrect(c, 58, 116, 84, 10, 5); fill(c, INK)
    rrect(c, 58, 140, 58, 10, 5); fill(c, INK)
    cursor(c, 138, 126, .82)


def c_window_globe(c):
    window(c, 36, 44, 184, 168)
    c.arc(128, 149, 44, 0, 2 * PI); fill(c, INK)
    c.save(); c.arc(128, 149, 44, 0, 2 * PI); c.clip(); c.set_source_rgb(*PAPER); c.set_line_width(7)
    c.move_to(84, 149); c.line_to(172, 149); c.stroke(); ell(c, 128, 149, 20, 44); c.stroke(); c.restore()


def d_compass(c):
    c.arc(128, 128, 84, 0, 2 * PI); fill(c, PAPER)
    c.arc(128, 128, 66, 0, 2 * PI); fill(c, INK)
    ax, ay = math.cos(-PI / 4), math.sin(-PI / 4)
    tip, tail = (128 + 60 * ax, 128 + 60 * ay), (128 - 60 * ax, 128 - 60 * ay)
    n = (-ay * 19, ax * 19)
    side = [(128 + n[0], 128 + n[1]), (128 - n[0], 128 - n[1])]
    poly(c, [tail, *side]); fill(c, PAPER)
    poly(c, [tip, *side]); fill(c, ORANGE)
    c.arc(128, 128, 8, 0, 2 * PI); fill(c, DARK)


def e_planet(c):
    a = -.42
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    ell(c, 128, 128, 100, 34, a); c.set_source_rgb(*ORANGE); c.set_line_width(17); c.stroke()
    c.arc(128, 128, 66, 0, 2 * PI); fill(c, DARK)
    c.arc(128, 128, 58, 0, 2 * PI); fill(c, PAPER)
    c.save(); c.arc(128, 128, 58, 0, 2 * PI); c.clip()
    c.arc(108, 104, 12, 0, 2 * PI); fill(c, SAND); c.arc(148, 92, 8, 0, 2 * PI); fill(c, SAND)
    c.restore()
    c.save(); c.translate(128, 128); c.rotate(a); c.rectangle(-130, 0, 260, 130); c.restore(); c.save(); c.clip()
    ell(c, 128, 128, 100, 34, a); c.set_source_rgb(*DARK); c.set_line_width(33); c.stroke_preserve()
    c.set_source_rgb(*ORANGE); c.set_line_width(17); c.stroke()
    c.restore()


def f_window_ears(c):
    # a browser window with the caracal's tufted ears
    for s in (-1, 1):
        def p(x, y, s=s):
            return 128 + s * x, y
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(*p(76, 54)); c.line_to(*p(86, 26)); c.set_source_rgb(*ORANGE); c.set_line_width(9); c.stroke()
        poly(c, [p(84, 96), p(76, 50), p(26, 88)]); fill(c, PAPER, PAPER, 10)
        poly(c, [p(72, 90), p(69, 65), p(42, 88)]); fill(c, INK)
    window(c, 36, 82, 184, 132, 38)
    for x in (94, 162):
        ell(c, x, 158, 10, 13); fill(c, INK)
    poly(c, [(119, 176), (137, 176), (128, 186)]); fill(c, ORANGE, ORANGE, 5)


# second round (2026-12-22): more of 1 (globe with pointer) and 5 (planet)
def simple_globe(c, x, y, r, w, col=PAPER, line=DARK, tilt=0.0):
    """fewer, thicker lines, so it stays clear at 16 px"""
    c.arc(x, y, r, 0, 2 * PI); fill(c, col)
    c.save(); c.arc(x, y, r, 0, 2 * PI); c.clip(); c.translate(x, y); c.rotate(tilt)
    c.set_source_rgb(*line); c.set_line_width(w)
    c.move_to(-r, 0); c.line_to(r, 0); c.stroke()
    ell(c, 0, 0, r * .46, r * 1.02); c.stroke()
    c.restore()


def pointer(c, x, y, k, col=ORANGE):
    pts = [(0, 0), (0, 100), (24, 78), (41, 116), (62, 107), (45, 70), (76, 68)]
    pts = [(x + a * k, y + b * k) for a, b in pts]
    poly(c, pts); c.set_source_rgb(*DARK); c.set_line_width(26); c.stroke()
    poly(c, pts); fill(c, col, col, 7)


def g_a(c):
    simple_globe(c, 116, 116, 80, 12)
    pointer(c, 134, 126, .88)


def g_b(c):
    simple_globe(c, 116, 116, 80, 12, ORANGE)
    pointer(c, 134, 126, .88, PAPER)


def g_c(c):
    c.set_source_rgb(*PAPER); c.set_line_width(14)
    c.arc(116, 116, 74, 0, 2 * PI); c.stroke()
    ell(c, 116, 116, 33, 74); c.stroke()
    c.move_to(42, 116); c.line_to(190, 116); c.stroke()
    pointer(c, 130, 124, .9)


def g_d(c):
    simple_globe(c, 128, 128, 92, 13)
    pointer(c, 104, 88, 1.02)


def g_e(c):
    globe(c, 116, 116, 80, 8, INK)
    c.arc(178, 178, 48, 0, 2 * PI); fill(c, DARK)
    c.arc(178, 178, 39, 0, 2 * PI); fill(c, ORANGE)
    pts = [(163, 154), (163, 200), (174, 190), (182, 207), (192, 202), (184, 186), (198, 185)]
    poly(c, pts); fill(c, PAPER, PAPER, 3)


def ringed(c, body, ring=ORANGE, r=66, a=-.38, rx=106, ry=27, w=17, gap=9):
    """planet drawn by body(c), with the ring behind it at the top and in front of it at the bottom"""
    ell(c, 128, 128, rx, ry, a); c.set_source_rgb(*ring); c.set_line_width(w); c.stroke()
    c.arc(128, 128, r + gap, 0, 2 * PI); fill(c, DARK)
    c.save(); c.arc(128, 128, r, 0, 2 * PI); c.clip(); body(c); c.restore()
    c.save(); c.translate(128, 128); c.rotate(a); c.rectangle(-140, 0, 280, 140); c.restore()
    c.save(); c.clip()
    c.save(); c.arc(128, 128, r + gap, 0, 2 * PI); c.clip()
    ell(c, 128, 128, rx, ry, a); c.set_source_rgb(*DARK); c.set_line_width(w + 2 * gap); c.stroke(); c.restore()
    ell(c, 128, 128, rx, ry, a); c.set_source_rgb(*ring); c.set_line_width(w); c.stroke()
    c.restore()


def solid(col, spots=None):
    def body(c):
        c.set_source_rgb(*col); c.paint()
        for x, y, r in ((104, 96, 13), (146, 84, 8), (160, 108, 6), (112, 172, 9)) if spots else ():
            c.arc(x, y, r, 0, 2 * PI); fill(c, spots)
    return body


def p_a(c):
    ringed(c, solid(PAPER, SAND))


def p_b(c):
    ringed(c, lambda c: simple_globe(c, 128, 128, 67, 10, tilt=-.38))


def p_c(c):
    ringed(c, solid(ORANGE), PAPER)


def p_d(c):
    ringed(c, solid(PAPER), r=60, rx=98, ry=25, w=15)
    pointer(c, 152, 146, .72)


def p_e(c):
    # planet with the caracal's tufted ears
    for s in (-1, 1):
        def q(x, y, s=s):
            return 128 + s * x, y
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(*q(56, 50)); c.line_to(*q(64, 28)); c.set_source_rgb(*ORANGE); c.set_line_width(9); c.stroke()
        poly(c, [q(60, 104), q(56, 50), q(14, 78)]); fill(c, PAPER, PAPER, 9)
        poly(c, [q(50, 88), q(49, 65), q(30, 78)]); fill(c, INK)
    c.save(); c.translate(0, 12)
    ringed(c, solid(PAPER), r=62, a=-.24, rx=104, ry=25, w=16)
    for x in (106, 150):
        ell(c, x, 106, 7.5, 10); fill(c, INK)
    poly(c, [(121, 121), (135, 121), (128, 129)]); fill(c, ORANGE, ORANGE, 4)
    c.restore()


OPTIONS = {"1": a_globe_cursor, "2": b_window_cursor, "3": c_window_globe, "4": d_compass, "5": e_planet, "6": f_window_ears,
           "1A": g_a, "1B": g_b, "1C": g_c, "1D": g_d, "1E": g_e, "5A": p_a, "5B": p_b, "5C": p_c, "5D": p_d, "5E": p_e}


def draw(fn, size, out):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surf)
    c.scale(size / 256, size / 256)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    rrect(c, 8, 8, 240, 240, 52); fill(c, DARK)
    fn(c)
    surf.write_to_png(out)


if __name__ == "__main__":
    for k, f in OPTIONS.items():
        for n in (512, 48, 32, 16):
            draw(f, n, f"{sys.argv[1]}/{k}_{n}.png")
