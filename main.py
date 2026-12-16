#!/usr/bin/env python3
"""The Freezer Is My Office — a snowman ice-cream seller works his first
beach shift from inside his own glass freezer cart.

Pure Python stdlib rasteriser (2x supersampling, scanline spans, PNG via
zlib). Deterministic, no network, no external files. Writes
/output/entry.png when /output exists, else ./entry.png. 1024x1024.
"""
import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
fb = bytearray(W * H * 3)  # RGB framebuffer

INK = (24, 42, 74)         # deep navy outline
WHITE = (255, 255, 255)
SNOW = (250, 253, 255)
SNOW_SH = (196, 226, 248)
RED = (232, 48, 62)
RED_DK = (178, 28, 44)
CREAM = (255, 246, 224)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, col):
    """Solid horizontal span in supersampled coords."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    fb[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def span_a(y, x0, x1, col, alpha):
    """Alpha-blended span (0..1)."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    ia = 1.0 - alpha
    for x in range(x0, x1 + 1):
        i = (y * W + x) * 3
        fb[i] = clamp(fb[i] * ia + col[0] * alpha)
        fb[i + 1] = clamp(fb[i + 1] * ia + col[1] * alpha)
        fb[i + 2] = clamp(fb[i + 2] * ia + col[2] * alpha)


def rect(x, y, w, h, col, alpha=1.0):
    for yy in range(int(y * S), int((y + h) * S)):
        if alpha >= 1.0:
            span(yy, x * S, (x + w) * S - 1, col)
        else:
            span_a(yy, x * S, (x + w) * S - 1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = ((yy / S) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        if alpha >= 1.0:
            span(yy, (cx - dx) * S, (cx + dx) * S, col)
        else:
            span_a(yy, (cx - dx) * S, (cx + dx) * S, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def poly(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            if alpha >= 1.0:
                span(yy, xs[i] * S, xs[i + 1] * S, col)
            else:
                span_a(yy, xs[i] * S, xs[i + 1] * S, col, alpha)


def line(x1, y1, x2, y2, w, col, alpha=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * S))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col, alpha)


def arc(cx, cy, r, a0, a1, w, col):
    steps = max(8, int(abs(a1 - a0) * r))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), w / 2, col)


def rrect(x, y, w, h, r, col, alpha=1.0):
    rect(x + r, y, w - 2 * r, h, col, alpha)
    rect(x, y + r, w, h - 2 * r, col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col, alpha)


def outline_ellipse(cx, cy, rx, ry, w, col=INK):
    steps = int(2 * math.pi * max(rx, ry))
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), w / 2, col)


# ---------------------------------------------------------------- scene
def background(rng):
    # sky gradient
    for y in range(0, 470):
        t = y / 470
        rect(0, y, 1024, 1.6, mix((64, 178, 240), (190, 238, 252), t))
    # sun, top right, with triangular rays
    sx, sy = 882, 128
    for i in range(12):
        a = i * math.pi / 6 + 0.26
        for da, ln, wd in ((0, 168, 26),):
            bx, by = sx + 92 * math.cos(a), sy + 92 * math.sin(a)
            px, py = -math.sin(a), math.cos(a)
            poly([(bx + px * wd, by + py * wd), (bx - px * wd, by - py * wd),
                  (sx + ln * math.cos(a), sy + ln * math.sin(a))],
                 (255, 196, 40))
    circle(sx, sy, 96, (255, 214, 64))
    circle(sx, sy, 80, (255, 228, 110))
    # heat shimmer rings around sun
    for r in (118, 142):
        arc(sx, sy, r, 2.4, 4.6, 7, (255, 240, 180))
    # clouds
    for cx, cy, sc in ((150, 105, 1.0), (430, 66, 0.75), (660, 150, 0.6)):
        for dx, dy, r in ((0, 0, 46), (48, 8, 36), (-50, 10, 34), (16, -20, 34)):
            circle(cx + dx * sc, cy + dy * sc, r * sc, WHITE)
        rect(cx - 82 * sc, cy, 168 * sc, 26 * sc, WHITE)
    # sea
    for y in range(452, 600):
        t = (y - 452) / 148
        rect(0, y, 1024, 1.6, mix((16, 165, 205), (64, 210, 220), t))
    for i in range(46):  # foam flecks
        x = rng.uniform(0, 1000); y = rng.uniform(462, 588)
        ln = rng.uniform(22, 66)
        line(x, y, x + ln, y, 5, (235, 252, 255), 0.75)
    # sand
    for y in range(592, 1024):
        t = (y - 592) / 432
        rect(0, y, 1024, 1.6, mix((252, 224, 158), (246, 196, 116), t))
    # shoreline foam
    for x in range(0, 1024, 8):
        circle(x, 594 + 7 * math.sin(x / 90.0), 13, (255, 252, 240))
    for i in range(900):  # sand speckle
        x = rng.uniform(0, 1024); y = rng.uniform(612, 1018)
        circle(x, y, rng.uniform(1.6, 3.4),
               rng.choice([(232, 180, 104), (255, 238, 190), (222, 168, 92)]))
    # distant beach umbrella, left
    line(96, 700, 128, 560, 8, (140, 90, 50))
    for i in range(6):
        a0 = math.pi + i * math.pi / 6
        pts = [(128, 560)]
        for k in range(7):
            a = a0 + k * math.pi / 36
            pts.append((128 + 108 * math.cos(a), 560 + 62 * math.sin(a)))
        poly(pts, (20, 170, 190) if i % 2 else CREAM)
    ellipse(112, 706, 66, 12, (226, 176, 100))


