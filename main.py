#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Pure-stdlib flat-vector illustration drawn with a small supersampling
rasterizer. Writes /output/entry.png (1024x1024) when /output exists or can
be created, otherwise ./entry.png next to the working directory.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS
INK = (18, 30, 46)
buf = bytearray(CW * CH * 3)


def _span(y, x0, x1, color):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0))
    x1 = min(CW, int(x1))
    if x1 <= x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def _blend_span(y, x0, x1, color, alpha):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0))
    x1 = min(CW, int(x1))
    a = alpha / 255.0
    ia = 1.0 - a
    r, g, b = color
    i = (y * CW + x0) * 3
    for _ in range(x0, x1):
        buf[i] = int(buf[i] * ia + r * a)
        buf[i + 1] = int(buf[i + 1] * ia + g * a)
        buf[i + 2] = int(buf[i + 2] * ia + b * a)
        i += 3


def rect(x, y, w, h, color):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x * SS, (x + w) * SS, color)


def grad_rect(x, y, w, h, top, bottom):
    rows = int(h * SS)
    for k in range(rows):
        t = k / max(1, rows - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        _span(int(y * SS) + k, x * SS, (x + w) * SS, c)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        dy = (yy / SS - cy) / ry
        if abs(dy) >= 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        if alpha == 255:
            _span(yy, (cx - dx) * SS, (cx + dx) * SS, color)
        else:
            _blend_span(yy, (cx - dx) * SS, (cx + dx) * SS, color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def poly(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            if alpha == 255:
                _span(yy, xs[i], xs[i + 1], color)
            else:
                _blend_span(yy, xs[i], xs[i + 1], color, alpha)


def rrect(x, y, w, h, r, color):
    rect(x + r, y, w - 2 * r, h, color)
    rect(x, y + r, w, h - 2 * r, color)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, color)


def line(x1, y1, x2, y2, width, color):
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
    circle(x1, y1, width / 2, color)
    circle(x2, y2, width / 2, color)


def polyline(points, width, color, close=False):
    pts = list(points) + ([points[0]] if close else [])
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], width, color)


def arc(cx, cy, r, a0, a1, width, color, ry=None):
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * r / 6))
    pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, width, color)


def o_ellipse(cx, cy, rx, ry, color, ow=5):
    ellipse(cx, cy, rx + ow / 2, ry + ow / 2, INK)
    ellipse(cx, cy, rx, ry, color)


def o_rrect(x, y, w, h, r, color, ow=5):
    rrect(x - ow / 2, y - ow / 2, w + ow, h + ow, r + ow / 2, INK)
    rrect(x, y, w, h, r, color)


def o_poly(points, color, ow=5):
    poly(points, color)
    polyline(points, ow, INK, close=True)


def shadow(cx, cy, rx, ry=14):
    ellipse(cx, cy, rx, ry, (7, 22, 34), alpha=110)


def eyes(cx, cy, dx, r=11, look=(0, 0), lids=False):
    for s in (-1, 1):
        o_ellipse(cx + s * dx, cy, r, r * 1.15, (255, 255, 255), 3.5)
        circle(cx + s * dx + look[0], cy + look[1], r * 0.42, INK)
        circle(cx + s * dx + look[0] + 2, cy + look[1] - 2, r * 0.15,
               (255, 255, 255))
        if lids:
            arc(cx + s * dx, cy - r * 0.25, r * 0.95, math.pi * 1.08,
                math.pi * 1.92, 4, INK, ry=r * 0.8)


def blush(cx, cy, dx):
    ellipse(cx - dx, cy, 13, 7, (255, 140, 150), alpha=130)
    ellipse(cx + dx, cy, 13, 7, (255, 140, 150), alpha=130)


def smile(cx, cy, r=16, width=5):
    arc(cx, cy - r * 0.35, r, math.pi * 0.15, math.pi * 0.85, width, INK,
        ry=r * 0.75)


