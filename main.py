#!/usr/bin/env python3
"""One picture: a penguin on the night shift at a tiny lighthouse.

Stdlib-only, deterministic. Drawn at 2x and box-downsampled to 1024x1024,
encoded as PNG with struct+zlib. No text anywhere in the picture.
"""
import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
CW, CH = W * S, H * S
px = [bytearray(CW * 3) for _ in range(CH)]

INK = (16, 32, 54)         # outline navy


def _span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    row = px[y]
    if alpha >= 255:
        row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
    else:
        r, g, b = color
        ia = 255 - alpha
        for x in range(x0, x1 + 1):
            i = x * 3
            row[i] = (r * alpha + row[i] * ia) // 255
            row[i + 1] = (g * alpha + row[i + 1] * ia) // 255
            row[i + 2] = (b * alpha + row[i + 2] * ia) // 255


def poly(pts, color, alpha=255):
    """Scanline polygon fill. pts in 1024-space."""
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = max(0, int(min(ys))), min(CH - 1, int(max(ys)))
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            ax, ay = p[i]; bx, by = p[(i + 1) % n]
            if (ay <= yc < by) or (by <= yc < ay):
                xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    y0, y1 = max(0, int(cy - ry)), min(CH - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, cx - dx, cx + dx, color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def capsule(a, b, r, color, alpha=255):
    ax, ay = a; bx, by = b
    ang = math.atan2(by - ay, bx - ax)
    pts = []
    for i in range(9):                      # cap around b
        t = ang - math.pi / 2 + i * math.pi / 8
        pts.append((bx + r * math.cos(t), by + r * math.sin(t)))
    for i in range(9):                      # cap around a
        t = ang + math.pi / 2 + i * math.pi / 8
        pts.append((ax + r * math.cos(t), ay + r * math.sin(t)))
    poly(pts, color, alpha)


def stroke(pts, width, color, alpha=255, closed=False):
    seq = list(pts) + ([pts[0]] if closed else [])
    for i in range(len(seq) - 1):
        capsule(seq[i], seq[i + 1], width / 2, color, alpha)
    for q in seq:
        circle(q[0], q[1], width / 2, color, alpha)


def arc_pts(cx, cy, rx, ry, a0, a1, n=28):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def bez(p0, p1, p2, p3, n=26):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def rrect(x, y, w, h, r, color, alpha=255):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -math.pi / 2), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, math.pi / 2), (x + r, y + r, math.pi)):
        pts += arc_pts(cx, cy, r, r, a0, a0 + math.pi / 2, 8)
    poly(pts, color, alpha)


def outlined_poly(pts, color, width=6, alpha=255):
    poly(pts, color, alpha)
    stroke(pts, width, INK, closed=True)


def outlined_ellipse(cx, cy, rx, ry, color, width=6):
    ellipse(cx, cy, rx + width / 2, ry + width / 2, INK)
    ellipse(cx, cy, rx, ry, color)


def sparkle(cx, cy, r, color=(255, 236, 170)):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], color)


def heart(cx, cy, s, color):
    pts = (bez((cx, cy + s * 0.9), (cx - s * 1.5, cy - s * 0.1),
               (cx - s * 0.75, cy - s * 1.25), (cx, cy - s * 0.35)) +
           bez((cx, cy - s * 0.35), (cx + s * 0.75, cy - s * 1.25),
               (cx + s * 1.5, cy - s * 0.1), (cx, cy + s * 0.9)))
    poly(pts, color)