def cone(cx, cy, scoop, scale=1.0, tilt=0.0):
    """Ice-cream cone; (cx,cy) = scoop centre."""
    w, h = 34 * scale, 74 * scale
    tx, ty = cx + tilt * h, cy + h
    poly([(cx - w, cy + 8 * scale), (cx + w, cy + 8 * scale), (tx, ty)],
         (214, 150, 82))
    for f in (0.25, 0.5, 0.75):  # waffle cross-hatch
        line(cx - w * (1 - f), cy + 8 * scale + f * (h - 8 * scale),
             cx + w * (1 - f) * 0.4 + tilt * h * f,
             cy + 8 * scale + f * (h - 8 * scale) + 16 * scale,
             3.4 * scale, (176, 112, 56))
    circle(cx, cy, 40 * scale, scoop)
    circle(cx - 30 * scale, cy + 16 * scale, 18 * scale, scoop)
    circle(cx + 30 * scale, cy + 16 * scale, 18 * scale, scoop)
    circle(cx - 13 * scale, cy - 15 * scale, 12 * scale, WHITE, 0.55)
    circle(cx, cy - 42 * scale, 9 * scale, RED)  # cherry


def snowman_inside():
    """Big squeezed snowman filling the freezer box (glass drawn later)."""
    # body: huge belly pressed to the glass, kept inside the box
    ellipse(470, 664, 238, 132, SNOW_SH)
    ellipse(462, 654, 230, 126, SNOW)
    ellipse(392, 606, 118, 76, WHITE, 0.8)
    outline_ellipse(466, 660, 234, 129, 7, (140, 190, 228))
    # coal buttons down the belly
    for by in (652, 706, 752):
        circle(470, by, 13, INK)
        circle(465, by - 5, 4, WHITE, 0.7)
    # head: enormous, squished against the glass (wider than tall)
    ellipse(470, 452, 196, 172, SNOW_SH)
    ellipse(462, 444, 190, 166, SNOW)
    ellipse(392, 386, 104, 74, WHITE, 0.85)
    outline_ellipse(466, 448, 193, 169, 7, (140, 190, 228))
    # frosty swirl of hair, pressed flat by the freezer ceiling
    arc(470, 322, 58, math.pi * 1.05, math.pi * 1.95, 13, SNOW)
    arc(470, 330, 34, math.pi * 1.1, math.pi * 1.9, 11, SNOW_SH)
    # frosty hair tufts
    for dx, dy, r in ((-70, -148, 26), (-18, -162, 30), (38, -150, 24)):
        circle(470 + dx, 452 + dy, r, SNOW)
    # rosy cheeks, big and round
    ellipse(336, 506, 44, 30, (255, 150, 158), 0.85)
    ellipse(598, 506, 44, 30, (255, 150, 158), 0.85)
    # happy closed-arc eyes (blissfully cold) with coal brows
    arc(392, 448, 34, math.pi * 1.08, math.pi * 1.92, 13, INK)
    arc(548, 448, 34, math.pi * 1.08, math.pi * 1.92, 13, INK)
    arc(392, 414, 40, math.pi * 1.15, math.pi * 1.8, 9, (90, 60, 40))
    arc(548, 414, 40, math.pi * 1.2, math.pi * 1.85, 9, (90, 60, 40))
    # carrot nose pointing right, slight droop of relief
    poly([(462, 478), (462, 514), (606, 512)], (245, 124, 32))
    poly([(462, 478), (462, 496), (606, 512)], (255, 160, 64))
    for f in (0.3, 0.55, 0.78):
        x = 462 + f * 144
        line(x, 480 + f * 14, x - 6, 508 + f * 2, 4, (205, 92, 24))
    # huge open grin: dark half-ellipse, teeth, tongue
    poly([(470 + 88 * math.cos(a), 534 + 58 * math.sin(a))
          for a in [i * math.pi / 20 for i in range(21)]],
         (120, 36, 48))                                  # flat-topped grin
    ellipse(470, 572, 42, 19, (244, 110, 128))           # tongue
    rrect(414, 532, 112, 20, 8, WHITE)                   # top teeth
    arc(470, 534, 88, 0.05, math.pi - 0.05, 9, INK)
    line(386, 534, 554, 534, 7, INK)
    circle(382, 528, 10, INK)                            # grin dimples
    circle(558, 528, 10, INK)
    # happy breath fogging the glass beside his grin
    ellipse(610, 566, 46, 30, WHITE, 0.4)
    ellipse(330, 566, 40, 26, WHITE, 0.35)
    # red bow tie at the neck (his work uniform)
    poly([(470, 618), (398, 586), (398, 650)], RED)
    poly([(470, 618), (542, 586), (542, 650)], RED)
    poly([(470, 618), (398, 586), (432, 618)], RED_DK)
    poly([(470, 618), (542, 586), (508, 618)], RED_DK)
    circle(470, 618, 17, RED_DK)
    # left twig arm INSIDE the glass: big thumbs-up
    line(300, 660, 244, 566, 20, (110, 72, 40))
    line(244, 566, 256, 512, 17, (110, 72, 40))
    circle(258, 508, 25, (122, 80, 44))                  # twig fist
    line(264, 496, 270, 438, 20, (122, 80, 44))          # thumb straight up
    circle(270, 436, 12, (122, 80, 44))
    arc(252, 512, 15, 0.6, 3.6, 7, (96, 62, 34))         # one curled finger


