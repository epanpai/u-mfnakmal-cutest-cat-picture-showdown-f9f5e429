#!/usr/bin/env python3
"""
Cutest Cat Picture Showdown — entry program.

Draws, entirely procedurally with the Python standard library only (no
network, no external assets, no fonts), a 1024x1024 picture of "Mochi", a
tiny cream-and-ginger kitten wedged into a cardboard box, caught mid-yawn:
one big sparkling eye open, one eye winking shut, a little paw raised to
its cheek, a ball of yarn at the box's side and a butterfly drifting by.

Writes /output/entry.png (or $OUTPUT_DIR/entry.png for local testing).
The image is a whole PNG, <= 1 MiB, 1024x1024.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
CREAM = (255, 246, 232)
CREAM_SHADE = (250, 232, 205)
GINGER = (245, 165, 92)
GINGER_DARK = (232, 138, 60)
OUTLINE = (122, 74, 44)        # soft brown, never black: keeps it cute
EYE_DARK = (74, 46, 30)
NOSE = (242, 125, 141)
INNER_EAR = (247, 168, 184)
BLUSH = (255, 179, 193)
BOX = (201, 143, 95)
BOX_DARK = (169, 111, 66)
BOX_LIGHT = (216, 164, 116)
TAPE = (232, 200, 143)
YARN = (232, 93, 117)
YARN_DARK = (206, 62, 88)
BG_TOP = (255, 233, 210)
BG_BOT = (255, 211, 190)
GLOW = (255, 246, 216)
MOUTH_DARK = (122, 52, 48)
TONGUE = (244, 139, 150)
LEAF = (139, 195, 140)

# ---------------------------------------------------------------- canvas
# img is a list of bytearrays, 3 bytes per pixel (RGB).
img = [bytearray(W * 3) for _ in range(H)]


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def blend(px, py, color, alpha):
    """Blend one pixel; alpha 0..1."""
    if px < 0 or px >= W or py < 0 or py >= H:
        return
    row = img[py]
    i = px * 3
    a = alpha
    ia = 1.0 - a
    row[i] = int(color[0] * a + row[i] * ia + 0.5)
    row[i + 1] = int(color[1] * a + row[i + 1] * ia + 0.5)
    row[i + 2] = int(color[2] * a + row[i + 2] * ia + 0.5)


def hspan(y, x0, x1, color):
    """Solid horizontal span (clipped)."""
    if y < 0 or y >= H:
        return
    x0 = int(max(0, math.floor(x0)))
    x1 = int(min(W - 1, math.ceil(x1)))
    if x1 < x0:
        return
    row = img[y]
    seg = bytes(color) * (x1 - x0 + 1)
    row[x0 * 3:(x1 + 1) * 3] = seg


def hspan_alpha(y, x0, x1, color, alpha):
    if y < 0 or y >= H or alpha <= 0:
        return
    x0 = int(max(0, math.floor(x0)))
    x1 = int(min(W - 1, math.ceil(x1)))
    if x1 < x0:
        return
    row = img[y]
    r, g, b = color
    ia = 1.0 - alpha
    for x in range(x0, x1 + 1):
        i = x * 3
        row[i] = int(r * alpha + row[i] * ia + 0.5)
        row[i + 1] = int(g * alpha + row[i + 1] * ia + 0.5)
        row[i + 2] = int(b * alpha + row[i + 2] * ia + 0.5)


def smooth(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def circle(cx, cy, r, color, alpha=1.0, aa=1.6):
    """Filled circle with a soft edge."""
    y0 = int(max(0, math.floor(cy - r - aa)))
    y1 = int(min(H - 1, math.ceil(cy + r + aa)))
    r2 = r * r
    for y in range(y0, y1 + 1):
        dy = y - cy
        rem = r2 - dy * dy
        if rem < 0:
            continue
        dx = math.sqrt(rem)
        inner = dx - aa
        if inner > 0:
            hspan_alpha(y, cx - inner, cx + inner, color, alpha)
        # soft rim: the 2-3 edge columns on each side
        for side in (-1, 1):
            xe = int(cx + side * dx)
            for xx in range(max(0, xe - 2), min(W - 1, xe + 2) + 1):
                d = math.hypot(xx - cx, dy) - r
                a = alpha * smooth((aa - d) / (2 * aa))
                if a > 0:
                    blend(xx, y, color, a)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, aa=1.6):
    y0 = int(max(0, math.floor(cy - ry - aa)))
    y1 = int(min(H - 1, math.ceil(cy + ry + aa)))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        rem = 1.0 - dy * dy
        if rem < 0:
            continue
        dx = rx * math.sqrt(rem)
        inner = dx - aa
        if inner > 0:
            hspan_alpha(y, cx - inner, cx + inner, color, alpha)
        for side in (-1, 1):
            xe = int(cx + side * dx)
            for xx in range(max(0, xe - 2), min(W - 1, xe + 2) + 1):
                d = math.hypot((xx - cx) / rx, (y - cy) / ry) - 1.0
                a = alpha * smooth((0.03 - d) / 0.06)
                if a > 0:
                    blend(xx, y, color, a)


def disc_clipped(cx, cy, r, color, clip_cx, clip_cy, clip_r, alpha=1.0):
    """Filled disc, clipped to stay inside another disc (e.g. a fur
    patch that must not spill past the head's edge)."""
    y0 = int(max(0, math.ceil(cy - r)))
    y1 = int(min(H - 1, math.floor(cy + r)))
    r2 = r * r
    cr2 = clip_r * clip_r
    for y in range(y0, y1 + 1):
        dy = y - cy
        rem = r2 - dy * dy
        if rem < 0:
            continue
        dx = math.sqrt(rem)
        cdy = y - clip_cy
        crem = cr2 - cdy * cdy
        if crem < 0:
            continue
        cdx = math.sqrt(crem)
        xa = max(cx - dx, clip_cx - cdx)
        xb = min(cx + dx, clip_cx + cdx)
        if xb >= xa:
            if alpha >= 1.0:
                hspan(y, xa, xb, color)
            else:
                hspan_alpha(y, xa, xb, color, alpha)


def disc(cx, cy, r, color, alpha=1.0):
    """Hard-edged filled disc (fast, span based, no AA)."""
    y0 = int(max(0, math.ceil(cy - r)))
    y1 = int(min(H - 1, math.floor(cy + r)))
    r2 = r * r
    for y in range(y0, y1 + 1):
        dy = y - cy
        dx = math.sqrt(max(0.0, r2 - dy * dy))
        if alpha >= 1.0:
            hspan(y, cx - dx, cx + dx, color)
        else:
            hspan_alpha(y, cx - dx, cx + dx, color, alpha)


def edisc(cx, cy, rx, ry, color, alpha=1.0):
    """Hard-edged filled ellipse, span based."""
    y0 = int(max(0, math.ceil(cy - ry)))
    y1 = int(min(H - 1, math.floor(cy + ry)))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        rem = 1.0 - dy * dy
        if rem < 0:
            continue
        dx = rx * math.sqrt(rem)
        if alpha >= 1.0:
            hspan(y, cx - dx, cx + dx, color)
        else:
            hspan_alpha(y, cx - dx, cx + dx, color, alpha)


def triangle(p1, p2, p3, color, alpha=1.0):
    """Filled triangle, scanline based."""
    pts = sorted([p1, p2, p3], key=lambda p: p[1])
    (x1, y1), (x2, y2), (x3, y3) = pts
    for y in range(int(max(0, math.ceil(y1))), int(min(H - 1, math.floor(y3))) + 1):
        xs = []
        for (ax, ay), (bx, by) in (((x1, y1), (x2, y2)),
                                   ((x2, y2), (x3, y3)),
                                   ((x1, y1), (x3, y3))):
            if ay == by:
                continue
            if min(ay, by) <= y <= max(ay, by):
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        if len(xs) >= 2:
            xa, xb = min(xs), max(xs)
            if alpha >= 1.0:
                hspan(y, xa, xb, color)
            else:
                hspan_alpha(y, xa, xb, color, alpha)


def polygon(points, color, alpha=1.0):
    """Filled polygon, scanline based."""
    ys = [p[1] for p in points]
    y0 = int(max(0, math.ceil(min(ys))))
    y1 = int(min(H - 1, math.floor(max(ys))))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            ax, ay = points[i]
            bx, by = points[(i + 1) % n]
            if ay == by:
                continue
            if min(ay, by) <= y < max(ay, by):
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            if alpha >= 1.0:
                hspan(y, xs[k], xs[k + 1], color)
            else:
                hspan_alpha(y, xs[k], xs[k + 1], color, alpha)


def thick_line(x1, y1, x2, y2, width, color, alpha=1.0):
    """Thick line as a chain of small discs."""
    length = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(length))
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color, alpha)