# ---------------------------------------------------------------- sky & sea
def sky_and_sea():
    top, mid, hor = (9, 24, 54), (18, 52, 92), (30, 88, 118)
    for y in range(712):
        t = y / 712
        c = tuple(int((top[i] + (mid[i] - top[i]) * t * 2) if t < 0.5
                      else (mid[i] + (hor[i] - mid[i]) * (t - 0.5) * 2))
                  for i in range(3))
        _span(y * S, 0, CW - 1, c)
        _span(y * S + 1, 0, CW - 1, c)
    stop, sbot = (22, 76, 106), (8, 38, 66)
    for y in range(712, H):
        t = (y - 712) / (H - 712)
        c = tuple(int(stop[i] + (sbot[i] - stop[i]) * t) for i in range(3))
        _span(y * S, 0, CW - 1, c)
        _span(y * S + 1, 0, CW - 1, c)

    rng = random.Random(20261227)
    for _ in range(170):                                   # stars
        x, y = rng.uniform(8, 1016), rng.uniform(8, 640)
        r = rng.choice((1.6, 2.0, 2.6, 3.4))
        a = rng.randint(90, 235)
        circle(x, y, r, (255, 244, 205), a)
        if r > 3:
            sparkle(x, y, 9, (255, 244, 205))

    # crescent moon, top left
    outer = arc_pts(150, 138, 60, 60, math.radians(55), math.radians(305), 40)
    inner = arc_pts(182, 122, 50, 50, math.radians(300), math.radians(60), 40)
    poly(outer + inner, (250, 232, 178))
    circle(122, 108, 7, (232, 205, 150), 160)
    circle(112, 160, 5, (232, 205, 150), 140)

    # sleepy clouds
    for cx, cy, s in ((330, 120, 1.0), (760, 92, 1.25), (930, 210, 0.8), (90, 330, 0.7)):
        for dx, dy, rx, ry in ((-70, 8, 62, 24), (0, -12, 78, 32), (72, 8, 60, 23)):
            ellipse(cx + dx * s, cy + dy * s, rx * s, ry * s, (34, 58, 96), 215)
        ellipse(cx, cy + 16 * s, 105 * s, 15 * s, (52, 82, 122), 150)

    # distant headlands
    poly([(0, 712), (0, 648), (90, 622), (190, 656), (250, 712)], (16, 44, 74))
    poly([(1024, 712), (1024, 664), (950, 640), (880, 676), (840, 712)], (16, 44, 74))


def waves_and_reflections():
    rng = random.Random(99)
    for i in range(46):                                    # sea wavelets
        y = rng.uniform(730, 1006)
        x = rng.uniform(10, 960)
        ln = rng.uniform(26, 74) * (0.6 + (y - 730) / 420)
        pts = [(x + ln * t / 6, y + 4.5 * math.sin(t * 1.7 + i)) for t in range(7)]
        stroke(pts, 3.6, (120, 190, 216), rng.randint(70, 150))
    for i in range(26):                                    # lamp reflection
        y = 742 + i * 10.5
        wdt = 26 + i * 3.4 + rng.uniform(-8, 8)
        x = 566 + rng.uniform(-16, 16)
        stroke([(x - wdt / 2, y), (x + wdt / 2, y)], 5,
               (255, 196, 96), max(28, 150 - i * 5))
    for i in range(12):                                    # moon reflection
        y = 736 + i * 15
        x = 150 + rng.uniform(-12, 12)
        wdt = 18 + i * 2.6
        stroke([(x - wdt / 2, y), (x + wdt / 2, y)], 4,
               (240, 224, 170), max(24, 105 - i * 8))


def beams():
    lamp = (566, 302)
    poly([lamp, (1024, 500), (1024, 806)], (255, 205, 105), 46)
    poly([lamp, (1024, 566), (1024, 762)], (255, 219, 135), 58)
    poly([lamp, (0, 176), (0, 392)], (255, 205, 105), 30)
    for i in range(14):                                    # feathered glow
        t = i / 13
        ellipse(566, 302, 170 - 96 * t, 134 - 74 * t, (255, 212, 118), 7)


