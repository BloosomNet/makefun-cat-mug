#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Pure-stdlib procedural illustration: a calm orange tabby with a halo sits
beside a toppled red coffee mug and a spreading spill, wearing the wide-eyed
expression of a cat who has never seen that mug before in its life.
Renders a 1024x1024 PNG (supersampled 2x for anti-aliasing) with a
hand-rolled rasterizer and PNG encoder -- no third-party libraries.
"""
import math
import os
import struct
import sys
import zlib

S = 2                      # supersample factor
W = H = 1024 * S


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.rows = [bytearray(W * 3) for _ in range(H)]

    # -- low level span fill (coordinates in 1024-space) -------------------
    def span(self, y, x0, x1, color, alpha=255):
        yi = int(round(y * S))
        if yi < 0 or yi >= H:
            return
        a = max(0, int(round(x0 * S)))
        b = min(W - 1, int(round(x1 * S)))
        if b < a:
            return
        row = self.rows[yi]
        if alpha >= 255:
            row[a * 3:(b + 1) * 3] = bytes(color) * (b - a + 1)
        else:
            t = alpha / 255.0
            for x in range(a, b + 1):
                i = x * 3
                row[i] = int(row[i] + (color[0] - row[i]) * t)
                row[i + 1] = int(row[i + 1] + (color[1] - row[i + 1]) * t)
                row[i + 2] = int(row[i + 2] + (color[2] - row[i + 2]) * t)

    def gradient(self, y0, y1, top, bottom):
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1.0, (y1 - y0))
            c = mix(top, bottom, min(1.0, max(0.0, t)))
            self.rows[yy][:] = bytes(c) * W

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            y = yy / S
            d = (y - cy) / ry
            if abs(d) >= 1:
                continue
            dx = rx * math.sqrt(1 - d * d)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color, alpha)

    def rounded_rect(self, cx, cy, w, h, r, color, alpha=255, rot=0.0):
        pts = []
        for (ox, oy, a0) in [(w/2-r, -h/2+r, -90), (w/2-r, h/2-r, 0),
                             (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180)]:
            for k in range(9):
                a = math.radians(a0 + k * 11.25)
                pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
        if rot:
            ca, sa = math.cos(rot), math.sin(rot)
            pts = [(x * ca - y * sa, x * sa + y * ca) for x, y in pts]
        self.polygon([(cx + x, cy + y) for x, y in pts], color, alpha)

    def thick_line(self, pts, width, color, alpha=255):
        r = width / 2.0
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / max(3.0, width * 0.35)))
            for k in range(steps + 1):
                t = k / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        steps = max(8, int(max(rx, ry) * math.radians(abs(a1 - a0)) / 4))
        pts = []
        for k in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * k / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.thick_line(pts, width, color, alpha)

    def blob(self, cx, cy, rx, ry, wobble, seed, color, alpha=255):
        pts = []
        for k in range(48):
            a = 2 * math.pi * k / 48
            f = 1 + wobble * math.sin(3 * a + seed) + 0.5 * wobble * math.sin(5 * a + seed * 2)
            pts.append((cx + rx * f * math.cos(a), cy + ry * f * math.sin(a)))
        self.polygon(pts, color, alpha)


# palette -------------------------------------------------------------------
CREAM_TOP, CREAM_BOT = (252, 238, 214), (246, 214, 172)
FLOOR_TOP, FLOOR_BOT = (196, 138, 92), (160, 104, 64)
TEAL, TEAL_DARK = (64, 145, 150), (44, 108, 114)
RUG, RUG_RING = (222, 120, 96), (196, 92, 72)
FUR, FUR_LIGHT, FUR_DARK = (240, 156, 74), (252, 196, 130), (198, 110, 44)
CREAM_FUR = (255, 240, 218)
PINK, NOSE = (244, 164, 164), (214, 96, 104)
INK = (58, 40, 34)
MUG, MUG_DARK, MUG_LIGHT = (206, 62, 58), (158, 40, 42), (238, 110, 96)
COFFEE, COFFEE_LIGHT = (96, 52, 30), (140, 86, 48)
GOLD = (246, 196, 76)
WHITE = (255, 252, 246)


def draw():
    c = Canvas()
    # room: warm wall, wooden floor, skirting line
    c.gradient(0, 700, CREAM_TOP, CREAM_BOT)
    c.gradient(700, 1024, FLOOR_TOP, FLOOR_BOT)
    c.polygon([(0, 692), (1024, 692), (1024, 712), (0, 712)], (232, 196, 152))
    for x in range(60, 1024, 150):                      # floor boards
        c.thick_line([(x, 716), (x - 70, 1024)], 5, (146, 94, 56), 90)
    # window with soft daylight, upper right
    c.rounded_rect(812, 218, 300, 330, 26, TEAL_DARK)
    c.rounded_rect(812, 218, 268, 298, 18, (196, 226, 228))
    c.circle(880, 140, 44, (252, 220, 130))
    c.ellipse(760, 180, 74, 30, WHITE, 200)
    c.ellipse(820, 160, 60, 26, WHITE, 200)
    c.polygon([(812, 76), (828, 76), (828, 360), (812, 360)], TEAL_DARK)
    c.polygon([(686, 210), (938, 210), (938, 226), (686, 226)], TEAL_DARK)
    c.polygon([(662, 388), (962, 388), (962, 408), (662, 408)], TEAL)
    # framed picture, upper left: a very upright, un-knocked mug (evidence)
    c.rounded_rect(150, 196, 196, 236, 14, (150, 96, 60))
    c.rounded_rect(150, 196, 168, 208, 8, (250, 242, 224))
    c.rounded_rect(142, 216, 84, 96, 14, TEAL)
    c.arc(196, 216, 30, 34, -80, 80, 13, TEAL)
    c.ellipse(142, 170, 40, 10, COFFEE)
    c.arc(126, 138, 12, 20, 200, 520, 6, (180, 170, 160), 170)
    c.arc(158, 132, 12, 20, 200, 520, 6, (180, 170, 160), 170)
    # rug
    c.ellipse(512, 892, 470, 118, RUG_RING)
    c.ellipse(512, 884, 448, 106, RUG)
    c.ellipse(512, 884, 380, 84, (230, 138, 112))
    # soft shadows
    c.ellipse(420, 918, 300, 52, (90, 50, 30), 80)
    c.ellipse(790, 872, 190, 36, (90, 50, 30), 80)

    # ---- tail, curled neatly around (a cat at peace) ---------------------
    tail = [(220, 820), (150, 900), (210, 962), (360, 978)]
    c.thick_line(tail, 54, FUR)
    c.thick_line(tail[2:], 54, FUR_LIGHT)
    for (x, y) in [(168, 884), (206, 940), (286, 966)]:
        c.thick_line([(x - 20, y - 14), (x + 14, y + 20)], 14, FUR_DARK, 200)

    # ---- body -------------------------------------------------------------
    c.ellipse(420, 726, 252, 268, FUR)
    c.ellipse(420, 760, 168, 208, CREAM_FUR)            # chest / belly
    c.ellipse(238, 800, 92, 150, FUR)                   # haunches
    c.ellipse(602, 800, 92, 150, FUR)
    for i, x in enumerate((228, 612)):                  # flank stripes
        c.arc(x, 690, 26, 52, 100, 260, 15, FUR_DARK, 170)
        c.arc(x, 800, 26, 52, 100, 260, 15, FUR_DARK, 170)
    # front legs, paws together, prim and proper
    c.rounded_rect(362, 856, 84, 190, 40, FUR)
    c.rounded_rect(478, 856, 84, 190, 40, FUR)
    c.ellipse(362, 946, 56, 30, CREAM_FUR)
    c.ellipse(478, 946, 56, 30, CREAM_FUR)
    for x in (344, 380, 460, 496):
        c.thick_line([(x, 930), (x, 958)], 6, FUR_DARK, 160)
    # ---- head -------------------------------------------------------------
    c.polygon([(268, 330), (238, 128), (404, 216)], FUR)       # ears
    c.polygon([(572, 330), (602, 128), (436, 216)], FUR)
    c.polygon([(286, 296), (268, 168), (376, 224)], PINK)
    c.polygon([(554, 296), (572, 168), (464, 224)], PINK)
    c.ellipse(420, 404, 212, 196, FUR)
    c.ellipse(420, 492, 128, 92, CREAM_FUR)                    # muzzle
    for dx in (-64, 0, 64):                                    # forehead stripes
        c.thick_line([(420 + dx, 222), (420 + dx * 0.8, 282)], 20, FUR_DARK, 190)
    for sgn in (-1, 1):                                        # cheek stripes
        c.thick_line([(420 + sgn * 196, 430), (420 + sgn * 140, 446)], 16, FUR_DARK, 170)
        c.thick_line([(420 + sgn * 190, 486), (420 + sgn * 138, 492)], 16, FUR_DARK, 170)
    # halo of innocence, slightly tilted, sparkles included
    c.arc(420, 128, 118, 34, 0, 360, 17, GOLD)
    c.arc(420, 124, 118, 34, 180, 360, 8, (255, 226, 150))
    for (x, y, r) in [(238, 96, 17), (612, 82, 13), (652, 176, 10)]:
        c.polygon([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                   (x + r * 0.28, y + r * 0.28), (x, y + r),
                   (x - r * 0.28, y + r * 0.28), (x - r, y),
                   (x - r * 0.28, y - r * 0.28)], GOLD)
    # raised brows: the picture of innocence
    c.arc(338, 330, 52, 30, 195, 335, 13, FUR_DARK)
    c.arc(502, 330, 52, 30, 205, 345, 13, FUR_DARK)
    # huge wide eyes, pupils drifting up and away from the crime scene
    for cx in (338, 502):
        c.ellipse(cx, 404, 58, 68, WHITE)
        c.ellipse(cx, 404, 58, 68, INK, 0)
        c.arc(cx, 404, 58, 68, 0, 360, 7, INK)
        c.circle(cx - 16, 382, 27, (86, 150, 92))              # iris
        c.circle(cx - 16, 382, 15, INK)                        # pupil
        c.circle(cx - 25, 371, 9, WHITE)
        c.circle(cx - 4, 394, 5, WHITE)
    # nose, tiny "o" mouth, blush, whiskers
    c.polygon([(398, 478), (442, 478), (420, 502)], NOSE)
    c.arc(420, 530, 17, 15, 0, 360, 8, INK)
    c.ellipse(282, 500, 42, 24, PINK, 130)
    c.ellipse(558, 500, 42, 24, PINK, 130)
    for sgn in (-1, 1):
        for dy, tilt in ((-26, -14), (0, 0), (26, 14)):
            c.thick_line([(420 + sgn * 84, 496 + dy // 2),
                          (420 + sgn * 252, 496 + dy + tilt)], 6, WHITE, 220)

    # ---- coffee spill in the foreground ----------------------------------
    c.blob(796, 928, 228, 62, 0.15, 1.7, COFFEE)
    c.blob(776, 918, 186, 46, 0.13, 4.1, COFFEE_LIGHT, 140)
    c.blob(598, 962, 96, 26, 0.2, 2.3, COFFEE)
    for (x, y, r) in [(986, 866, 13), (660, 896, 9), (1010, 916, 8), (906, 976, 9)]:
        c.ellipse(x, y, r, r * 0.55, COFFEE)
    for (x, y) in [(560, 986), (486, 952)]:
        c.ellipse(x, y, 16, 11, COFFEE, 190)
        for dx in (-17, -6, 6, 17):
            c.ellipse(x + dx, y - 17 - abs(dx) * 0.25, 6, 8, COFFEE, 190)

    # ---- the mug: freshly toppled on its side, opening to the left -------
    # handle flopped up behind the body
    c.arc(852, 726, 58, 54, 180, 385, 30, MUG_DARK)
    c.arc(852, 726, 58, 54, 195, 360, 13, MUG_LIGHT)
    # cylindrical body lying sideways, slight tilt
    rot = math.radians(-7)
    c.rounded_rect(820, 806, 248, 176, 34, MUG_DARK, rot=rot)
    c.rounded_rect(812, 796, 248, 176, 34, MUG, rot=rot)
    c.rounded_rect(812, 742, 210, 40, 20, MUG_LIGHT, 150, rot=rot)
    # base end (right) and open rim (left)
    c.ellipse(928, 782, 30, 84, MUG_DARK)
    c.ellipse(922, 782, 22, 74, MUG)
    c.ellipse(700, 812, 38, 88, MUG_DARK)
    c.ellipse(696, 812, 30, 78, (250, 240, 228))
    c.ellipse(694, 826, 23, 62, COFFEE)
    c.ellipse(690, 798, 13, 30, COFFEE_LIGHT)
    # white paw-print logo on the side -- the prosecution rests
    c.ellipse(826, 826, 27, 21, WHITE, 235)
    for dx in (-31, -10, 10, 31):
        c.ellipse(826 + dx, 786 - abs(dx) * 0.3, 9, 13, WHITE, 235)
    # coffee pouring from the rim into the puddle
    c.polygon([(676, 856), (706, 864), (724, 924), (664, 924)], COFFEE)
    c.circle(694, 928, 16, COFFEE)
    # gentle steam wisps over the spill: it *just* happened
    for (sx, sy) in [(742, 700), (862, 676)]:
        pts = [(sx + 16 * math.sin(k / 6 * math.pi), sy - k * 13) for k in range(7)]
        c.thick_line(pts, 9, (206, 196, 188), 150)
    return c


def write_png(canvas, path):
    raw = bytearray()
    rows = canvas.rows
    for y in range(1024):
        raw.append(0)
        r0, r1 = rows[2 * y], rows[2 * y + 1]
        line = bytearray(1024 * 3)
        for x in range(1024):
            i, j = x * 6, x * 3
            line[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
            line[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
            line[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
        raw += line

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    size = write_png(draw(), out)
    print(f"wrote {out} ({size} bytes, 1024x1024)")


if __name__ == "__main__":
    main()
