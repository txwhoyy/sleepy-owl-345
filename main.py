#!/usr/bin/env python3
"""One Eye Open, One Crooked Heart: The Sleepy Owl's First Latte.

Pure-stdlib storybook renderer (zlib + struct PNG), 2x supersampled.
A small drowsy owl barista in a teal cafe apron pours steamed milk from
a steel pitcher into a big ceramic mug; the latte art comes out as one
clearly crooked, lopsided heart -- one huge lobe, one tiny lobe, tip
bent sideways and drooping.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS


def C(hexstr, a=255):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


# warm storybook palette
CREAM = C("#f7e8c8")
CREAM_D = C("#eed9ae")
WALL = C("#f3dfba")
WOOD = C("#a9744a")
WOOD_D = C("#8a5a36")
WOOD_L = C("#c08a58")
INK = C("#4a3220")
OWL = C("#9a6b45")
OWL_D = C("#7c5233")
OWL_L = C("#b98a5c")
BELLY = C("#f2e2c4")
FACE = C("#f7ecd2")
TEAL = C("#2e7f7a")
TEAL_D = C("#22635f")
TEAL_L = C("#4a9a94")
STEEL = C("#c9d2d6")
STEEL_D = C("#93a5ad")
STEEL_L = C("#eef3f4")
MUG = C("#d95f4b")
MUG_D = C("#b84a38")
MUG_L = C("#ef8268")
COFFEE = C("#5a3822")
COFFEE_L = C("#77502f")
FOAM = C("#f6e7c9")
MILK = C("#fffaf0")
BLUSH = C("#f0a08e", 190)
BEAK = C("#e89a3c")
GOLD = C("#f2c14e")
LEAF = C("#6f9e5f")


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def blend(self, x, y, col):
        if 0 <= x < CW and 0 <= y < CH:
            r, g, b, a = col
            i = (y * CW + x) * 3
            if a >= 255:
                self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b
            elif a > 0:
                t = a / 255.0
                self.px[i] = int(self.px[i] * (1 - t) + r * t)
                self.px[i + 1] = int(self.px[i + 1] * (1 - t) + g * t)
                self.px[i + 2] = int(self.px[i + 2] * (1 - t) + b * t)

    def bbox(self, x0, y0, x1, y1):
        return (max(0, int(x0 * SS)), max(0, int(y0 * SS)),
                min(CW - 1, int(x1 * SS) + 1), min(CH - 1, int(y1 * SS) + 1))

    def rect(self, x0, y0, x1, y1, col):
        ax, ay, bx, by = self.bbox(x0, y0, x1, y1)
        for y in range(ay, by + 1):
            for x in range(ax, bx + 1):
                self.blend(x, y, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        r = max(rx, ry)
        ax, ay, bx, by = self.bbox(cx - r, cy - r, cx + r, cy + r)
        ca, sa = math.cos(rot), math.sin(rot)
        for y in range(ay, by + 1):
            fy = y / SS - cy
            for x in range(ax, bx + 1):
                fx = x / SS - cx
                u = fx * ca + fy * sa
                v = -fx * sa + fy * ca
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                    self.blend(x, y, col)

    def ring(self, cx, cy, rx, ry, width, col, rot=0.0, a0=None, a1=None):
        r = max(rx, ry) + width
        ax, ay, bx, by = self.bbox(cx - r, cy - r, cx + r, cy + r)
        ca, sa = math.cos(rot), math.sin(rot)
        for y in range(ay, by + 1):
            fy = y / SS - cy
            for x in range(ax, bx + 1):
                fx = x / SS - cx
                u = fx * ca + fy * sa
                v = -fx * sa + fy * ca
                d = math.sqrt((u / rx) ** 2 + (v / ry) ** 2)
                if abs(d - 1.0) * min(rx, ry) <= width / 2:
                    if a0 is not None:
                        ang = math.degrees(math.atan2(v / ry, u / rx)) % 360
                        lo, hi = a0 % 360, a1 % 360
                        inside = lo <= ang <= hi if lo <= hi else (ang >= lo or ang <= hi)
                        if not inside:
                            continue
                    self.blend(x, y, col)

    def rrect(self, x0, y0, x1, y1, rad, col):
        ax, ay, bx, by = self.bbox(x0, y0, x1, y1)
        for y in range(ay, by + 1):
            fy = y / SS
            for x in range(ax, bx + 1):
                fx = x / SS
                qx = max(x0 + rad - fx, 0, fx - (x1 - rad))
                qy = max(y0 + rad - fy, 0, fy - (y1 - rad))
                if qx * qx + qy * qy <= rad * rad and x0 <= fx <= x1 and y0 <= fy <= y1:
                    self.blend(x, y, col)

    def poly(self, pts, col):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ax, ay, bx, by = self.bbox(min(xs), min(ys), max(xs), max(ys))
        n = len(pts)
        for y in range(ay, by + 1):
            fy = y / SS
            nodes = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= fy < y2) or (y2 <= fy < y1):
                    nodes.append(x1 + (fy - y1) / (y2 - y1) * (x2 - x1))
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                sx = max(ax, int(nodes[k] * SS))
                ex = min(bx, int(nodes[k + 1] * SS))
                for x in range(sx, ex + 1):
                    self.blend(x, y, col)

    def line(self, x1, y1, x2, y2, width, col):
        pad = width
        ax, ay, bx, by = self.bbox(min(x1, x2) - pad, min(y1, y2) - pad,
                                   max(x1, x2) + pad, max(y1, y2) + pad)
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy or 1.0
        hw = width / 2
        for y in range(ay, by + 1):
            fy = y / SS
            for x in range(ax, bx + 1):
                fx = x / SS
                t = max(0.0, min(1.0, ((fx - x1) * dx + (fy - y1) * dy) / L2))
                ddx = fx - (x1 + t * dx)
                ddy = fy - (y1 + t * dy)
                if ddx * ddx + ddy * ddy <= hw * hw:
                    self.blend(x, y, col)

    def path(self, pts, width, col):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width, col)

    def bezier(self, p0, p1, p2, p3, width, col, steps=60):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            mt = 1 - t
            x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
            y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        self.path(pts, width, col)
        return pts


def heart_points(cx, cy, scale, squash, crooked=True):
    """Latte heart: deliberately lopsided -- huge left lobe, tiny right
    lobe, tip bent sideways. Squashed vertically for mug perspective."""
    pts = []
    for i in range(140):
        t = i / 140 * 2 * math.pi
        # classic heart curve
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        if crooked:
            if x < 0:
                x *= 1.45          # one lobe way too big
                y = y * 1.12 + 1.5
            else:
                x *= 0.44          # the other lobe barely there
                y = y * 0.66 - 3.5  # and drooping lower
            # bend the whole thing: tip slides sideways
            x += (6 - y) * 0.28
        pts.append((cx + x * scale, cy - y * scale * squash))
    return pts


def draw():
    cv = Canvas()

    # ---------- background: warm cafe wall, morning gradient ----------
    for row in range(H):
        t = row / H
        col = (int(250 - 22 * t), int(233 - 30 * t), int(196 - 34 * t), 255)
        cv.rect(0, row, W, row + 1, col)

    # arched morning window, left
    cv.rrect(56, 84, 330, 470, 120, C("#8a5a36"))
    cv.rrect(72, 100, 314, 454, 104, C("#ffe9b8"))
    cv.ellipse(150, 210, 52, 52, C("#ffd76e"))          # sun
    cv.ellipse(150, 210, 78, 78, C("#ffd76e", 70))
    cv.ellipse(238, 300, 66, 30, C("#fff6da", 200))     # soft hills/clouds
    cv.ellipse(168, 392, 88, 36, C("#f7d98f", 220))
    cv.line(193, 104, 193, 450, 10, C("#8a5a36"))       # mullions
    cv.line(76, 282, 310, 282, 10, C("#8a5a36"))
    # light rays spilling in
    cv.poly([(330, 150), (760, 430), (700, 560), (330, 330)], C("#ffedb5", 60))
    cv.poly([(330, 330), (620, 640), (520, 720), (330, 460)], C("#ffedb5", 45))

    # chalkboard menu, top right (heart doodle, no fussy text)
    cv.rrect(716, 78, 968, 268, 16, C("#8a5a36"))
    cv.rrect(732, 94, 952, 252, 10, C("#3d4a44"))
    cv.poly(heart_points(792, 168, 2.1, 1.0, crooked=False), C("#f7ecd2", 230))
    for i, wlen in enumerate((96, 70, 84)):
        cv.line(852, 128 + i * 34, 852 + wlen, 128 + i * 34, 7, C("#f7ecd2", 170))
    cv.line(756, 224, 852, 224, 7, C("#f7ecd2", 140))

    # hanging lamp
    cv.line(560, 0, 560, 92, 6, INK)
    cv.poly([(500, 150), (620, 150), (584, 92), (536, 92)], TEAL_D)
    cv.ellipse(560, 158, 26, 18, GOLD)
    cv.ellipse(560, 180, 90, 46, C("#ffd76e", 55))

    # shelf with cups, mid right (kept quiet)
    cv.rect(700, 356, 972, 372, WOOD_D)
    for cx, col in ((748, MUG), (812, TEAL), (876, GOLD)):
        cv.rrect(cx - 24, 318, cx + 24, 356, 8, col)
        cv.ring(cx + 30, 336, 12, 12, 6, col, a0=-80, a1=80)
    cv.rrect(922, 306, 956, 356, 6, C("#b84a38"))       # plant pot
    for ang in (-0.7, -0.25, 0.25, 0.7):
        cv.ellipse(939 + 26 * math.sin(ang), 288 - 14 * math.cos(ang), 11, 24, LEAF, rot=ang)

    # ---------- counter ----------
    cv.rect(0, 764, W, 800, WOOD_L)
    cv.rect(0, 800, W, H, WOOD)
    for x in range(0, W, 146):
        cv.line(x, 802, x - 30, H, 5, C("#8a5a36", 160))
    cv.line(0, 800, W, 800, 6, WOOD_D)
    for px0 in (70, 330, 590):                                   # counter panels
        cv.rrect(px0, 836, px0 + 210, 972, 14, C("#96653d"))
        cv.rrect(px0 + 14, 850, px0 + 196, 958, 10, C("#a9744a"))
    cv.ellipse(512, 1010, 560, 60, C("#8a5a36", 70))

    # soft shadows on counter
    cv.ellipse(352, 792, 210, 30, C("#6e4525", 110))
    cv.ellipse(790, 952, 230, 34, C("#6e4525", 120))

    # ---------- OWL (left-centre, standing on the counter) ----------
    ox, oy = 352, 520
    # ear tufts, ruffled / sleepy-messy
    cv.poly([(ox - 150, oy - 150), (ox - 196, oy - 262), (ox - 96, oy - 196),
             (ox - 128, oy - 268), (ox - 52, oy - 188)], OWL_D)
    cv.poly([(ox + 150, oy - 150), (ox + 200, oy - 248), (ox + 100, oy - 192),
             (ox + 140, oy - 258), (ox + 56, oy - 186)], OWL_D)
    # body with ink-ish outline (slightly bigger dark copy behind)
    cv.ellipse(ox, oy, 196, 238, INK)
    cv.ellipse(ox, oy, 188, 230, OWL)
    # ruffled feather scallops on the sides
    for i in range(5):
        yy = oy - 60 + i * 58
        cv.ring(ox - 152, yy, 30, 24, 7, OWL_D, a0=110, a1=280)
        cv.ring(ox + 152, yy, 30, 24, 7, OWL_D, a0=-100, a1=70)
    # belly
    cv.ellipse(ox, oy + 96, 128, 138, BELLY)
    for i in range(3):
        for j in range(3):
            cv.ring(ox - 56 + j * 56, oy + 52 + i * 52, 22, 15, 5,
                    C("#dec49a"), a0=15, a1=165)

    # face disc (two overlapping lobes, classic owl heart-face)
    cv.ellipse(ox - 66, oy - 108, 88, 96, FACE)
    cv.ellipse(ox + 66, oy - 108, 88, 96, FACE)
    cv.ellipse(ox, oy - 52, 96, 84, FACE)
    # messy brow feathers sticking up
    for dx, tilt in ((-70, -18), (-34, -6), (6, 8), (44, 20)):
        cv.line(ox + dx, oy - 196, ox + dx + tilt, oy - 238, 9, OWL_D)
        cv.line(ox + dx + tilt, oy - 238, ox + dx + tilt + 12, oy - 222, 7, OWL_D)

    # LEFT eye: half-closed, drowsy, long lashes
    ex, ey = ox - 70, oy - 118
    cv.ellipse(ex, ey, 46, 50, C("#ffffff"))
    cv.ellipse(ex + 8, ey + 22, 24, 25, C("#3a2a1a"))   # pupil peeking low
    cv.ellipse(ex + 16, ey + 15, 8, 8, C("#ffffff"))
    # heavy lid: a soft cap whose curved lower edge cuts across the eye
    cv.ellipse(ex, ey - 44, 52, 44, C("#d9b98c"))
    cv.ring(ex, ey - 44, 52, 44, 8, INK, a0=18, a1=162)  # drooping lid line
    for k, dx in enumerate((-38, -16, 8)):               # sleepy lashes
        cv.line(ex + dx, ey + 2 - abs(dx) * 0.18,
                ex + dx - 8 + k * 3, ey + 20 - abs(dx) * 0.18, 6, INK)

    # RIGHT eye: wide open, earnest, locked onto the mug (down-right)
    ex2, ey2 = ox + 72, oy - 118
    cv.ellipse(ex2, ey2, 48, 54, C("#ffffff"))
    cv.ring(ex2, ey2, 48, 54, 6, C("#c8a878"))
    cv.ellipse(ex2 + 17, ey2 + 19, 26, 29, C("#3a2a1a"))
    cv.ellipse(ex2 + 26, ey2 + 9, 9, 9, C("#ffffff"))
    cv.ellipse(ex2 + 8, ey2 + 30, 5, 5, C("#ffffff", 200))
    cv.ring(ex2, ey2 - 6, 50, 52, 8, OWL_D, a0=195, a1=335)  # raised brow arc

    # tiny concentrating beak (small open 'o' of effort)
    cv.poly([(ox - 20, oy - 62), (ox + 20, oy - 62), (ox, oy - 30)], BEAK)
    cv.ellipse(ox, oy - 48, 8, 7, C("#8a5a1e"))
    # blush
    cv.ellipse(ox - 128, oy - 52, 34, 20, BLUSH)
    cv.ellipse(ox + 130, oy - 52, 34, 20, BLUSH)

    # sleepy Z's drifting up-left
    def draw_z(cx, cy, s, col, wdt):
        cv.path([(cx - s, cy - s), (cx + s, cy - s), (cx - s, cy + s),
                 (cx + s, cy + s)], wdt, col)
    draw_z(ox - 196, oy - 232, 20, C("#5f7a94", 235), 9)
    draw_z(ox - 238, oy - 288, 14, C("#5f7a94", 180), 7)
    draw_z(ox - 268, oy - 326, 9, C("#5f7a94", 130), 6)

    # ---------- apron ----------
    cv.poly([(ox - 118, oy + 6), (ox + 118, oy + 6), (ox + 142, oy + 222),
             (ox - 142, oy + 222)], INK)
    cv.poly([(ox - 110, oy + 12), (ox + 110, oy + 12), (ox + 133, oy + 214),
             (ox - 133, oy + 214)], TEAL)
    cv.line(ox - 84, oy + 12, ox - 96, oy - 44, 16, TEAL_D)   # straps
    cv.line(ox + 84, oy + 12, ox + 96, oy - 44, 16, TEAL_D)
    cv.rect(ox - 110, oy + 12, ox + 110, oy + 34, TEAL_D)     # waistband
    cv.rrect(ox - 58, oy + 128, ox + 58, oy + 196, 12, TEAL_D)  # pocket
    cv.rrect(ox - 48, oy + 138, ox + 48, oy + 188, 9, TEAL_L)
    cv.poly(heart_points(ox + 78, oy + 74, 1.5, 1.0, crooked=False), GOLD)  # heart pin
    cv.line(ox - 100, oy + 214, ox + 100, oy + 214, 6, TEAL_D)
    # stitched hem + side tie bows so the apron reads as cloth, not a box
    for sx in range(-96, 100, 24):
        cv.line(ox + sx, oy + 200, ox + sx + 12, oy + 200, 5, C("#f7ecd2", 190))
    for side in (-1, 1):
        bx = ox + side * 128
        cv.ellipse(bx + side * 16, oy + 44, 22, 13, TEAL_L, rot=side * 0.6)
        cv.ellipse(bx + side * 16, oy + 72, 20, 12, TEAL_D, rot=-side * 0.6)
        cv.ellipse(bx, oy + 58, 11, 11, TEAL_D)

    # feet gripping the counter edge
    for fx in (ox - 78, ox + 78):
        for toe in (-22, 0, 22):
            cv.line(fx + toe * 0.5, oy + 232, fx + toe, oy + 262, 13, BEAK)

    # left wing hanging sleepily
    cv.ellipse(ox - 178, oy + 84, 52, 118, INK, rot=0.28)
    cv.ellipse(ox - 176, oy + 82, 46, 112, OWL_D, rot=0.28)
    for i in range(3):
        cv.ring(ox - 186 + i * 8, oy + 40 + i * 52, 30, 20, 6, OWL, rot=0.28,
                a0=100, a1=300)

    # ---------- pitcher + pouring wing ----------
    # right wing reaching out, holding the pitcher
    cv.bezier((ox + 150, oy + 40), (ox + 250, oy + 6), (560, 500), (596, 512),
              74, INK)
    cv.bezier((ox + 150, oy + 40), (ox + 250, oy + 6), (560, 500), (596, 512),
              62, OWL_D)
    for i in range(3):
        cv.ring(520 + i * 26, 512 - i * 4, 20, 14, 5, OWL, a0=20, a1=200)

    # steel pitcher, tilted hard toward the mug
    px, py = 626, 486
    # body sheared so the whole pitcher visibly tips toward the mug
    cv.poly([(px - 66, py - 78), (px + 58, py - 34), (px + 30, py + 80),
             (px - 52, py + 74)], INK)
    cv.poly([(px - 60, py - 72), (px + 52, py - 30), (px + 24, py + 74),
             (px - 46, py + 68)], STEEL)
    cv.poly([(px - 60, py - 72), (px - 16, py - 58), (px - 22, py + 70),
             (px - 46, py + 68)], STEEL_L)                       # highlight
    cv.poly([(px + 24, py - 38), (px + 52, py - 30), (px + 24, py + 74),
             (px + 2, py + 72)], STEEL_D)                        # shade
    cv.ellipse(px - 4, py - 54, 58, 17, STEEL_D, rot=0.38)       # rim
    cv.ellipse(px - 2, py - 55, 50, 13, MILK, rot=0.38)          # milk surface
    cv.poly([(px + 40, py - 44), (px + 104, py - 18), (px + 44, py - 4)],
            STEEL)                                               # long spout
    cv.poly([(px + 40, py - 44), (px + 104, py - 18), (px + 58, py - 20)],
            STEEL_L)
    cv.ring(px - 66, py + 4, 30, 44, 13, STEEL_D, a0=80, a1=285)  # handle
    # wing-tip feathers gripping the handle
    for i in range(3):
        cv.ellipse(px - 82 + i * 6, py - 18 + i * 24, 17, 12, OWL_D, rot=-0.5)

    # ---------- THE MUG (big, foreground right) ----------
    mx, my = 776, 806           # mug centre
    # saucer
    cv.ellipse(mx, 946, 218, 40, INK)
    cv.ellipse(mx, 942, 210, 37, C("#f2e2c4"))
    cv.ellipse(mx, 940, 150, 25, C("#e2cda2"))
    # handle (behind body edge, right side)
    cv.ring(mx + 168, my + 26, 56, 82, 34, INK, a0=-95, a1=95)
    cv.ring(mx + 168, my + 26, 56, 82, 24, MUG, a0=-95, a1=95)
    # body: tapered ceramic
    cv.poly([(mx - 186, my - 118), (mx + 186, my - 118), (mx + 156, my + 128),
             (mx - 156, my + 128)], INK)
    cv.poly([(mx - 178, my - 112), (mx + 178, my - 112), (mx + 148, my + 120),
             (mx - 148, my + 120)], MUG)
    cv.poly([(mx - 178, my - 112), (mx - 96, my - 112), (mx - 104, my + 120),
             (mx - 148, my + 120)], MUG_L)                       # light side
    cv.poly([(mx + 118, my - 112), (mx + 178, my - 112), (mx + 148, my + 120),
             (mx + 96, my + 120)], MUG_D)                        # shade side
    cv.ellipse(mx, my + 120, 148, 26, MUG_D)                     # base curve
    # painted band + dots on the mug
    cv.rect(mx - 162, my + 58, mx + 162, my + 70, C("#f7ecd2", 200))
    for i in range(7):
        cv.ellipse(mx - 126 + i * 42, my + 92, 8, 8, C("#f7ecd2", 220))

    # coffee surface (tilted ellipse so the heart reads)
    cv.ellipse(mx, my - 112, 186, 68, INK)
    cv.ellipse(mx, my - 114, 178, 63, C("#f7ecd2"))              # ceramic rim
    cv.ellipse(mx, my - 114, 164, 56, COFFEE)
    cv.ellipse(mx - 46, my - 130, 92, 28, COFFEE_L)              # sheen

    # THE CROOKED HEART -- the gag. Huge lobe, tiny lobe, bent tip.
    # Big and tall enough to read as a (failed) heart at thumbnail size.
    cv.poly(heart_points(mx + 16, my - 106, 5.6, 0.42, crooked=True),
            C("#3d2413"))                                        # foam shadow
    cv.poly(heart_points(mx + 12, my - 110, 5.6, 0.42, crooked=True), FOAM)
    cv.poly(heart_points(mx - 52, my - 128, 1.7, 0.42, crooked=False),
            C("#fff6e0", 170))                                   # foam highlight
    # a stray foam drip escaping toward the rim
    cv.bezier((mx + 66, my - 96), (mx + 104, my - 88), (mx + 128, my - 96),
              (mx + 146, my - 104), 9, FOAM)
    cv.ellipse(mx + 150, my - 105, 10, 6, FOAM)

    # milk stream: one earnest white arc, spout -> heart
    cv.bezier((px + 100, py - 16), (756, 522), (742, 600), (mx - 22, my - 128),
              15, C("#e8dcc2"))
    cv.bezier((px + 100, py - 16), (756, 522), (742, 600), (mx - 22, my - 128),
              10, MILK)
    cv.ellipse(mx - 22, my - 126, 17, 7, MILK)                   # splash
    for dx, dy in ((-38, -140), (-4, -146), (14, -136)):
        cv.ellipse(mx + dx, my + dy, 5, 7, MILK)

    # steam curls
    cv.bezier((mx - 138, my - 168), (mx - 166, my - 214), (mx - 112, my - 246),
              (mx - 136, my - 292), 10, C("#ffffff", 110))
    cv.bezier((mx + 96, my - 172), (mx + 128, my - 224), (mx + 66, my - 258),
              (mx + 94, my - 310), 11, C("#ffffff", 130))

    # scattered coffee beans on the counter
    for bx, by, ang in ((556, 884, 0.6), (606, 928, -0.4), (540, 952, 1.1),
                        (986, 884, 0.3), (150, 916, -0.8), (216, 958, 0.5)):
        cv.ellipse(bx, by, 17, 12, C("#4a2e1a"), rot=ang)
        cv.line(bx - 12 * math.cos(ang), by - 12 * math.sin(ang),
                bx + 12 * math.cos(ang), by + 12 * math.sin(ang), 4,
                C("#2e1c0e"))

    # small spoon resting by the saucer
    cv.line(560, 972, 648, 946, 9, STEEL_D)
    cv.ellipse(664, 942, 24, 13, STEEL, rot=-0.28)

    # warm vignette corners
    for cx, cy in ((0, 0), (W, 0), (0, H), (W, H)):
        cv.ellipse(cx, cy, 300, 300, C("#b87a3e", 26))

    return cv


def encode_png(cv):
    # box downsample 2x -> 1024x1024
    raw = bytearray()
    px = cv.px
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            for ch in range(3):
                raw.append((px[i0 + ch] + px[i0 + 3 + ch]
                            + px[i1 + ch] + px[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    png = encode_png(draw())
    written = []
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as f:
            f.write(png)
        written.append("/output/entry.png")
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(png)
        written.append("entry.png")
    # local preview copy (does not affect the judged output)
    try:
        with open("/tmp/sleepy-owl-preview.png", "wb") as f:
            f.write(png)
    except OSError:
        pass
    print(f"wrote {written} {len(png)} bytes {W}x{H}")


if __name__ == "__main__":
    main()