def open_mouth(cx, cy, rx=11, ry=14):
    o_ellipse(cx, cy, rx, ry, (90, 30, 40), 3.5)
    ellipse(cx, cy + ry * 0.45, rx * 0.6, ry * 0.35, (240, 120, 130))


def sparkle(cx, cy, r, color=(255, 240, 170)):
    poly([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28), (cx + r, cy),
          (cx + r * 0.28, cy + r * 0.28), (cx, cy + r),
          (cx - r * 0.28, cy + r * 0.28), (cx - r, cy),
          (cx - r * 0.28, cy - r * 0.28)], color)


def snowflake(cx, cy, r, color=(190, 230, 245)):
    for k in range(3):
        a = k * math.pi / 3
        line(cx - r * math.cos(a), cy - r * math.sin(a),
             cx + r * math.cos(a), cy + r * math.sin(a), 3.5, color)


def zzz(x, y, s, color=(170, 220, 250)):
    polyline([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], 5, color)


# ---------------------------------------------------------------- scene
def draw_fridge():
    rect(0, 0, W, H, (8, 12, 30))
    # faint stars / kitchen darkness around the fridge
    for x, y, r in ((28, 90, 3), (990, 140, 3), (40, 880, 2.5),
                    (985, 820, 2.5), (500, 14, 2)):
        circle(x, y, r, (120, 150, 200))
    # outer body + door frame
    o_rrect(52, 30, 920, 964, 48, (205, 226, 238), 7)
    rrect(72, 50, 880, 924, 38, (165, 198, 218))
    # interior cavity
    grad_rect(108, 82, 808, 862, (38, 84, 108), (13, 38, 58))
    # side walls in perspective
    poly([(108, 82), (152, 122), (152, 904), (108, 944)], (52, 104, 130))
    poly([(916, 82), (872, 122), (872, 904), (916, 944)], (30, 68, 92))
    poly([(108, 82), (916, 82), (872, 122), (152, 122)], (66, 122, 148))
    polyline([(152, 122), (872, 122), (872, 904), (152, 904)], 4,
             (90, 150, 175))
    # warm bulb glow (layered, then a soft cone over the back wall)
    for rx, ry, c in ((392, 238, (58, 102, 118)), (314, 196, (92, 128, 126)),
                      (234, 152, (140, 152, 126)), (156, 108, (196, 182, 132))):
        ellipse(512, 322, rx, ry, c)
    poly([(462, 128), (562, 128), (838, 912), (186, 912)],
         (255, 214, 130), alpha=34)
    # shelves
    for y in (336, 704, 908):
        shadow(512, y + 22, 360, 12)
        o_rrect(140, y, 744, 20, 8, (196, 226, 240), 4)
        rect(152, y + 4, 720, 5, (240, 252, 255))
        for x in range(190, 850, 55):
            line(x, y + 15, x + 26, y + 15, 3, (140, 185, 205))
    # condensation + frost
    for x, y in ((170, 200), (205, 270), (845, 250), (820, 560),
                 (175, 600), (855, 760), (230, 150), (790, 160)):
        ellipse(x, y, 5, 8, (185, 232, 250), alpha=170)
        circle(x - 1.5, y - 3, 1.8, (255, 255, 255), alpha=200)
    snowflake(168, 150, 17)
    snowflake(862, 132, 13)
    snowflake(160, 862, 14)
    # bulb
    line(512, 82, 512, 108, 7, INK)
    o_rrect(488, 104, 48, 22, 7, (120, 140, 160), 4)
    o_ellipse(512, 148, 34, 30, (255, 226, 140), 5)
    ellipse(500, 138, 11, 8, (255, 252, 220))
    for a in (-2.6, -2.0, -1.2, -0.5, 0.2, 0.9):
        x1 = 512 + 48 * math.cos(a)
        y1 = 148 + 44 * math.sin(a)
        line(x1, y1, 512 + 66 * math.cos(a), 148 + 60 * math.sin(a), 5,
             (255, 214, 120))
    # clock reading exactly 3:00, top right of the back wall
    o_ellipse(822, 205, 54, 54, (250, 248, 238), 6)
    for k in range(12):
        a = k * math.pi / 6
        r1 = 42 if k % 3 else 38
        line(822 + r1 * math.cos(a), 205 + r1 * math.sin(a),
             822 + 47 * math.cos(a), 205 + 47 * math.sin(a),
             4 if k % 3 == 0 else 2.5, INK)
    line(822, 205, 822, 172, 7, INK)          # minute hand up
    line(822, 205, 856, 205, 8, (220, 60, 60))  # hour hand on 3
    circle(822, 205, 6, INK)
    # handle + hinges on the frame
    o_rrect(934, 330, 20, 210, 9, (130, 160, 185), 4)
    for y in (180, 790):
        o_rrect(40, y, 26, 54, 7, (130, 160, 185), 4)