# ------------------------------------------------------------------- island
def island():
    rock = [(196, 852), (238, 792), (330, 762), (470, 748), (620, 752),
            (712, 788), (748, 846), (700, 892), (560, 908), (380, 906), (250, 890)]
    outlined_poly(rock, (52, 72, 94), 7)
    poly([(238, 792), (330, 762), (420, 756), (400, 830), (300, 856), (252, 838)],
         (70, 94, 118))
    poly([(470, 748), (620, 752), (660, 812), (560, 852), (470, 830)], (62, 84, 108))
    poly([(560, 852), (700, 892), (560, 908), (470, 880)], (40, 58, 80))
    for a, b in (((330, 800), (392, 846)), ((520, 790), (486, 842)),
                 ((640, 800), (600, 856)), ((280, 852), (348, 876))):
        stroke([a, b], 5, (34, 50, 72))
    rng = random.Random(5)
    for _ in range(60):                                    # rock speckle
        x, y = rng.uniform(240, 710), rng.uniform(772, 888)
        circle(x, y, rng.uniform(2, 4.5), (96, 122, 146), 130)
    # foam collar
    for cx, cy, rx in ((300, 896, 120), (520, 912, 150), (700, 884, 90)):
        stroke(arc_pts(cx, cy, rx, 20, math.radians(8), math.radians(172), 30),
               7, (205, 238, 248), 190)
    # grass tufts on the rock
    for gx, gy in ((262, 786), (672, 782), (706, 820)):
        for d in (-14, -5, 4, 13):
            stroke([(gx, gy), (gx + d, gy - 26 - abs(d))], 5, (64, 140, 108))


# --------------------------------------------------------------- lighthouse
def lighthouse():
    cx = 566
    # tower: tapered, striped bands following the taper
    top_y, bot_y = 392, 768
    def half(y):
        t = (y - top_y) / (bot_y - top_y)
        return 40 + t * 26
    bands = [(392, 462, (250, 240, 220)), (462, 540, (214, 74, 66)),
             (540, 618, (250, 240, 220)), (618, 694, (214, 74, 66)),
             (694, 768, (250, 240, 220))]
    for y0, y1, c in bands:
        poly([(cx - half(y0), y0), (cx + half(y0), y0),
              (cx + half(y1), y1), (cx - half(y1), y1)], c)
    # shaded right side
    poly([(cx + 12, top_y), (cx + half(top_y), top_y),
          (cx + half(bot_y), bot_y), (cx + 20, bot_y)], (30, 40, 80), 52)
    stroke([(cx - half(top_y), top_y), (cx - half(bot_y), bot_y)], 7, INK)
    stroke([(cx + half(top_y), top_y), (cx + half(bot_y), bot_y)], 7, INK)
    stroke([(cx - half(bot_y), bot_y), (cx + half(bot_y), bot_y)], 7, INK)

    # round window, warm
    outlined_ellipse(cx, 502, 21, 25, (255, 199, 92), 6)
    stroke([(cx - 20, 502), (cx + 20, 502)], 5, INK)
    stroke([(cx, 478), (cx, 526)], 5, INK)
    # small square window
    rrect(cx - 16, 648, 32, 38, 7, (255, 199, 92))
    stroke([(cx - 16, 648), (cx + 16, 648), (cx + 16, 686), (cx - 16, 686)],
           5, INK, closed=True)
    stroke([(cx, 648), (cx, 686)], 4, INK)

    # arched door (comically small) + step
    door = ([(cx - 24, 768), (cx - 24, 716)] +
            arc_pts(cx, 716, 24, 24, math.pi, 0, 18) +
            [(cx + 24, 768)])
    outlined_poly(door, (38, 92, 104), 6)
    circle(cx + 13, 738, 4.5, (255, 205, 105))
    rrect(cx - 36, 764, 72, 13, 6, (70, 94, 118))

    # gallery deck + railing
    rrect(cx - 76, 374, 152, 20, 8, (38, 92, 104))
    stroke([(cx - 76, 374), (cx + 76, 374), (cx + 76, 394), (cx - 76, 394)],
           5, INK, closed=True)
    for i in range(9):
        x = cx - 68 + i * 17
        stroke([(x, 374), (x, 344)], 5, (24, 52, 74))
    stroke([(cx - 72, 344), (cx + 72, 344)], 6, (24, 52, 74))

    # lamp room: glowing glass, mullions, the lamp itself
    rrect(cx - 46, 256, 92, 118, 10, (255, 214, 120))
    ellipse(cx, 315, 34, 46, (255, 240, 190))
    ellipse(cx, 322, 19, 30, (255, 252, 226))
    poly([(cx - 13, 352), (cx + 13, 352), (cx + 8, 330), (cx - 8, 330)],
         (150, 92, 48))                                    # lamp base
    flame = (bez((cx, 352), (cx - 13, 330), (cx - 6, 306), (cx, 288)) +
             bez((cx, 288), (cx + 8, 308), (cx + 13, 332), (cx, 352)))
    poly(flame, (255, 166, 60))
    flame2 = (bez((cx, 348), (cx - 7, 334), (cx - 3, 318), (cx, 306)) +
              bez((cx, 306), (cx + 5, 320), (cx + 7, 336), (cx, 348)))
    poly(flame2, (255, 226, 140))
    for dx in (-46, -23, 0, 23, 46):
        stroke([(cx + dx, 258), (cx + dx, 372)], 6, INK)
    stroke([(cx - 46, 256), (cx + 46, 256), (cx + 46, 374), (cx - 46, 374)],
           6, INK, closed=True)
    stroke([(cx - 46, 315), (cx + 46, 315)], 4, INK)

    # roof cone, finial, pennant
    outlined_poly([(cx - 66, 262), (cx + 66, 262), (cx, 188)], (196, 60, 58), 7)
    stroke([(cx - 40, 232), (cx + 40, 232)], 5, (150, 42, 46))
    stroke([(cx, 188), (cx, 158)], 6, INK)
    circle(cx, 152, 9, (255, 205, 105))
    stroke([(cx, 152), (cx, 152)], 5, INK)
    poly([(cx, 160), (cx + 44, 170), (cx, 182)], (64, 178, 178))
    stroke([(cx, 160), (cx + 44, 170), (cx, 182)], 4, INK, closed=True)

    # spare lamp wick + matchbox left on the gallery deck
    rrect(cx + 52, 356, 30, 17, 4, (214, 74, 66))
    stroke([(cx + 52, 356), (cx + 82, 356), (cx + 82, 373), (cx + 52, 373)],
           4, INK, closed=True)
    stroke([(cx + 58, 364), (cx + 76, 364)], 4, (252, 240, 214))