def cart_and_glass(rng):
    # soft ground shadow
    ellipse(500, 936, 380, 42, (222, 168, 92))
    # cart body below the freezer
    rrect(196, 792, 568, 118, 22, INK)
    rrect(204, 800, 552, 102, 18, (250, 250, 248))
    rrect(204, 800, 552, 34, 16, RED)
    for i, col in enumerate([(255, 150, 180), (140, 220, 160), (255, 214, 90),
                             (150, 200, 255), (200, 160, 255)]):
        cone(282 + i * 108, 862, col, 0.52)              # painted cones row
    # wheels
    for wx in (300, 664):
        circle(wx, 922, 52, INK)
        circle(wx, 922, 34, (240, 244, 248))
        circle(wx, 922, 13, RED)
        for i in range(4):
            a = i * math.pi / 4
            line(wx - 30 * math.cos(a), 922 - 30 * math.sin(a),
                 wx + 30 * math.cos(a), 922 + 30 * math.sin(a), 6, INK)
    line(764, 880, 856, 952, 13, INK)                    # push handle leg
    # freezer frame
    rrect(180, 300, 600, 506, 26, INK)
    rrect(192, 312, 576, 482, 20, (214, 244, 252))
    # interior back wall: pale icy gradient + shelf of tubs
    for y in range(320, 790, 4):
        rect(200, y, 560, 4.4, mix((168, 222, 248), (120, 196, 238),
                                   (y - 320) / 470))
    snowman_inside()
    # flavour tubs in a front row at his feet, drawn over the belly edge
    for i, col in enumerate([(255, 150, 180), (140, 220, 160),
                             (255, 214, 90), (150, 200, 255),
                             (200, 160, 255)]):
        tx = 216 + i * 112
        rrect(tx, 736, 100, 52, 10, INK)
        rrect(tx + 4, 740, 92, 44, 8, (240, 248, 252))
        ellipse(tx + 50, 742, 46, 14, col)
        circle(tx + 34, 736, 7, WHITE, 0.7)
    # ---- glass overlay: tint, shine, frost, condensation
    rrect(192, 312, 576, 482, 20, (170, 225, 250), 0.16)
    poly([(250, 794), (470, 312), (580, 312), (360, 794)], WHITE, 0.20)
    poly([(620, 794), (760, 430), (760, 560), (700, 794)], WHITE, 0.14)
    # frost creeping from the corners
    for cx, cy in ((212, 332), (748, 332), (212, 774), (748, 774)):
        for i in range(26):
            a = rng.uniform(0, 2 * math.pi)
            d = rng.uniform(0, 86)
            x = min(756, max(204, cx + d * math.cos(a)))
            y = min(782, max(324, cy + d * math.sin(a) * 0.8))
            circle(x, y, rng.uniform(7, 22) * (1 - d / 130), WHITE, 0.75)
    for i in range(70):  # condensation droplets
        x = rng.uniform(214, 746); y = rng.uniform(334, 772)
        circle(x, y, rng.uniform(2.4, 5.2), WHITE, 0.65)
    # frame mullions + sliding window opening on the right
    rect(192, 312, 576, 14, (250, 252, 252))
    rect(192, 780, 576, 14, (250, 252, 252))
    rrect(180, 300, 600, 506, 26, INK, 0.0)
    for x in (180, 768):
        rect(x, 300, 12, 506, INK)
    rect(180, 300, 600, 12, INK)
    rect(180, 794, 600, 12, INK)