def draw_top_shelf():
    # sleeping egg carton, left
    shadow(248, 340, 105)
    o_rrect(158, 286, 180, 52, 16, (226, 196, 158), 5)
    for i, x in enumerate((190, 232, 274, 312)):
        o_ellipse(x, 282 - (i % 2) * 6, 25, 32, (255, 246, 226), 4.5)
        arc(x - 9, 282 - (i % 2) * 6, 8, math.pi * 1.1, math.pi * 1.9, 3.5,
            INK, ry=6)
        arc(x + 10, 282 - (i % 2) * 6, 8, math.pi * 1.1, math.pi * 1.9, 3.5,
            INK, ry=6)
    smile(232, 296, 9, 3.5)
    zzz(330, 216, 26)
    zzz(368, 182, 19)
    zzz(398, 156, 13)
    # cheese wedge in sunglasses, far too cool for 3 a.m.
    shadow(492, 340, 92)
    o_poly([(406, 334), (572, 334), (572, 208)], (255, 196, 64), 6)
    poly([(406, 334), (572, 334), (572, 304), (446, 304)], (240, 164, 40))
    for x, y, r in ((516, 314, 15), (550, 282, 11), (480, 322, 9)):
        o_ellipse(x, y, r, r * 0.8, (232, 150, 34), 3.5)
    o_rrect(484, 234, 44, 26, 12, INK, 3)
    o_rrect(534, 234, 38, 26, 12, INK, 3)
    line(528, 244, 534, 244, 6, INK)
    line(496, 240, 510, 240, 4, (160, 220, 250))
    arc(534, 282, 15, math.pi * 0.1, math.pi * 0.6, 5, INK, ry=10)
    line(452, 322, 420, 300, 9, (255, 196, 64))   # arm
    circle(418, 298, 9, (255, 196, 64))
    # jam jar DJ with a pickle-slice record
    shadow(668, 340, 82)
    o_rrect(612, 232, 112, 104, 20, (196, 44, 84), 6)
    o_rrect(604, 212, 128, 30, 10, (255, 210, 90), 5)
    for x in range(620, 724, 18):
        line(x, 216, x, 238, 4, (214, 160, 50))
    ellipse(644, 268, 17, 26, (255, 150, 180), alpha=150)
    eyes(668, 282, 24, 10, look=(3, -2))
    open_mouth(668, 308, 10, 12)
    arc(668, 272, 66, math.pi * 1.02, math.pi * 1.98, 10, INK, ry=58)
    o_rrect(590, 262, 26, 44, 11, (70, 80, 110), 4)
    o_rrect(720, 262, 26, 44, 11, (70, 80, 110), 4)
    o_ellipse(668, 340, 58, 13, (40, 44, 66), 4)   # turntable
    o_ellipse(668, 336, 42, 10, (96, 190, 92), 3.5)
    o_ellipse(668, 336, 13, 4, (210, 245, 190), 2.5)
    line(612, 306, 578, 326, 10, (196, 44, 84))
    circle(576, 328, 9, (196, 44, 84))
    for x, y in ((578, 214), (756, 200), (742, 150)):
        circle(x, y, 8, (255, 220, 120))
        line(x + 8, y, x + 8, y - 26, 4, (255, 220, 120))
        poly([(x + 8, y - 26), (x + 24, y - 20), (x + 8, y - 12)],
             (255, 220, 120))


