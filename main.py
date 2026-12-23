#!/usr/bin/env python3
"""Shiba Barista Latte Art Sprint.

A focused Shiba Inu barista pours a rosetta-heart into a ceramic cup.
Pure standard library: a small supersampling rasteriser draws the whole
illustration with ellipses, polygons and thick strokes, then encodes a
1024x1024 PNG with zlib/struct.  No image assets, no third-party code.
"""
import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersample factor for anti-aliasing
W = SIZE * SS


def hexcol(text):
    """'#rrggbb' -> (r, g, b)."""
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB raster in 1024-space coordinates, stored supersampled."""

    def __init__(self):
        self.px = bytearray(W * W * 3)

    def blend(self, x, y, color, alpha=1.0):
        if 0 <= x < W and 0 <= y < W:
            i = (y * W + x) * 3
            if alpha >= 1.0:
                self.px[i:i + 3] = bytes(color)
            elif alpha > 0.0:
                for c in range(3):
                    self.px[i + c] = round(
                        self.px[i + c] * (1 - alpha) + color[c] * alpha)

    def gradient(self, top, bottom):
        for y in range(W):
            row = bytes(mix(top, bottom, y / (W - 1))) * W
            self.px[y * W * 3:(y + 1) * W * 3] = row

    def _box(self, x0, y0, x1, y1):
        return (max(0, int(x0 * SS)), max(0, int(y0 * SS)),
                min(W - 1, int(x1 * SS) + 1), min(W - 1, int(y1 * SS) + 1))

    def _span(self, y, xa, xb, color, alpha=1.0):
        """Fill pixels xa..xb on row y (supersampled coords)."""
        xa, xb = max(0, xa), min(W - 1, xb)
        if xb < xa or not 0 <= y < W:
            return
        if alpha >= 1.0:
            i = (y * W + xa) * 3
            self.px[i:(y * W + xb + 1) * 3] = bytes(color) * (xb - xa + 1)
        else:
            for x in range(xa, xb + 1):
                self.blend(x, y, color, alpha)

    @staticmethod
    def _ellipse_span(cx, rx, ry, dy):
        """Supersampled x-span of an axis-aligned ellipse at offset dy."""
        if ry <= 0 or abs(dy) > ry:
            return None
        half = rx * math.sqrt(max(0.0, 1 - (dy / ry) ** 2))
        return int((cx - half) * SS), int((cx + half) * SS)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
        # Per row, solve the rotated-ellipse quadratic for the x-span.
        r = max(rx, ry)
        _, y0, _, y1 = self._box(cx - r, cy - r, cx + r, cy + r)
        cosr, sinr = math.cos(rot), math.sin(rot)
        a = (cosr / rx) ** 2 + (sinr / ry) ** 2
        for y in range(y0, y1 + 1):
            dy = y / SS - cy
            b = 2 * dy * (cosr * sinr / rx ** 2 - sinr * cosr / ry ** 2)
            c = (dy * sinr / rx) ** 2 + (dy * cosr / ry) ** 2 - 1.0
            disc = b * b - 4 * a * c
            if disc < 0:
                continue
            root = math.sqrt(disc)
            xa = int((cx + (-b - root) / (2 * a)) * SS)
            xb = int((cx + (-b + root) / (2 * a)) * SS)
            self._span(y, xa, xb, color, alpha)

    def ring(self, cx, cy, rx, ry, width, color, alpha=1.0,
             a0=0.0, a1=2 * math.pi):
        """Elliptical arc stroke between angles a0..a1 (radians)."""
        if a1 - a0 >= 2 * math.pi:                            # full ring: spans
            grow = 1 + width / (2 * min(rx, ry))
            shrink = max(0.0, 1 - width / (2 * min(rx, ry)))
            _, y0, _, y1 = self._box(cx, cy - ry * grow, cx, cy + ry * grow)
            for y in range(y0, y1 + 1):
                dy = y / SS - cy
                outer = self._ellipse_span(cx, rx * grow, ry * grow, dy)
                if outer is None:
                    continue
                inner = self._ellipse_span(cx, rx * shrink, ry * shrink, dy)
                if inner is None:
                    self._span(y, outer[0], outer[1], color, alpha)
                else:
                    self._span(y, outer[0], inner[0], color, alpha)
                    self._span(y, inner[1], outer[1], color, alpha)
            return
        r = max(rx, ry) + width
        x0, y0, x1, y1 = self._box(cx - r, cy - r, cx + r, cy + r)
        for y in range(y0, y1 + 1):
            dy = y / SS - cy
            for x in range(x0, x1 + 1):
                dx = x / SS - cx
                d = math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
                if abs(d - 1.0) * min(rx, ry) <= width / 2:
                    ang = math.atan2(dy / ry, dx / rx) % (2 * math.pi)
                    lo, hi = a0 % (2 * math.pi), a1 % (2 * math.pi)
                    inside = lo <= ang <= hi if lo <= hi else \
                        ang >= lo or ang <= hi
                    if inside:
                        self.blend(x, y, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, y0, x1, y1 = self._box(min(xs), min(ys), max(xs), max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            py = y / SS
            nodes = []
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay <= py < by) or (by <= py < ay):
                    nodes.append(ax + (py - ay) / (by - ay) * (bx - ax))
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                xa = max(x0, int(nodes[k] * SS))
                xb = min(x1, int(nodes[k + 1] * SS))
                self._span(y, xa, xb, color, alpha)

    def capsule(self, p, q, radius, color, alpha=1.0):
        # Per row the capsule is a union of intervals: the two end disks
        # plus the strip between them (two linear inequalities in x).
        vx, vy = q[0] - p[0], q[1] - p[1]
        length = math.hypot(vx, vy) or 1.0
        _, y0, _, y1 = self._box(0, min(p[1], q[1]) - radius,
                                 0, max(p[1], q[1]) + radius)
        for y in range(y0, y1 + 1):
            py = y / SS
            spans = []
            for ex, ey in (p, q):                             # end disks
                dy = py - ey
                if abs(dy) <= radius:
                    half = math.sqrt(radius ** 2 - dy ** 2)
                    spans.append((ex - half, ex + half))
            lo, hi = -1e18, 1e18                              # strip
            # |(x-px)*vy - (py-py0)*vx| <= radius*length
            c = p[0] * vy + (py - p[1]) * vx
            if abs(vy) > 1e-9:
                a, b = (c - radius * length) / vy, (c + radius * length) / vy
                lo, hi = max(lo, min(a, b)), min(hi, max(a, b))
            elif abs(py - p[1]) * abs(vx) > radius * length:
                lo, hi = 1.0, -1.0
            # 0 <= (x-px)*vx + (py-py0)*vy <= length^2
            d = p[0] * vx - (py - p[1]) * vy
            if abs(vx) > 1e-9:
                a, b = d / vx, (d + length ** 2) / vx
                lo, hi = max(lo, min(a, b)), min(hi, max(a, b))
            elif not 0 <= (py - p[1]) * vy <= length ** 2:
                lo, hi = 1.0, -1.0
            if lo <= hi:
                spans.append((lo, hi))
            spans.sort()
            merged = []
            for a, b in spans:
                if merged and a <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], b))
                else:
                    merged.append((a, b))
            for a, b in merged:
                self._span(y, int(a * SS), int(b * SS), color, alpha)

    def polyline(self, pts, radius, color, alpha=1.0):
        for a, b in zip(pts, pts[1:]):
            self.capsule(a, b, radius, color, alpha)

    def bezier(self, p0, p1, p2, p3, radius, color, alpha=1.0, steps=48):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            s = 1 - t
            pts.append((
                s ** 3 * p0[0] + 3 * s * s * t * p1[0] +
                3 * s * t * t * p2[0] + t ** 3 * p3[0],
                s ** 3 * p0[1] + 3 * s * s * t * p1[1] +
                3 * s * t * t * p2[1] + t ** 3 * p3[1]))
        self.polyline(pts, radius, color, alpha)
        return pts

    def rounded_rect(self, x, y, w, h, r, color, alpha=1.0):
        self.polygon([(x + r, y), (x + w - r, y), (x + w, y + r),
                      (x + w, y + h - r), (x + w - r, y + h),
                      (x + r, y + h), (x, y + h - r), (x, y + r)],
                     color, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, color, alpha)
        self.polygon([(x + r, y), (x + w - r, y),
                      (x + w - r, y + h), (x + r, y + h)], color, alpha)
        self.polygon([(x, y + r), (x + w, y + r),
                      (x + w, y + h - r), (x, y + h - r)], color, alpha)

    def downsample(self):
        out = bytearray(SIZE * SIZE * 3)
        for y in range(SIZE):
            for x in range(SIZE):
                o = (y * SIZE + x) * 3
                for c in range(3):
                    total = 0
                    for dy in range(SS):
                        base = ((y * SS + dy) * W + x * SS) * 3 + c
                        for dx in range(SS):
                            total += self.px[base + dx * 3]
                    out[o + c] = total // (SS * SS)
        return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + rgb[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# Palette: warm cafe cream, Shiba orange, teal apron, ceramic red.
CREAM = hexcol("#fff3dd")
WALL_TOP = hexcol("#f9e7c8")
WALL_BOT = hexcol("#eebd8d")
ARCH = hexcol("#bfe0d8")
ARCH_DARK = hexcol("#7fb5a8")
WOOD = hexcol("#8a5632")
WOOD_DARK = hexcol("#68401f")
WOOD_LIGHT = hexcol("#a9713f")
ORANGE = hexcol("#e08a3c")
ORANGE_DARK = hexcol("#b96524")
ORANGE_LIGHT = hexcol("#f2a95c")
FUR_CREAM = hexcol("#fff6e6")
INK = hexcol("#33241a")
PINK = hexcol("#f2a0a0")
BLUSH = hexcol("#f4a261")
TEAL = hexcol("#1f7a72")
TEAL_DARK = hexcol("#155e57")
RED = hexcol("#c8433c")
RED_DARK = hexcol("#9e2f2b")
STEEL = hexcol("#c9d2d8")
STEEL_DARK = hexcol("#8d9aa3")
STEEL_LIGHT = hexcol("#eef4f7")
COFFEE = hexcol("#6b3a1e")
COFFEE_LIGHT = hexcol("#96603a")
MILK = hexcol("#fffaf0")
GOLD = hexcol("#f6c453")
GREEN = hexcol("#5d8a4a")


def draw_background(cv):
    cv.gradient(WALL_TOP, WALL_BOT)
    # Big arched cafe window behind the barista.
    cv.ellipse(512, 470, 392, 400, ARCH_DARK)
    cv.ellipse(512, 470, 368, 376, ARCH)
    cv.ellipse(512, 300, 150, 150, hexcol("#fdeec0"), 0.85)   # morning sun
    cv.ellipse(330, 250, 110, 42, MILK, 0.55)                 # clouds
    cv.ellipse(700, 210, 130, 46, MILK, 0.5)
    cv.ellipse(660, 360, 90, 34, MILK, 0.4)
    # Distant rooftops seen through the arch.
    cv.polygon([(170, 760), (170, 620), (300, 560), (430, 620),
                (430, 760)], hexcol("#d99a6c"), 0.75)
    cv.polygon([(600, 760), (600, 640), (730, 575), (860, 640),
                (860, 760)], hexcol("#c9855a"), 0.75)
    for wx, wy in ((250, 660), (340, 660), (680, 680), (770, 680)):
        cv.rounded_rect(wx, wy, 34, 44, 6, hexcol("#fff0c4"), 0.9)
    # Window mullions.
    cv.capsule((512, 100), (512, 800), 9, ARCH_DARK)
    cv.capsule((150, 470), (874, 470), 9, ARCH_DARK)
    cv.ring(512, 470, 368, 376, 14, WOOD)
    # Hanging lamps either side.
    for lx in (128, 896):
        cv.capsule((lx, 0), (lx, 118), 5, INK)
        cv.ellipse(lx, 168, 74, 62, GOLD, 0.28)               # glow
        cv.polygon([(lx - 58, 168), (lx + 58, 168), (lx + 26, 112),
                    (lx - 26, 112)], TEAL_DARK)
        cv.ellipse(lx, 172, 30, 18, hexcol("#ffe9a8"))
    # Shelves with jars and spare cups.
    for sx, sy in ((36, 300), (828, 300)):
        cv.rounded_rect(sx, sy + 74, 160, 14, 6, WOOD)
        for i, jar in enumerate((RED, TEAL, GOLD)):
            jx = sx + 14 + i * 52
            cv.rounded_rect(jx, sy + 18, 38, 56, 9, jar)
            cv.rounded_rect(jx + 3, sy + 8, 32, 14, 6, WOOD_DARK)
            cv.ellipse(jx + 19, sy + 46, 11, 14, MILK, 0.75)
    # Bunting across the top corners.
    for side in (-1, 1):
        pts = [(512 + side * 512, 6), (512 + side * 330, 74),
               (512 + side * 150, 40)]
        cv.polyline(pts, 3, WOOD_DARK, 0.7)
        for i, flag in enumerate((RED, GOLD, TEAL, PINK)):
            fx = 512 + side * (430 - i * 92)
            fy = 34 + (i % 2) * 22
            cv.polygon([(fx - 24, fy), (fx + 24, fy), (fx, fy + 46)], flag)


def draw_counter(cv):
    # Wooden counter the cup sits on; drawn after the barista's body.
    cv.polygon([(0, 806), (1024, 806), (1024, 1024), (0, 1024)], WOOD)
    cv.polygon([(0, 782), (1024, 782), (1024, 824), (0, 824)], WOOD_LIGHT)
    cv.capsule((0, 824), (1024, 824), 5, WOOD_DARK)
    for i in range(7):                                        # plank seams
        x = 70 + i * 150
        cv.capsule((x, 838), (x - 26, 1024), 4, WOOD_DARK, 0.45)
    for gx, gy in ((180, 900), (470, 950), (880, 915), (700, 975)):
        cv.ring(gx, gy, 34, 12, 4, WOOD_DARK, 0.35)           # wood grain


def draw_tail(cv):
    # The breed's signature curl: a filled spiral ball at the left hip.
    cv.ellipse(152, 618, 72, 72, ORANGE_DARK)
    cv.ellipse(152, 618, 60, 60, ORANGE)
    cv.ellipse(160, 610, 42, 42, ORANGE_LIGHT)
    cv.ellipse(168, 602, 26, 26, FUR_CREAM)                   # cream tip
    cv.ring(152, 618, 52, 52, 7, ORANGE_DARK, 0.5,
            a0=math.pi * 0.2, a1=math.pi * 1.3)               # curl groove


def draw_body(cv):
    # Torso in a white shirt, mostly covered by the apron.
    cv.ellipse(428, 720, 215, 205, FUR_CREAM)
    cv.ellipse(428, 720, 215, 205, ORANGE, 0.0)
    cv.polygon([(252, 830), (268, 600), (340, 540), (516, 540),
                (588, 600), (604, 830)], FUR_CREAM)
    # Teal apron with a bib, straps and a pocket.
    cv.polygon([(318, 830), (330, 640), (372, 566), (484, 566),
                (526, 640), (538, 830)], TEAL)
    cv.polygon([(318, 830), (330, 640), (372, 566), (400, 566),
                (392, 830)], TEAL_DARK, 0.55)
    cv.capsule((372, 572), (336, 512), 13, TEAL_DARK)         # straps
    cv.capsule((484, 572), (520, 512), 13, TEAL_DARK)
    cv.capsule((322, 700), (534, 700), 6, TEAL_DARK, 0.8)     # waist seam
    cv.rounded_rect(386, 724, 86, 66, 12, TEAL_DARK)
    cv.rounded_rect(386, 724, 86, 20, 10, TEAL)
    cv.ellipse(429, 762, 15, 12, FUR_CREAM)                   # paw print
    for dx, dy in ((-20, -14), (-7, -20), (7, -20), (20, -14)):
        cv.ellipse(429 + dx, 762 + dy, 6, 8, FUR_CREAM)
    # Red neckerchief knotted at the throat.
    cv.polygon([(356, 520), (500, 520), (428, 612)], RED)
    cv.polygon([(356, 520), (428, 612), (398, 520)], RED_DARK, 0.6)
    cv.ellipse(428, 528, 30, 24, RED_DARK)
    cv.ellipse(428, 522, 24, 18, RED)
    # Name badge on the bib.
    cv.rounded_rect(462, 596, 62, 40, 9, GOLD)
    cv.ellipse(493, 616, 10, 8, INK)
    for dx, dy in ((-14, -9), (0, -13), (14, -9)):
        cv.ellipse(493 + dx, 616 + dy, 4, 6, INK)


def draw_head(cv):
    # Upright triangular ears first, so the skull overlaps their bases.
    for side in (-1, 1):
        cx = 428 + side * 138
        cv.polygon([(cx - 88, 300), (cx + side * 6, 104),
                    (cx + 92, 272)], ORANGE_DARK)
        cv.polygon([(cx - 72, 292), (cx + side * 4, 128),
                    (cx + 76, 264)], ORANGE)
        cv.polygon([(cx - 38, 272), (cx + side * 2, 168),
                    (cx + 44, 252)], PINK)
        cv.polygon([(cx - 20, 262), (cx + side * 2, 196),
                    (cx + 26, 246)], hexcol("#f7c8c8"))
    # Skull and cheek ruff.
    cv.ellipse(428, 382, 212, 192, ORANGE)
    cv.ellipse(428, 330, 196, 150, ORANGE_LIGHT, 0.55)
    for side in (-1, 1):                                      # cheek spikes
        for i in range(3):
            bx = 428 + side * (178 - i * 16)
            by = 420 + i * 52
            cv.polygon([(bx, by - 34), (bx + side * 58, by + 8),
                        (bx - side * 6, by + 42)], ORANGE)
    # Cream face mask: brow spots, cheeks and muzzle (classic Shiba).
    cv.ellipse(340, 322, 42, 26, FUR_CREAM, 0.95, rot=-0.25)  # eyebrow dots
    cv.ellipse(516, 322, 42, 26, FUR_CREAM, 0.95, rot=0.25)
    cv.ellipse(322, 468, 104, 92, FUR_CREAM)
    cv.ellipse(534, 468, 104, 92, FUR_CREAM)
    cv.ellipse(428, 486, 128, 92, FUR_CREAM)
    cv.ellipse(428, 540, 78, 46, FUR_CREAM)
    # A few forehead fur strokes.
    for dx in (-46, 0, 46):
        cv.capsule((428 + dx, 222), (428 + dx // 2, 262), 6,
                   ORANGE_DARK, 0.55)


def draw_face(cv):
    # Focused expression: brows pinched, eyes locked down-right on the cup.
    cv.capsule((300, 352), (382, 378), 11, INK)               # left brow
    cv.capsule((556, 352), (474, 378), 11, INK)               # right brow
    for ex in (348, 508):
        cv.ellipse(ex, 404, 34, 38, MILK)                     # eye white
        cv.ellipse(ex + 13, 416, 21, 25, INK)                 # pupil, low-right
        cv.ellipse(ex + 20, 406, 7, 9, MILK)                  # catchlight
        cv.ring(ex, 404, 34, 38, 7, INK, a0=math.pi, a1=2 * math.pi)
    # Nose, philtrum and a small determined mouth.
    cv.ellipse(428, 462, 34, 25, INK)
    cv.ellipse(416, 452, 12, 8, hexcol("#7a6a5f"))            # nose shine
    cv.capsule((428, 484), (428, 508), 6, INK)
    cv.bezier((428, 508), (404, 524), (382, 520), (372, 502),
              6, INK)                                         # mouth L
    cv.bezier((428, 508), (452, 524), (474, 520), (484, 502),
              6, INK)                                         # mouth R
    # Tongue tip poking out in concentration -- the joke of the piece.
    cv.ellipse(466, 526, 20, 26, PINK, rot=0.35)
    cv.capsule((462, 508), (472, 540), 4, hexcol("#d97b7b"))
    # Blush and whisker dots.
    cv.ellipse(292, 486, 38, 20, BLUSH, 0.55, rot=-0.2)
    cv.ellipse(564, 486, 38, 20, BLUSH, 0.55, rot=0.2)
    for dx, dy in ((-58, 492), (-40, 506), (58, 492), (40, 506)):
        cv.ellipse(428 + dx, dy, 3, 3, ORANGE_DARK, 0.7)
    # One bead of effort-sweat flying off the temple.
    cv.ellipse(648, 300, 15, 22, hexcol("#9fd4e8"), rot=0.5)
    cv.ellipse(643, 292, 5, 8, MILK, 0.9, rot=0.5)
    cv.capsule((618, 326), (640, 312), 5, hexcol("#9fd4e8"), 0.8)


def draw_arms(cv):
    # Left paw braced on the counter, steadying the saucer side.
    cv.capsule((300, 640), (238, 768), 46, ORANGE)
    cv.capsule((300, 640), (238, 768), 34, ORANGE_LIGHT)
    cv.ellipse(232, 788, 56, 34, FUR_CREAM)
    for i in range(3):                                        # toe beans
        cv.capsule((196 + i * 34, 772), (196 + i * 34, 796), 5,
                   ORANGE_DARK, 0.65)
    # Right arm reaching up to grip the pitcher handle.
    cv.capsule((548, 648), (640, 540), 48, ORANGE)
    cv.capsule((548, 648), (640, 540), 35, ORANGE_LIGHT)
    cv.ellipse(652, 528, 44, 40, FUR_CREAM)                   # gripping paw
    for i in range(3):
        cv.capsule((632 + i * 22, 502), (636 + i * 22, 534), 5,
                   ORANGE_DARK, 0.6)


def heart_points(cx, cy, scale, squash=1.0):
    pts = []
    for i in range(64):
        t = 2 * math.pi * i / 64
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t) -
             2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * scale, cy - y * scale * squash))
    return pts


def draw_pitcher(cv):
    # Stainless milk pitcher, tipped toward the cup; paw grips the handle.
    cv.ring(668, 520, 52, 66, 17, STEEL_DARK,
            a0=math.pi * 0.45, a1=math.pi * 1.55)             # handle
    cv.polygon([(668, 448), (812, 492), (788, 596), (706, 584),
                (672, 520)], STEEL)                           # body
    cv.polygon([(668, 448), (720, 462), (724, 588), (706, 584),
                (672, 520)], STEEL_LIGHT, 0.8)                # highlight
    cv.polygon([(812, 492), (788, 596), (752, 592), (770, 480)],
               STEEL_DARK, 0.55)                              # shade
    cv.polygon([(800, 486), (856, 540), (792, 566)], STEEL)   # spout
    cv.polygon([(800, 486), (856, 540), (818, 528)], STEEL_LIGHT)
    cv.ellipse(738, 466, 82, 27, STEEL_DARK, rot=0.30)        # rim
    cv.ellipse(738, 464, 70, 20, MILK, rot=0.30)              # milk surface
    cv.capsule((700, 540), (770, 562), 5, STEEL_DARK, 0.5)    # brushed lines
    cv.capsule((706, 562), (764, 580), 5, STEEL_DARK, 0.4)


def draw_stream(cv):
    # One clean, tapering stream of milk from spout to coffee surface.
    pts = cv.bezier((848, 544), (838, 612), (796, 648), (772, 694),
                    9, MILK)
    for i in range(0, len(pts) - 4, 4):
        r = 9 - 5 * i / len(pts)
        cv.capsule(pts[i], pts[i + 4], r, MILK)
    cv.ellipse(772, 696, 26, 8, MILK, 0.95)                   # splash pool
    cv.ring(772, 698, 46, 13, 5, MILK, 0.75)                  # ripples
    cv.ring(772, 698, 70, 19, 4, MILK, 0.45)
    for dx, dy, r in ((-34, -16, 6), (30, -22, 5), (52, -6, 4)):
        cv.ellipse(772 + dx, 696 + dy, r, r + 3, MILK, 0.9)  # droplets


def draw_cup(cv):
    # Saucer, then handle behind the cup body.
    cv.ellipse(770, 852, 216, 44, hexcol("#e8dcc8"))
    cv.ellipse(770, 844, 216, 44, CREAM)
    cv.ellipse(770, 844, 150, 29, hexcol("#e8dcc8"))
    cv.ring(928, 766, 54, 64, 24, RED_DARK)
    cv.ring(928, 766, 54, 64, 15, RED)
    # Ceramic cup body with a cream band and a paw motif.
    cv.polygon([(612, 698), (928, 698), (888, 828), (652, 828)], RED)
    cv.polygon([(612, 698), (700, 698), (690, 828), (652, 828)],
               hexcol("#e0655c"), 0.8)
    cv.polygon([(850, 698), (928, 698), (888, 828), (842, 828)],
               RED_DARK, 0.65)
    cv.polygon([(626, 756), (914, 756), (906, 786), (634, 786)], CREAM)
    cv.ellipse(770, 774, 14, 10, RED)
    for dx, dy in ((-20, -8), (-7, -11), (7, -11), (20, -8)):
        cv.ellipse(770 + dx, 774 + dy, 5, 6, RED)
    cv.ellipse(770, 832, 128, 20, RED_DARK)                   # foot shadow
    # Rim and coffee surface.
    cv.ellipse(770, 698, 168, 48, CREAM)
    cv.ellipse(770, 698, 152, 40, COFFEE)
    cv.ellipse(770, 694, 152, 38, COFFEE_LIGHT, 0.55)
    # Latte art: a rosetta of leaves feeding into a heart, in milk foam.
    # Tulip latte art: three nested hearts stacked toward the pour point.
    for cy, scale in ((720, 3.4), (704, 2.5), (690, 1.7)):
        cv.polygon(heart_points(770, cy, scale, squash=0.40), MILK)
        cv.polygon(heart_points(770, cy, scale * 0.68, squash=0.40),
                   COFFEE_LIGHT)
    cv.polygon(heart_points(770, 690, 0.9, squash=0.40), MILK)
    # Faint steam curls either side of the stream.
    steam = hexcol("#cfe4e2")
    for sx, flip in ((646, 1), (888, -1)):
        cv.bezier((sx, 652), (sx + 22 * flip, 624),
                  (sx - 18 * flip, 600), (sx + 4 * flip, 574),
                  5, steam, alpha=0.38)


FONT = {
    "S": ["01110", "10001", "10000", "01110", "00001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    " ": ["00000"] * 7,
}


def draw_text(cv, text, cx, cy, scale, color):
    width = len(text) * 6 * scale - scale
    x = cx - width / 2
    for ch in text:
        glyph = FONT[ch]
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    cv.ellipse(x + col * scale, cy + row * scale,
                               scale * 0.62, scale * 0.62, color)
        x += 6 * scale


def draw_sign(cv):
    cv.capsule((392, 0), (392, 30), 4, WOOD_DARK)
    cv.capsule((632, 0), (632, 30), 4, WOOD_DARK)
    cv.rounded_rect(322, 28, 380, 72, 18, WOOD_DARK)
    cv.rounded_rect(334, 38, 356, 52, 13, hexcol("#4a3421"))
    draw_text(cv, "SHIBA CAFE", 512, 50, 4.6, GOLD)


def draw_props(cv):
    # Coffee beans scattered on the counter.
    for bx, by, rot in ((120, 806, 0.6), (470, 812, 0.9),
                        (540, 800, -0.5), (70, 820, 0.2)):
        cv.ellipse(bx, by, 18, 11, COFFEE, rot=rot)
        cv.capsule((bx - 11 * math.cos(rot), by - 11 * math.sin(rot)),
                   (bx + 11 * math.cos(rot), by + 11 * math.sin(rot)),
                   3, COFFEE_LIGHT)
    # A croissant on a small plate, waiting for its latte.
    cv.ellipse(330, 822, 108, 24, CREAM)
    cv.ellipse(330, 816, 108, 24, MILK)
    for i, (dx, r) in enumerate(((-62, 26), (-32, 36), (0, 42),
                                 (32, 36), (62, 26))):
        cv.ellipse(330 + dx, 804 - (r - 26) // 2, r, r - 8,
                   hexcol("#d98e45") if i % 2 else hexcol("#eaa85c"))
    for dx in (-46, -16, 16, 46):
        cv.capsule((330 + dx, 776), (330 + dx, 818), 4,
                   hexcol("#b06a2c"), 0.7)
    # Sugar cubes by the saucer, spoon resting on it.
    for sx, sy in ((486, 788), (518, 796)):
        cv.rounded_rect(sx, sy, 30, 26, 6, MILK)
        cv.rounded_rect(sx, sy, 30, 9, 4, hexcol("#e8dcc8"))
    cv.capsule((922, 848), (984, 874), 6, STEEL_DARK)
    cv.ellipse(912, 842, 22, 13, STEEL, rot=-0.5)
    # Sparkles of pure concentration around the pour.
    for sx, sy, r in ((612, 420, 20), (928, 452, 24), (884, 600, 16),
                      (566, 300, 15)):
        cv.polygon([(sx, sy - r), (sx + r // 4, sy - r // 4),
                    (sx + r, sy), (sx + r // 4, sy + r // 4),
                    (sx, sy + r), (sx - r // 4, sy + r // 4),
                    (sx - r, sy), (sx - r // 4, sy - r // 4)], GOLD)


def render():
    cv = Canvas()
    draw_background(cv)
    draw_sign(cv)
    draw_body(cv)
    draw_tail(cv)
    draw_head(cv)
    draw_face(cv)
    draw_counter(cv)
    draw_arms(cv)
    draw_pitcher(cv)
    # Re-draw the gripping paw over the pitcher handle.
    cv.ellipse(652, 528, 42, 38, FUR_CREAM)
    for i in range(3):
        cv.capsule((632 + i * 22, 504), (636 + i * 22, 534), 5,
                   ORANGE_DARK, 0.6)
    draw_cup(cv)
    draw_stream(cv)
    draw_props(cv)
    return cv.downsample()


def main():
    rgb = render()
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, rgb)
    print(f"wrote {path}: {SIZE}x{SIZE} PNG, {size} bytes")


if __name__ == "__main__":
    main()