def curve(points, width, color, alpha=1.0):
    """Polyline with round joints."""
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        thick_line(x1, y1, x2, y2, width, color, alpha)


def rounded_rect(x0, y0, x1, y1, rad, color, alpha=1.0):
    """Filled rounded rectangle."""
    for y in range(int(max(0, math.ceil(y0))), int(min(H - 1, math.floor(y1))) + 1):
        if y < y0 + rad:
            dy = (y0 + rad) - y
            dx = rad - math.sqrt(max(0.0, rad * rad - dy * dy))
            xa, xb = x0 + dx, x1 - dx
        elif y > y1 - rad:
            dy = y - (y1 - rad)
            dx = rad - math.sqrt(max(0.0, rad * rad - dy * dy))
            xa, xb = x0 + dx, x1 - dx
        else:
            xa, xb = x0, x1
        if alpha >= 1.0:
            hspan(y, xa, xb, color)
        else:
            hspan_alpha(y, xa, xb, color, alpha)


def heart(cx, cy, s, color, alpha=1.0):
    """Little heart: two discs + triangle."""
    disc(cx - s * 0.45, cy - s * 0.25, s * 0.55, color, alpha)
    disc(cx + s * 0.45, cy - s * 0.25, s * 0.55, color, alpha)
    triangle((cx - s * 0.95, cy - s * 0.05),
             (cx + s * 0.95, cy - s * 0.05),
             (cx, cy + s * 1.05), color, alpha)