def draw_milk_guard():
    cx = 238
    shadow(cx, 706, 96, 16)
    # toothpick spear with an olive, planted like a sentry
    line(136, 700, 152, 452, 7, (214, 178, 120))
    o_ellipse(154, 436, 17, 21, (110, 170, 70), 4.5)
    circle(154, 430, 6, (210, 70, 70))
    poly([(152, 452), (182, 466), (150, 480)], (230, 70, 80))
    # legs / boots
    line(cx - 34, 664, cx - 40, 696, 15, (240, 246, 252))
    line(cx + 34, 664, cx + 42, 696, 15, (240, 246, 252))
    o_ellipse(cx - 44, 700, 24, 10, INK, 3)
    o_ellipse(cx + 48, 700, 24, 10, INK, 3)
    # carton body + gable
    o_rrect(cx - 72, 470, 144, 204, 14, (248, 251, 255), 6)
    o_poly([(cx - 72, 472), (cx, 398), (cx + 72, 472)], (225, 240, 252), 6)
    poly([(cx, 398), (cx + 72, 472), (cx, 472)], (196, 222, 244))
    o_rrect(cx - 26, 384, 52, 24, 8, (70, 140, 220), 4)
    # blue label with a droplet, no words needed
    o_rrect(cx - 72, 560, 144, 62, 10, (64, 138, 224), 5)
    poly([(cx - 30, 572), (cx - 13, 596), (cx - 30, 612), (cx - 47, 596)],
         (220, 242, 255))
    circle(cx - 30, 600, 12, (220, 242, 255))
    sparkle(cx + 38, 591, 17, (255, 214, 90))  # guard badge
    # cow spots
    ellipse(cx - 48, 640, 22, 15, (52, 64, 84))
    ellipse(cx + 52, 512, 18, 13, (52, 64, 84))
    # colander helmet
    arc(cx, 452, 62, math.pi, math.pi * 2, 26, (170, 190, 208), ry=44)
    for x, y in ((cx - 36, 424), (cx, 412), (cx + 36, 424),
                 (cx - 18, 436), (cx + 18, 436)):
        circle(x, y, 4.5, (90, 115, 140))
    # stern guard face
    eyes(cx, 516, 27, 12, look=(4, 0))
    line(cx - 44, 492, cx - 14, 502, 7, INK)
    line(cx + 44, 492, cx + 14, 502, 7, INK)
    line(cx - 16, 544, cx + 16, 544, 6, INK)
    # flashlight arm is drawn later, over the meeting (draw_flashlight)
    # other arm saluting
    line(cx - 66, 570, cx - 104, 512, 16, (248, 251, 255))
    circle(cx - 106, 508, 13, (248, 251, 255))


def draw_easel():
    # chart behind the meeting: a fork, crossed out in red
    line(452, 560, 430, 660, 9, (140, 96, 58))
    line(572, 560, 594, 660, 9, (140, 96, 58))
    o_rrect(428, 372, 168, 196, 10, (252, 250, 240), 6)
    # fork pictogram
    for dx in (-18, 0, 18):
        line(512 + dx, 408, 512 + dx, 452, 7, (110, 125, 145))
    arc(512, 452, 24, 0, math.pi, 7, (110, 125, 145), ry=20)
    line(512, 470, 512, 536, 9, (110, 125, 145))
    # red prohibition ring + slash
    arc(512, 472, 72, 0, math.pi * 2, 13, (226, 48, 56), ry=80)
    line(458, 532, 566, 412, 13, (226, 48, 56))
    # agenda ticks under the chart
    for i, y in enumerate((540, 552)):
        line(462, y, 512 + (30 if i == 0 else 8), y, 4, (150, 160, 175))


