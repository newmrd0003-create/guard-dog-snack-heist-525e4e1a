#!/usr/bin/env python3
"""Wordless sight gag: a proud guard dog helps a raccoon raid the snacks.

Pure standard library. Draws one 1024x1024 cartoon frame with flat shapes
and writes it as a PNG to /output/entry.png (falling back to ./entry.png
when /output is not writable, e.g. a local test run).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersample factor for smooth edges
CW, CH = W * SS, H * SS
px = bytearray(CW * CH * 3)


def S(v):
    return int(round(v * SS))


def set_px(x, y, color):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        px[i:i + 3] = bytes(color)


def rect(x0, y0, x1, y1, color):
    for y in range(S(y0), S(y1)):
        base = y * CW * 3
        row = bytes(color) * (S(x1) - S(x0))
        px[base + S(x0) * 3: base + S(x1) * 3] = row


def ellipse(cx, cy, rx, ry, color, rot=0.0):
    cx, cy, rx, ry = S(cx), S(cy), S(rx), S(ry)
    cr, sr = math.cos(rot), math.sin(rot)
    ext = int(math.hypot(rx, ry)) + 2
    for y in range(cy - ext, cy + ext):
        if y < 0 or y >= CH:
            continue
        dy = y - cy
        # solve the rotated-ellipse row span analytically
        # (x*cr + dy*sr)^2/rx^2 + (-x*sr + dy*cr)^2/ry^2 <= 1
        a = (cr / rx) ** 2 + (sr / ry) ** 2
        b = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
        c = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2 - 1
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        root = math.sqrt(disc)
        xa = int(cx + (-b - root) / (2 * a))
        xb = int(cx + (-b + root) / (2 * a))
        xa = max(xa, 0)
        xb = min(xb, CW - 1)
        if xb < xa:
            continue
        base = y * CW * 3
        px[base + xa * 3: base + (xb + 1) * 3] = bytes(color) * (xb - xa + 1)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def poly(points, color):
    pts = [(S(x), S(y)) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(max(min(ys), 0), min(max(ys), CH - 1) + 1):
        nodes = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        base = y * CW * 3
        for i in range(0, len(nodes) - 1, 2):
            xa = max(int(nodes[i]), 0)
            xb = min(int(nodes[i + 1]), CW - 1)
            if xb >= xa:
                px[base + xa * 3: base + (xb + 1) * 3] = bytes(color) * (xb - xa + 1)


def line(x0, y0, x1, y1, width, color):
    steps = max(int(math.hypot(x1 - x0, y1 - y0) * SS), 1)
    r = max(width // 2, 1)
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)


def arc(cx, cy, r, a0, a1, width, color):
    steps = max(int(abs(a1 - a0) * r * SS), 1)
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), max(width // 2, 1), color)


def bez(p0, p1, p2, p3, width, color):
    steps = 90
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
        line(prev[0], prev[1], x, y, width, color)
        prev = (x, y)


# palette
INK = (43, 34, 48)
WALL = (255, 231, 196)
WALL2 = (255, 214, 165)
FLOOR = (196, 132, 92)
FLOOR2 = (172, 110, 74)
CAB = (94, 158, 160)
CAB_D = (70, 128, 132)
COUNTER = (122, 82, 58)
CREAM = (255, 248, 230)
DOG = (240, 178, 92)
DOG_D = (205, 138, 62)
DOG_L = (255, 220, 168)
EAR = (146, 90, 52)
PINK = (244, 130, 140)
RED = (216, 66, 72)
NAVY = (46, 64, 110)
GOLD = (250, 196, 64)
GREY = (140, 146, 158)
GREY_D = (92, 98, 112)
GREY_L = (205, 210, 220)
COOKIE = (214, 152, 84)
CHOC = (96, 58, 38)
GREEN = (110, 184, 110)
WHITE = (255, 255, 255)


def cookie(cx, cy, r, rot=0.0):
    circle(cx, cy, r, INK)
    circle(cx, cy, r - 3, COOKIE)
    for dx, dy in [(-0.4, -0.3), (0.35, -0.45), (0.05, 0.15), (-0.45, 0.4), (0.45, 0.4)]:
        ca, sa = math.cos(rot), math.sin(rot)
        circle(cx + (dx * ca - dy * sa) * r, cy + (dx * sa + dy * ca) * r,
               max(3, r // 6), CHOC)


def draw():
    # ---- kitchen backdrop -------------------------------------------------
    rect(0, 0, 1024, 1024, WALL)
    for x in range(0, 1024, 128):  # wall tiles
        rect(x, 0, x + 4, 640, WALL2)
    for y in range(0, 640, 128):
        rect(0, y, 1024, y + 4, WALL2)
    rect(0, 800, 1024, 1024, FLOOR)
    for i in range(6):
        poly([(i * 190 - 60, 1024), (i * 190 + 60, 800), (i * 190 + 64, 800),
              (i * 190 - 52, 1024)], FLOOR2)
    rect(0, 792, 1024, 806, INK)

    # window with moonlight, top right: the break-in route
    rect(742, 56, 972, 300, INK)
    rect(756, 70, 958, 286, (52, 74, 130))
    circle(892, 128, 34, (255, 240, 190))
    circle(878, 118, 30, (52, 74, 130))
    for sx, sy in [(792, 110), (830, 180), (780, 230), (930, 220), (905, 262)]:
        circle(sx, sy, 5, WHITE)
    rect(850, 70, 864, 286, INK)
    rect(756, 170, 958, 184, INK)
    # open casement swung inward
    poly([(742, 56), (648, 110), (648, 330), (742, 300)], INK)
    poly([(730, 76), (662, 120), (662, 312), (730, 284)], (140, 190, 225))

    # hanging pans, top left
    line(90, 0, 90, 92, 6, INK)
    circle(90, 150, 58, INK)
    circle(90, 150, 50, GREY)
    circle(90, 150, 34, GREY_L)
    line(212, 0, 212, 70, 6, INK)
    circle(212, 116, 44, INK)
    circle(212, 116, 37, (206, 110, 84))
    circle(212, 116, 24, (232, 150, 116))

    # ---- counter and cabinets --------------------------------------------
    rect(430, 560, 1024, 596, INK)
    rect(438, 566, 1024, 592, COUNTER)
    rect(452, 596, 1024, 800, CAB)
    for x in (452, 640, 828):
        rect(x, 612, x + 168, 784, CAB_D)
        rect(x + 10, 622, x + 158, 774, CAB)
        circle(x + 84, 640, 9, GOLD)
        circle(x + 84, 640, 9, INK)
        circle(x + 84, 640, 6, GOLD)
    # one cabinet door flung open, snacks spilling
    poly([(640, 612), (556, 652), (556, 820), (640, 784)], INK)
    poly([(632, 626), (568, 660), (568, 804), (632, 772)], CAB_D)
    cookie(600, 850, 26, 0.4)
    cookie(668, 872, 22, 1.2)
    cookie(548, 896, 20, 2.1)

    # fruit bowl and snack jars on the counter (left end)
    poly([(452, 520), (566, 520), (540, 566), (478, 566)], INK)
    poly([(460, 524), (558, 524), (536, 560), (482, 560)], RED)
    circle(486, 512, 24, INK); circle(486, 512, 20, (244, 164, 60))
    circle(528, 506, 24, INK); circle(528, 506, 20, (216, 66, 72))
    circle(508, 488, 22, INK); circle(508, 488, 18, GREEN)
    # toppled jar, lid off
    ellipse(958, 540, 52, 30, INK, rot=0.25)
    ellipse(958, 540, 46, 25, (196, 226, 238), rot=0.25)
    ellipse(938, 534, 26, 16, COOKIE, rot=0.25)
    ellipse(884, 556, 26, 10, INK)
    ellipse(884, 552, 26, 10, GOLD)

    # ---- the dog: huge, proud, standing guard over the heist -------------
    # tail wagging hard behind him
    bez((196, 700), (84, 660), (60, 560), (116, 492), 40, INK)
    bez((196, 700), (84, 660), (60, 560), (116, 492), 30, DOG)
    circle(116, 492, 24, DOG_L)
    for r, a0, a1 in [(120, 2.6, 3.6), (160, 2.7, 3.5)]:
        arc(196, 660, r, a0, a1, 9, INK)
    # legs and big feet planted like a sentry
    ellipse(238, 792, 52, 96, INK, rot=0.12)
    ellipse(238, 792, 44, 88, DOG, rot=0.12)
    ellipse(392, 792, 52, 96, INK, rot=-0.1)
    ellipse(392, 792, 44, 88, DOG, rot=-0.1)
    ellipse(224, 892, 66, 30, INK)
    ellipse(224, 888, 58, 24, DOG_L)
    ellipse(412, 892, 66, 30, INK)
    ellipse(412, 888, 58, 24, DOG_L)
    for fx in (196, 232, 384, 420):
        arc(fx, 884, 13, 3.4, 6.0, 6, INK)
    # belly
    ellipse(316, 640, 168, 220, INK)
    ellipse(316, 640, 158, 210, DOG)
    ellipse(316, 692, 104, 150, DOG_L)
    # guard badge on a ribbon, worn with enormous pride
    poly([(252, 478), (316, 560), (380, 478), (348, 462), (316, 512), (284, 462)], RED)
    circle(316, 586, 40, INK)
    circle(316, 586, 34, GOLD)
    poly([(316, 562), (324, 580), (343, 580), (328, 592), (333, 610),
          (316, 599), (299, 610), (304, 592), (289, 580), (308, 580)], INK)
    # left arm: big thumbs-up to the thief, clear of the head
    bez((196, 580), (104, 560), (66, 500), (74, 430), 62, INK)
    bez((196, 580), (104, 560), (66, 500), (74, 430), 50, DOG)
    circle(76, 412, 46, INK)
    circle(76, 412, 39, DOG_L)
    ellipse(76, 338, 22, 50, INK)          # thumb up
    ellipse(76, 338, 15, 44, DOG_L)
    for i, dx in enumerate((-27, -9, 9, 27)):  # curled fingers
        arc(76 + dx, 408, 13, 3.2, 6.1, 7, INK)
    # right arm: holding the cookie jar out, tipped toward the raccoon
    bez((428, 560), (520, 540), (576, 500), (612, 452), 62, INK)
    bez((428, 560), (520, 540), (576, 500), (612, 452), 50, DOG)
    # head
    ellipse(150, 300, 52, 118, INK, rot=0.35)   # floppy ears
    ellipse(150, 300, 42, 108, EAR, rot=0.35)
    ellipse(486, 292, 50, 112, INK, rot=-0.5)
    ellipse(486, 292, 40, 102, EAR, rot=-0.5)
    ellipse(316, 330, 176, 162, INK)
    ellipse(316, 330, 166, 152, DOG)
    ellipse(316, 408, 108, 78, DOG_L)           # muzzle
    ellipse(316, 366, 44, 30, INK)              # nose
    ellipse(300, 356, 15, 9, WHITE)
    # enormous dopey grin, tongue lolling
    arc(316, 402, 84, 0.25, math.pi - 0.25, 12, INK)
    poly([(330, 458), (402, 448), (416, 528), (376, 556), (334, 522)], INK)
    poly([(340, 462), (394, 456), (404, 520), (376, 540), (344, 514)], PINK)
    line(374, 468, 376, 530, 6, (216, 96, 110))
    circle(238, 452, 4, INK)  # freckles
    circle(262, 466, 4, INK)
    circle(392, 462, 4, INK)
    # blissfully closed eyes: he sees nothing wrong at all
    arc(240, 306, 34, math.pi + 0.3, 2 * math.pi - 0.3, 13, INK)
    arc(392, 306, 34, math.pi + 0.3, 2 * math.pi - 0.3, 13, INK)
    arc(238, 258, 30, math.pi + 0.5, 2 * math.pi - 0.7, 10, EAR)
    arc(394, 258, 30, math.pi + 0.7, 2 * math.pi - 0.5, 10, EAR)
    circle(196, 388, 26, (244, 160, 130))  # blush
    circle(438, 388, 26, (244, 160, 130))
    # guard cap, worn at a jaunty angle
    ellipse(316, 196, 150, 66, INK, rot=-0.1)
    ellipse(316, 192, 142, 58, NAVY, rot=-0.1)
    poly([(176, 216), (470, 188), (512, 224), (220, 256)], INK)
    poly([(190, 214), (458, 190), (492, 218), (228, 244)], (34, 48, 88))
    circle(316, 158, 26, INK)
    circle(316, 158, 20, GOLD)
    poly([(316, 144), (321, 154), (332, 154), (323, 161), (326, 172),
          (316, 165), (306, 172), (309, 161), (300, 154), (311, 154)], INK)

    # ---- cookie jar in his paw, pouring toward the raccoon ---------------
    ellipse(640, 368, 62, 78, INK, rot=0.85)
    ellipse(640, 368, 54, 70, (196, 226, 238), rot=0.85)
    cookie(622, 392, 30, 0.4)
    cookie(652, 348, 26, 1.3)
    ellipse(696, 312, 46, 23, INK, rot=0.85)     # jar mouth
    ellipse(696, 312, 38, 17, (240, 250, 252), rot=0.85)
    circle(612, 452, 40, INK)                   # paw gripping the jar
    circle(612, 452, 33, DOG_L)
    for dx in (-20, 0, 20):
        arc(612 + dx, 446, 12, 3.2, 6.1, 6, INK)
    # cookies mid-flight on a dotted arc into the sack
    for cx, cy, r, rot in [(752, 286, 26, 0.3), (816, 282, 24, 1.1),
                           (872, 322, 22, 2.0)]:
        cookie(cx, cy, r, rot)
    for cx, cy in [(724, 296), (784, 274), (846, 296), (892, 362)]:
        circle(cx, cy, 5, INK)

    # ---- the raccoon on the counter, stuffing its cheeks -----------------
    # ringed tail curling up behind
    bez((936, 520), (1006, 470), (1010, 372), (952, 318), 52, INK)
    bez((936, 520), (1006, 470), (1010, 372), (952, 318), 40, GREY)
    for t in (0.25, 0.5, 0.75):
        mt = 1 - t
        x = mt**3 * 936 + 3 * mt * mt * t * 1006 + 3 * mt * t * t * 1010 + t**3 * 952
        y = mt**3 * 520 + 3 * mt * mt * t * 470 + 3 * mt * t * t * 372 + t**3 * 318
        circle(x, y, 21, GREY_D)
    circle(952, 318, 22, GREY_L)
    # sack overflowing with loot at its feet
    poly([(846, 566), (862, 470), (916, 446), (962, 478), (966, 566)], INK)
    poly([(856, 560), (870, 480), (914, 458), (952, 484), (956, 560)], (176, 138, 96))
    arc(912, 478, 42, 0.1, math.pi - 0.1, 10, INK)
    cookie(884, 452, 24, 0.8)
    cookie(930, 444, 22, 1.9)
    circle(906, 428, 18, INK); circle(906, 428, 14, RED)  # an apple on top
    line(906, 414, 914, 400, 6, CHOC)
    ellipse(926, 402, 14, 7, GREEN, rot=-0.5)
    # body, leaning back under the weight of success
    ellipse(812, 492, 78, 74, INK, rot=0.25)
    ellipse(812, 492, 69, 65, GREY, rot=0.25)
    ellipse(800, 516, 42, 44, GREY_L, rot=0.25)
    ellipse(756, 552, 34, 16, INK)   # feet
    ellipse(756, 549, 28, 12, GREY_D)
    ellipse(848, 556, 34, 16, INK)
    ellipse(848, 553, 28, 12, GREY_D)
    # one arm cramming a cookie into its mouth, other clutching the sack
    bez((772, 500), (726, 486), (706, 458), (712, 430), 34, INK)
    bez((772, 500), (726, 486), (706, 458), (712, 430), 25, GREY)
    bez((852, 496), (884, 500), (900, 492), (908, 476), 34, INK)
    bez((852, 496), (884, 500), (900, 492), (908, 476), 25, GREY)
    circle(908, 474, 17, INK); circle(908, 474, 13, GREY_D)
    # head with bandit mask and stuffed cheeks
    poly([(742, 356), (716, 300), (776, 322)], INK)   # ears
    poly([(746, 348), (730, 314), (766, 328)], GREY)
    poly([(846, 344), (884, 296), (892, 362)], INK)
    poly([(850, 340), (876, 312), (882, 352)], GREY)
    ellipse(806, 402, 86, 76, INK)
    ellipse(806, 402, 77, 67, GREY)
    ellipse(748, 442, 40, 34, GREY_L)   # bulging cheeks
    ellipse(862, 438, 40, 34, GREY_L)
    ellipse(806, 448, 44, 34, CREAM)    # muzzle
    poly([(748, 392), (864, 384), (872, 420), (806, 436), (740, 424)], GREY_D)  # mask
    circle(778, 406, 15, WHITE)         # sly sideways eyes, on the dog
    circle(836, 402, 15, WHITE)
    circle(768, 408, 7, INK)
    circle(826, 404, 7, INK)
    circle(765, 404, 3, WHITE)
    circle(823, 400, 3, WHITE)
    arc(776, 384, 16, math.pi + 0.4, 2 * math.pi - 0.2, 7, INK)  # raised brows
    arc(838, 380, 16, math.pi + 0.2, 2 * math.pi - 0.4, 7, INK)
    ellipse(806, 438, 13, 9, INK)       # nose
    arc(806, 448, 30, 0.3, math.pi - 0.9, 8, INK)  # smug grin around the cookie
    cookie(716, 420, 30, 0.5)           # the cookie being crammed in
    circle(714, 428, 16, INK)
    circle(714, 428, 12, GREY_D)
    # crumbs everywhere
    for cx, cy, r in [(700, 470, 6), (742, 500, 5), (676, 520, 5),
                      (790, 548, 6), (880, 540, 5), (640, 556, 5)]:
        circle(cx, cy, r, COOKIE)
    # sweat-free sparkle of triumph over the sack
    for cx, cy, r in [(976, 420, 16), (700, 300, 13), (620, 250, 11)]:
        poly([(cx, cy - r), (cx + r // 4, cy - r // 4), (cx + r, cy),
              (cx + r // 4, cy + r // 4), (cx, cy + r), (cx - r // 4, cy + r // 4),
              (cx - r, cy), (cx - r // 4, cy - r // 4)], GOLD)


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            o = (y * W + x) * 3
            for c in range(3):
                s = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * CW + x * SS) * 3 + c
                    for dx in range(SS):
                        s += px[base + dx * 3]
                out[o + c] = s // (SS * SS)
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    rgb = downscale()
    target = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        size = write_png(target, rgb)
    except OSError:
        target = os.path.join(os.getcwd(), "entry.png")
        size = write_png(target, rgb)
    print(f"wrote {target} {size} bytes")


if __name__ == "__main__":
    main()
