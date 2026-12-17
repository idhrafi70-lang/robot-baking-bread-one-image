#!/usr/bin/env python3
"""Ta-da! A tiny flour-dusted robot proudly hoists its lopsided sourdough.

Pure Python 3 standard library. A hand-written rasteriser (supersampled,
box-downscaled for anti-aliasing) and PNG encoder draw one square picture
to /output/entry.png (1024x1024). No Pillow, no network, deterministic.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS

# Warm bakery palette: peach wall, teal robot (pops against the gold loaf).
WALL_TOP = (252, 226, 188)
WALL_BOT = (246, 199, 152)
ARCH = (255, 240, 210)
FLOOR = (196, 120, 78)
FLOOR_DARK = (172, 99, 62)
RUG = (178, 74, 66)
RUG_EDGE = (150, 56, 52)
INK = (58, 40, 34)
TEAL = (64, 160, 158)
TEAL_DARK = (42, 118, 120)
TEAL_LIGHT = (128, 205, 198)
CREAM = (255, 248, 232)
FACE = (38, 52, 58)
EYE = (255, 236, 170)
CHEEK = (244, 138, 122)
APRON = (255, 251, 240)
APRON_SHADE = (232, 220, 196)
CRUST = (214, 138, 58)
CRUST_DARK = (172, 96, 36)
CRUST_LIGHT = (242, 182, 96)
CRUMB = (252, 228, 176)
FLOUR = (255, 253, 248)
STEEL = (150, 158, 164)
STEEL_DARK = (104, 112, 120)
WOOD = (154, 98, 58)
WOOD_DARK = (122, 74, 42)
SACK = (222, 190, 140)
HEART = (232, 92, 92)
GLOW = (255, 190, 90)

canvas = bytearray(CW * CH * 3)


def put(x, y, color, alpha=255):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        if alpha >= 255:
            canvas[i], canvas[i + 1], canvas[i + 2] = color
        else:
            a = alpha / 255.0
            canvas[i] = int(canvas[i] * (1 - a) + color[0] * a)
            canvas[i + 1] = int(canvas[i + 1] * (1 - a) + color[1] * a)
            canvas[i + 2] = int(canvas[i + 2] * (1 - a) + color[2] * a)


def ellipse(cx, cy, rx, ry, color, alpha=255, rot=0.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry)
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            if u * u + v * v <= 1.0:
                put(x, y, color, alpha)


def rrect(x0, y0, x1, y1, r, color, alpha=255):
    x0, y0, x1, y1, r = x0 * SS, y0 * SS, x1 * SS, y1 * SS, r * SS
    for y in range(int(y0), int(y1) + 1):
        for x in range(int(x0), int(x1) + 1):
            qx = min(max(x, x0 + r), x1 - r)
            qy = min(max(y, y0 + r), y1 - r)
            if (x - qx) ** 2 + (y - qy) ** 2 <= r * r:
                put(x, y, color, alpha)


def poly(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            if (ay <= y < by) or (by <= y < ay):
                nodes.append(ax + (y - ay) * (bx - ax) / (by - ay))
        nodes.sort()
        for a, b in zip(nodes[::2], nodes[1::2]):
            for x in range(int(a), int(b) + 1):
                put(x, y, color, alpha)


def capsule(x0, y0, x1, y1, w, color, alpha=255):
    x0, y0, x1, y1, w = x0 * SS, y0 * SS, x1 * SS, y1 * SS, w * SS / 2
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy or 1
    for y in range(int(min(y0, y1) - w), int(max(y0, y1) + w) + 1):
        for x in range(int(min(x0, x1) - w), int(max(x0, x1) + w) + 1):
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / length2))
            if (x - (x0 + t * dx)) ** 2 + (y - (y0 + t * dy)) ** 2 <= w * w:
                put(x, y, color, alpha)


def bezier(p0, p1, p2, p3, w, color, alpha=255, steps=40):
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        pt = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
              + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
              mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
              + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
        capsule(prev[0], prev[1], pt[0], pt[1], w, color, alpha)
        prev = pt


def arc(cx, cy, r, a0, a1, w, color, alpha=255):
    steps = 36
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pt = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], pt[0], pt[1], w, color, alpha)
        prev = pt


def heart(cx, cy, s, color, alpha=255):
    ellipse(cx - s * 0.42, cy - s * 0.18, s * 0.48, s * 0.48, color, alpha)
    ellipse(cx + s * 0.42, cy - s * 0.18, s * 0.48, s * 0.48, color, alpha)
    poly([(cx - s * 0.85, cy), (cx + s * 0.85, cy), (cx, cy + s * 1.05)],
         color, alpha)


def sparkle(cx, cy, s, color, alpha=255):
    poly([(cx, cy - s), (cx + s * 0.22, cy - s * 0.22), (cx + s, cy),
          (cx + s * 0.22, cy + s * 0.22), (cx, cy + s),
          (cx - s * 0.22, cy + s * 0.22), (cx - s, cy),
          (cx - s * 0.22, cy - s * 0.22)], color, alpha)


def flour_puff(cx, cy, s, alpha=210):
    for dx, dy, r in ((-0.6, 0.15, 0.55), (0, -0.25, 0.75), (0.6, 0.15, 0.55),
                      (-0.25, 0.3, 0.6), (0.3, 0.3, 0.6)):
        ellipse(cx + dx * s, cy + dy * s, r * s, r * s * 0.82, FLOUR, alpha)


# ---------------------------------------------------------------- scene
def background():
    for y in range(CH):
        t = y / CH
        row = bytes(int(WALL_TOP[i] * (1 - t) + WALL_BOT[i] * t)
                    for i in range(3)) * CW
        canvas[y * CW * 3:(y + 1) * CW * 3] = row
    # Big soft arch of window light behind the hero.
    rrect(212, 70, 812, 850, 300, ARCH, 170)
    rrect(252, 110, 772, 850, 260, ARCH, 120)
    # Floor and rug.
    poly([(0, 838), (1024, 838), (1024, 1024), (0, 1024)], FLOOR)
    for x in range(-200, 1200, 170):
        capsule(x, 1024, x + 90, 838, 5, FLOOR_DARK, 130)
    capsule(0, 838, 1024, 838, 6, FLOOR_DARK, 160)
    ellipse(512, 928, 360, 74, RUG_EDGE)
    ellipse(512, 922, 338, 66, RUG)
    ellipse(512, 922, 280, 50, RUG_EDGE, 90)
    # Bunting of tiny flags, high and quiet.
    bezier((40, 66), (300, 150), (724, 150), (984, 66), 4, WOOD_DARK, 150)
    flags = [(150, 102), (300, 128), (512, 140), (724, 128), (874, 102)]
    cols = [RUG, TEAL, GLOW, HEART, TEAL]
    for (x, y), c in zip(flags, cols):
        poly([(x - 26, y), (x + 26, y), (x, y + 46)], c, 190)


def props():
    # Flour sack, tipped, spilling a little pile (left).
    ellipse(128, 856, 96, 20, INK, 45)
    poly([(58, 852), (66, 716), (96, 676), (168, 676), (198, 716),
          (206, 852)], SACK)
    rrect(88, 652, 176, 700, 16, WOOD)
    ellipse(132, 770, 44, 40, APRON, 200)
    heart(132, 762, 20, CRUST)
    flour_puff(238, 856, 34, 230)
    ellipse(238, 868, 52, 13, FLOUR, 200)
    # Mixing bowl with dough rising over the rim (right).
    ellipse(892, 858, 104, 20, INK, 45)
    ellipse(892, 742, 76, 46, CRUMB)
    ellipse(892, 726, 58, 34, CRUST_LIGHT)
    poly([(786, 752), (998, 752), (962, 848), (822, 848)], TEAL_DARK)
    rrect(778, 738, 1006, 766, 14, TEAL)
    capsule(950, 700, 1010, 622, 15, WOOD)          # spoon handle
    ellipse(1014, 614, 17, 24, WOOD, 255, rot=0.6)
    flour_puff(806, 700, 22, 170)


def loaf():
    """The hilariously lopsided sourdough, hoisted like a trophy."""
    # Tray first, tilted: left side high, right side dipping under the weight.
    capsule(268, 392, 756, 428, 20, STEEL_DARK)
    capsule(268, 386, 756, 422, 12, STEEL)
    # Squat flat end (left) swelling into one enormous bubble dome (right).
    ellipse(392, 352, 150, 62, CRUST, rot=0.10)
    ellipse(560, 292, 218, 138, CRUST, rot=0.16)
    ellipse(648, 238, 150, 118, CRUST, rot=0.30)
    # Shading: darker belly, warm lit crown.
    ellipse(560, 356, 205, 74, CRUST_DARK, 120, rot=0.14)
    ellipse(620, 214, 128, 76, CRUST_LIGHT, 170, rot=0.32)
    ellipse(420, 322, 96, 36, CRUST_LIGHT, 130, rot=0.10)
    # The proud 'ear' where the score burst open, plus pale slashes.
    bezier((520, 196), (610, 138), (712, 150), (764, 214), 26, CRUMB)
    bezier((520, 196), (610, 138), (712, 150), (764, 214), 12, CRUST_DARK)
    for x, y, r in ((430, 318, 0.5), (512, 288, 0.62), (596, 300, 0.72)):
        capsule(x - 34 * math.cos(r), y - 34 * math.sin(r),
                 x + 34 * math.cos(r), y + 34 * math.sin(r), 13, CRUMB, 220)
    # Flour dusting and a few brave seeds.
    flour_puff(392, 306, 30, 150)
    flour_puff(688, 300, 26, 130)
    for x, y in ((470, 352), (540, 332), (628, 356), (700, 330), (404, 360)):
        ellipse(x, y, 7, 4, CRUMB, 230, rot=0.6)
    # Steam curls and love.
    for x, y, s in ((452, 196, 1.0), (768, 128, 0.8)):
        bezier((x, y), (x - 26 * s, y - 42 * s), (x + 26 * s, y - 74 * s),
               (x, y - 112 * s), 11, FLOUR, 190)
    heart(836, 238, 26, HEART, 235)
    heart(196, 268, 19, HEART, 210)
    sparkle(858, 352, 24, GLOW)
    sparkle(176, 392, 19, GLOW)
    sparkle(724, 96, 17, GLOW)


def robot():
    # Soft shadow, then legs mid happy-hop (one foot kicked up).
    ellipse(500, 916, 190, 30, INK, 55)
    capsule(452, 820, 438, 886, 34, TEAL_DARK)              # standing leg
    ellipse(430, 898, 46, 20, TEAL_DARK)                    # foot
    ellipse(430, 890, 46, 15, TEAL)
    capsule(560, 812, 640, 856, 34, TEAL_DARK)              # kicked leg
    ellipse(664, 862, 44, 20, TEAL_DARK, rot=0.5)
    ellipse(660, 854, 44, 15, TEAL, rot=0.5)
    # Arms stretched up to the tray, straining a little.
    capsule(398, 668, 316, 470, 36, TEAL_DARK)
    capsule(398, 668, 316, 470, 24, TEAL)
    capsule(612, 668, 700, 496, 36, TEAL_DARK)
    capsule(612, 668, 700, 496, 24, TEAL)
    for x, y in ((312, 452), (704, 482)):                   # mitten hands
        ellipse(x, y, 30, 26, TEAL_LIGHT)
        ellipse(x, y - 4, 30, 20, CREAM)
    # Round belly body, leaning back against the loaf's tilt.
    ellipse(505, 716, 138, 128, TEAL_DARK)
    ellipse(498, 706, 132, 124, TEAL)
    ellipse(452, 648, 62, 44, TEAL_LIGHT, 150, rot=-0.5)
    # Apron with a floury handprint and a heart pocket.
    poly([(430, 646), (576, 646), (606, 812), (402, 812)], APRON)
    poly([(430, 646), (576, 646), (584, 700), (424, 700)], APRON_SHADE, 120)
    capsule(424, 648, 398, 612, 12, APRON_SHADE)
    capsule(582, 648, 606, 612, 12, APRON_SHADE)
    heart(503, 748, 24, HEART)
    flour_puff(452, 790, 20, 170)
    ellipse(560, 700, 16, 11, FLOUR, 190, rot=0.5)
    # Head: big, earnest, gazing up at its masterpiece.
    ellipse(500, 520, 152, 128, TEAL_DARK)
    ellipse(494, 510, 148, 124, TEAL)
    ellipse(430, 444, 66, 40, TEAL_LIGHT, 140, rot=-0.45)
    for x in (344, 656):                                    # ear dials
        ellipse(x, 522, 26, 34, TEAL_DARK)
        ellipse(x, 522, 15, 22, GLOW)
    rrect(392, 446, 608, 592, 66, FACE)
    # Eyes: huge, shining, rolled up toward the loaf.
    for x in (452, 548):
        ellipse(x, 508, 34, 40, CREAM)
        ellipse(x + 6, 492, 19, 23, INK)
        ellipse(x + 12, 482, 7, 9, FLOUR)
        ellipse(x - 2, 502, 4, 5, FLOUR, 200)
    arc(452, 452, 34, math.pi * 1.12, math.pi * 1.72, 9, CREAM)   # brows up
    arc(548, 452, 34, math.pi * 1.28, math.pi * 1.88, 9, CREAM)
    ellipse(414, 556, 26, 15, CHEEK, 210)
    ellipse(586, 556, 26, 15, CHEEK, 210)
    # Open delighted grin with a tiny tongue.
    poly([(462, 548), (538, 548), (526, 590), (474, 590)], INK)
    ellipse(500, 550, 38, 12, INK)
    ellipse(500, 582, 20, 10, HEART)
    rrect(468, 544, 532, 558, 6, FLOUR)                     # front teeth
    # Chef hat, flour-dusted, sliding sideways with the effort.
    rrect(404, 386, 596, 448, 26, APRON_SHADE)
    rrect(404, 378, 596, 440, 26, APRON)
    flour_puff(452, 356, 52, 255)
    flour_puff(548, 348, 58, 255)
    flour_puff(500, 322, 54, 255)
    ellipse(500, 386, 104, 30, APRON)
    flour_puff(428, 398, 18, 200)
    ellipse(566, 404, 18, 10, FLOUR, 220, rot=-0.4)
    # Antenna poking through the hat, bent, bulb glowing with pride.
    bezier((500, 330), (512, 282), (552, 262), (592, 272), 9, TEAL_DARK)
    ellipse(600, 276, 17, 17, GLOW)
    ellipse(594, 269, 6, 6, FLOUR)
    sparkle(636, 240, 15, GLOW)
    # Flour all over: cheeks, shoulder, belly, floor footprints.
    ellipse(382, 596, 22, 13, FLOUR, 200, rot=0.5)
    ellipse(618, 610, 18, 11, FLOUR, 190, rot=-0.5)
    flour_puff(330, 880, 26, 190)
    flour_puff(700, 906, 22, 170)
    for x, y, r in ((356, 918, 0.4), (300, 940, -0.3), (668, 936, 0.5)):
        ellipse(x, y, 20, 9, FLOUR, 150, rot=r)


def main():
    background()
    props()
    robot()
    loaf()
    # Downscale SSxSS blocks into the final 1024x1024 RGB image.
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            for c in range(3):
                total = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * CW + x * SS) * 3 + c
                    for dx in range(SS):
                        total += canvas[base + dx * 3]
                raw.append(total // (SS * SS))

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(png)
    print(f"wrote {out}: {W}x{H}, {len(png)} bytes")


if __name__ == "__main__":
    main()