def container(cx, cy, w, h, body, lid, face_y=None):
    shadow(cx, cy + h / 2 + 8, w * 0.55, 12)
    o_poly([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2),
            (cx + w / 2 - 14, cy + h / 2), (cx - w / 2 + 14, cy + h / 2)],
           body, 6)
    o_rrect(cx - w / 2 - 6, cy - h / 2 - 18, w + 12, 26, 10, lid, 5)
    return cy if face_y is None else face_y


def draw_meeting():
    draw_easel()
    # back row: pizza slice (left) and drumstick tub (right)
    shadow(408, 646, 74, 12)
    o_poly([(356, 520), (462, 520), (409, 652)], (255, 214, 130), 6)
    o_rrect(348, 500, 122, 34, 16, (222, 150, 74), 5)
    poly([(368, 534), (450, 534), (409, 632)], (255, 190, 84))
    for x, y in ((382, 592), (438, 592), (409, 622)):
        o_ellipse(x, y, 13, 11, (214, 62, 56), 3.5)
    eyes(409, 556, 20, 9, look=(3, 2))
    open_mouth(409, 584, 9, 11)
    line(366, 592, 330, 622, 10, (255, 214, 130))
    circle(328, 624, 9, (255, 214, 130))

    fy = container(632, 562, 128, 118, (250, 244, 230), (230, 70, 80))
    # drumstick poking out of the tub, wearing the lid as a hat
    line(664, 496, 696, 452, 13, (255, 246, 226))
    circle(702, 444, 15, (255, 246, 226))
    circle(686, 436, 13, (255, 246, 226))
    o_ellipse(640, 498, 42, 34, (196, 116, 62), 5)
    ellipse(626, 486, 16, 11, (232, 166, 104))
    eyes(632, fy + 2, 24, 10, look=(-4, 0))
    smile(632, fy + 30, 14)
    blush(632, fy + 22, 42)
    line(690, 580, 722, 552, 11, (250, 244, 230))
    circle(724, 550, 10, (250, 244, 230))

    # the table: a pickle-jar lid on a jar pedestal
    o_rrect(452, 640, 120, 62, 14, (120, 180, 96), 5)
    for x, y in ((482, 668), (516, 682), (544, 660)):
        o_ellipse(x, y, 13, 20, (86, 150, 70), 3.5)
    o_ellipse(512, 638, 196, 52, (214, 232, 240), 6)
    o_ellipse(512, 630, 182, 44, (244, 250, 252), 3)
    # agenda papers + thimble mugs on the table
    for x, y, a in ((420, 626, -0.2), (596, 620, 0.25), (512, 652, 0.05)):
        pts = []
        for dx, dy in ((-34, -20), (34, -20), (34, 20), (-34, 20)):
            pts.append((x + dx * math.cos(a) - dy * math.sin(a),
                        y + dx * math.sin(a) + dy * math.cos(a)))
        o_poly(pts, (255, 255, 252), 3)
        for k in (-9, 0, 9):
            line(x - 22, y + k, x + 20, y + k - 4, 3, (150, 165, 185))
    for x, y in ((452, 606), (574, 602)):
        o_rrect(x - 13, y - 16, 26, 30, 6, (230, 70, 80), 4)
        arc(x + 15, y, 9, -math.pi / 2, math.pi / 2, 4, (230, 70, 80))

    # chairman pickle standing on the table, pointer at the chart
    cx, cy = 512, 540
    line(cx - 14, cy + 62, cx - 20, cy + 88, 11, (86, 150, 70))
    line(cx + 14, cy + 62, cx + 22, cy + 88, 11, (86, 150, 70))
    o_ellipse(cx - 24, cy + 92, 16, 7, INK, 2.5)
    o_ellipse(cx + 26, cy + 92, 16, 7, INK, 2.5)
    o_ellipse(cx, cy, 42, 74, (104, 186, 84), 6)
    ellipse(cx - 16, cy - 26, 12, 34, (150, 220, 128), alpha=160)
    for x, y in ((cx + 22, cy - 40), (cx + 28, cy + 6), (cx - 26, cy + 34)):
        circle(x, y, 5, (70, 140, 60))
    # tie
    poly([(cx - 9, cy + 26), (cx + 9, cy + 26), (cx + 5, cy + 62),
          (cx, cy + 72), (cx - 5, cy + 62)], (214, 48, 64))
    eyes(cx, cy - 22, 17, 9.5, look=(-3, -2))
    line(cx - 28, cy - 42, cx - 8, cy - 36, 5, INK)
    line(cx + 28, cy - 42, cx + 8, cy - 36, 5, INK)
    open_mouth(cx, cy + 6, 10, 13)
    # pointer arm up at the crossed-out fork
    line(cx - 38, cy + 8, cx - 84, cy - 44, 12, (104, 186, 84))
    circle(cx - 86, cy - 46, 10, (104, 186, 84))
    line(cx - 86, cy - 46, cx - 58, cy - 118, 5, (214, 178, 120))
    line(cx + 38, cy + 10, cx + 76, cy + 40, 12, (104, 186, 84))
    circle(cx + 78, cy + 42, 10, (104, 186, 84))

    # front row: noodle takeout box (left), soup pot (right)
    fy = container(392, 660, 126, 96, (252, 250, 244), (64, 138, 224))
    poly([(352, 640), (432, 640), (424, 700), (360, 700)], (255, 226, 170))
    for x in (368, 392, 416):
        arc(x, 652, 11, math.pi, math.pi * 2, 5, (240, 190, 90), ry=16)
    eyes(392, fy - 2, 23, 10, look=(4, -2))
    smile(392, fy + 24, 13)
    line(338, 668, 306, 640, 10, (252, 250, 244))
    circle(304, 638, 9, (252, 250, 244))

    shadow(640, 712, 80, 12)
    o_rrect(572, 622, 136, 82, 18, (96, 120, 150), 6)
    o_ellipse(640, 622, 68, 20, (255, 166, 66), 5)
    for x, y in ((612, 618), (648, 626), (672, 616)):
        circle(x, y, 8, (255, 214, 130))
    arc(640, 606, 30, math.pi, math.pi * 2, 8, (70, 90, 118), ry=22)
    eyes(640, 656, 24, 10, look=(-4, -2))
    open_mouth(640, 682, 10, 12)
    for x in (618, 640, 662):  # steam curls
        arc(x, 586, 10, math.pi * 0.9, math.pi * 2.1, 4,
            (210, 238, 250), ry=18)