# ------------------------------------------------------------------ penguin
def penguin():
    body = (28, 44, 66)
    # scarf tail flying left, behind body
    tail = (bez((322, 526), (228, 492), (168, 534), (140, 618)) +
            bez((140, 618), (192, 638), (258, 618), (310, 588)))
    outlined_poly(tail, (46, 166, 166), 6)
    for t in (0.25, 0.5, 0.75):
        x = 298 - t * 132; y = 540 + t * 58
        stroke([(x, y - 18), (x - 10, y + 22)], 10, (255, 205, 105))
    for i in range(5):                                     # fringe
        stroke([(144 + i * 10, 618), (138 + i * 10, 646)], 5, (46, 166, 166))

    # feet: left planted, right on tiptoe (reaching up)
    outlined_ellipse(318, 792, 46, 17, (244, 140, 52), 6)
    toe = (bez((398, 764), (432, 752), (468, 766), (472, 784)) +
           bez((472, 784), (440, 796), (408, 792), (398, 764)))
    outlined_poly(toe, (244, 140, 52), 6)
    stroke([(330, 786), (330, 798)], 4, (190, 100, 36))
    stroke([(436, 768), (432, 786)], 4, (190, 100, 36))

    # body + belly
    outlined_ellipse(362, 584, 128, 196, body, 7)
    ellipse(386, 622, 84, 146, (252, 244, 226))
    ellipse(386, 622, 84, 146, (0, 0, 0), 0)
    for i in range(3):                                     # belly feather arcs
        stroke(arc_pts(386, 600 + i * 44, 46 - i * 6, 20,
                       math.radians(25), math.radians(155), 20),
               4, (226, 210, 182))

    # face patch
    ellipse(388, 438, 80, 72, (252, 244, 226))
    # black cap over the top of the head
    cap = (arc_pts(362, 412, 122, 108, math.radians(168), math.radians(372), 36) +
           bez((478, 438), (430, 392), (300, 392), (248, 438)))
    poly(cap, body)
    stroke(arc_pts(362, 412, 122, 108, math.radians(180), math.radians(360), 36),
           7, INK)

    # nightcap flopping left
    cap2 = (bez((300, 330), (238, 268), (168, 262), (132, 318)) +
            bez((132, 318), (196, 330), (258, 352), (322, 368)))
    outlined_poly(cap2, (214, 74, 66), 6)
    for (x, y) in ((238, 292), (196, 306), (272, 322)):
        circle(x, y, 8, (255, 214, 150))
    circle(128, 322, 21, (252, 244, 226))                  # pompom
    stroke(arc_pts(128, 322, 21, 21, 0, math.tau, 28), 5, INK)
    band = [(286, 326), (440, 310), (448, 348), (294, 364)]
    outlined_poly(band, (252, 244, 226), 6)
    for i in range(5):
        x = 314 + i * 28
        stroke([(x, 322 - i * 3), (x + 4, 356 - i * 3)], 6, (214, 74, 66))

    # sleepy eyes, pupils glancing right at the lamp
    for ex in (348, 420):
        outlined_ellipse(ex, 448, 24, 28, (255, 255, 255), 5)
        circle(ex + 9, 454, 10, (20, 28, 44))
        circle(ex + 12, 450, 3.6, (255, 255, 255))
        lid = (arc_pts(ex, 448, 24, 28, math.radians(180), math.radians(360), 22) +
               [(ex + 24, 442), (ex - 24, 442)])
        poly(lid, body)                                    # heavy eyelid
        stroke([(ex - 24, 442), (ex + 24, 442)], 5, INK)
    stroke(arc_pts(348, 408, 26, 14, math.radians(200), math.radians(330), 16),
           6, INK)                                         # worried brow
    stroke(arc_pts(422, 406, 26, 14, math.radians(210), math.radians(340), 16),
           6, INK)

    # yawning beak, wide open above the scarf
    outlined_poly([(382, 470), (456, 482), (386, 496)], (244, 140, 52), 5)
    mouth = (bez((390, 496), (430, 496), (450, 510), (436, 530)) +
             bez((436, 530), (416, 542), (394, 530), (390, 496)))
    outlined_poly(mouth, (122, 52, 56), 5)
    ellipse(416, 524, 14, 8, (232, 120, 128))              # tongue
    outlined_poly([(388, 530), (442, 522), (396, 546)], (244, 140, 52), 5)

    # blush
    ellipse(318, 500, 20, 12, (244, 150, 140), 170)
    ellipse(458, 498, 17, 11, (244, 150, 140), 170)

    # scarf wrap
    wrap = (bez((270, 574), (340, 610), (442, 610), (474, 564)) +
            bez((474, 564), (454, 532), (300, 528), (270, 574)))
    outlined_poly(wrap, (46, 166, 166), 6)
    for i in range(4):
        x = 316 + i * 40
        stroke([(x, 550), (x + 6, 590)], 9, (255, 205, 105))

    # right flipper reaching up, polishing the lamp glass with a cloth
    capsule((452, 592), (508, 398), 26, INK)
    capsule((452, 592), (508, 398), 20, body)
    cloth = [(488, 322), (522, 300), (552, 322), (546, 360), (556, 384),
             (528, 378), (520, 402), (500, 380), (482, 390), (490, 356)]
    outlined_poly(cloth, (196, 228, 238), 6)
    stroke([(502, 326), (520, 356), (514, 384)], 4, (140, 186, 204))
    stroke([(534, 322), (532, 352), (540, 374)], 4, (140, 186, 204))
    stroke([(492, 352), (518, 344)], 4, (140, 186, 204))
    capsule((498, 404), (512, 372), 16, body)              # flipper tip on cloth
    for (x, y, r) in ((486, 306, 15), (556, 300, 12), (566, 372, 13), (478, 368, 10)):
        sparkle(x, y, r)

    # left flipper holding a mug of cocoa
    capsule((268, 586), (222, 676), 27, INK)
    capsule((268, 586), (222, 676), 21, body)
    rrect(176, 656, 76, 66, 12, (214, 74, 66))
    stroke([(176, 656), (252, 656), (252, 722), (176, 722)], 6, INK, closed=True)
    stroke(arc_pts(256, 690, 20, 24, math.radians(-80), math.radians(80), 22),
           9, (214, 74, 66))
    ellipse(214, 660, 34, 10, (122, 72, 44))               # cocoa surface
    circle(198, 656, 9, (252, 244, 226))                   # marshmallows
    circle(224, 654, 8, (252, 244, 226))
    heart(214, 692, 11, (252, 240, 214))
    capsule((232, 664), (214, 692), 15, body)              # flipper over mug
    for dx in (-16, 14):                                   # steam curls
        pts = bez((214 + dx, 640), (196 + dx, 612), (232 + dx, 596), (212 + dx, 566))
        stroke(pts, 6, (220, 240, 248), 190)


