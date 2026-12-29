# -*- coding: utf-8 -*-
"""Оверлеи поверх интерьера: пузыри-сообщения, индикатор набора, засветка
говорящего, финальный неоновый заголовок и подпись «3 из 10 уже в баре».

Пузыри и мелкие спрайты рисуются в логическом разрешении 480x270 и
увеличиваются x4 (NEAREST) — так они остаются на одной пиксельной сетке
с интерьером. Свечения считаются в numpy (screen-блендинг).
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import (W, H, FONTS, U, CHARACTERS, TIPS_SCREEN, TAGLINE, TITLE_TEXT,
                    WINK_TITLE, T_TITLE_IN, T_TAGLINE_IN, PIP_W, PIP_H, PIP_GAP,
                    PIP_TIMES, PIPS_REST_T, PIPS_Y, BEATS as _BEATS, TYPING_LEAD,
                    T_POP, POP_TEXT, POP_POS, POP_DUR, PRE_POP_TYPING)
from show import BEATS_X, pop_scale, clamp, smooth

CREAM = (255, 243, 214)
INK_OUT = (26, 16, 13)
TEXT = (44, 26, 20)
NEON_ON = (255, 78, 112)
NEON_CORE = (255, 214, 222)
NEON_OFF = (92, 40, 60)
TITLE_SIZE = 150
TITLE_CY = 132


def pix(size, weight=700):
    f = ImageFont.truetype(str(FONTS / "PixelifySans-VF.ttf"), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def _mix(c, other, k):
    return tuple(int(round(c[i] + (other[i] - c[i]) * k)) for i in range(3))


# ============================================================================
#  Пузырь сообщения (логическое разрешение)
# ============================================================================
def make_bubble(text, sender, ink, glow, size=16, name_size=9, tipx=22, tail=13):
    """Возвращает (RGBA-спрайт w_l x h_l, (tipx, tipy))."""
    fm = pix(size, 700)
    fn = pix(name_size, 700)
    bb = fm.getbbox(text)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    nb = fn.getbbox(sender)
    nw, nh = nb[2] - nb[0], nb[3] - nb[1]
    pad_x, pad_top, gap, pad_bot = 13, 7, 4, 9
    dot = 6
    w_l = max(tw + 2 * pad_x + 1, pad_x + dot + 4 + nw + pad_x)
    y_name = pad_top
    y_text = pad_top + nh + gap
    h_l = y_text + th + pad_bot
    Wl, Hl = w_l, h_l + tail
    shape = Image.new("L", (Wl, Hl), 0)
    sd = ImageDraw.Draw(shape)
    sd.rounded_rectangle([1, 1, Wl - 2, h_l - 2], radius=5, fill=255)
    sd.polygon([(tipx, Hl - 1), (tipx - 8, h_l - 4), (tipx + 8, h_l - 4)], fill=255)
    dark = shape.filter(ImageFilter.MaxFilter(5))
    spr = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0))
    px = spr.load()
    dp, sp = dark.load(), shape.load()
    for y in range(Hl):
        for x in range(Wl):
            if dp[x, y]:
                px[x, y] = CREAM + (255,) if sp[x, y] else INK_OUT + (255,)
    d = ImageDraw.Draw(spr)
    # внутренняя мягкая тень у нижнего края (2 логических px)
    d.line([(6, h_l - 3), (Wl - 7, h_l - 3)], fill=(238, 220, 186, 255))
    d.line([(7, h_l - 2), (Wl - 8, h_l - 2)], fill=(248, 232, 200, 255))
    # точка-статус и имя отправителя
    dy = y_name + (nh - dot) // 2
    d.rounded_rectangle([pad_x, dy, pad_x + dot - 1, dy + dot - 1], radius=1, fill=glow + (255,))
    d.point((pad_x + 1, dy + 1), fill=_mix(glow, (255, 255, 255), 0.45) + (255,))
    d.text((pad_x + dot + 4 - nb[0], y_name - nb[1]), sender, font=fn, fill=ink + (255,))
    # текст сообщения
    d.text((pad_x - bb[0], y_text - bb[1]), text, font=fm, fill=TEXT + (255,))
    return spr, (tipx, Hl - 1)


def make_typing(phase, glow, tipx=22):
    """Индикатор набора: пилюля с тремя точками (phase 0..2 — активная точка)."""
    Wl, h_l, tail = 46, 18, 11
    Hl = h_l + tail
    shape = Image.new("L", (Wl, Hl), 0)
    sd = ImageDraw.Draw(shape)
    sd.rounded_rectangle([1, 1, Wl - 2, h_l - 2], radius=5, fill=255)
    sd.polygon([(tipx, Hl - 1), (tipx - 7, h_l - 4), (tipx + 7, h_l - 4)], fill=255)
    dark = shape.filter(ImageFilter.MaxFilter(5))
    spr = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0))
    px = spr.load()
    dp, sp = dark.load(), shape.load()
    for y in range(Hl):
        for x in range(Wl):
            if dp[x, y]:
                px[x, y] = CREAM + (255,) if sp[x, y] else INK_OUT + (255,)
    d = ImageDraw.Draw(spr)
    dim = _mix(glow, CREAM, 0.55)
    hi = _mix(glow, (255, 255, 255), 0.35)
    for k in range(3):
        x = 11 + k * 9
        y = 7 if (k == phase) else 8
        col = hi if k == phase else dim
        d.rounded_rectangle([x, y, x + 4, y + 3], radius=1, fill=col + (255,))
    return spr, (tipx, Hl - 1)


def make_pop(text=POP_TEXT):
    """Комікс-надпись «ПОП!» с лучами (логическое разрешение)."""
    f = pix(23, 700)
    bb = f.getbbox(text)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    hw, hh = tw // 2 + 2, th // 2 + 2
    Wl, Hl = tw + 50, th + 40
    spr = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0))
    d = ImageDraw.Draw(spr)
    cx, cy = Wl // 2, Hl // 2
    YEL = (255, 226, 110, 255)
    rays = [(hw + 8, 0), (hw + 15, 0), (-hw - 8, 0), (-hw - 15, 0),
            (0, hh + 6), (0, hh + 11), (0, -hh - 6), (0, -hh - 11),
            (hw + 7, hh + 5), (hw + 11, hh + 8), (-hw - 7, hh + 5), (-hw - 11, hh + 8),
            (hw + 7, -hh - 5), (hw + 11, -hh - 8), (-hw - 7, -hh - 5), (-hw - 11, -hh - 8)]
    for (dx, dy) in rays:
        d.rectangle([cx + dx - 1, cy + dy - 1, cx + dx, cy + dy], fill=YEL)
    # маленькие угловые звёздочки
    for (sx, sy) in [(cx - hw - 14, cy - hh - 9), (cx + hw + 12, cy + hh + 9)]:
        d.rectangle([sx - 1, sy - 3, sx, sy + 2], fill=(190, 132, 255, 255))
        d.rectangle([sx - 3, sy - 1, sx + 2, sy], fill=(190, 132, 255, 255))
    d.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), text, font=f, fill=(255, 236, 130, 255),
           stroke_width=2, stroke_fill=(24, 14, 12, 255))
    return spr, (cx, cy)


# ============================================================================
#  Свечения (numpy, screen-блендинг)
# ============================================================================
def build_halo(spr, tip, anchor, glow_rgb, blur=16, strength=0.60, pad=110, expand=6, gain=1.45):
    """Мягкий ореол вокруг спрайта (в экранных координатах, финальный масштаб)."""
    bw, bh = spr.width * U, spr.height * U
    m = Image.new("L", (bw + 2 * pad, bh + 2 * pad), 0)
    m.paste(spr.resize((bw, bh), Image.NEAREST).split()[3], (pad, pad))
    if expand:
        m = m.filter(ImageFilter.MaxFilter(2 * expand + 1))
    a = np.asarray(m.filter(ImageFilter.GaussianBlur(blur)), dtype=np.float32) / 255.0
    a = np.clip(a * gain, 0.0, 1.0) * strength
    rgb = a[..., None] * (np.array(glow_rgb, dtype=np.float32) / 255.0)
    gx0 = anchor[0] - tip[0] * U - pad
    gy0 = anchor[1] - tip[1] * U - pad
    x0, y0 = max(0, gx0), max(0, gy0)
    x1, y1 = min(W, gx0 + m.width), min(H, gy0 + m.height)
    return np.ascontiguousarray(rgb[y0 - gy0:y1 - gy0, x0 - gx0:x1 - gx0]), (x0, y0, x1, y1)


def add_glow(arr, halo, bbox, k=1.0):
    """arr: float32 HxWx3 (0..255), изменяется на месте: screen-блендинг."""
    if k <= 0.0 or halo is None:
        return
    x0, y0, x1, y1 = bbox
    a = arr[y0:y1, x0:x1]
    a[:] = 255.0 - (255.0 - a) * (1.0 - halo * k)


def blit(im, spr_logical, tip, anchor, scale=1.0):
    """Вставить логический RGBA-спрайт (x U, NEAREST) хвостиком в anchor."""
    if scale == 1.0:
        s2 = spr_logical
        w2, h2 = s2.size
    else:
        w2 = max(1, int(round(spr_logical.width * scale)))
        h2 = max(1, int(round(spr_logical.height * scale)))
        s2 = spr_logical.resize((w2, h2), Image.NEAREST)
    big = s2 if U == 1 else s2.resize((w2 * U, h2 * U), Image.NEAREST)
    fx = tip[0] * (w2 / spr_logical.width) * U
    fy = tip[1] * (h2 / spr_logical.height) * U
    x = int(round((anchor[0] - fx) / U)) * U
    y = int(round((anchor[1] - fy) / U)) * U
    im.paste(big, (x, y), big)
    return (x, y, x + w2 * U, y + h2 * U)


# ============================================================================
#  Финальный неоновый заголовок (Pacifico, как вывеска на улице)
# ============================================================================
def _crop_layer(rgb_alpha, alpha_mask):
    ys, xs = np.where(alpha_mask > 0)
    if len(xs) == 0:
        return None, (0, 0)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    crop = np.ascontiguousarray(rgb_alpha[y0:y1, x0:x1])
    return Image.fromarray(crop, "RGBA"), (int(x0), int(y0))


def _crop_glow(profile, color, threshold=0.004):
    ys, xs = np.where(profile > threshold)
    if len(xs) == 0:
        return None, (0, 0)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    rgb = np.ascontiguousarray(profile[y0:y1, x0:x1, None] * (np.array(color, dtype=np.float32) / 255.0))
    return rgb, (int(x0), int(y0), int(x1), int(y1))


def _glow_profile(mask, radii, gains):
    acc = np.zeros((H, W), dtype=np.float32)
    for r, k in zip(radii, gains):
        b = np.asarray(mask.filter(ImageFilter.GaussianBlur(r)), dtype=np.float32) / 255.0
        acc = 1.0 - (1.0 - acc) * (1.0 - np.clip(b * k, 0.0, 1.0))
    return np.clip(acc, 0.0, 0.97)


class NeonTitle:
    def __init__(self):
        f = ImageFont.truetype(str(FONTS / "PixelifySans-VF.ttf"), TITLE_SIZE)
        text = TITLE_TEXT
        bb = f.getbbox(text)
        tw = f.getlength(text)
        cx, cy = W / 2.0, TITLE_CY
        tx = int(round(cx - tw / 2.0))
        ty = int(round(cy - (bb[1] + bb[3]) / 2.0))
        self.tx, self.ty, self.tw = tx, ty, tw
        adv_blink = f.getlength("OFF")
        adv_rest = f.getlength("-topic")

        def mask_of(s, x, y=ty):
            m = Image.new("L", (W, H), 0)
            ImageDraw.Draw(m).text((int(round(x)), y), s, font=f, fill=255)
            return m

        m_blink = mask_of("OFF", tx)
        m_rest = mask_of("-topic", tx + adv_blink)
        full = mask_of(text, tx)
        main = m_rest
        core = full.filter(ImageFilter.MinFilter(5))

        def tube_layer(mask, grow, tube_c, core_c, core_mask=None):
            shape = np.asarray(mask.filter(ImageFilter.MaxFilter(2 * grow + 1)))
            rgba = np.zeros((H, W, 4), dtype=np.uint8)
            rgb = np.empty((H, W, 3), dtype=np.uint8)
            rgb[:] = tube_c
            if core_mask is not None:
                cm = np.asarray(core_mask) > 128
                rgb[cm & (shape > 0)] = core_c
            rgba[..., :3] = rgb
            rgba[..., 3] = shape
            return _crop_layer(rgba, shape)

        self.main_tube, self.main_tube_pos = tube_layer(main, 2, NEON_ON, NEON_CORE, core)
        self.m_tube_on, self.m_tube_on_pos = tube_layer(m_blink, 2, NEON_ON, NEON_CORE, core)
        self.m_tube_off, self.m_tube_off_pos = tube_layer(m_blink, 2, NEON_OFF, NEON_OFF, None)

        # свечение
        glow_c = (255, 60, 102)
        prof_main = _glow_profile(main, (4.0, 14.0, 36.0), (0.95, 1.0, 0.95))
        prof_m = _glow_profile(m_blink, (4.0, 14.0, 36.0), (0.95, 1.0, 0.95))
        self.main_glow, self.main_glow_box = _crop_glow(prof_main, glow_c)
        self.m_glow, self.m_glow_box = _crop_glow(prof_m, glow_c)

        # жёлтые «звёздочки» по бокам, как на вывеске
        stars = Image.new("L", (W, H), 0)
        sd = ImageDraw.Draw(stars)
        self.star_pos = [(int(tx - 62), int(cy - 44)), (int(tx + tw + 62), int(cy + 52))]
        for (sx, sy) in self.star_pos:
            sd.rectangle([sx - 2, sy - 14, sx + 1, sy + 13], fill=255)
            sd.rectangle([sx - 14, sy - 2, sx + 13, sy + 1], fill=255)
            sd.rectangle([sx - 4, sy - 4, sx + 3, sy + 3], fill=255)
        star_rgba = np.zeros((H, W, 4), dtype=np.uint8)
        star_rgba[..., :3] = (255, 208, 100)
        star_rgba[..., 3] = np.asarray(stars)
        self.stars_layer, self.stars_pos = _crop_layer(star_rgba, np.asarray(stars))
        prof_stars = _glow_profile(stars, (3.0, 8.0), (0.8, 0.9))
        self.stars_glow, self.stars_glow_box = _crop_glow(prof_stars, (255, 176, 72))

    def state(self, t):
        """(main_on, m_on, stars_on, flash, age) — состояние неона в момент t."""
        dt = t - T_TITLE_IN
        if dt < 0:
            return dict(main_on=False, m_on=False, stars_on=False, flash=0.0)
        # зажигание: вспышки, как у настоящей неоновой трубки
        seq = [(0.00, 0.05), (0.10, 0.17), (0.27, 0.34), (0.43, 999.0)]
        main_on = any(a <= dt < b for (a, b) in seq)
        flash = 0.0
        for (a, b) in seq:
            if a <= dt < a + 0.09 and b - a > 0.06:   # вспышка при включении
                flash = max(flash, 1.0 - (dt - a) / 0.09)
        m_on = main_on and not any(a <= t < b for (a, b) in WINK_TITLE)
        stars_on = dt >= 0.36
        return dict(main_on=main_on, m_on=m_on, stars_on=stars_on, flash=flash)

    def add_glows(self, arr, st):
        if st["main_on"]:
            k = 0.95 + 0.30 * st["flash"]
            add_glow(arr, self.main_glow, self.main_glow_box, k)
        if st["m_on"]:
            k = 0.95 + 0.45 * st["flash"]
            add_glow(arr, self.m_glow, self.m_glow_box, k)
        if st["stars_on"]:
            add_glow(arr, self.stars_glow, self.stars_glow_box, 0.85)

    def paste(self, im, st):
        if st["main_on"]:
            im.paste(self.main_tube, self.main_tube_pos, self.main_tube)
            if self.m_tube_on is not None:
                pass
        if st["main_on"]:
            if st["m_on"]:
                im.paste(self.m_tube_on, self.m_tube_on_pos, self.m_tube_on)
            else:
                im.paste(self.m_tube_off, self.m_tube_off_pos, self.m_tube_off)
        if st["stars_on"]:
            im.paste(self.stars_layer, self.stars_pos, self.stars_layer)


# ============================================================================
#  Подпись «3 из 10 уже в баре» и 10 «мест»
# ============================================================================
class Tagline:
    def __init__(self):
        f = pix(14, 600)
        bb = f.getbbox(TAGLINE)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pad = 6
        w_l, h_l = tw + 2 * pad, th + 2 * pad + 2
        spr = Image.new("RGBA", (w_l, h_l), (0, 0, 0, 0))
        d = ImageDraw.Draw(spr)
        d.text((pad - bb[0], pad - bb[1]), TAGLINE, font=f, fill=(255, 236, 200, 255),
               stroke_width=2, stroke_fill=(24, 14, 12, 255))
        self.spr = spr
        self.center = (960, 266)
        self.pos = (int(round(self.center[0] - w_l * U / 2)), int(round(self.center[1] - h_l * U / 2)))

        # «места»: 10 фишек
        self.pip_pos = []
        total = 10 * PIP_W + 9 * PIP_GAP
        x0 = 960 - total / 2
        for k in range(10):
            self.pip_pos.append((int(round(x0 + k * (PIP_W + PIP_GAP) + PIP_W / 2)), PIPS_Y))
        self.empty_spr = self._make_pip((40, 30, 28), (118, 96, 84))
        self.full_spr = {}
        for key in ("rus", "vlad", "nov"):
            g = CHARACTERS[key]["glow"]
            self.full_spr[key] = self._make_pip(g, _mix(g, (18, 10, 10), 0.86), highlight=_mix(g, (255, 255, 255), 0.5))

    @staticmethod
    def _make_pip(fill_c, edge_c, highlight=None):
        """Логическая фишка 8x8 (32x32 экранных px)."""
        n = 8
        spr = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        px = spr.load()
        for y in range(n):
            for x in range(n):
                if (x in (0, n - 1)) and (y in (0, n - 1)):
                    continue
                edge = (x in (0, n - 1)) or (y in (0, n - 1))
                if edge:
                    px[x, y] = edge_c + (255,)
                else:
                    c = fill_c
                    if highlight is not None and (x <= 2 and y <= 2) and not (x == 2 and y == 2):
                        c = highlight
                    px[x, y] = c + (255,)
        return spr

    def paste(self, im, t):
        dt = t - T_TAGLINE_IN
        if dt < 0:
            return
        # подпись: пружинное появление вокруг центра
        s = pop_scale(dt)
        if s == 1.0:
            big = self.spr.resize((self.spr.width * U, self.spr.height * U), Image.NEAREST)
            im.paste(big, self.pos, big)
        else:
            w2 = max(1, int(round(self.spr.width * s)))
            h2 = max(1, int(round(self.spr.height * s)))
            s2 = self.spr.resize((w2, h2), Image.NEAREST)
            big = s2.resize((w2 * U, h2 * U), Image.NEAREST)
            x = int(round((self.center[0] - w2 * U / 2) / U)) * U
            y = int(round((self.center[1] - h2 * U / 2) / U)) * U
            im.paste(big, (x, y), big)
        # три занятых места
        for k, key in enumerate(("rus", "vlad", "nov")):
            d = t - PIP_TIMES[k]
            if d < 0:
                continue
            spr = self.full_spr[key]
            cx, cy = self.pip_pos[k]
            if d < 0.16:
                p = d / 0.16
                sc = 1.0 + 0.45 * (1 - p) ** 2
                dy = -10 * math.sin(math.pi * p)
            else:
                sc, dy = 1.0, 0.0
            self._paste_pip(im, spr, cx, cy + dy, sc)
        # семь свободных мест
        d = t - PIPS_REST_T
        if d >= 0:
            sc = 0.8 + 0.2 * smooth(d / 0.14)
            for k in range(3, 10):
                cx, cy = self.pip_pos[k]
                self._paste_pip(im, self.empty_spr, cx, cy, sc)

    @staticmethod
    def _paste_pip(im, spr, cx, cy, sc):
        if abs(sc - 1.0) < 1e-6:
            big = spr.resize((spr.width * U, spr.height * U), Image.NEAREST)
            im.paste(big, (cx - big.width // 2, int(cy - big.height // 2)), big)
        else:
            w2 = max(1, int(round(spr.width * sc)))
            h2 = max(1, int(round(spr.height * sc)))
            big = spr.resize((w2, h2), Image.NEAREST).resize((w2 * U, h2 * U), Image.NEAREST)
            im.paste(big, (int(round(cx - big.width / 2)), int(round(cy - big.height / 2))), big)


# ============================================================================
#  Сборка всех оверлеев
# ============================================================================
class Overlays:
    def __init__(self):
        # --- пузыри реплик ---
        self.beats = []
        for b in BEATS_X:
            ch = CHARACTERS[b["who"]]
            spr, tip = make_bubble(b["text"], ch["bubble_name"], ch["ink"], ch["glow"])
            anchor = TIPS_SCREEN[b["who"]]
            halo, hbox = build_halo(spr, tip, anchor, ch["glow"], blur=18, strength=0.55)
            self.beats.append(dict(spr=spr, tip=tip, anchor=anchor, halo=halo, hbox=hbox))
        # --- индикаторы набора ---
        self.typing = {}
        for key in ("rus", "vlad", "nov"):
            ch = CHARACTERS[key]
            for ph in range(3):
                spr, tip = make_typing(ph, ch["glow"])
                anchor = TIPS_SCREEN[key]
                halo, hbox = build_halo(spr, tip, anchor, ch["glow"], blur=15, strength=0.42, pad=90)
                self.typing[(key, ph)] = dict(spr=spr, tip=tip, anchor=anchor, halo=halo, hbox=hbox)
        # --- «ПОП!» при появлении Новичка ---
        self.pop_spr, self.pop_tip = make_pop(POP_TEXT)
        self.pop_pos = POP_POS
        self.pop_halo, self.pop_hbox = build_halo(self.pop_spr, self.pop_tip, POP_POS,
                                                  (238, 190, 255), blur=16, strength=0.42, pad=100)

    def pop_state(self, t):
        dt = t - T_POP
        if dt < 0 or dt >= POP_DUR:
            return None
        if dt < 0.10:
            u = dt / 0.10
            sc = 0.45 + 0.75 * (1.0 - (1.0 - u) ** 2)     # 0.45 -> 1.2
        elif dt < 0.26:
            sc = 1.2 - 0.2 * (dt - 0.10) / 0.16            # 1.2 -> 1.0
        else:
            p = (dt - 0.26) / (POP_DUR - 0.26)
            sc = 1.0 - 0.45 * p * p
        return sc

    def blit_pop(self, im, t):
        sc = self.pop_state(t)
        if sc is not None:
            blit(im, self.pop_spr, self.pop_tip, self.pop_pos, sc)

    # ---- пузыри / индикатор набора ----
    def active_message(self, t):
        """Что показать сейчас: None | dict(kind, spr, tip, anchor, halo, hbox, scale, halo_k, idx)."""
        a, b, who = PRE_POP_TYPING
        if a <= t < b:
            dt = t - a
            ph = int(dt / 0.085) % 3
            info = self.typing[(who, ph)]
            sc = 0.7 + 0.3 * smooth(dt / 0.07)
            return dict(kind="typing", idx=-1, who=who, scale=sc,
                        halo_k=0.95 * (0.55 + 0.45 * smooth(dt / 0.14)), **info)
        for idx, b in enumerate(BEATS_X):
            ts = b["t0"] - TYPING_LEAD
            if ts <= t < b["t0"]:
                dt = t - ts
                ph = int(dt / 0.085) % 3
                info = self.typing[(b["who"], ph)]
                sc = 0.7 + 0.3 * smooth(dt / 0.07)
                ch = CHARACTERS[b["who"]]
                return dict(kind="typing", idx=idx, who=b["who"], scale=sc,
                            halo_k=0.95 * (0.55 + 0.45 * smooth(dt / 0.14)), **info)
            if b["t0"] <= t < b["t1"]:
                info = self.beats[idx]
                dt = t - b["t0"]
                sc = pop_scale(dt) if dt >= 0.10 or dt < 0 else 1.0
                # схлопывание перед сменой реплики
                out0 = b["t1"] - 0.12
                if t > out0:
                    p = clamp((t - out0) / 0.12)
                    sc *= 1.0 - 0.32 * p * p
                return dict(kind="bubble", idx=idx, who=b["who"], scale=sc,
                            halo_k=1.0, **info)
        return None

    def blit_message(self, im, msg):
        if msg is not None:
            blit(im, msg["spr"], msg["tip"], msg["anchor"], msg["scale"])