def draw_cake():
    cx = 806
    shadow(cx, 706, 104, 16)
    # crumb trail sneaking away from the plate
    for x, y, r in ((716, 700, 6), (688, 688, 5), (664, 700, 4),
                    (700, 716, 4), (736, 688, 5)):
        circle(x, y, r, (240, 205, 150))
    # plate + stand
    line(cx, 676, cx, 700, 12, (170, 195, 215))
    o_ellipse(cx, 702, 52, 11, (170, 195, 215), 4)
    o_ellipse(cx, 676, 112, 24, (238, 246, 252), 5)
    # cake body with layers
    o_rrect(cx - 88, 540, 176, 132, 22, (255, 240, 226), 6)
    rect(cx - 88, 586, 176, 20, (255, 150, 178))
    rect(cx - 88, 632, 176, 18, (255, 190, 120))
    polyline([(cx - 88, 540), (cx + 88, 540), (cx + 88, 672),
              (cx - 88, 672)], 5, INK, close=True)
    # the missing slice: a dark empty wedge cut out of the front,
    # only a thin sponge edge left along the cut
    o_poly([(cx - 88, 556), (cx - 2, 606), (cx - 88, 664)],
           (74, 44, 40), 5)
    polyline([(cx - 88, 556), (cx - 2, 606), (cx - 88, 664)], 9,
             (255, 222, 170))
    polyline([(cx - 88, 556), (cx - 2, 606), (cx - 88, 664)], 3.5, INK)
    for x, y in ((cx - 66, 584), (cx - 44, 604), (cx - 66, 632)):
        circle(x, y, 4.5, (214, 120, 90))
    # frosting cap with drips + cherries
    o_ellipse(cx, 540, 92, 30, (255, 150, 178), 5)
    for x, d in ((-70, 34), (-38, 48), (0, 30), (38, 52), (70, 36)):
        o_rrect(cx + x - 13, 540, 26, d, 12, (255, 150, 178), 4)
    for x in (-56, 0, 56):
        circle(cx + x, 516, 15, (214, 40, 64))
        circle(cx + x - 5, 510, 4.5, (255, 190, 200))
        arc(cx + x + 4, 504, 12, math.pi * 1.1, math.pi * 1.9, 3.5,
            (90, 140, 70), ry=10)
    # halo of innocence
    arc(cx + 6, 470, 46, 0, math.pi * 2, 9, (255, 224, 110), ry=15)
    sparkle(cx - 66, 462, 14)
    sparkle(cx + 78, 486, 11)
    # whistling, eyes sliding away, frosting on the cheek
    eyes(cx + 30, 600, 24, 11, look=(-6, -3))
    circle(cx + 6, 634, 9, (255, 150, 178))
    circle(cx + 16, 642, 6, (255, 150, 178))
    o_ellipse(cx + 38, 638, 8, 10, (255, 252, 248), 3.5)
    for x, y in ((cx + 66, 612), (cx + 84, 594)):
        circle(x, y, 5, (210, 238, 250))
    blush(cx + 30, 622, 46)
    # arm hiding the guilty fork behind its back
    line(cx + 86, 610, cx + 118, 648, 13, (255, 240, 226))
    circle(cx + 120, 650, 11, (255, 240, 226))
    line(cx + 120, 650, cx + 132, 596, 6, (150, 165, 185))
    for dx in (-8, 0, 8):
        line(cx + 132 + dx, 596, cx + 132 + dx, 572, 4.5, (150, 165, 185))


