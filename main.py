#!/usr/bin/env python3
"""Editorial cartoon: a golden retriever denies exploding a sofa cushion.

Pure standard library. Renders at 2x and downsamples for smooth edges,
then writes a 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
CW, CH = W * SS, H * SS

# Palette: limited, punchy, editorial.
INK = (43, 32, 40)
WALL = (250, 231, 199)
WALL_D = (244, 214, 172)
FLOOR = (196, 132, 92)
FLOOR_D = (172, 108, 74)
RUG = (176, 62, 66)
RUG_D = (148, 46, 54)
SOFA = (38, 128, 134)
SOFA_D = (27, 98, 106)
SOFA_L = (74, 158, 160)
CUSHION = (238, 172, 62)
CUSHION_D = (205, 138, 40)
FLUFF = (255, 252, 244)
FLUFF_SH = (232, 222, 205)
GOLD = (232, 164, 76)
GOLD_D = (196, 122, 48)
GOLD_L = (247, 196, 116)
CREAM = (255, 236, 205)
PINK = (244, 140, 140)
RED = (205, 52, 56)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def fill_all(self, color):
        self.px[:] = bytes(color) * (CW * CH)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0))
        x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, x0 * SS, x1 * SS, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
        exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
        for y in range(int(cy - exty), int(cy + exty) + 1):
            dy = y - cy
            # Solve ellipse equation for x at this y.
            a = (cr / rx) ** 2 + (sr / ry) ** 2
            b = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
            c = (sr * dy / rx) ** 2 + (cr * dy / ry) ** 2 - 1
            disc = b * b - 4 * a * c
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            self._span(y, cx + (-b - sq) / (2 * a), cx + (-b + sq) / (2 * a), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], color)

    def line(self, pts, width, color):
        r = width / 2
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 2))
            for i in range(steps + 1):
                t = i / steps
                self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def bezier(self, p0, p1, p2, p3=None, n=40):
        pts = []
        for i in range(n + 1):
            t = i / n
            if p3 is None:
                x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
                y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
            else:
                x = ((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0]
                     + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0])
                y = ((1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1]
                     + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        return pts

    def curve(self, p0, p1, p2, width, color, p3=None):
        self.line(self.bezier(p0, p1, p2, p3), width, color)

    def shape(self, pts, fill, outline=INK, ow=7):
        """Filled polygon with a confident ink outline."""
        self.polygon(pts, fill)
        self.line(pts + [pts[0]], ow, outline)

    def blob(self, cx, cy, r, fill=FLUFF, outline=INK, ow=6, seed=1):
        """A cloud of cushion fluff: overlapping circles, inked silhouette."""
        bumps = []
        for i in range(9):
            a = i / 9 * math.tau + seed
            d = r * (0.55 + 0.18 * math.sin(seed * 7 + i * 2.3))
            bumps.append((cx + d * math.cos(a), cy + d * 0.72 * math.sin(a),
                          r * (0.42 + 0.13 * math.cos(seed * 3 + i * 1.7))))
        for x, y, br in bumps:
            self.circle(x, y, br + ow / 2, outline)
        self.circle(cx, cy, r * 0.72 + ow / 2, outline)
        for x, y, br in bumps:
            self.circle(x, y, br, fill)
        self.circle(cx, cy, r * 0.72, fill)
        # A couple of soft inner curls so it reads as stuffing, not snow.
        self.curve((cx - r * 0.35, cy + r * 0.1), (cx - r * 0.1, cy - r * 0.25),
                   (cx + r * 0.2, cy + r * 0.05), 4, FLUFF_SH)

    def rrect(self, x0, y0, x1, y1, r, fill, outline=INK, ow=7):
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for i in range(9):
                a = math.radians(a0 + i * 11.25)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.shape(pts, fill, outline, ow)


# --- Tiny stroke font for the speech bubble -------------------------------
GLYPHS = {
    'A': [[(0, 1), (.5, 0), (1, 1)], [(.22, .62), (.78, .62)]],
    'C': [[(.95, .18), (.55, 0), (.12, .18), (0, .5), (.12, .82), (.55, 1), (.95, .82)]],
    'D': [[(0, 0), (0, 1)], [(0, 0), (.55, 0), (.95, .3), (.95, .7), (.55, 1), (0, 1)]],
    'E': [[(.9, 0), (0, 0), (0, 1), (.9, 1)], [(0, .5), (.7, .5)]],
    'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    'I': [[(.5, 0), (.5, 1)], [(.15, 0), (.85, 0)], [(.15, 1), (.85, 1)]],
    'N': [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    'O': [[(.5, 0), (.9, .12), (1, .5), (.9, .88), (.5, 1), (.1, .88), (0, .5), (.1, .12), (.5, 0)]],
    'P': [[(0, 1), (0, 0), (.62, 0), (.95, .22), (.62, .48), (0, .48)]],
    'S': [[(.92, .15), (.5, 0), (.12, .15), (.15, .42), (.85, .58), (.88, .85), (.5, 1), (.08, .85)]],
    'T': [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    'V': [[(0, 0), (.5, 1), (1, 0)]],
    'W': [[(0, 0), (.22, 1), (.5, .35), (.78, 1), (1, 0)]],
    '%': [[(.95, 0), (.05, 1)], [(.22, .05), (.42, .2), (.22, .35), (.02, .2), (.22, .05)],
          [(.78, .65), (.98, .8), (.78, .95), (.58, .8), (.78, .65)]],
    '1': [[(.3, .18), (.58, 0), (.58, 1)], [(.3, 1), (.85, 1)]],
    '0': [[(.5, 0), (.88, .12), (.95, .5), (.88, .88), (.5, 1), (.12, .88), (.05, .5), (.12, .12), (.5, 0)]],
    '.': [[(.5, .97), (.52, .97)]],
    '!': [[(.5, 0), (.5, .72)], [(.5, .97), (.52, .97)]],
    'F': [[(.9, 0), (0, 0), (0, 1)], [(0, .5), (.7, .5)]],
    'L': [[(0, 0), (0, 1), (.9, 1)]],
    'M': [[(0, 1), (0, 0), (.5, .55), (1, 0), (1, 1)]],
    'R': [[(0, 1), (0, 0), (.62, 0), (.95, .22), (.62, .48), (0, .48)],
          [(.55, .48), (.95, 1)]],
    'U': [[(0, 0), (0, .8), (.5, 1), (1, .8), (1, 0)]],
    'X': [[(0, 0), (1, 1)], [(1, 0), (0, 1)]],
    'Y': [[(0, 0), (.5, .45), (1, 0)], [(.5, .45), (.5, 1)]],
    "'": [[(.5, 0), (.42, .25)]],
}


def draw_text(cv, text, cx, cy, size, color=INK):
    """Centered hand-lettered text; size is cap height in px."""
    adv = size * 0.78
    width = adv * len(text) - size * 0.18
    x = cx - width / 2
    for ch in text:
        if ch != ' ':
            for stroke in GLYPHS[ch]:
                pts = [(x + gx * size * 0.6, cy - size / 2 + gy * size) for gx, gy in stroke]
                cv.line(pts, max(4, size * 0.13), color)
        x += adv


def draw():
    cv = Canvas()
    cv.fill_all(WALL)
    # Wallpaper dots + wainscot line.
    for gy in range(60, 640, 92):
        for gx in range(50 + (gy // 92 % 2) * 46, 1024, 92):
            cv.circle(gx, gy, 7, WALL_D)
    cv.rect(0, 640, 1024, 1024, FLOOR)
    for i in range(7):
        cv.line([(0, 668 + i * 54), (1024, 648 + i * 54)], 4, FLOOR_D)
    cv.line([(0, 640), (1024, 640)], 8, INK)
    # Rug.
    cv.ellipse(512, 912, 470, 108, RUG_D)
    cv.ellipse(512, 902, 462, 104, RUG)
    cv.ellipse(512, 902, 372, 76, RUG_D)
    cv.ellipse(512, 902, 360, 70, RUG)

    # ---- Sofa ------------------------------------------------------------
    # Legs.
    for lx in (128, 862):
        cv.shape([(lx, 742), (lx + 34, 742), (lx + 28, 812), (lx + 6, 812)], INK, INK, 4)
    # Back.
    cv.rrect(96, 300, 928, 640, 70, SOFA)
    cv.rrect(128, 332, 896, 612, 52, SOFA_L, INK, 5)
    # Back cushions: left intact, right intact, middle one has exploded.
    cv.rrect(150, 352, 356, 596, 42, SOFA)
    cv.rrect(668, 352, 874, 596, 42, SOFA)
    for bx, by in ((274, 430), (274, 520), (750, 430), (750, 520)):
        cv.circle(bx, by, 10, SOFA_D)
        cv.circle(bx, by, 5, INK)
    # The exploded middle cushion: torn mustard shell, flaps peeled back.
    cv.shape([(366, 348), (658, 348), (690, 470), (656, 606), (376, 606), (338, 468)],
             CUSHION_D)
    cv.shape([(366, 348), (500, 430), (448, 520), (376, 606), (338, 468)], CUSHION)
    cv.shape([(658, 348), (690, 470), (656, 606), (560, 505), (528, 425)], CUSHION)
    # Jagged tear edges.
    cv.line([(500, 430), (478, 470), (508, 492), (472, 530), (448, 520)], 6, INK)
    cv.line([(528, 425), (552, 462), (524, 488), (556, 522), (560, 505)], 6, INK)
    # Seat base + arms.
    cv.rrect(110, 592, 914, 762, 46, SOFA)
    cv.line([(398, 610), (398, 744)], 6, SOFA_D)
    cv.line([(626, 610), (626, 744)], 6, SOFA_D)
    cv.rrect(64, 452, 196, 770, 58, SOFA)
    cv.rrect(828, 452, 960, 770, 58, SOFA)
    cv.ellipse(130, 492, 52, 34, SOFA_L)
    cv.ellipse(894, 492, 52, 34, SOFA_L)
    # Torn seat-cushion halves spilling stuffing either side of the dog.
    cv.shape([(206, 618), (392, 606), (404, 668), (372, 736), (222, 742), (192, 676)], CUSHION)
    cv.shape([(632, 606), (820, 618), (834, 680), (804, 742), (652, 736), (622, 666)], CUSHION)
    cv.line([(392, 606), (362, 648), (398, 682), (372, 736)], 6, INK)
    cv.line([(632, 606), (664, 646), (630, 684), (652, 736)], 6, INK)

    # Fluff erupting from the tear, behind the dog.
    cv.blob(512, 452, 128, seed=2)
    cv.blob(362, 500, 88, seed=5)
    cv.blob(666, 496, 92, seed=8)
    cv.blob(282, 652, 46, seed=17)
    cv.blob(746, 648, 48, seed=19)
    cv.blob(452, 372, 62, seed=11)
    cv.blob(584, 366, 58, seed=14)
    # Burst lines around the explosion.
    for ang in range(0, 360, 24):
        a = math.radians(ang)
        if 55 < ang < 125:  # keep the dog's spot clear
            continue
        x0, y0 = 512 + 168 * math.cos(a), 452 + 138 * math.sin(a)
        x1, y1 = 512 + 208 * math.cos(a), 452 + 172 * math.sin(a)
        cv.line([(x0, y0), (x1, y1)], 7, CUSHION_D)

    # ---- The dog, sitting proudly in the wreckage ------------------------
    # Tail sweeping out to the right, feathered, wagging innocently.
    cv.curve((612, 806), (742, 830), (820, 762), 64, INK)
    cv.curve((612, 806), (742, 830), (820, 762), 50, GOLD)
    cv.curve((640, 818), (748, 834), (806, 782), 22, GOLD_L)
    for i in range(3):  # wag motion arcs
        cv.curve((812 + i * 26, 700 - i * 6), (846 + i * 26, 742),
                 (812 + i * 26, 788), 7, INK)
    # Hind paws splayed either side.
    for sx, flip in ((368, -1), (656, 1)):
        cv.ellipse(sx, 858, 86, 44, INK, rot=flip * 0.18)
        cv.ellipse(sx, 854, 78, 38, GOLD, rot=flip * 0.18)
        for t in (-1, 0, 1):
            cv.line([(sx + flip * 52 + t * 16, 836), (sx + flip * 60 + t * 18, 862)], 6, INK)
    # Body: proud pear, chest out.
    body = cv.bezier((512, 520), (640, 560), (672, 700), (648, 852), n=24)
    body += cv.bezier((648, 852), (580, 884), (444, 884), (376, 852), n=16)[1:]
    body += cv.bezier((376, 852), (352, 700), (384, 560), (512, 520), n=24)[1:]
    cv.shape(body, GOLD, INK, 8)
    # Cream chest bib.
    chest = cv.bezier((512, 566), (584, 620), (592, 740), (548, 848), n=20)
    chest += cv.bezier((548, 848), (512, 864), (476, 848), (476, 848), n=4)[1:]
    chest += cv.bezier((476, 848), (432, 740), (440, 620), (512, 566), n=20)[1:]
    cv.polygon(chest, CREAM)
    # Front legs planted straight and proper. Left one down...
    cv.shape([(448, 700), (488, 700), (494, 852), (442, 852)], GOLD_L, INK, 7)
    cv.ellipse(467, 862, 42, 24, INK)
    cv.ellipse(467, 858, 36, 20, GOLD_L)
    for t in (-14, 0, 14):
        cv.line([(467 + t, 846), (467 + t, 866)], 5, INK)
    # ...right paw raised in a solemn "wasn't me" gesture.
    cv.curve((576, 700), (668, 668), (700, 576), 74, INK)
    cv.curve((576, 700), (668, 668), (700, 576), 58, GOLD)
    cv.ellipse(706, 548, 52, 60, INK, rot=-0.25)
    cv.ellipse(706, 548, 44, 52, GOLD_L, rot=-0.25)
    cv.ellipse(706, 566, 24, 18, PINK, rot=-0.25)          # main pad
    for dx, dy in ((-30, -34), (-10, -44), (12, -44), (30, -32)):
        cv.ellipse(706 + dx, 548 + dy, 11, 14, PINK, rot=-0.25)
    # Collar with a tag that protests too much.
    cv.curve((428, 556), (512, 604), (596, 556), 34, INK)
    cv.curve((428, 556), (512, 604), (596, 556), 24, RED)
    cv.circle(512, 620, 40, INK)
    cv.circle(512, 620, 34, CUSHION)
    draw_text(cv, "NOT", 512, 606, 20)
    draw_text(cv, "ME", 512, 634, 14)

    # Ears: long, floppy, darker gold, one flipped by the blast.
    ear_l = cv.bezier((420, 330), (330, 350), (318, 500), (372, 566), n=20)
    ear_l += cv.bezier((372, 566), (424, 560), (446, 470), (438, 380), n=16)[1:]
    cv.shape(ear_l, GOLD_D, INK, 8)
    ear_r = cv.bezier((604, 330), (694, 330), (724, 430), (688, 540), n=20)
    ear_r += cv.bezier((688, 540), (626, 548), (590, 460), (586, 378), n=16)[1:]
    cv.shape(ear_r, GOLD_D, INK, 8)
    cv.curve((392, 386), (368, 460), (388, 528), 10, GOLD)
    cv.curve((640, 380), (668, 448), (650, 514), 10, GOLD)

    # Head, held high.
    cv.ellipse(512, 428, 138, 126, INK)
    cv.ellipse(512, 424, 130, 118, GOLD)
    cv.ellipse(512, 372, 104, 72, GOLD_L)                    # forehead light
    # Muzzle.
    cv.ellipse(512, 500, 84, 62, INK)
    cv.ellipse(512, 496, 77, 56, CREAM)
    # Nose, with a damning tuft of fluff stuck to it.
    cv.ellipse(512, 462, 36, 26, INK)
    cv.ellipse(500, 452, 13, 8, (110, 96, 108), rot=-0.4)
    cv.blob(562, 450, 20, seed=21)
    # Smug smirk: mouth closed, one corner lifted.
    cv.curve((512, 486), (512, 508), (500, 522), 7, INK)
    cv.curve((500, 522), (466, 538), (438, 524), 7, INK)
    cv.curve((500, 522), (538, 542), (574, 516), 7, INK)
    cv.curve((574, 516), (588, 506), (592, 494), 6, INK)    # lifted corner
    # A wisp of stuffing escaping the corner of the mouth.
    cv.blob(596, 528, 22, seed=27)
    # Eyes: half-lidded, glancing sideways away from the cushion.
    for ex, brow_lift in ((452, 0), (572, -16)):
        cv.ellipse(ex, 408, 30, 26, WHITE)
        cv.circle(ex - 13, 412, 13, INK)                     # pupils look left
        cv.circle(ex - 17, 407, 4, WHITE)
        cv.curve((ex - 32, 402), (ex, 378), (ex + 32, 402), 9, INK)   # heavy lid
        cv.line([(ex - 30, 400), (ex + 30, 400)], 7, INK)
        # Raised brow on one side: pure indignation.
        cv.curve((ex - 34, 356 + brow_lift), (ex, 338 + brow_lift),
                 (ex + 36, 352 + brow_lift), 10, INK)
    # Cheek blush of a dog who has never done anything wrong, ever.
    cv.ellipse(408, 478, 26, 15, PINK, rot=0.2)
    cv.ellipse(616, 478, 26, 15, PINK, rot=-0.2)
    # Fluff wig perched on top of the head like a powdered judge.
    cv.blob(512, 280, 58, seed=31)
    cv.blob(446, 306, 38, seed=37)
    cv.blob(580, 304, 40, seed=41)

    # ---- Fluff everywhere else -------------------------------------------
    for x, y, r, s in ((150, 806, 66, 3), (268, 866, 52, 6), (806, 884, 58, 9),
                       (908, 800, 62, 12), (196, 690, 44, 15), (848, 672, 46, 18),
                       (120, 560, 40, 23), (916, 540, 42, 29), (330, 944, 46, 33),
                       (700, 950, 50, 39), (512, 958, 44, 43)):
        cv.blob(x, y, r, seed=s)
    # Loose tufts drifting in the air.
    for x, y, r, s in ((238, 250, 30, 47), (812, 210, 34, 53), (700, 120, 26, 59),
                       (330, 130, 24, 61), (120, 380, 26, 67), (928, 360, 28, 71),
                       (640, 262, 22, 73), (372, 216, 20, 79)):
        cv.blob(x, y, r, seed=s)
    # Paw prints in spilled fluff, leading away from the scene. Not his, surely.
    for px, py, rot in ((286, 930, 0.5), (214, 884, 0.5), (150, 930, 0.5)):
        cv.ellipse(px, py, 17, 13, FLUFF_SH, rot=rot)
        for dx, dy in ((-18, -14), (-6, -20), (7, -20), (18, -13)):
            cv.circle(px + dx, py + dy, 6, FLUFF_SH)

    # ---- Speech bubble ----------------------------------------------------
    tail = [(300, 192), (392, 268), (268, 236)]
    cv.shape(tail, WHITE, INK, 7)
    cv.rrect(40, 40, 612, 208, 52, WHITE, INK, 8)
    cv.polygon([(268, 192), (392, 268), (300, 192)], WHITE)
    cv.line([(300, 192), (392, 268)], 7, INK)
    draw_text(cv, "THE SOFA EXPLODED.", 326, 98, 38)
    draw_text(cv, "I SURVIVED.", 326, 158, 38)
    # A hero's halo of fluff, earned by surviving the explosion.
    cv.ellipse(512, 196, 92, 26, INK)
    cv.ellipse(512, 196, 92, 26, CUSHION)
    cv.ellipse(512, 196, 62, 14, WALL)
    return cv


def write_png(cv, path):
    # Downsample 2x2 blocks.
    raw = bytearray()
    px, stride = cv.px, CW * 3
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * stride
        r1 = r0 + stride
        for x in range(W):
            i = r0 + 6 * x
            j = r1 + 6 * x
            raw.append((px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2)
            raw.append((px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2)
            raw.append((px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    write_png(draw(), "/output/entry.png")