# ---------------------------------------------------------------- scene
def background():
    # vertical gradient, warm peach
    for y in range(H):
        t = y / (H - 1)
        r = int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t)
        img[y] = bytearray(bytes((r, g, b)) * W)
    # soft sun glow behind the cat
    disc(512, 470, 430, GLOW, 0.55)
    disc(512, 470, 360, (255, 250, 228), 0.5)
    # faint polka dots
    for (x, y, r) in [(140, 170, 16), (880, 150, 20), (905, 420, 13),
                      (120, 480, 13), (850, 640, 15), (160, 760, 18),
                      (915, 880, 16), (105, 905, 14)]:
        disc(x, y, r, (255, 255, 255), 0.35)
    # drifting hearts
    heart(185, 250, 16, (255, 170, 185), 0.8)
    heart(845, 235, 13, (255, 170, 185), 0.8)
    heart(895, 540, 11, (255, 190, 200), 0.7)


def box():
    # soft shadow under the box
    ellipse(512, 952, 370, 34, (190, 120, 80), 0.30)
    # open flaps behind the kitten, pointing up and out
    polygon([(170, 700), (118, 606), (196, 556), (262, 686)], BOX_LIGHT)
    polygon([(854, 700), (906, 606), (828, 556), (762, 686)], BOX_LIGHT)
    # box interior (dark opening the kitten sits in)
    rounded_rect(178, 640, 846, 720, 18, (122, 78, 46))
    # box front face
    rounded_rect(170, 700, 854, 940, 26, BOX)
    # front face shading: darker at the bottom, lighter at the top edge
    for y in range(700, 941):
        t = (y - 700) / 240.0
        hspan_alpha(y, 170, 854, (120, 70, 40), 0.16 * t)
    hspan(700, 178, 846, BOX_LIGHT)
    # packing tape strip down the middle
    hspan(700, 492, 532, TAPE)
    for y in range(700, 941):
        hspan_alpha(y, 492, 532, (255, 240, 200), 0.25)
    # little heart stamped on the box front
    heart(360, 830, 30, (255, 235, 225), 0.95)
    heart(664, 830, 30, (255, 235, 225), 0.95)