def props():
    # alarm clock on the rock by the penguin's foot
    cx, cy = 252, 812
    circle(cx - 26, cy - 34, 13, (255, 205, 105))
    circle(cx + 26, cy - 34, 13, (255, 205, 105))
    stroke([(cx - 18, cy - 26), (cx - 8, cy - 14)], 6, INK)
    stroke([(cx + 18, cy - 26), (cx + 8, cy - 14)], 6, INK)
    outlined_ellipse(cx, cy, 34, 34, (252, 244, 226), 6)
    for a in range(0, 360, 30):
        x = cx + 27 * math.cos(math.radians(a)); y = cy + 27 * math.sin(math.radians(a))
        circle(x, y, 2.6, INK)
    stroke([(cx, cy), (cx + 4, cy - 20)], 6, INK)
    stroke([(cx, cy), (cx + 17, cy + 8)], 5, (214, 74, 66))
    circle(cx, cy, 5, INK)
    stroke([(cx - 20, cy + 30), (cx - 28, cy + 46)], 6, INK)
    stroke([(cx + 20, cy + 30), (cx + 28, cy + 46)], 6, INK)
    # oil can + toolbox by the tower base
    outlined_poly([(648, 792), (648, 752), (676, 752), (676, 792)], (64, 178, 178), 5)
    poly([(676, 756), (706, 730), (714, 740), (682, 766)], (64, 178, 178))
    stroke([(676, 756), (706, 730), (714, 740), (682, 766)], 5, INK, closed=True)
    rrect(650, 736, 24, 18, 5, (38, 92, 104))
    heart(662, 772, 8, (252, 240, 214))
    rrect(196, 838, 74, 40, 8, (150, 92, 48))
    stroke([(196, 838), (270, 838), (270, 878), (196, 878)], 5, INK, closed=True)
    stroke(arc_pts(233, 838, 22, 16, math.pi, 0, 18), 7, (110, 66, 36))
    stroke([(196, 856), (270, 856)], 5, (110, 66, 36))


