# -*- coding: utf-8 -*-
"""Улица, 0–3 с: фасад бара вечером, неоновая вывеска «OFF-topic»
(буква «m» во втором слове подмигивает), плавный наезд камеры на дверь.

Мир рисуется в 960x540 логических пикселей (2 px на экранный пиксель при zoom=1).
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import FONTS, WINK_STREET

WW, WH = 960, 540
OUT = (20, 13, 16)
NEON_ON = (255, 78, 112)
NEON_CORE = (255, 214, 222)
NEON_OFF = (92, 40, 60)


def R(d, x, y, w, h, c):
    if w > 0 and h > 0:
        d.rectangle([int(x), int(y), int(x) + int(w) - 1, int(y) + int(h) - 1], fill=c)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c[:3])


# ============================================================================
#  Небо, дальние дома, луна
# ============================================================================
def _draw_sky(im, rng):
    d = ImageDraw.Draw(im)
    top = (9, 14, 34)
    mid = (20, 30, 66)
    bot = (44, 44, 92)
    for y in range(0, 380):
        k = min(1.0, y / 340.0)
        if k < 0.55:
            t = k / 0.55
            c = tuple(int(top[i] + (mid[i] - top[i]) * t) for i in range(3))
        else:
            t = (k - 0.55) / 0.45
            c = tuple(int(mid[i] + (bot[i] - mid[i]) * t) for i in range(3))
        R(d, 0, y, WW, 1, c)
    # звёзды
    for _ in range(150):
        x = rng.randint(0, WW - 1)
        y = rng.randint(4, 250)
        b = rng.random()
        c = (236, 236, 255) if b > 0.5 else ((170, 186, 230) if b > 0.2 else (110, 124, 176))
        R(d, x, y, 1, 1, c)
    for (x, y) in [(70, 40), (182, 86), (256, 30), (352, 64), (600, 42), (704, 104), (770, 34),
                   (904, 92), (128, 140), (430, 24), (530, 118), (862, 150)]:
        R(d, x, y, 2, 2, (240, 244, 255))
        R(d, x - 1, y + 1, 4, 1, (150, 170, 226))
        R(d, x + 1, y - 1, 1, 4, (150, 170, 226))
    # луна (серп)
    mx, my, mr = 836, 78, 24
    for y in range(-mr, mr + 1):
        for x in range(-mr, mr + 1):
            if x * x + y * y <= mr * mr:
                R(d, mx + x, my + y, 1, 1, (246, 232, 176))
    for y in range(-mr, mr + 1):
        for x in range(-mr, mr + 1):
            if x * x + y * y <= mr * mr and (x - 11) * (x - 11) + (y + 4) * (y + 4) <= mr * mr:
                R(d, mx + x, my + y, 1, 1, (0, 0, 0, 0))
    # закрасим «выкушенную» часть небом заново (проще: рисуем серп пиксельно)
    _crescent(im, mx, my, mr)


def _crescent(im, mx, my, mr):
    px = im.load()
    for y in range(my - mr, my + mr + 1):
        for x in range(mx - mr, mx + mr + 1):
            dx, dy = x - mx, y - my
            if dx * dx + dy * dy <= mr * mr:
                inside = (dx - 11) * (dx - 11) + (dy + 4) * (dy + 4) <= mr * mr
                if inside:
                    k = min(1.0, max(0.0, y / 340.0))
                    if k < 0.55:
                        t = k / 0.55
                        a, b = (9, 14, 34), (20, 30, 66)
                    else:
                        t = (k - 0.55) / 0.45
                        a, b = (20, 30, 66), (44, 44, 92)
                    px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
                else:
                    px[x, y] = (248, 236, 186)


def _draw_skyline(im, rng):
    d = ImageDraw.Draw(im)
    # дальний ряд
    x = -10
    while x < WW + 10:
        w = rng.randint(44, 86)
        h = rng.randint(70, 150)
        top = 352 - h
        R(d, x, top, w, 420 - top, (22, 28, 58))
        R(d, x, top, w, 2, (32, 40, 78))
        # окна
        for wy in range(top + 8, 350, 12):
            for wx in range(x + 6, x + w - 6, 10):
                r = rng.random()
                if r < 0.28:
                    c = (246, 196, 104) if r < 0.2 else (128, 164, 224)
                    R(d, wx, wy, 3, 4, c)
                elif r < 0.36:
                    R(d, wx, wy, 3, 4, (40, 50, 92))
        x += w + rng.randint(2, 12)
    # ближний ряд (низкие дома по краям)
    for (x0, w, h) in [(-10, 122, 196), (778, 200, 188), (60, 60, 150), (858, 60, 140)]:
        top = 446 - h
        R(d, x0, top, w, h + 6, (29, 35, 66))
        R(d, x0, top, w, 3, (45, 54, 94))
        for wy in range(top + 14, 430, 18):
            for wx in range(x0 + 10, x0 + w - 10, 16):
                r = rng.random()
                if r < 0.34:
                    R(d, wx, wy, 6, 8, (244, 190, 98) if r < 0.25 else (120, 152, 210))
                    R(d, wx, wy, 6, 2, (255, 222, 150) if r < 0.25 else (160, 188, 236))
                else:
                    R(d, wx, wy, 6, 8, (22, 27, 54))


# ============================================================================
#  Здание бара
# ============================================================================
def _draw_building(im, rng):
    d = ImageDraw.Draw(im)
    X0, X1 = 126, 834
    # задняя стенка/крыша
    R(d, X0 - 6, 118, X1 - X0 + 12, 40, (24, 17, 28))
    # труба и вентиляция на крыше
    R(d, 220, 96, 30, 28, (24, 17, 28))
    R(d, 220, 96, 30, 3, (48, 36, 52))
    R(d, 686, 86, 44, 40, (24, 17, 28))
    R(d, 686, 86, 44, 3, (48, 36, 52))
    R(d, 694, 74, 28, 12, (32, 24, 38))
    R(d, 694, 74, 28, 2, (58, 44, 62))
    # кирпичная стена
    brick_cols = [(96, 48, 44), (108, 56, 50), (88, 43, 40), (114, 62, 54), (100, 50, 46)]
    R(d, X0, 146, X1 - X0, 300, (62, 33, 32))
    row = 0
    y = 146
    while y < 446:
        bh = 11
        off = 0 if row % 2 == 0 else 14
        for x in range(X0 + off - 28, X1, 28):
            c = rng.choice(brick_cols)
            xa, xb = max(X0, x + 1), min(X1, x + 27)
            if xb > xa:
                R(d, xa, y, xb - xa, min(bh - 1, 446 - y), c)
                if rng.random() < 0.18:
                    R(d, xa, y, xb - xa, 1, shade(c, 1.22))
        y += bh
        row += 1
    # тень под карнизом
    R(d, X0, 146, X1 - X0, 5, (54, 28, 28))
    R(d, X0, 151, X1 - X0, 2, (68, 36, 34))
    # угловые пилястры
    for px in (X0, X1 - 18):
        R(d, px - 2, 146, 22, 300, OUT)
        R(d, px, 146, 18, 300, (74, 40, 44))
        R(d, px, 146, 2, 300, (108, 62, 62))
        R(d, px + 14, 146, 4, 300, (52, 28, 34))
        for by in range(160, 440, 22):
            R(d, px + 2, by, 12, 1, (58, 31, 36))
    # карниз
    R(d, X0 - 10, 132, X1 - X0 + 20, 16, OUT)
    R(d, X0 - 8, 134, X1 - X0 + 16, 4, (86, 54, 56))
    R(d, X0 - 8, 138, X1 - X0 + 16, 6, (58, 36, 42))
    R(d, X0 - 8, 134, X1 - X0 + 16, 1, (128, 84, 82))
    R(d, X0 - 12, 143, X1 - X0 + 24, 7, OUT)
    R(d, X0 - 12, 144, X1 - X0 + 24, 3, (70, 46, 52))
    for x in range(X0 - 4, X1 + 4, 16):
        R(d, x, 147, 8, 4, (88, 60, 66))
        R(d, x, 150, 8, 1, (38, 24, 30))

    # балкончик/вывеска: кронштейны
    for bx in (268, 692):
        R(d, bx - 3, 164, 6, 12, OUT)
        R(d, bx - 2, 164, 4, 12, (44, 40, 52))
        R(d, bx - 2, 164, 1, 12, (84, 80, 100))

    # ---- окна ----
    _window(im, 154, 270, 392, 414, rng, variant=0)
    _window(im, 568, 270, 806, 414, rng, variant=1)
    # цветочные ящики
    _flower_box(im, 156, 392, 414, rng, 11)
    _flower_box(im, 570, 806, 414, rng, 23)
    # ---- дверь ----
    _door(im)
    # фонари у двери
    _wall_lantern(im, 402, 326)
    _wall_lantern(im, 558, 326)


def _interior_glass(im, x0, y0, x1, y1, rng, variant=0):
    """Тёплое нутро бара за стеклом: градиент, полки, бутылки, лампы, стойка."""
    d = ImageDraw.Draw(im)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    for y in range(y0, y1 + 1):
        k = (y - y0) / max(1, h - 1)
        if k < 0.45:
            t = k / 0.45
            a, b = (255, 222, 140), (252, 176, 86)
        else:
            t = (k - 0.45) / 0.55
            a, b = (252, 176, 86), (226, 124, 58)
        R(d, x0, y, w, 1, tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    # полки с бутылками (силуэты)
    shelves = [y0 + int(h * 0.30), y0 + int(h * 0.58)]
    for si, sy in enumerate(shelves):
        R(d, x0, sy, w, 2, (150, 74, 34))
        R(d, x0, sy + 2, w, 1, (110, 52, 26))
        bx = x0 + 4
        while bx < x1 - 6:
            bw = rng.choice([4, 5, 5, 6])
            bh = rng.randint(12, 22)
            bc = rng.choice([(150, 70, 34), (118, 52, 28), (176, 92, 44), (132, 60, 32), (92, 46, 28)])
            R(d, bx, sy - bh, bw, bh, bc)
            R(d, bx + 1, sy - bh - 3, max(1, bw - 2), 3, bc)
            R(d, bx, sy - bh, 1, bh, shade(bc, 1.3))
            if rng.random() < 0.65:
                R(d, bx + 1, sy - bh + rng.randint(4, 8), max(1, bw - 2), 4, rng.choice([(246, 222, 160), (214, 76, 56), (242, 190, 84), (60, 120, 84)]))
            bx += bw + rng.choice([3, 4, 5, 6])
    # подвесные лампы
    lamps = [x0 + int(w * 0.22), x0 + int(w * 0.55), x0 + int(w * 0.84)] if variant == 0 else \
            [x0 + int(w * 0.16), x0 + int(w * 0.46), x0 + int(w * 0.78)]
    for i, lx in enumerate(lamps):
        ly = y0 + 22 + (i % 2) * 6
        R(d, lx, y0, 1, ly - y0, (96, 42, 24))
        for j in range(7):
            hw = 2 + (j * 4) // 6
            R(d, lx - hw, ly + j, 2 * hw + 1, 1, (112, 52, 26))
        R(d, lx - 3, ly + 7, 7, 4, (255, 240, 190))
        R(d, lx - 2, ly + 8, 5, 3, (255, 252, 232))
        R(d, lx - 4, ly + 11, 9, 1, (255, 214, 130))
    # стойка внизу
    cy = y1 - int(h * 0.20)
    R(d, x0, cy, w, 4, (182, 96, 44))
    R(d, x0, cy, w, 1, (240, 160, 84))
    R(d, x0, cy + 4, w, y1 - cy - 3, (92, 44, 26))
    for px in range(x0 + 8, x1 - 8, 22):
        R(d, px, cy + 8, 14, y1 - cy - 14, (74, 34, 22))
        R(d, px, cy + 8, 14, 1, (112, 54, 30))
    # кружки/стаканы на стойке
    for _ in range(7 if variant == 0 else 6):
        gx = rng.randint(x0 + 6, x1 - 12)
        R(d, gx, cy - 7, 5, 7, (240, 224, 180))
        R(d, gx, cy - 7, 5, 2, (255, 244, 214))
        R(d, gx + 4, cy - 5, 1, 4, (176, 148, 100))
    # отражения на стекле
    for i in range(5):
        R(d, x0 + 14 + i, y1 - 24 - i * 3, 1, 14, (255, 244, 208))
        R(d, x0 + 60 + i, y1 - 30 - i * 3, 1, 10, (255, 236, 190))
    for i in range(4):
        R(d, x1 - 30 + i, y0 + 22 + i * 3, 1, 16, (255, 240, 200))


def _window(im, x0, y0, x1, y1, rng, variant=0):
    d = ImageDraw.Draw(im)
    # рама
    R(d, x0 - 8, y0 - 8, x1 - x0 + 17, y1 - y0 + 25, OUT)
    R(d, x0 - 6, y0 - 6, x1 - x0 + 13, y1 - y0 + 14, (54, 30, 32))
    R(d, x0 - 6, y0 - 6, x1 - x0 + 13, 3, (104, 62, 58))
    R(d, x0 - 6, y0 - 6, 3, y1 - y0 + 14, (86, 50, 50))
    R(d, x0 - 6, y1 + 6, x1 - x0 + 13, 2, (30, 17, 20))
    # стекло
    _interior_glass(im, x0, y0, x1, y1, rng, variant)
    # переплёт: 2 вертикальных + 1 горизонтальный
    for mx in (x0 + (x1 - x0) // 3, x0 + 2 * (x1 - x0) // 3):
        R(d, mx - 4, y0, 8, y1 - y0 + 1, OUT)
        R(d, mx - 3, y0, 6, y1 - y0 + 1, (54, 30, 32))
        R(d, mx - 3, y0, 2, y1 - y0 + 1, (104, 62, 58))
    my = y1 - int((y1 - y0) * 0.26)
    R(d, x0, my - 3, x1 - x0 + 1, 7, OUT)
    R(d, x0, my - 2, x1 - x0 + 1, 5, (54, 30, 32))
    R(d, x0, my - 2, x1 - x0 + 1, 1, (104, 62, 58))
    # внутренняя тень рамы на стекле
    R(d, x0, y0, x1 - x0 + 1, 2, (214, 128, 62))
    # подоконник
    R(d, x0 - 12, y1 + 1, x1 - x0 + 25, 3, (128, 78, 62))
    R(d, x0 - 12, y1 + 4, x1 - x0 + 25, 5, (62, 36, 36))
    R(d, x0 - 12, y1 + 8, x1 - x0 + 25, 2, OUT)


def _flower_box(im, x0, x1, y1, rng, seed):
    d = ImageDraw.Draw(im)
    rng = random.Random(seed)
    bx0, bx1 = x0 - 4, x1 + 4
    top = y1 + 11
    R(d, bx0, top, bx1 - bx0 + 1, 20, OUT)
    R(d, bx0 + 2, top + 2, bx1 - bx0 - 3, 16, (86, 46, 40))
    R(d, bx0 + 2, top + 2, bx1 - bx0 - 3, 2, (128, 74, 56))
    for px in range(bx0 + 12, bx1 - 6, 18):
        R(d, px, top + 5, 2, 13, (64, 34, 32))
    # листва
    for _ in range(int((bx1 - bx0) * 0.9)):
        lx = rng.randint(bx0 + 2, bx1 - 5)
        ly = top - rng.randint(0, 12) + rng.randint(0, 8)
        c = rng.choice([(32, 92, 62), (44, 118, 74), (60, 144, 84), (24, 72, 52), (84, 160, 86)])
        R(d, lx, ly, rng.choice([2, 3, 4]), rng.choice([2, 2, 3]), c)
    # цветы
    flowers = [(96, 40, 44), (244, 192, 74), (238, 128, 152), (250, 232, 208)]
    for _ in range(int((bx1 - bx0) / 16)):
        fx = rng.randint(bx0 + 6, bx1 - 8)
        fy = top - rng.randint(2, 12)
        c = rng.choice(flowers)
        R(d, fx, fy, 1, 3, (40, 104, 66))
        R(d, fx - 1, fy, 3, 1, c)
        R(d, fx, fy - 1, 1, 3, c)
        R(d, fx, fy, 1, 1, (255, 244, 180))
    # свисающие листья
    for _ in range(14):
        lx = rng.randint(bx0 + 4, bx1 - 6)
        R(d, lx, top + 4 + rng.randint(0, 16), 2, 3, rng.choice([(32, 92, 62), (44, 118, 74), (24, 72, 52)]))


def _door(im):
    d = ImageDraw.Draw(im)
    # внешняя рама
    R(d, 414, 280, 132, 168, OUT)
    R(d, 418, 284, 124, 160, (62, 36, 34))
    R(d, 418, 284, 124, 3, (112, 68, 58))
    R(d, 418, 284, 3, 160, (90, 52, 48))
    # фрамуга (стекло над дверью)
    R(d, 426, 292, 108, 30, OUT)
    _interior_glass(im, 429, 295, 530, 318, random.Random(5), variant=0)
    for i in range(6):
        R(d, 444 + i, 314 - i, 1, 8, (255, 240, 204))
        R(d, 486 + i, 316 - i, 1, 8, (255, 236, 190))
    # перекладина
    R(d, 418, 326, 124, 6, OUT)
    R(d, 420, 327, 120, 4, (92, 54, 42))
    R(d, 420, 327, 120, 1, (140, 88, 62))
    # створки
    for li, (lx0, lx1) in enumerate([(424, 477), (483, 536)]):
        R(d, lx0, 334, lx1 - lx0 + 1, 112, OUT)
        R(d, lx0 + 2, 336, lx1 - lx0 - 3, 108, (112, 62, 38))
        R(d, lx0 + 2, 336, 2, 108, (150, 88, 52))
        R(d, lx0 + 2, 336, lx1 - lx0 - 3, 2, (156, 92, 54))
        # стекло створки
        gx0, gx1, gy0, gy1 = lx0 + 8, lx1 - 8, 342, 394
        R(d, gx0 - 2, gy0 - 2, gx1 - gx0 + 5, gy1 - gy0 + 5, OUT)
        for y in range(gy0, gy1 + 1):
            k = (y - gy0) / (gy1 - gy0)
            c = (int(255 - 24 * k), int(216 - 64 * k), int(132 - 60 * k))
            R(d, gx0, y, gx1 - gx0 + 1, 1, c)
        # силуэты внутри: стойка и лампа
        R(d, gx0, gy1 - 12, gx1 - gx0 + 1, 2, (176, 88, 42))
        R(d, gx0, gy1 - 10, gx1 - gx0 + 1, 11, (128, 60, 34))
        for bx in range(gx0 + 5, gx1 - 6, 9):
            R(d, bx, gy1 - 24, 4, 12, (176, 86, 42))
            R(d, bx + 1, gy1 - 27, 2, 3, (176, 86, 42))
        R(d, gx0 + 12, gy0, 1, 10, (110, 50, 28))
        for j in range(5):
            R(d, gx0 + 12 - 1 - (j * 3) // 4, gy0 + 10 + j, 3 + (j * 3) // 2, 1, (116, 54, 28))
        R(d, gx0 + 10, gy0 + 15, 5, 3, (255, 248, 220))
        # блики на стекле
        for i in range(5):
            R(d, gx0 + 6 + i, gy1 - 8 - i * 3, 1, 12, (255, 244, 212))
            R(d, gx0 + 18 + i, gy0 + 8 + i * 3, 1, 10, (255, 240, 200))
        # филёнка внизу
        R(d, lx0 + 8, 402, lx1 - lx0 - 15, 32, OUT)
        R(d, lx0 + 10, 404, lx1 - lx0 - 19, 28, (92, 50, 32))
        R(d, lx0 + 10, 404, lx1 - lx0 - 19, 2, (136, 78, 48))
        R(d, lx0 + 10, 430, lx1 - lx0 - 19, 2, (66, 36, 24))
        R(d, lx0 + 10, 404, 2, 28, (126, 72, 44))
        # латунная накладка внизу
        R(d, lx0 + 4, 437, lx1 - lx0 - 7, 6, OUT)
        R(d, lx0 + 6, 438, lx1 - lx0 - 11, 4, (150, 98, 44))
        R(d, lx0 + 6, 438, lx1 - lx0 - 11, 1, (232, 176, 84))
    # ручки
    for hx in (470, 490):
        R(d, hx - 2, 378, 5, 20, OUT)
        R(d, hx - 1, 379, 3, 18, (232, 184, 88))
        R(d, hx - 1, 379, 1, 18, (255, 228, 148))
        R(d, hx - 1, 394, 3, 3, (168, 114, 48))
        R(d, hx - 1, 383, 3, 2, (168, 114, 48))
    # порог-ступенька
    R(d, 404, 446, 152, 6, OUT)
    R(d, 406, 447, 148, 2, (126, 120, 148))
    R(d, 406, 449, 148, 2, (84, 80, 108))
    R(d, 392, 452, 176, 6, OUT)
    R(d, 394, 453, 172, 2, (110, 104, 134))
    R(d, 394, 455, 172, 2, (72, 68, 96))


def _wall_lantern(im, x, y):
    d = ImageDraw.Draw(im)
    # кронштейн
    R(d, x - 2, y + 22, 5, 16, OUT)
    R(d, x - 1, y + 22, 3, 16, (40, 36, 48))
    R(d, x - 1, y + 22, 1, 16, (78, 72, 92))
    # колпак
    R(d, x - 7, y, 15, 2, OUT)
    R(d, x - 5, y - 3, 11, 3, OUT)
    R(d, x - 4, y - 2, 9, 2, (52, 46, 60))
    R(d, x - 6, y + 2, 13, 2, (64, 56, 70))
    # стекло
    R(d, x - 8, y + 4, 17, 18, OUT)
    R(d, x - 6, y + 5, 13, 16, (255, 222, 140))
    R(d, x - 4, y + 6, 9, 14, (255, 244, 200))
    R(d, x - 2, y + 8, 5, 10, (255, 252, 232))
    # рёбра
    R(d, x - 1, y + 5, 2, 16, (176, 112, 52))
    R(d, x - 6, y + 5, 1, 16, (176, 112, 52))
    R(d, x + 5, y + 5, 1, 16, (176, 112, 52))
    # низ
    R(d, x - 7, y + 21, 15, 2, OUT)
    R(d, x - 4, y + 23, 9, 2, (52, 46, 60))


# ============================================================================
#  Тротуар, дорога, фонарь, кусты, штендер, кот
# ============================================================================
def _draw_street(im, rng):
    d = ImageDraw.Draw(im)
    # тротуар
    for y in range(446, 486):
        k = (y - 446) / 40.0
        c = (int(64 + 8 * k), int(62 + 6 * k), int(92 + 8 * k))
        R(d, 0, y, WW, 1, c)
    for x in range(-20, WW + 40, 54):
        R(d, x, 446, 2, 40, (44, 44, 70))
    for row, y in enumerate((454, 464, 474)):
        R(d, 0, y, WW, 2, (46, 46, 72))
        for x in range(-40 + (row % 2) * 27, WW + 40, 54):
            R(d, x, y, 2, 10, (46, 46, 72))
    R(d, 0, 446, WW, 2, (138, 134, 164))
    R(d, 0, 448, WW, 1, (86, 84, 116))
    # бордюр
    R(d, 0, 484, WW, 3, (150, 146, 176))
    R(d, 0, 487, WW, 4, (70, 68, 98))
    R(d, 0, 491, WW, 2, (26, 24, 40))
    # дорога
    for y in range(493, WH):
        k = (y - 493) / 47.0
        c = (int(30 + 6 * k), int(32 + 6 * k), int(56 + 8 * k))
        R(d, 0, y, WW, 1, c)
    for _ in range(70):
        y = rng.randint(496, WH - 2)
        x = rng.randint(0, WW - 30)
        R(d, x, y, rng.randint(6, 26), 1, (42, 46, 74) if rng.random() < 0.6 else (22, 24, 44))
    # разметка-лужи с отражением неона
    for (px0, px1, py0, py1) in [(350, 640, 504, 530), (120, 250, 512, 528), (700, 820, 508, 524)]:
        for y in range(py0, py1 + 1):
            t = (y - py0) / (py1 - py0)
            half = (px1 - px0) / 2 * math.sin(math.pi * (0.12 + 0.88 * t))
            cx = (px0 + px1) / 2
            xa, xb = int(cx - half), int(cx + half)
            R(d, xa, y, xb - xa + 1, 1, (26, 36, 76))
        for i in range(10):
            yy = rng.randint(py0 + 2, py1 - 1)
            xx = rng.randint(px0 + 20, px1 - 40)
            c = rng.choice([(236, 88, 116), (255, 136, 152), (250, 178, 92), (255, 208, 150), (120, 148, 236)])
            R(d, xx, yy, rng.randint(8, 30), 1, c)
    # тёплые пятна света на тротуаре под окнами и дверью
    for (cx, rw) in [(273, 120), (687, 120), (480, 62)]:
        for i, a in enumerate([0.10, 0.14, 0.2, 0.26, 0.18, 0.10]):
            yy = 452 + i * 5
            hw = int(rw * (1.0 - i * 0.12))
            ov = Image.new("RGBA", (WW, WH), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.rectangle([cx - hw, yy, cx + hw, yy + 4], fill=(255, 190, 96, int(255 * a)))
            im.alpha_composite(ov) if im.mode == "RGBA" else None
    # тёплые мазки вручную (без alpha-композита)
    for (cx, rw) in [(273, 118), (687, 118), (480, 58)]:
        for i, off in enumerate(range(0, 26, 4)):
            yy = 456 + off
            hw = int(rw * (1.0 - off / 34.0))
            for x in range(cx - hw, cx + hw, 3):
                xa, xb = max(0, x), min(WW, x + 2)
                c = im.getpixel((min(WW - 1, max(0, x)), yy))
                nc = (min(255, int(c[0] * 1.16 + 22)), min(255, int(c[1] * 1.10 + 12)), int(c[2] * 0.95 + 4))
                for y2 in range(yy, min(486, yy + 4)):
                    c2 = im.getpixel((min(WW - 1, max(0, x)), y2))
                    im.putpixel((min(WW - 1, max(0, x)), y2), (min(255, int(c2[0] * 1.16 + 22)), min(255, int(c2[1] * 1.10 + 12)), int(c2[2] * 0.95 + 4)))
    # коврик у двери
    R(d, 416, 458, 128, 13, OUT)
    for i in range(6):
        R(d, 419 + i * 2, 460 + i, 122 - i * 4, 2, (122, 44, 46) if i % 2 == 0 else (88, 32, 38))
    R(d, 432, 461, 96, 8, (146, 58, 52))
    for i in range(0, 96, 8):
        R(d, 434 + i, 463, 4, 4, (108, 40, 42))


def _draw_lamppost(im):
    d = ImageDraw.Draw(im)
    x = 68
    # основание
    R(d, x - 10, 460, 21, 16, OUT)
    R(d, x - 8, 462, 17, 12, (38, 36, 54))
    R(d, x - 8, 462, 17, 2, (78, 76, 104))
    R(d, x - 6, 466, 13, 2, (56, 54, 78))
    R(d, x - 4, 446, 9, 16, OUT)
    R(d, x - 2, 446, 5, 16, (42, 40, 58))
    R(d, x - 2, 446, 1, 16, (88, 86, 116))
    # столб
    R(d, x - 4, 238, 9, 210, OUT)
    R(d, x - 2, 238, 5, 210, (42, 40, 58))
    R(d, x - 2, 238, 1, 210, (90, 88, 118))
    R(d, x + 2, 238, 1, 210, (26, 24, 40))
    for yy in (300, 380, 452):
        R(d, x - 4, yy, 9, 4, OUT)
        R(d, x - 2, yy + 1, 5, 2, (74, 72, 98))
    # консоль
    R(d, x - 14, 236, 29, 5, OUT)
    R(d, x - 12, 238, 25, 2, (54, 52, 74))
    # фонарь
    R(d, x - 12, 214, 25, 6, OUT)
    R(d, x - 9, 216, 19, 3, (58, 56, 80))
    R(d, x - 8, 222, 17, 16, OUT)
    R(d, x - 6, 223, 13, 14, (255, 226, 146))
    R(d, x - 4, 224, 9, 12, (255, 244, 202))
    R(d, x - 2, 226, 5, 9, (255, 252, 236))
    R(d, x, 223, 1, 14, (186, 120, 56))
    R(d, x - 6, 223, 1, 14, (186, 120, 56))
    R(d, x + 4, 223, 1, 14, (186, 120, 56))
    R(d, x - 8, 238, 17, 3, OUT)
    R(d, x - 5, 241, 11, 3, (58, 56, 80))
    R(d, x - 2, 210, 5, 6, (58, 56, 80))


def _draw_bush(im, cx, base, rng, pot=True):
    d = ImageDraw.Draw(im)
    # кадка
    R(d, cx - 24, base - 30, 49, 34, OUT)
    R(d, cx - 21, base - 28, 43, 30, (122, 62, 48))
    R(d, cx - 25, base - 32, 51, 8, OUT)
    R(d, cx - 22, base - 30, 45, 6, (154, 84, 60))
    R(d, cx - 22, base - 30, 45, 1, (198, 122, 82))
    R(d, cx - 21, base - 24, 43, 2, (86, 42, 36))
    for px in range(cx - 12, cx + 16, 9):
        R(d, px, base - 20, 4, 22, (98, 48, 40))
        R(d, px, base - 20, 1, 22, (144, 76, 56))
    # куст (кластеры листвы)
    leaf = [(24, 72, 58), (32, 92, 68), (42, 112, 78), (54, 132, 86), (28, 82, 62)]
    rng = random.Random(rng)
    for i in range(190):
        ang = rng.uniform(0, math.tau)
        rad = rng.uniform(0, 1) ** 0.6
        lx = cx + math.cos(ang) * rad * 38
        ly = base - 64 + math.sin(ang) * rad * 34
        if ly > base - 28:
            ly = base - 28 - rng.uniform(0, 8)
        c = rng.choice(leaf)
        if lx < cx - 8 and ly < base - 58:
            c = (60, 140, 90) if rng.random() < 0.6 else c
        sz = rng.choice([4, 5, 6, 7])
        R(d, lx, ly, sz, sz - 1, c)
        if rng.random() < 0.25:
            R(d, lx, ly, sz - 2, 1, shade(c, 1.35))
    # мелкие цветочки/ягоды
    for _ in range(8):
        fx = cx + rng.randint(-26, 26)
        fy = base - rng.randint(58, 92)
        R(d, fx, fy, 2, 2, rng.choice([(250, 214, 130), (240, 128, 140), (250, 236, 210)]))


def _draw_aframe(im, x, base):
    d = ImageDraw.Draw(im)
    # штендер-«домик»
    R(d, x - 4, base - 58, 42, 62, OUT)
    R(d, x, base - 54, 34, 58, (86, 52, 38))
    R(d, x + 3, base - 51, 28, 50, (38, 30, 36))
    R(d, x + 3, base - 51, 28, 2, (128, 84, 56))
    R(d, x, base - 54, 2, 58, (146, 94, 60))
    # мелом: кружка
    R(d, x + 12, base - 42, 8, 11, (238, 226, 190))
    R(d, x + 13, base - 43, 6, 3, (255, 248, 224))
    R(d, x + 20, base - 38, 3, 5, (238, 226, 190))
    R(d, x + 20, base - 38, 2, 4, (38, 30, 36))
    R(d, x + 13, base - 31, 6, 1, (238, 226, 190))
    # мелом: строчки
    for i, w in enumerate([18, 12, 16]):
        R(d, x + 8, base - 24 + i * 5, w, 2, (200, 188, 164) if i != 1 else (240, 160, 96))
    # ножка-опора
    R(d, x - 4, base - 2, 42, 4, OUT)
    R(d, x, base - 1, 34, 2, (86, 52, 38))


def _draw_cat(im, x, base):
    """Чёрный кот сидит у двери (силуэт)."""
    d = ImageDraw.Draw(im)
    c = (16, 12, 20)
    R(d, x - 7, base - 12, 15, 12, c)          # тело
    R(d, x - 9, base - 18, 11, 9, c)           # голова
    R(d, x - 9, base - 22, 4, 5, c)            # ухо
    R(d, x - 4, base - 22, 4, 5, c)            # ухо
    R(d, x - 8, base - 21, 2, 3, (52, 42, 58))
    R(d, x - 4, base - 21, 2, 3, (52, 42, 58))
    R(d, x - 8, base - 15, 2, 2, (250, 220, 120))   # глаза
    R(d, x - 3, base - 15, 2, 2, (250, 220, 120))
    R(d, x + 2, base - 10, 8, 4, c)            # хвост
    R(d, x + 8, base - 14, 3, 6, c)
    R(d, x + 7, base - 16, 4, 3, c)
    R(d, x - 6, base - 2, 4, 2, c)
    R(d, x - 1, base - 2, 4, 2, c)


# ============================================================================
#  Сборка базовой сцены + неон
# ============================================================================
def _screen_add_f(base_f, glow_f):
    """Screen-блендинг: out = 1 - (1-a)(1-b)."""
    return 255.0 - (255.0 - base_f) * (255.0 - glow_f) / 255.0


def _blur_rgb(arr_f, radius):
    """Размытие яркого слоя (H,W,3 float) через PIL."""
    im = Image.fromarray(np.clip(arr_f, 0, 255).astype(np.uint8), "RGB")
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)


def _bloom_into(rgb_im, threshold=196, radius=6.0, strength=0.85, passes=2):
    """Добавить мягкое свечение ярких пикселей к изображению (RGB PIL)."""
    arr = np.asarray(rgb_im.convert("RGB"), dtype=np.float32)
    lum = arr.max(axis=2)
    mask = np.clip((lum - threshold) / (255.0 - threshold), 0, 1)
    bright = arr * mask[..., None]
    glow = np.zeros_like(arr)
    r = radius
    for _ in range(passes):
        glow = _screen_add_f(glow, _blur_rgb(bright, r) * strength)
        r *= 2.1
        strength *= 0.7
    out = _screen_add_f(arr, glow)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB"), glow


class Street:
    def __init__(self):
        self.font = ImageFont.truetype(str(FONTS / "PixelifySans-VF.ttf"), 62)
        base = Image.new("RGB", (WW, WH), (10, 14, 34))
        self._prepare_bg_layers()
        rng = random.Random(31337)
        _draw_sky(base, rng)
        _draw_skyline(base, rng)
        _draw_street(base, rng)
        _draw_lamppost(base)
        _draw_building(base, rng)
        _draw_bush(base, 146, 468, 5)
        _draw_bush(base, 824, 468, 9)
        _draw_aframe(base, 880, 470)
        _draw_cat(base, 396, 462)
        # лёгкая общая тёплая подсветка фасада + блум от окон/фонарей/луны
        self.base_bloom, glow = _bloom_into(base, threshold=188, radius=5.0, strength=0.95, passes=3)
        self.static_glow = glow
        # ---- неоновая вывеска ----
        self._build_neon()

    def _prepare_bg_layers(self):
        pass

    def _text_mask(self, text, xy=(0, 0), stroke=0, stroke_fill=255):
        mask = Image.new("L", (WW, WH), 0)
        md = ImageDraw.Draw(mask)
        if stroke:
            md.text(xy, text, font=self.font, fill=stroke_fill, stroke_width=stroke, stroke_fill=stroke_fill)
        else:
            md.text(xy, text, font=self.font, fill=255)
        return mask

    def _build_neon(self):
        f = self.font
        # метрики текста
        bb = f.getbbox("OFF-topic")
        tw = f.getlength("OFF-topic")
        board_x0, board_x1 = 210, 750
        board_y0, board_y1 = 170, 258
        cx = (board_x0 + board_x1) / 2
        # позиция отрисовки: bbox по вертикали центрируем в доске
        ty = int((board_y0 + board_y1) / 2 - (bb[1] + bb[3]) / 2)
        tx = int(cx - tw / 2)
        self.neon_org = (tx, ty)
        self.neon_adv = {
            "blink": f.getlength("OFF"),
            "suffix": f.getlength("-topic"),
            "full": tw,
        }
        self.board = (board_x0, board_y0, board_x1, board_y1)
        # слои текста: маски
        self.mask_blink = self._text_mask("OFF", (tx, ty))
        self.mask_suffix = self._text_mask("-topic", (tx + int(round(self.neon_adv["blink"])), ty))
        self.mask_stars = Image.new("L", (WW, WH), 0)
        sd = ImageDraw.Draw(self.mask_stars)
        # маленькие неоновые «звёздочки» по краям доски (жёлтые)
        for (sx, sy) in [(236, 196), (724, 230)]:
            sd.rectangle([sx - 1, sy - 5, sx + 1, sy + 5], fill=255)
            sd.rectangle([sx - 5, sy - 1, sx + 5, sy + 1], fill=255)
            sd.rectangle([sx - 2, sy - 2, sx + 2, sy + 2], fill=255)
        self.mask_stars_big = self.mask_stars.filter(ImageFilter.GaussianBlur(0.6))

        # «включённые» слои текста (RGBA): подложка-трубка + светлое ядро
        def colored(mask, color):
            layer = Image.new("RGBA", (WW, WH), color + (0,))
            layer.putalpha(mask)
            return layer

        core_full = Image.new("L", (WW, WH), 0)
        cd = ImageDraw.Draw(core_full)
        cd.text((tx, ty), "OFF-topic", font=f, fill=255)
        # ядро уже, чем трубка: эрозия через MinFilter
        core = core_full.filter(ImageFilter.MinFilter(3))
        self.core_suffix = colored(self._intersect(core, self._grow(self.mask_suffix, 1, 0)), NEON_CORE)
        self.core_blink = colored(self._intersect(core, self._grow(self.mask_blink, 1, 0)), NEON_CORE)
        self.tube_suffix = colored(self._grow(self.mask_suffix, 1, 0), NEON_ON)
        self.tube_blink_on = colored(self._grow(self.mask_blink, 1, 0), NEON_ON)
        self.tube_blink_off = colored(self.mask_blink.filter(ImageFilter.MaxFilter(3)), NEON_OFF)
        self.stars_layer = colored(self.mask_stars_big, (255, 206, 96))

        # свечение (blur масок)
        def glow_of(mask, radius, color, k):
            g = np.asarray(mask.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255.0
            return g[..., None] * np.array(color, dtype=np.float32) * k

        mask_main = self.mask_suffix
        self.glow_main = _screen_add_f(
            _screen_add_f(glow_of(mask_main, 3.0, (255, 60, 100), 0.85), glow_of(mask_main, 12.0, (255, 40, 90), 0.95)),
            glow_of(mask_main, 30.0, (220, 30, 80), 0.75),
        )
        self.glow_blink = _screen_add_f(
            _screen_add_f(glow_of(self.mask_blink, 3.0, (255, 60, 100), 0.85), glow_of(self.mask_blink, 12.0, (255, 40, 90), 0.95)),
            glow_of(self.mask_blink, 30.0, (220, 30, 80), 0.75),
        )
        self.glow_stars = glow_of(self.mask_stars_big, 6.0, (255, 190, 80), 0.6)

    @staticmethod
    def _grow(mask, r, threshold=0):
        m = mask.filter(ImageFilter.MaxFilter(2 * r + 1))
        if threshold:
            return m.point(lambda v: 255 if v > threshold else 0)
        return m

    @staticmethod
    def _intersect(a, b):
        return Image.fromarray(np.minimum(np.asarray(a), np.asarray(b)))

    def m_is_on(self, t):
        for (a, b) in WINK_STREET:
            if a <= t < b:
                return False
        return True

    def render_world(self, t):
        """Мир 960x540 без камеры: RGB PIL (со встроенным блумом и неоном)."""
        im = self.base_bloom.copy()
        # доска вывески уже в базе? Нет — рисуем доску поверх базы здесь (она статична, но проще один раз)
        if not hasattr(self, "_board_img"):
            self._board_img = self._make_signboard()
        im.paste(self._board_img, (0, 0), self._board_img)
        m_on = self.m_is_on(t)
        arr = np.asarray(im, dtype=np.float32)
        glow = self.static_glow.copy() * 0.0 + self.glow_main + self.glow_stars
        if m_on:
            glow = glow + self.glow_blink
        arr = _screen_add_f(arr, glow)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
        # текст
        im.paste(self.tube_suffix, (0, 0), self.tube_suffix)
        im.paste(self.tube_blink_on if m_on else self.tube_blink_off, (0, 0), self.tube_blink_on if m_on else self.tube_blink_off)
        for layer in ([self.core_suffix, self.core_blink] if m_on
                      else [self.core_suffix]):
            im.paste(layer, (0, 0), layer)
        im.paste(self.stars_layer, (0, 0), self.stars_layer)
        # при включении — короткая вспышка
        flash = 0.0
        for (a, b) in WINK_STREET:
            if b <= t < b + 0.07:
                flash = 1.0 - (t - b) / 0.07
        if flash > 0:
            a2 = np.asarray(im, dtype=np.float32)
            a2 = _screen_add_f(a2, self.glow_blink * (0.9 * flash))
            im = Image.fromarray(np.clip(a2, 0, 255).astype(np.uint8), "RGB")
        return im

    def _make_signboard(self):
        im = Image.new("RGBA", (WW, WH), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        x0, y0, x1, y1 = self.board
        # тень
        R(d, x0 + 4, y0 + 6, x1 - x0 + 1, y1 - y0 + 1, (8, 6, 12, 150))
        # контур + рамка + полотно
        R(d, x0 - 2, y0 - 2, x1 - x0 + 5, y1 - y0 + 5, (10, 8, 16, 255))
        # срезанные углы
        for (cx0, cy0) in [(x0 - 2, y0 - 2), (x1, y0 - 2), (x0 - 2, y1), (x1, y1)]:
            pass
        R(d, x0, y0, x1 - x0 + 1, y1 - y0 + 1, (34, 20, 34, 255))
        R(d, x0 + 3, y0 + 3, x1 - x0 - 5, y1 - y0 - 5, (22, 13, 26, 255))
        # скосы-блики рамки
        R(d, x0 + 2, y0 + 2, x1 - x0 - 3, 2, (78, 46, 70, 255))
        R(d, x0 + 2, y0 + 2, 2, y1 - y0 - 3, (64, 38, 58, 255))
        R(d, x0 + 2, y1 - 1, x1 - x0 - 3, 2, (14, 8, 18, 255))
        R(d, x1 - 2, y0 + 2, 2, y1 - y0 - 3, (14, 8, 18, 255))
        # внутренняя тонкая линия
        R(d, x0 + 12, y0 + 8, x1 - x0 - 23, 2, (58, 34, 56, 255))
        R(d, x0 + 12, y1 - 9, x1 - x0 - 23, 2, (58, 34, 56, 255))
        R(d, x0 + 12, y0 + 8, 2, y1 - y0 - 15, (58, 34, 56, 255))
        R(d, x1 - 13, y0 + 8, 2, y1 - y0 - 15, (58, 34, 56, 255))
        # крепления-заклёпки
        for (rx, ry) in [(x0 + 16, y0 + 12), (x1 - 18, y0 + 12), (x0 + 16, y1 - 14), (x1 - 18, y1 - 14)]:
            R(d, rx, ry, 3, 3, (92, 62, 88, 255))
        # срезаем углы (прозрачность)
        for (cx0, cy0, sx, sy) in [(x0 - 2, y0 - 2, 1, 1), (x1 + 2, y0 - 2, -1, 1), (x0 - 2, y1 + 2, 1, -1), (x1 + 2, y1 + 2, -1, -1)]:
            for yy in range(6):
                for xx in range(6 - yy):
                    px, py = cx0 + sx * xx, cy0 + sy * yy
                    if 0 <= px < WW and 0 <= py < WH:
                        d.point((px, py), fill=(0, 0, 0, 0))
        return im

    def render(self, t, frame=None):
        """Кадр улицы 1920x1080 (RGB PIL) с камерой."""
        world = self.render_world(t)
        u = min(1.0, max(0.0, t / 2.72))
        e = u ** 1.75
        zoom = 1.0 + 0.8 * e
        cx = 480.0
        cy = 270.0 + 60.0 * e
        bw, bh = WW / zoom, WH / zoom
        x0, y0 = cx - bw / 2, cy - bh / 2
        frame_im = world.resize((1920, 1080), Image.NEAREST, box=(x0, y0, x0 + bw, y0 + bh))
        # «дверь открывается»: тёплый свет из проёма наезжает перед склейкой
        surge = 0.0
        if t > 2.55:
            surge = ((t - 2.55) / 0.45) ** 2.2
        if surge > 0:
            # экранная позиция двери
            sx = (480 - x0) * 1920 / bw
            sy = (372 - y0) * 1080 / bh
            yy, xx = np.mgrid[0:1080, 0:1920].astype(np.float32)
            d2 = ((xx - sx) / 340.0) ** 2 + ((yy - sy) / 420.0) ** 2
            g = np.exp(-d2 * 1.4) * surge
            arr = np.asarray(frame_im, dtype=np.float32)
            # тёплый свет + лёгкое общее высветление
            arr = _screen_add_f(arr, g[..., None] * np.array([255, 206, 128], dtype=np.float32) * 0.85)
            arr = arr * (1 - 0.0) + surge * 46.0
            frame_im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
        return frame_im