def kitten():
    # (no tail: a curling tail drawn beside the box read as a stray pipe
    #  in the render, so the composition stays clean without it)
    # ---- ears (behind head), tall so they peek out clearly
    triangle((288, 335), (338, 128), (478, 330), GINGER)
    triangle((736, 335), (686, 128), (546, 330), GINGER)
    triangle((322, 312), (354, 178), (442, 306), INNER_EAR)
    triangle((702, 312), (670, 178), (582, 306), INNER_EAR)
    # ear outlines (soft)
    thick_line(288, 335, 338, 128, 7, OUTLINE, 0.55)
    thick_line(338, 128, 478, 330, 7, OUTLINE, 0.55)
    thick_line(736, 335, 686, 128, 7, OUTLINE, 0.55)
    thick_line(686, 128, 546, 330, 7, OUTLINE, 0.55)
    # ---- head
    circle(512, 480, 292, CREAM)
    # ginger patch over the right ear / forehead, clipped to the head
    disc_clipped(668, 292, 138, GINGER, 512, 480, 290, 0.95)
    # forehead stripes
    thick_line(470, 240, 462, 285, 12, GINGER, 0.9)
    thick_line(512, 232, 512, 280, 12, GINGER, 0.9)
    thick_line(554, 240, 562, 285, 12, GINGER, 0.9)
    # ---- blush
    ellipse(322, 585, 58, 34, BLUSH, 0.75)
    ellipse(702, 585, 58, 34, BLUSH, 0.75)
    # ---- left eye: big, open, sparkling
    ellipse(398, 478, 54, 66, EYE_DARK)
    disc(382, 452, 20, (255, 255, 255))
    disc(414, 498, 9, (255, 255, 255), 0.9)
    # ---- right eye: happy wink (closed eye, a soft downward arc)
    curve([(604, 452), (640, 492), (676, 494), (708, 452)],
          13, OUTLINE, 1.0)
    # wink lashes, pointing down-out from the arc's ends
    thick_line(612, 458, 596, 478, 7, OUTLINE, 0.9)
    thick_line(700, 458, 716, 478, 7, OUTLINE, 0.9)
    # ---- nose (little pink triangle-heart)
    triangle((492, 572), (532, 572), (512, 596), NOSE)
    disc(512, 574, 12, NOSE)
    # ---- mouth: wide open yawn
    ellipse(512, 656, 56, 48, MOUTH_DARK)
    ellipse(512, 672, 36, 24, TONGUE)
    # ---- whiskers (short, staying close to the cheeks)
    for (x1, y1, x2, y2) in [(296, 560, 210, 534), (298, 592, 214, 592),
                             (300, 624, 218, 650)]:
        thick_line(x1, y1, x2, y2, 5, OUTLINE, 0.65)
    for (x1, y1, x2, y2) in [(728, 560, 814, 534), (726, 592, 810, 592),
                             (724, 624, 806, 650)]:
        thick_line(x1, y1, x2, y2, 5, OUTLINE, 0.65)
    # ---- raised paw at the cheek (right side)
    circle(726, 668, 62, CREAM)
    # toe beans on the raised paw
    disc(706, 690, 9, NOSE, 0.85)
    disc(726, 696, 9, NOSE, 0.85)
    disc(746, 690, 9, NOSE, 0.85)
    # ---- paws draped over the box front edge (left paw)
    ellipse(392, 716, 78, 44, CREAM)
    disc(372, 730, 8, NOSE, 0.7)
    disc(392, 734, 8, NOSE, 0.7)
    disc(412, 730, 8, NOSE, 0.7)


def yarn_and_butterfly():
    # ball of yarn at the box's right side
    circle(846, 872, 58, YARN)
    curve([(800, 840), (830, 872), (860, 900), (890, 872)], 7, YARN_DARK, 0.9)
    curve([(806, 896), (846, 872), (884, 848)], 7, YARN_DARK, 0.9)
    curve([(846, 816), (830, 872), (846, 928)], 7, YARN_DARK, 0.9)
    disc(830, 852, 12, (255, 255, 255), 0.55)  # shine
    # loose thread curling from the yarn up to the box
    curve([(800, 850), (740, 800), (700, 760), (668, 730)], 6, YARN_DARK, 0.9)
    # butterfly drifting top-left of the kitten
    bx, by = 232, 300
    polygon([(bx, by), (bx - 34, by - 26), (bx - 30, by + 14)], (255, 150, 180))
    polygon([(bx, by), (bx + 34, by - 26), (bx + 30, by + 14)], (255, 150, 180))
    polygon([(bx, by), (bx - 26, by + 30), (bx - 6, by + 34)], (255, 110, 150))
    polygon([(bx, by), (bx + 26, by + 30), (bx + 6, by + 34)], (255, 110, 150))
    thick_line(bx, by - 8, bx, by + 30, 5, OUTLINE, 0.8)


def png_bytes():
    raw = b"".join(b"\x00" + bytes(row) for row in img)
    comp = zlib.compress(raw, 6)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def main():
    background()
    box()
    kitten()
    yarn_and_butterfly()
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes()
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print(f"wrote {path}: {len(data)} bytes, {W}x{H}")


if __name__ == "__main__":
    main()