# -------------------------------------------------------------------- boats
def boat(cx, cy, s, hull_c, cap_c):
    # mast + drooping sail like a blanket
    stroke([(cx, cy - 118 * s), (cx, cy)], 8 * s, (110, 66, 36))
    sail = (bez((cx + 6 * s, cy - 112 * s), (cx + 74 * s, cy - 96 * s),
                (cx + 82 * s, cy - 44 * s), (cx + 58 * s, cy - 14 * s)) +
            bez((cx + 58 * s, cy - 14 * s), (cx + 34 * s, cy - 34 * s),
                (cx + 14 * s, cy - 60 * s), (cx + 6 * s, cy - 112 * s)))
    outlined_poly(sail, (252, 240, 214), 5)
    stroke(bez((cx + 16 * s, cy - 92 * s), (cx + 52 * s, cy - 80 * s),
               (cx + 60 * s, cy - 50 * s), (cx + 46 * s, cy - 26 * s)),
           4, (226, 210, 182))
    # little nightcap on the mast top
    cap = (bez((cx - 16 * s, cy - 116 * s), (cx - 6 * s, cy - 148 * s),
               (cx + 30 * s, cy - 150 * s), (cx + 44 * s, cy - 128 * s)) +
           bez((cx + 44 * s, cy - 128 * s), (cx + 22 * s, cy - 118 * s),
               (cx - 2 * s, cy - 112 * s), (cx - 16 * s, cy - 116 * s)))
    outlined_poly(cap, cap_c, 5)
    circle(cx + 46 * s, cy - 126 * s, 9 * s, (252, 244, 226))
    rrect(cx - 19 * s, cy - 122 * s, 40 * s, 11 * s, 5 * s, (252, 244, 226))
    # hull
    hull = [(cx - 86 * s, cy), (cx + 92 * s, cy), (cx + 62 * s, cy + 46 * s),
            (cx - 52 * s, cy + 46 * s)]
    outlined_poly(hull, hull_c, 6)
    stroke([(cx - 86 * s, cy + 14 * s), (cx + 84 * s, cy + 14 * s)], 6 * s,
           (252, 240, 214))
    # sleepy face on the hull: closed eye, small smile, cheek
    stroke(arc_pts(cx + 34 * s, cy + 26 * s, 13 * s, 9 * s,
                   math.radians(15), math.radians(165), 18), 5, INK)
    stroke(arc_pts(cx + 58 * s, cy + 30 * s, 9 * s, 7 * s,
                   math.radians(20), math.radians(150), 14), 4, INK)
    ellipse(cx + 14 * s, cy + 36 * s, 10 * s, 6 * s, (244, 150, 140), 170)
    # portholes, one lit
    circle(cx - 44 * s, cy + 28 * s, 8 * s, (255, 205, 105))
    stroke(arc_pts(cx - 44 * s, cy + 28 * s, 8 * s, 8 * s, 0, math.tau, 20), 4, INK)
    circle(cx - 12 * s, cy + 28 * s, 8 * s, (38, 92, 104))
    stroke(arc_pts(cx - 12 * s, cy + 28 * s, 8 * s, 8 * s, 0, math.tau, 20), 4, INK)
    # bow lantern answering the lighthouse
    lx, ly = cx + 96 * s, cy - 16 * s
    ellipse(lx, ly, 26 * s, 26 * s, (255, 205, 105), 70)
    rrect(lx - 9 * s, ly - 12 * s, 18 * s, 24 * s, 5 * s, (255, 214, 120))
    stroke([(lx - 9 * s, ly - 12 * s), (lx + 9 * s, ly - 12 * s),
            (lx + 9 * s, ly + 12 * s), (lx - 9 * s, ly + 12 * s)], 4, INK, closed=True)
    stroke([(cx + 84 * s, cy - 2 * s), (lx, ly + 12 * s)], 5, (110, 66, 36))
    # foam at the waterline
    stroke(arc_pts(cx, cy + 50 * s, 92 * s, 15 * s,
                   math.radians(10), math.radians(170), 26), 6, (205, 238, 248), 200)