def awning_and_extras(rng):
    # support poles
    line(212, 306, 212, 196, 12, INK)
    line(748, 306, 748, 196, 12, INK)
    # striped awning, slightly trapezoidal, scalloped edge
    x0, x1, y0, y1 = 128, 832, 168, 268
    n = 9
    for i in range(n):
        xa = x0 + (x1 - x0) * i / n
        xb = x0 + (x1 - x0) * (i + 1) / n
        col = RED if i % 2 == 0 else CREAM
        poly([(xa + 26, y0), (xb + 26, y0), (xb, y1), (xa, y1)], col)
        ellipse((xa + xb) / 2, y1, (xb - xa) / 2, 26, col)
    line(x0 + 26, y0, x1 + 26, y0, 10, INK)
    # icicles dripping from the awning edge (he is THAT cold)
    for i in range(13):
        x = 168 + i * 54 + rng.uniform(-8, 8)
        ln = rng.uniform(30, 66)
        poly([(x - 10, y1 + 18), (x + 10, y1 + 18), (x, y1 + 18 + ln)],
             (200, 238, 252))
        circle(x, y1 + 24 + ln, 4.5, (220, 246, 255))
    # seagull perched on the awning, eyeing the cones
    gx, gy = 700, 128
    ellipse(gx, gy, 52, 30, WHITE)
    poly([(gx - 44, gy - 6), (gx - 96, gy - 34), (gx - 40, gy + 14)],
         (196, 214, 228))
    circle(gx + 46, gy - 26, 24, WHITE)
    poly([(gx + 66, gy - 30), (gx + 104, gy - 18), (gx + 66, gy - 12)],
         (245, 150, 40))
    circle(gx + 52, gy - 32, 5, INK)
    arc(gx - 4, gy - 8, 30, 0.2, 2.6, 6, (170, 192, 210))
    line(gx - 8, gy + 28, gx - 8, gy + 46, 5, (245, 150, 40))
    line(gx + 14, gy + 28, gx + 14, gy + 46, 5, (245, 150, 40))


