# -*- coding: utf-8 -*-
"""Таймлайн «спектакля»: кто говорит, кто моргает, куда смотрят, кто светится.

Чистые функции от времени (и номера кадра) — используются и рендером кадра,
и (для звуковых акцентов) генератором аудио.
"""
import random

from config import (BEATS, TYPING_LEAD, BUBBLE_OUT, TALK_EXTRA, SMILES, WIDE,
                    POP_BOUNCE, T_POP, T_CUT_IN, T_PULL, WINK_STREET, WINK_TITLE,
                    TITLE_TEXT, T_TITLE_IN, T_TAGLINE_IN, PIP_TIMES, PIPS_REST_T)

KEYS = ("rus", "vlad", "nov")
_MOUTH_PATTERN = [1, 2, 3, 2, 1, 0, 2, 3, 2, 1, 0, 3, 2, 1]
MOUTH_RATE = 8.5


def clamp(x, a=0.0, b=1.0):
    return a if x < a else (b if x > b else x)


def smooth(x):
    x = clamp(x)
    return x * x * (3.0 - 2.0 * x)


def ease_io(x):
    x = clamp(x)
    return x * x * x * (x * (6.0 * x - 15.0) + 10.0)


# ---------------------------------------------------------------------------
#  Реплики и пузыри
# ---------------------------------------------------------------------------
def talk_dur(text):
    return min(1.40, 0.36 + 0.075 * len(text))


def beats():
    return [dict(b, talk=min(1.40, 0.36 + 0.075 * len(b["text"]))) for b in BEATS]


BEATS_X = beats()


def beat_at(t):
    """Текущая реплика (пузырь виден при t0 <= t < t1)."""
    for b in BEATS_X:
        if b["t0"] <= t < b["t1"]:
            return b
    return None


def typing_at(t):
    """Индикатор набора: (реплика, фаза точек 0..2, прогресс появления 0..1)."""
    for b in BEATS_X:
        ts = b["t0"] - TYPING_LEAD
        if ts <= t < b["t0"]:
            dt = t - ts
            return b, int(dt / 0.085) % 3, clamp(dt / 0.07)
    return None


def speaker_at(t):
    """Кто «владеет» вниманием: от начала набора до конца показа пузыря."""
    for b in BEATS_X:
        if b["t0"] - TYPING_LEAD <= t < b["t1"]:
            return b["who"]
    return None


def glow_env(t, b):
    """Яркость подсветки говорящего 0..1 (плавно вверх/вниз)."""
    ts = b["t0"] - TYPING_LEAD
    up = smooth((t - ts) / 0.22)
    down = 1.0 - smooth((t - (b["t1"] - BUBBLE_OUT)) / BUBBLE_OUT)
    return up * down


def active_glow(t):
    """(кто, яркость) для мягкой подсветки; (None, 0) если никто не говорит."""
    for b in BEATS_X:
        if b["t0"] - TYPING_LEAD <= t < b["t1"]:
            return b["who"], glow_env(t, b)
    return None, 0.0


def pop_scale(dt):
    """Пружинное появление пузыря: 0.6 -> 1.1 -> 1.0 за 0.32 с."""
    if dt < 0.10:
        u = dt / 0.10
        return 0.60 + 0.50 * (1.0 - (1.0 - u) ** 2)
    if dt < 0.32:
        return 1.10 - 0.10 * (dt - 0.10) / 0.22
    return 1.0


def bubble_scale(t, b):
    dt = t - b["t0"]
    s = pop_scale(dt) if dt >= 0 else 1.0
    out0 = b["t1"] - BUBBLE_OUT
    if t > out0:
        p = clamp((t - out0) / BUBBLE_OUT)
        s *= 1.0 - 0.32 * p * p
    return s


# ---------------------------------------------------------------------------
#  Взгляды
# ---------------------------------------------------------------------------
_LOOK_PHASES = [
    (T_CUT_IN, 4.68, "rus"),
    (4.68, T_POP, "nov"),
    (T_POP, 5.70, "nov"),
    (17.70, 19.30, "nov"),
]


def speaker_for_look(t):
    sp = speaker_at(t)
    if sp is not None:
        return sp
    for (a, b, who) in _LOOK_PHASES:
        if a <= t < b:
            return who
    return None


def look_for(key, t):
    sp = speaker_for_look(t)
    if sp is None or sp == key:
        return 0
    if key == "rus":
        return 2
    if key == "nov":
        return -2
    return -2 if sp == "rus" else 2


# ---------------------------------------------------------------------------
#  Моргание, речь, улыбки, удивление
# ---------------------------------------------------------------------------
def _blink_times(seed, start, first):
    rng = random.Random(seed)
    out = []
    t = first
    while t < 25.0:
        # не моргаем в момент удивления
        bad = any(a - 0.05 <= t <= b + 0.08 for (_, a, b) in WIDE)
        if not bad:
            out.append(t)
        t += rng.uniform(2.2, 3.7)
    return out


_BLINKS = {
    "rus": _blink_times(11, 0, 1.05),
    "vlad": _blink_times(23, 0, 1.72),
    "nov": _blink_times(37, 0, 2.42),
}
BLINK_LEN = 0.105


def blink_for(key, t):
    for b in _BLINKS[key]:
        if b <= t < b + BLINK_LEN:
            return True
    return False


def _talk_spans():
    spans = {k: [] for k in KEYS}
    for (who, a, b) in TALK_EXTRA:
        spans[who].append((a, b))
    for b in BEATS_X:
        spans[b["who"]].append((b["t0"] + 0.02, b["t0"] + 0.02 + b["talk"]))
    return spans


_TALK = _talk_spans()


def talk_for(key, t):
    """Форма рта 0..3."""
    for (a, b) in _TALK[key]:
        if a <= t < b:
            if t > b - 0.09:
                return 0
            idx = int((t - a) * MOUTH_RATE)
            return _MOUTH_PATTERN[idx % len(_MOUTH_PATTERN)]
    return 0


def _in_spans(spans, key, t):
    for (who, a, b) in spans:
        if who == key and a <= t < b:
            return True
    return False


def smile_for(key, t):
    return _in_spans(SMILES, key, t) and talk_for(key, t) == 0


def wide_for(key, t):
    return _in_spans(WIDE, key, t)


# ---------------------------------------------------------------------------
#  Полное состояние кадра
# ---------------------------------------------------------------------------
def nov_present(t, frame):
    return frame >= int(round(T_POP * 60))


def state_at(t, frame):
    """Состояния для chars.draw_char + служебные флаги."""
    look = {k: look_for(k, t) for k in KEYS}
    st = {}
    for k in KEYS:
        wide = wide_for(k, t)
        st[k] = dict(
            look=look[k],
            blink=(not wide) and blink_for(k, t),
            talk=talk_for(k, t),
            smile=smile_for(k, t),
            wide=wide,
            o_mouth=(k == "rus" and wide),
        )
    st["nov_dy"] = POP_BOUNCE.get(frame, 0) if frame >= 300 and frame <= 303 else 0
    return st


# ---------------------------------------------------------------------------
#  События для звука
# ---------------------------------------------------------------------------
def street_m_state(t):
    for (a, b) in WINK_STREET:
        if a <= t < b:
            return False
    return True


def wink_events():
    """События неона: (время, тип: 'off'|'on', где: 'street'|'title')."""
    ev = []
    for (a, b) in WINK_STREET:
        ev.append((a, "off", "street"))
        ev.append((b, "on", "street"))
    for (a, b) in WINK_TITLE:
        ev.append((a, "off", "title"))
        ev.append((b, "on", "title"))
    return sorted(ev)