def draw_flashlight():
    # milk's flashlight, drawn over the meeting: a guard's beam raking
    # down onto a suspicious crumb trail on the shelf
    poly([(372, 626), (318, 708), (452, 708), (392, 642)],
         (255, 236, 160), alpha=100)
    ellipse(386, 704, 62, 11, (255, 240, 180), alpha=130)
    for x, y, r in ((356, 700, 6), (388, 706, 5), (420, 698, 6),
                    (404, 690, 4)):
        circle(x, y, r, (240, 205, 150))
    line(304, 592, 352, 626, 16, (248, 251, 255))
    circle(354, 628, 13, (248, 251, 255))
    o_poly([(348, 608), (384, 622), (376, 652), (342, 638)],
           (255, 196, 64), 4.5)
    ellipse(380, 637, 7, 13, (255, 246, 200))


def draw_bottom():
    # crisper drawer glass
    rrect(152, 736, 720, 168, 18, (120, 190, 220))
    grad_rect(160, 744, 704, 152, (44, 96, 124), (20, 54, 78))
    # carrot doing yoga on a lettuce mat
    o_ellipse(258, 884, 92, 20, (110, 205, 110), 4)
    o_ellipse(258, 878, 70, 15, (150, 230, 140), 3)
    o_poly([(232, 772), (284, 772), (258, 884)], (255, 138, 54), 6)
    for y, w in ((800, 17), (828, 12), (852, 8)):
        line(258 - w, y, 258 + w, y, 5, (214, 96, 36))
    for a in (-0.7, -0.25, 0.25, 0.7):
        line(258, 772, 258 + 52 * math.sin(a), 772 - 46 * math.cos(a), 9,
             (84, 190, 84))
    eyes(258, 806, 15, 8, lids=True)
    smile(258, 826, 10, 4)
    line(240, 812, 206, 772, 11, (255, 138, 54))   # yoga arms up
    line(276, 812, 310, 772, 11, (255, 138, 54))
    circle(204, 770, 9, (255, 138, 54))
    circle(312, 770, 9, (255, 138, 54))
    # pickles' poker game around a bottle cap
    o_ellipse(512, 852, 86, 26, (214, 170, 70), 5)
    o_ellipse(512, 846, 72, 20, (240, 200, 100), 3)
    for x, y, lean in ((420, 816, -14), (512, 792, 0), (604, 816, 14)):
        shadow(x, 884, 40, 9)
        o_ellipse(x, y + 34, 30, 56, (104, 186, 84), 5)
        ellipse(x - 11, y + 14, 8, 24, (150, 220, 128), alpha=150)
        eyes(x + lean // 3, y + 16, 13, 8, look=(0, 3))
        line(x - 10, y + 40, x + 10, y + 40, 4.5, INK)
        # cards fanned in front
        for k, a in enumerate((-0.35, 0.0, 0.35)):
            px = x + lean + (k - 1) * 20
            py = y + 66
            pts = []
            for dx, dy in ((-13, -19), (13, -19), (13, 19), (-13, 19)):
                pts.append((px + dx * math.cos(a) - dy * math.sin(a),
                            py + dx * math.sin(a) + dy * math.cos(a)))
            o_poly(pts, (255, 255, 252), 3)
            circle(px, py, 5, (214, 48, 64) if k != 1 else INK)
    for x, y, c in ((486, 842, (230, 70, 80)), (512, 852, (64, 138, 224)),
                    (538, 842, (255, 210, 90))):
        o_ellipse(x, y, 15, 7, c, 3)
    # ketchup gossiping to mustard, heart bubble
    for cx, body, cap in ((742, (226, 52, 60), (255, 240, 230)),
                          (828, (255, 196, 64), (226, 52, 60))):
        shadow(cx, 896, 44, 10)
        o_rrect(cx - 34, 796, 68, 96, 18, body, 5)
        o_poly([(cx - 20, 798), (cx + 20, 798), (cx + 9, 762),
                (cx - 9, 762)], body, 5)
        o_rrect(cx - 11, 742, 22, 24, 6, cap, 4)
        ellipse(cx - 16, 830, 9, 26, (255, 255, 255), alpha=110)
    eyes(742, 832, 15, 8.5, look=(5, 0))
    open_mouth(756, 856, 8, 10)
    line(774, 852, 800, 852, 10, (226, 52, 60))   # whispering arm
    eyes(828, 832, 15, 8.5, look=(-5, -2))
    o_ellipse(828, 858, 8, 10, (90, 30, 40), 3)
    blush(828, 850, 26)
    o_ellipse(788, 724, 34, 26, (255, 252, 248), 4)
    poly([(772, 744), (758, 764), (788, 748)], (255, 252, 248))
    # heart in the bubble
    circle(778, 720, 10, (240, 90, 120))
    circle(798, 720, 10, (240, 90, 120))
    poly([(769, 726), (807, 726), (788, 748)], (240, 90, 120))
    # drawer glass sheen + handle, over everything in the drawer
    poly([(220, 744), (330, 744), (240, 896), (160, 896)],
         (220, 245, 255), alpha=36)
    poly([(620, 744), (680, 744), (600, 896), (556, 896)],
         (220, 245, 255), alpha=28)
    o_rrect(442, 730, 140, 18, 9, (196, 226, 240), 4)


def draw():
    draw_fridge()
    draw_top_shelf()
    draw_milk_guard()
    draw_meeting()
    draw_cake()
    draw_flashlight()
    draw_bottom()
    # a few sparkles in the bulb light
    sparkle(356, 210, 13)
    sparkle(664, 168, 11)
    sparkle(512, 262, 9)


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] +
                          buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] +
                          buf[i1 + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    pixels = downscale()
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png", pixels)
    except OSError:
        write_png("entry.png", pixels)


if __name__ == "__main__":
    main()