def serving_arm_and_crab():
    # sliding serving window slot in the right frame, cold vapour spilling
    rrect(744, 588, 44, 104, 18, INK)
    rrect(752, 596, 28, 88, 13, (90, 170, 220))
    for dx, dy, r in ((800, 576, 20), (828, 556, 15), (776, 700, 17),
                      (806, 724, 12)):
        circle(dx, dy, r, WHITE, 0.55)
    # thermometer gauge on the frame: needle buried in the blue
    circle(214, 352, 34, INK)
    circle(214, 352, 27, CREAM)
    arc(214, 352, 19, 2.6, 5.6, 8, (70, 170, 240))
    arc(214, 352, 19, -0.5, 1.2, 8, RED)
    line(214, 352, 198, 334, 6, INK)
    circle(214, 352, 6, INK)
    # right twig arm pokes OUT of the sliding window, serving a cone
    line(668, 656, 796, 620, 19, (110, 72, 40))
    line(796, 620, 856, 656, 16, (110, 72, 40))
    cone(878, 612, (255, 150, 180), 1.0, tilt=0.10)
    circle(860, 656, 17, (122, 80, 44))                  # twig hand gripping
    for dx, dy in ((-16, -16), (4, -22), (22, -10)):
        line(860, 656, 860 + dx, 656 + dy, 9, (110, 72, 40))
    # little crab customer below, both claws up in delight
    cx, cy = 892, 884
    ellipse(cx, cy + 44, 86, 16, (226, 176, 100))
    for sgn in (-1, 1):
        for i in range(3):
            line(cx + sgn * 52, cy + 18 + i * 10,
                 cx + sgn * (96 + i * 8), cy + 44 + i * 8, 11, RED_DK)
        line(cx + sgn * 44, cy - 6, cx + sgn * 82, cy - 66, 15, RED)
        circle(cx + sgn * 88, cy - 82, 30, RED)          # claw
        poly([(cx + sgn * 88, cy - 82), (cx + sgn * 122, cy - 122),
              (cx + sgn * 66, cy - 116)], RED)
    ellipse(cx, cy, 66, 48, RED)
    ellipse(cx, cy + 14, 48, 30, (255, 170, 150))
    for sgn in (-1, 1):                                  # eye stalks
        line(cx + sgn * 22, cy - 40, cx + sgn * 28, cy - 76, 8, RED_DK)
        circle(cx + sgn * 28, cy - 84, 15, WHITE)
        circle(cx + sgn * 28, cy - 88, 7, INK)
    arc(cx, cy + 2, 26, 0.25, math.pi - 0.25, 7, (120, 30, 40))
    ellipse(cx - 40, cy + 8, 15, 10, (255, 150, 158), 0.9)
    ellipse(cx + 40, cy + 8, 15, 10, (255, 150, 158), 0.9)
    # melting drip trail: wet footprints from the left to the cart
    for i in range(6):
        x = 66 + i * 30
        y = 952 - i * 9 + (14 if i % 2 else -6)
        ellipse(x, y, 17, 9, (150, 210, 235), 0.8)
        circle(x + 14, y - 6, 4, (170, 224, 248), 0.8)
    # dropped scoop melting in the sun, far left
    ellipse(96, 858, 44, 13, (255, 170, 195))
    circle(96, 842, 27, (255, 150, 180))
    circle(88, 828, 8, WHITE, 0.6)


def render():
    rng = random.Random(20261217)
    background(rng)
    cart_and_glass(rng)
    awning_and_extras(rng)
    serving_arm_and_crab()
    # downsample 2x2 box -> 1024x1024
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (fb[i0] + fb[i0 + 3] + fb[i1] + fb[i1 + 3]) >> 2
            out[j + 1] = (fb[i0 + 1] + fb[i0 + 4] + fb[i1 + 1] + fb[i1 + 4]) >> 2
            out[j + 2] = (fb[i0 + 2] + fb[i0 + 5] + fb[i1 + 2] + fb[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * 3072:(y + 1) * 3072] for y in range(1024))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    path = "/output/entry.png" if os.path.isdir("/output") else "./entry.png"
    size = write_png(path, render())
    print(f"wrote {path} 1024x1024 {size} bytes")


if __name__ == "__main__":
    main()
