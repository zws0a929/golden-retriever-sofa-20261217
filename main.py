#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded sofa, total innocence.

Stdlib-only editorial cartoon. Writes a PNG (default /output/entry.png,
or argv[1] if given) using a hand-written rasterizer and PNG encoder,
because the grading image has no Pillow.
"""
import math
import os
import random
import struct
import sys
import zlib

W, H = 960, 720

# Palette -- warm room, teal sofa so the golden dog pops at thumbnail size.
WALL = (243, 226, 199)
WALL_SHADE = (233, 211, 178)
FLOOR = (196, 148, 102)
FLOOR_DARK = (172, 124, 82)
INK = (58, 38, 28)
SOFA = (47, 111, 106)
SOFA_DARK = (35, 88, 84)
SOFA_LIGHT = (72, 138, 130)
CUSHION = (88, 158, 148)
FLUFF = (255, 252, 244)
FLUFF_SHADE = (232, 226, 210)
GOLD = (232, 169, 60)
GOLD_LIGHT = (246, 196, 92)
GOLD_DARK = (196, 128, 38)
CREAM = (252, 232, 190)
NOSE = (44, 32, 30)
WHITE = (255, 255, 255)
PINK = (238, 150, 140)
RED = (196, 74, 60)


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(color)

    def rect(self, x0, y0, x1, y1, color):
        x0, x1 = max(0, int(x0)), min(self.w - 1, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h - 1, int(y1))
        row = bytes(color) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def ellipse(self, cx, cy, rx, ry, color, outline=None, ow=5):
        x0, x1 = int(cx - rx - 2), int(cx + rx + 2)
        y0, y1 = int(cy - ry - 2), int(cy + ry + 2)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if d <= 1.0:
                    if outline is not None:
                        inner = ((x - cx) / max(1, rx - ow)) ** 2 + \
                                ((y - cy) / max(1, ry - ow)) ** 2
                        self.set(x, y, color if inner <= 1.0 else outline)
                    else:
                        self.set(x, y, color)

    def circle(self, cx, cy, r, color, outline=None, ow=5):
        self.ellipse(cx, cy, r, r, color, outline, ow)

    def polygon(self, pts, color, outline=None, ow=5):
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(self.h - 1, int(max(ys)) + 1)):
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.rect(nodes[i], y, nodes[i + 1], y, color)
        if outline is not None:
            for i in range(len(pts)):
                self.line(pts[i], pts[(i + 1) % len(pts)], outline, ow)

    def line(self, a, b, color, width=5):
        x1, y1 = a
        x2, y2 = b
        steps = max(1, int(math.hypot(x2 - x1, y2 - y1)))
        r = max(1, width // 2)
        for s in range(steps + 1):
            t = s / steps
            cx, cy = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dy * dy <= r * r + r:
                        self.set(int(cx + dx), int(cy + dy), color)

    def arc(self, cx, cy, rx, ry, a0, a1, color, width=5):
        steps = 90
        prev = None
        for s in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * s / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev, p, color, width)
            prev = p

    def rrect(self, x0, y0, x1, y1, rad, color, outline=None, ow=6):
        self.rect(x0 + rad, y0, x1 - rad, y1, color)
        self.rect(x0, y0 + rad, x1, y1 - rad, color)
        for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                       (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
            self.circle(cx, cy, rad, color)
        if outline is not None:
            self.line((x0 + rad, y0), (x1 - rad, y0), outline, ow)
            self.line((x0 + rad, y1), (x1 - rad, y1), outline, ow)
            self.line((x0, y0 + rad), (x0, y1 - rad), outline, ow)
            self.line((x1, y0 + rad), (x1, y1 - rad), outline, ow)
            self.arc(x0 + rad, y0 + rad, rad, rad, 180, 270, outline, ow)
            self.arc(x1 - rad, y0 + rad, rad, rad, 270, 360, outline, ow)
            self.arc(x1 - rad, y1 - rad, rad, rad, 0, 90, outline, ow)
            self.arc(x0 + rad, y1 - rad, rad, rad, 90, 180, outline, ow)


def fluff_blob(c, cx, cy, scale, rng, outline=True):
    """A cluster of overlapping white circles: sofa stuffing."""
    puffs = [(0, 0, 26), (-24, 8, 19), (24, 8, 20), (-12, -14, 17),
             (14, -13, 18), (0, 14, 18)]
    for dx, dy, r in puffs:
        jx = rng.uniform(-4, 4)
        jy = rng.uniform(-3, 3)
        c.circle(cx + (dx + jx) * scale, cy + (dy + jy) * scale,
                 r * scale, FLUFF_SHADE if dy > 8 else FLUFF)
    if outline:
        # A few ink arcs give the blob a cartoon edge without a hard ring.
        c.arc(cx, cy + 2 * scale, 38 * scale, 27 * scale, 15, 150, INK, 4)
        c.arc(cx - 6 * scale, cy - 4 * scale, 30 * scale, 24 * scale,
              190, 320, INK, 4)


def draw():
    rng = random.Random(20261217)
    c = Canvas(W, H, WALL)

    # --- Room -------------------------------------------------------------
    c.rect(0, 500, W, H, FLOOR)
    for x in range(-80, W + 80, 120):  # floorboards in perspective
        c.line((x, 500), (x - 70, H), FLOOR_DARK, 4)
    c.line((0, 500), (W, 500), INK, 5)
    c.rect(0, 482, W, 500, WALL_SHADE)  # skirting board
    c.line((0, 482), (W, 482), INK, 4)
    # Rug under the sofa, mostly buried in fluff.
    c.ellipse(480, 655, 400, 58, (168, 84, 72), INK, 5)
    c.ellipse(480, 655, 330, 42, (196, 112, 92))

    # Crooked picture frame: collateral damage, still hanging by one corner.
    c.polygon([(96, 84), (252, 58), (268, 176), (112, 202)], (120, 82, 52),
              INK, 6)
    c.polygon([(114, 96), (238, 74), (250, 164), (126, 186)], (190, 216, 222))
    c.circle(196, 104, 17, (246, 204, 92))          # sun in the painting
    c.polygon([(126, 186), (176, 128), (214, 164), (238, 138), (250, 164)],
              (110, 160, 110))
    c.line((112, 202), (96, 232), INK, 3)           # dangling wire

    # A second, intact frame on the right for balance.
    c.rrect(716, 76, 864, 196, 8, (120, 82, 52), INK, 6)
    c.rect(732, 92, 848, 180, (240, 230, 205))
    c.ellipse(790, 128, 34, 24, GOLD)               # portrait of the culprit
    c.circle(778, 120, 5, INK)
    c.circle(802, 120, 5, INK)
    c.ellipse(790, 142, 12, 8, NOSE)

    # --- Sofa -------------------------------------------------------------
    # Backrest
    c.rrect(150, 250, 810, 470, 46, SOFA, INK, 7)
    c.rrect(178, 276, 782, 440, 36, SOFA_LIGHT)
    # Side cushions (intact), centre cushion is the crime scene.
    c.rrect(196, 300, 356, 452, 30, CUSHION, INK, 6)
    c.rrect(604, 300, 764, 452, 30, CUSHION, INK, 6)
    for x in (276, 684):                            # cushion buttons
        c.circle(x, 376, 8, SOFA_DARK, INK, 3)
    # Torn centre cushion: dark gash behind the dog, jagged burst seams.
    c.rrect(372, 296, 588, 456, 30, SOFA_DARK, INK, 6)
    c.polygon([(480, 300), (530, 352), (492, 386), (548, 430), (486, 456),
               (430, 430), (466, 388), (416, 350)], (30, 52, 50), INK, 5)
    for a, b in [((480, 306), (402, 262)), ((524, 344), (604, 300)),
                 ((430, 344), (356, 316)), ((540, 424), (622, 452)),
                 ((424, 428), (350, 458))]:
        c.line(a, b, INK, 6)                        # radiating tear lines
    # Seat base and arms
    c.rrect(150, 438, 810, 548, 30, SOFA, INK, 7)
    c.rrect(118, 356, 224, 560, 42, SOFA_DARK, INK, 7)
    c.rrect(736, 356, 842, 560, 42, SOFA_DARK, INK, 7)
    c.ellipse(171, 368, 50, 26, SOFA_LIGHT, INK, 5)
    c.ellipse(789, 368, 50, 26, SOFA_LIGHT, INK, 5)
    # Seat cushions either side of the dog
    c.rrect(224, 452, 392, 516, 22, CUSHION, INK, 6)
    c.rrect(568, 452, 736, 516, 22, CUSHION, INK, 6)
    # Little wooden feet
    for x in (176, 756):
        c.polygon([(x, 556), (x + 34, 556), (x + 26, 592), (x + 8, 592)],
                  (110, 74, 46), INK, 5)

    # Stuffing erupting from the torn cushion, framing the dog like a halo.
    for cx, cy, s in [(392, 330, 1.15), (568, 330, 1.15), (372, 412, 1.0),
                      (588, 412, 1.0), (428, 282, 0.95), (532, 282, 0.95),
                      (480, 262, 0.8)]:
        fluff_blob(c, cx, cy, s, rng)

    # --- The golden retriever, planted proudly in the wreckage ------------
    # Tail sweeping out to the right, tip buried in fluff.
    c.polygon([(548, 500), (648, 470), (700, 496), (660, 532), (566, 536)],
              GOLD_DARK, INK, 6)
    c.ellipse(662, 500, 44, 24, GOLD_LIGHT)
    # Haunches spread either side, sitting square in the exploded cushion.
    c.ellipse(398, 500, 62, 52, GOLD, INK, 6)
    c.ellipse(562, 500, 62, 52, GOLD, INK, 6)
    # Body: upright, chest out, posture of a dog with nothing to confess.
    c.ellipse(480, 428, 104, 118, GOLD, INK, 7)
    c.ellipse(480, 462, 66, 84, CREAM)              # cream chest
    # Front legs straight down, paws planted side by side.
    for x in (438, 522):
        c.rrect(x - 24, 452, x + 24, 548, 20, GOLD, INK, 6)
        c.ellipse(x, 552, 34, 17, GOLD_LIGHT, INK, 5)
        c.line((x - 12, 544), (x - 12, 558), INK, 4)   # toe lines
        c.line((x + 10, 544), (x + 10, 558), INK, 4)
    # Head, held high.
    # Floppy ears first, behind the skull.
    c.ellipse(398, 272, 40, 76, GOLD_DARK, INK, 6)
    c.ellipse(562, 272, 40, 76, GOLD_DARK, INK, 6)
    c.ellipse(480, 262, 94, 84, GOLD, INK, 7)
    c.ellipse(480, 226, 62, 40, GOLD_LIGHT)         # forehead sheen
    # Snout
    c.ellipse(480, 308, 52, 38, CREAM, INK, 6)
    c.ellipse(480, 288, 24, 16, NOSE)
    c.ellipse(472, 282, 8, 5, (120, 105, 100))      # nose shine
    c.line((480, 302), (480, 318), INK, 5)
    # The slight, serene smile of total denial.
    c.arc(462, 312, 20, 14, 20, 120, INK, 5)
    c.arc(498, 312, 20, 14, 60, 160, INK, 5)
    c.ellipse(516, 326, 13, 8, PINK)                # tongue tip peeking out
    # Wide innocent eyes, pupils slid hard to the left: "wasn't me."
    for x in (440, 520):
        c.ellipse(x, 250, 21, 24, WHITE, INK, 5)
        c.circle(x - 9, 244, 9, INK)                # pupil looking away
        c.circle(x - 12, 240, 3, WHITE)             # glint
    # Raised brows: wounded innocence.
    c.arc(440, 222, 26, 16, 200, 330, INK, 6)
    c.arc(520, 222, 26, 16, 210, 340, INK, 6)
    # Cheek blush for charm.
    c.ellipse(408, 296, 16, 10, PINK)
    c.ellipse(552, 296, 16, 10, PINK)

    # A cushion spring has popped clean out and boings beside him.
    # He is not looking at it. He has never seen it before in his life.
    spring = []
    for i in range(41):
        t = i / 40
        spring.append((352 + 26 * math.sin(t * math.pi * 6),
                       486 - 118 * t))
    for a, b in zip(spring, spring[1:]):
        c.line(a, b, (90, 90, 96), 6)
    c.circle(spring[-1][0], spring[-1][1] - 8, 11, FLUFF, INK, 4)
    # Jagged torn-fabric flaps of the burst centre cushion peeking out
    # either side of him -- the seam gave way exactly where he sits.
    c.polygon([(392, 368), (338, 404), (372, 430), (332, 478), (384, 512),
               (404, 452), (386, 410)], SOFA_DARK, INK, 5)
    c.polygon([(568, 368), (622, 404), (588, 430), (628, 478), (576, 512),
               (556, 452), (574, 410)], SOFA_DARK, INK, 5)
    c.line((392, 368), (404, 452), FLUFF, 5)   # stuffing along the tear
    c.line((568, 368), (556, 452), FLUFF, 5)
    # Faint wallpaper dots, interrupted where the blast reached.
    for wy in range(36, 470, 56):
        for wx in range(36, W, 56):
            if 130 < wx < 830 and wy > 220:
                continue  # behind the sofa
            if 80 < wx < 280 and wy < 220:
                continue  # crooked picture frame
            if 700 < wx < 880 and wy < 220:
                continue  # portrait frame
            if 360 < wx < 600 and wy > 140:
                continue  # the dog and his fluff hat
            c.circle(wx + (28 if (wy // 56) % 2 else 0), wy, 4, WALL_SHADE)

    # --- Fluff everywhere ---------------------------------------------------
    # A proud little hat of stuffing on his head.
    fluff_blob(c, 452, 176, 0.85, rng)
    fluff_blob(c, 522, 188, 0.55, rng)
    # One piece stuck to his nose, unnoticed. Or noticed. Denied either way.
    fluff_blob(c, 508, 282, 0.32, rng, outline=False)
    # On his chest and paws.
    fluff_blob(c, 430, 448, 0.5, rng)
    fluff_blob(c, 540, 540, 0.6, rng)
    # Drifting in the air.
    for cx, cy, s in [(150, 300, 0.7), (820, 290, 0.75), (268, 180, 0.55),
                      (690, 168, 0.6), (96, 430, 0.8), (876, 430, 0.8),
                      (330, 108, 0.45), (628, 104, 0.45)]:
        fluff_blob(c, cx, cy, s, rng)
    # Piles on the seat, arms and floor -- the full extent of the incident.
    for cx, cy, s in [(296, 500, 1.0), (668, 500, 1.0), (176, 372, 0.8),
                      (792, 372, 0.8), (180, 612, 1.25), (360, 640, 1.1),
                      (600, 640, 1.15), (792, 612, 1.25), (480, 664, 0.95),
                      (96, 664, 0.9), (872, 664, 0.9), (268, 584, 0.8),
                      (700, 584, 0.8)]:
        fluff_blob(c, cx, cy, s, rng)
    # Loose single puffs scattered far and wide.
    for _ in range(46):
        x = rng.uniform(30, W - 30)
        y = rng.uniform(90, 690)
        if 380 < x < 580 and 180 < y < 560:
            continue  # keep the dog himself readable
        r = rng.uniform(7, 16)
        c.circle(x, y, r, FLUFF)
        c.arc(x, y, r, r * 0.8, 20, 160, INK, 3)

    # A torn cushion cover scrap draped over the left arm, label showing.
    c.polygon([(128, 380), (196, 362), (214, 452), (150, 470), (168, 424),
               (138, 440)], CUSHION, INK, 5)
    c.rect(158, 428, 186, 448, WHITE)
    c.line((162, 435), (182, 435), RED, 3)
    c.line((162, 442), (178, 442), INK, 3)

    return c


def encode_png(c):
    raw = bytearray()
    stride = c.w * 3
    for y in range(c.h):
        raw.append(0)  # filter: none
        raw += c.px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", c.w, c.h, 8, 2, 0, 0, 0)  # 8-bit RGB
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    png = encode_png(draw())
    parent = os.path.dirname(os.path.abspath(out))
    os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as f:
        f.write(png)
    os.chmod(out, 0o644)
    # Read back and validate signature + IHDR dimensions.
    with open(out, "rb") as f:
        head = f.read(33)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    assert head[12:16] == b"IHDR", "missing IHDR"
    w, h = struct.unpack(">II", head[16:24])
    assert (w, h) == (W, H), f"unexpected dimensions {w}x{h}"
    print(f"wrote {out}: {len(png)} bytes, {w}x{h} PNG")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