def foreground():
    poly([(0, 1024), (0, 962), (90, 934), (190, 966), (240, 1024)], (24, 44, 70))
    poly([(1024, 1024), (1024, 972), (946, 944), (866, 976), (826, 1024)],
         (24, 44, 70))
    for gx, gy in ((70, 958), (140, 972), (920, 962)):
        for d in (-12, -4, 5, 13):
            stroke([(gx, gy), (gx + d, gy - 24 - abs(d))], 5, (52, 118, 96))


def render():
    sky_and_sea()
    beams()
    waves_and_reflections()
    boat(128, 778, 0.52, (64, 120, 150), (46, 166, 166))   # far boat, left
    island()
    lighthouse()
    penguin()
    props()
    boat(828, 792, 1.0, (196, 84, 64), (214, 74, 66))      # hero sleepy boat
    boat(692, 902, 0.68, (64, 140, 140), (255, 170, 60))   # smaller, front
    heart(742, 648, 13, (244, 150, 140))
    heart(902, 620, 10, (244, 150, 140))
    foreground()


def downsample_and_encode():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0, r1 = px[2 * y], px[2 * y + 1]
        for x in range(W):
            i = 6 * x
            raw.append((r0[i] + r0[i + 3] + r1[i] + r1[i + 3] + 2) // 4)
            raw.append((r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4] + 2) // 4)
            raw.append((r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5] + 2) // 4)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    render()
    data = downsample_and_encode()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as f:
            f.write(data)
    except OSError:
        os.makedirs("output", exist_ok=True)
        with open(os.path.join("output", "entry.png"), "wb") as f:
            f.write(data)


if __name__ == "__main__":
    main()
