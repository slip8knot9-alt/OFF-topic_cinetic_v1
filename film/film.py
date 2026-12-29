# -*- coding: utf-8 -*-
"""Сборка кадра фильма «OFF-topic» (1920x1080, 60 fps, 24.0 c).

Film.frame(t, i) -> np.uint8 (1080, 1920, 3) RGB.
Сцены:
  0.0–3.0   улица: фасад бара, неоновая вывеска с подмигивающей «m», наезд на дверь
  3.0–3.4   интерьер, общий план (10 мест, заняты 1 и 2)
  3.4–4.4   наезд на средний план (места 1–3)
  4.7–5.0   индикатор набора над пустым 3-м местом
  5.0       ПОП! — мгновенное появление Новичка
  6.0–17.7  диалог в пузырях, подсветка говорящего его цветом
  17.7–18.55 отъезд на общий план
  20.0–24.0 финал: заголовок-неон, подпись «3 из 10 уже в баре», 10 фишек мест
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import barscene as bs
import overlays as ov
import show
import street as street_mod
from chars import draw_char
from config import (W, H, FPS, SECONDS, WORK, T_CUT_IN, T_PUSH0, T_PUSH1, T_POP,
                    T_PULL, T_PULL_END, T_WIDE, T_FADE_START, T_FADE_END, T_DIM0, T_DIM1,
                    CHAR_X, CHAR_TOP, CHARACTERS, POP_DUR)

WW, WH = bs.W, bs.H
KEYS = ("rus", "vlad", "nov")


def ease_io(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6.0 * x - 15.0) + 10.0)


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def wide_box():
    return (0.0, 0.0, float(WW), float(WH))


def medium_box():
    return (0.0, 46.0, 240.0, 181.0)


def camera_box(t):
    """Прямоугольник мира, попадающий в кадр 1920x1080."""
    if t < T_PUSH0 or t >= T_PULL_END:
        return wide_box()
    if T_PUSH1 <= t < T_PULL:
        return medium_box()
    if t < T_PUSH1:
        s = 1.0 - ease_io((t - T_PUSH0) / (T_PUSH1 - T_PUSH0))   # 0 = общий, 1 = средний
    else:
        s = ease_io((t - T_PULL) / (T_PULL_END - T_PULL))
    w = 480.0 + (240.0 - 480.0) * s
    cx = 240.0 + (120.0 - 240.0) * s
    cy = 135.0 + (113.5 - 135.0) * s
    h = w * 9.0 / 16.0
    return (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)


def _silhouette(key):
    im = Image.new("RGB", (WW, WH), (0, 0, 0))
    draw_char(im, key, CHAR_X[key], CHAR_TOP[key],
              dict(look=0, blink=False, talk=0, smile=False, wide=False))
    return (np.asarray(im).sum(axis=2) > 0)


def _char_halo_world(key, glow_rgb, union_inside):
    """Ореол вокруг силуэта персонажа в мировых координатах (480x270x3 float, 0..1).

    Свет ложится только на фон (стену/полки) за спинами: силуэты всех трёх
    персонажей и столешница (y >= 166) его перекрывают.
    """
    m = Image.fromarray((_silhouette(key) * 255).astype(np.uint8), "L")
    d1 = m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3.2))
    d2 = m.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(7.0))
    d1 = np.asarray(d1, dtype=np.float32) / 255.0
    d2 = np.asarray(d2, dtype=np.float32) / 255.0
    prof = np.clip(d1 * 2.0, 0, 1) * 0.52 + np.clip(d2 * 2.2, 0, 1) * 0.34
    prof = np.clip(prof, 0.0, 1.0)
    prof *= (1.0 - union_inside)
    prof[bs.TABLE_Y:, :] = 0.0
    col = np.array(glow_rgb, dtype=np.float32) / 255.0
    return prof[..., None] * col


class Film:
    def __init__(self, log=print):
        self.log = log
        self._street = None
        self._interior_ready = False

    # ------------------------------------------------------------------ init
    def _init_interior(self):
        if self._interior_ready:
            return
        layers = bs.build_interior()
        base = layers["back"].copy()
        base.paste(layers["chairs"], (0, 0), layers["chairs"])
        self.base = base
        self.fore = layers["fore"]
        self.over = ov.Overlays()
        self.title = ov.NeonTitle()
        self.tagline = ov.Tagline()
        # ореолы персонажей, сразу в экранном разрешении среднего плана
        mb = medium_box()
        union = (_silhouette("rus") | _silhouette("vlad") | _silhouette("nov")).astype(np.uint8) * 255
        inside_union = np.asarray(Image.fromarray(union, "L").filter(ImageFilter.GaussianBlur(1.0)),
                                  dtype=np.float32) / 255.0
        inside_union = np.clip(inside_union * 1.8, 0.0, 1.0)
        self.char_halo = {}
        for k in KEYS:
            g = CHARACTERS[k]["glow"]
            hw = _char_halo_world(k, g, inside_union)
            crop = hw[int(mb[1]):int(mb[3]), int(mb[0]):int(mb[2])]
            u8 = Image.fromarray(np.clip(crop * 255.0, 0, 255).astype(np.uint8), "RGB")
            self.char_halo[k] = np.asarray(u8.resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0
        # карта затемнения для финала (мягкая виньетка: центр светлее)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        vy = 0.33 + 0.29 * np.exp(-((yy - 600.0) / 250.0) ** 2)      # верх/низ темнее, середина светлее
        ex = np.clip((np.abs(xx - 960.0) / 960.0 - 0.45) / 0.55, 0.0, 1.0)
        ex = ex * ex * (3.0 - 2.0 * ex)
        self.dim_map = (vy * (1.0 - 0.22 * ex)).astype(np.float32)
        self._interior_ready = True

    @property
    def street(self):
        if self._street is None:
            self._street = street_mod.Street()
        return self._street

    # ------------------------------------------------------- interior world
    def render_world(self, t, i):
        im = self.base.copy()
        st = show.state_at(t, i)
        keys = ["rus", "vlad"] + (["nov"] if show.nov_present(t, i) else [])
        for k in keys:
            dy = st["nov_dy"] if k == "nov" else 0
            draw_char(im, k, CHAR_X[k], CHAR_TOP[k] + dy, st[k])
        im.paste(self.fore, (0, 0), self.fore)
        d = ImageDraw.Draw(im)
        for (fx, fy, ph) in bs.FLAMES:
            bs.draw_flame(d, fx, fy, t, ph)
        if show.nov_present(t, i):
            bs.draw_nov_glass(d)
        return im

    # ------------------------------------------------------------- финал
    def _apply_dim(self, arr, p):
        arr *= (1.0 - p * (1.0 - self.dim_map))[..., None]

    # stage.render вызывает scene(t, frame)
    def __call__(self, t, i=None):
        return self.frame(t, i)

    # -------------------------------------------------------------- frame
    def frame(self, t, i=None):
        if i is None:
            i = int(round(t * FPS))
        if t < T_CUT_IN:
            return np.asarray(self.street.render(t), dtype=np.uint8)

        self._init_interior()
        world = self.render_world(t, i)
        box = camera_box(t)
        if box == wide_box():
            frame = world.resize((W, H), Image.NEAREST)
        elif box == medium_box():
            frame = world.crop((0, 46, 240, 181)).resize((W, H), Image.NEAREST)
        else:
            frame = world.resize((W, H), Image.NEAREST, box=box)
        arr = np.array(frame, dtype=np.float32)

        # --- затемнение общего плана под финальные титры ---
        if t >= T_DIM0:
            self._apply_dim(arr, smooth((t - T_DIM0) / (T_DIM1 - T_DIM0)))

        # --- тёплая вспышка на склейке «улица -> бар» (мягкий «вход в свет») ---
        if t < T_CUT_IN + 0.30:
            k = (1.0 - (t - T_CUT_IN) / 0.30) ** 2.2 * 0.42
            g = np.array((1.0, 0.80, 0.56), dtype=np.float32) * k
            arr[:] = 255.0 - (255.0 - arr) * (1.0 - g)

        # --- мягкая подсветка говорящего (средний план) ---
        who, env = show.active_glow(t)
        if who is not None and env > 0.005 and T_PUSH1 <= t < T_PULL:
            pulse = 0.80 + 0.20 * math.sin(2.0 * math.pi * 1.55 * (t - 6.0))
            k = 0.95 * env * pulse
            arr[:] = 255.0 - (255.0 - arr) * (1.0 - self.char_halo[who] * k)

        # --- ореол пузыря / индикатора набора ---
        msg = self.over.active_message(t) if (T_PUSH1 <= t < T_PULL) else None
        if msg is not None:
            pulse = 0.86 + 0.14 * math.sin(2.0 * math.pi * 1.3 * t)
            ov.add_glow(arr, msg["halo"], msg["hbox"], msg["halo_k"] * pulse)

        # --- «ПОП!» ---
        if T_PUSH1 <= t < T_PULL and T_POP <= t < T_POP + POP_DUR:
            dt = t - T_POP
            k = (1.0 - dt / POP_DUR) ** 0.7 * 0.95
            ov.add_glow(arr, self.over.pop_halo, self.over.pop_hbox, k)

        # --- неон заголовка в финале ---
        st = None
        if t >= T_WIDE:
            st = self.title.state(t)
            self.title.add_glows(arr, st)

        im = Image.fromarray(np.clip(arr + 0.5, 0.0, 255.0).astype(np.uint8), "RGB")

        # --- спрайты поверх (пиксельная сетка) ---
        if msg is not None:
            self.over.blit_message(im, msg)
        if T_PUSH1 <= t < T_PULL:
            self.over.blit_pop(im, t)
        if t >= T_WIDE:
            self.title.paste(im, st)
            self.tagline.paste(im, t)

        # --- плавное затемнение в конце (включая титры) ---
        if t > T_FADE_START:
            k = smooth((t - T_FADE_START) / (T_FADE_END - T_FADE_START))
            out = np.asarray(im, dtype=np.float32) * (1.0 - k)
            return np.clip(out + 0.5, 0, 255).astype(np.uint8)
        return np.asarray(im, dtype=np.uint8)


# ---------------------------------------------------------------------------
#  CLI: рендер отдельных кадров для проверки
#  python film.py stills 0.0 0.6 2.5 3.0 5.0 ... [--tag name]
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    args = sys.argv[1:]
    tag = "f"
    if "--tag" in args:
        k = args.index("--tag")
        tag = args[k + 1]
        del args[k:k + 2]
    times = [float(a) for a in args] if args else [0.0, 3.0, 3.9, 4.4, 4.85, 5.0, 5.1, 5.25, 5.8, 6.1, 8.3, 10.5, 12.7, 14.9, 17.1, 17.9, 18.6, 20.3, 21.0, 22.0, 23.6]
    film = Film()
    outdir = WORK / "stills"
    outdir.mkdir(exist_ok=True, parents=True)
    for t in times:
        im = film.frame(t)
        p = outdir / ("%s_%06.3f.png" % (tag, t))
        Image.fromarray(im, "RGB").save(p)
        print("saved", p.name)
