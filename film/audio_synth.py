# -*- coding: utf-8 -*-
"""Синтез всей звуковой дорожки «OFF-topic» (numpy/scipy, без сэмплов).

Выход: audio/mix_raw.wav — стерео 48 кГц float32, 24.0 c (premix для stage.finish).
Один и тот же файл содержит музыку (lo-fi джаз 120 BPM), атмосферу улицы/бара
и все звуковые акценты, синхронизированные с таймлайном show.py/config.py.

Структура:
  0.0–3.0  улица: приглушённая музыка «из-за стены», гул города, гудение неона,
           щелчки подмигивания «m», нарастающий whoosh наезда на дверь
  3.0      склейка: «дзынь» дверного колокольчика + мягкий thump, музыка открывается
  4.7–5.0  тихие щелчки набора над 3-м местом
  5.0      ПОП! (bwoop + щелчок + искры + пружинка)
  6.0…17.7 блупы сообщений (у каждого персонажа своя высота и панорама) + щелчки набора
  20.22    зажигание неона заголовка (электрические потрескивания + «дзынь»)
  21.42…   подпись: поп + три нотки-«места» (красная, голубая, фиолетовая) + «шшш» 7 мест
  22.0     финальный аккорд Fmaj9, плавное затухание до 24.0
"""
import math
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (AUDIO, SECONDS, T_CUT_IN, T_POP, T_PUSH0, T_PULL, T_WIDE,
                    T_TITLE_IN, T_TAGLINE_IN, PIP_TIMES, PIPS_REST_T, T_FADE_START,
                    T_FADE_END, TYPING_LEAD, BEATS, WINK_STREET, WINK_TITLE,
                    PRE_POP_TYPING, POP_DUR)
from show import BEATS_X, _TALK, talk_dur

SR = 48000
N = int(round(SECONDS * SR))
BEAT = 0.5
BAR = 2.0

RNG = np.random.default_rng(20261229)


# ============================================================================
#  Утилиты
# ============================================================================
def midi(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def norm(x, peak=1.0):
    m = float(np.max(np.abs(x))) if len(x) else 0.0
    return x * (peak / m) if m > 1e-12 else x


def lp(x, fc, order=2):
    return sosfilt(butter(order, min(0.99, fc / (SR / 2)), "low", output="sos"), x)


def hp(x, fc, order=2):
    return sosfilt(butter(order, fc / (SR / 2), "high", output="sos"), x)


def bp(x, f1, f2, order=2):
    return sosfilt(butter(order, [f1 / (SR / 2), f2 / (SR / 2)], "band", output="sos"), x)


def noise(n, rng=None):
    return (rng or RNG).normal(size=n)


class Bus:
    """Стереошина фиксированной длины с панорамой и ревербом."""

    def __init__(self, name="bus"):
        self.name = name
        self.dry = np.zeros((N, 2), dtype=np.float64)
        self.wet = np.zeros((N, 2), dtype=np.float64)

    def add(self, sig, t0, gain=1.0, pan=0.0, send=0.0):
        i0 = int(round(t0 * SR))
        if i0 >= N:
            return
        if i0 < 0:
            sig = sig[-i0:]
            i0 = 0
        n = min(len(sig), N - i0)
        if n <= 0:
            return
        ang = (pan + 1.0) * math.pi / 4.0
        gl, gr = math.cos(ang) * gain, math.sin(ang) * gain
        s = sig[:n]
        self.dry[i0:i0 + n, 0] += s * gl
        self.dry[i0:i0 + n, 1] += s * gr
        if send > 0:
            self.wet[i0:i0 + n, 0] += s * gl * send
            self.wet[i0:i0 + n, 1] += s * gr * send

    def add_stereo(self, sl, sr, t0, gain=1.0, send=0.0):
        i0 = int(round(t0 * SR))
        if i0 >= N:
            return
        if i0 < 0:
            sl = sl[-i0:]
            sr = sr[-i0:]
            i0 = 0
        n = min(len(sl), N - i0)
        if n <= 0:
            return
        self.dry[i0:i0 + n, 0] += sl[:n] * gain
        self.dry[i0:i0 + n, 1] += sr[:n] * gain
        if send > 0:
            self.wet[i0:i0 + n, 0] += sl[:n] * gain * send
            self.wet[i0:i0 + n, 1] += sr[:n] * gain * send


def make_ir(seconds=1.9, tau=0.42, seed=7, lp_hz=4200.0):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = rng.normal(size=(n, 2)) * np.exp(-t / tau)[:, None]
    # ранние отражения
    for (d, g, ch) in [(0.011, 0.5, 0), (0.017, 0.42, 1), (0.026, 0.32, 0), (0.034, 0.28, 1)]:
        k = int(d * SR)
        ir[k, ch] += g
    ir[:, 0] = lp(ir[:, 0], lp_hz, 2)
    ir[:, 1] = lp(ir[:, 1], lp_hz, 2)
    ir = hp(ir.T, 220, 2).T
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))
    return ir


IR = make_ir()


def with_reverb(bus, wet_gain=1.0):
    out = bus.dry.copy()
    if np.any(bus.wet):
        wl = fftconvolve(bus.wet[:, 0], IR[:, 0])[:N]
        wr = fftconvolve(bus.wet[:, 1], IR[:, 1])[:N]
        out[:, 0] += wl * wet_gain
        out[:, 1] += wr * wet_gain
    return out


# ============================================================================
#  Инструменты
# ============================================================================
def ep_tone(freq, dur, vel=1.0, seed=0):
    """Электрическое пианино (мягкий колокольный тембр, как Rhodes)."""
    rng = np.random.default_rng(1000 + seed)
    n = int((dur + 0.6) * SR)
    t = np.arange(n) / SR
    det = 1.0 + rng.uniform(-0.0008, 0.0008)
    parts = [(1.0, 1.00, 1.5, 0.0), (2.0, 0.30 + 0.10 * vel, 0.75, 0.3), (3.0, 0.10 + 0.06 * vel, 0.45, 1.1),
             (4.0, 0.045 + 0.03 * vel, 0.28, 0.6), (5.0, 0.02, 0.2, 2.0)]
    s = np.zeros(n)
    for (ratio, amp, tau, ph) in parts:
        s += amp * np.sin(2 * np.pi * freq * det * ratio * t + ph) * np.exp(-t / tau)
    # «зубец» атаки
    s += 0.16 * vel * np.sin(2 * np.pi * freq * 6.0 * t) * np.exp(-t / 0.035)
    env = (1.0 - np.exp(-t / 0.004))
    # приглушение после отпускания клавиши
    rel = np.where(t > dur, np.exp(-(t - dur) / 0.22), 1.0)
    s *= env * rel * vel
    return lp(s, 2600.0 + 1800.0 * vel, 2)


def bell_tone(freq, dur=1.2, vel=1.0, seed=0, tau=0.55, trem=0.22):
    """Вибрафон/колокольчик: основной тон + верхние партиалы, тремоло."""
    rng = np.random.default_rng(2000 + seed)
    n = int((dur + 0.9) * SR)
    t = np.arange(n) / SR
    det = 1.0 + rng.uniform(-0.0006, 0.0006)
    parts = [(1.0, 1.0, tau), (2.0, 0.22, tau * 0.55), (4.0, 0.16, tau * 0.28),
             (9.0, 0.05, 0.06), (13.6, 0.03, 0.035)]
    s = np.zeros(n)
    for (ratio, amp, tt) in parts:
        s += amp * np.sin(2 * np.pi * freq * det * ratio * t) * np.exp(-t / tt)
    s *= (1.0 - np.exp(-t / 0.003)) * (1.0 - trem * 0.5 + trem * 0.5 * np.sin(2 * np.pi * 4.6 * t))
    rel = np.where(t > dur, np.exp(-(t - dur) / 0.3), 1.0)
    return s * rel * vel


def bass_tone(freq, dur, vel=1.0):
    """Контрабас: мягкий плюк с коротким подтягиванием высоты."""
    n = int((dur + 0.35) * SR)
    t = np.arange(n) / SR
    f = freq * (1.0 + 0.012 * np.exp(-t / 0.03))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.zeros(n)
    for (k, amp, tau) in [(1, 1.0, 1.2), (2, 0.42, 0.55), (3, 0.18, 0.3), (4, 0.07, 0.18)]:
        s += amp * np.sin(k * ph) * np.exp(-t / tau)
    env = (1.0 - np.exp(-t / 0.008)) * np.where(t > dur, np.exp(-(t - dur) / 0.09), 1.0)
    return lp(s * env * vel, 1100.0, 2)


def pad_tone(freqs, dur, attack=0.6, release=0.8, cutoff=1300.0):
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(555)
    s = np.zeros(n)
    for f in freqs:
        for det in (-0.0035, 0.0, 0.004):
            ph0 = rng.uniform(0, 2 * np.pi)
            s += np.sin(2 * np.pi * f * (1 + det) * t + ph0)
            s += 0.25 * np.sin(2 * np.pi * 2 * f * (1 + det) * t + ph0 * 0.7)
    s /= (len(freqs) * 3.4)
    env = np.clip(t / attack, 0, 1) ** 1.5 * np.clip((dur + release - t) / release, 0, 1) ** 1.5
    return lp(s * env, cutoff, 2)


def kick(vel=1.0):
    n = int(0.34 * SR)
    t = np.arange(n) / SR
    f = 46.0 + 95.0 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t / 0.11)
    s += 0.25 * hp(noise(n), 1500) * np.exp(-t / 0.004)
    return lp(s * vel, 320.0, 2)


def snare(vel=1.0, seed=0):
    rng = np.random.default_rng(3000 + seed)
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    nz = bp(rng.normal(size=n), 1300, 5200, 2) * np.exp(-t / 0.055)
    tone = np.sin(2 * np.pi * (185 * t + 20 * t * np.exp(-t / 0.02))) * np.exp(-t / 0.045)
    return (nz * 1.0 + tone * 0.55) * (1 - np.exp(-t / 0.0015)) * vel * 0.7


def rim(vel=1.0, seed=0):
    rng = np.random.default_rng(3100 + seed)
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    s = bp(rng.normal(size=n), 1800, 3600, 2) * np.exp(-t / 0.012) + 0.6 * np.sin(2 * np.pi * 820 * t) * np.exp(-t / 0.012)
    return s * vel * 0.5


def hat(vel=1.0, open_=False, seed=0):
    rng = np.random.default_rng(3200 + seed)
    tau = 0.085 if open_ else 0.022
    n = int((0.3 if open_ else 0.09) * SR)
    t = np.arange(n) / SR
    s = hp(rng.normal(size=n), 6500, 2) * np.exp(-t / tau)
    return s * vel * 0.5


def shaker(vel=1.0, seed=0):
    rng = np.random.default_rng(3300 + seed)
    n = int(0.07 * SR)
    t = np.arange(n) / SR
    s = bp(rng.normal(size=n), 4200, 9000, 2) * np.exp(-t / 0.018) * (1 - np.exp(-t / 0.003))
    return s * vel * 0.4


def clap(vel=1.0, seed=0):
    rng = np.random.default_rng(3400 + seed)
    n = int(0.2 * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for d, g in [(0.0, 0.7), (0.011, 0.85), (0.022, 1.0)]:
        k = int(d * SR)
        seg = bp(rng.normal(size=n - k), 900, 3200, 2) * np.exp(-np.arange(n - k) / (0.07 * SR))
        s[k:] += seg * g
    return s * vel * 0.35


# ============================================================================
#  Музыка: 12 тактов по 2.0 с, 120 BPM, свинг 58/42
# ============================================================================
CHORDS = {
    "Dm9": dict(bass=38, notes=[50, 53, 57, 60, 64]),        # D3 F3 A3 C4 E4
    "G13": dict(bass=43, notes=[47, 53, 57, 59, 64]),        # B2 F3 A3 B3 E4
    "Cmaj9": dict(bass=36, notes=[48, 55, 59, 62, 64]),      # C3 G3 B3 D4 E4
    "Am9": dict(bass=45, notes=[48, 52, 55, 59, 60]),        # C3 E3 G3 B3 C4
    "Fmaj9": dict(bass=41, notes=[48, 53, 57, 60, 67]),      # C3 F3 A3 C4 G4
}
PROG = ["Dm9", "G13", "Cmaj9", "Am9", "Dm9", "G13", "Cmaj9", "Am9", "Dm9", "G13", "Cmaj9", "Fmaj9"]

# Мелодия (вибрафон): (такт, доля в секундах от начала такта, midi, длительность, громкость)
MELODY = [
    (2, 0.50, 69, 0.5, 0.55), (2, 0.80, 72, 0.4, 0.5), (2, 1.30, 76, 0.9, 0.6), (2, 1.80, 74, 0.4, 0.5),
    (3, 0.50, 72, 0.5, 0.55), (3, 0.80, 69, 0.6, 0.5), (3, 1.30, 67, 0.6, 0.5), (3, 1.80, 69, 0.5, 0.5),
    (4, 0.50, 74, 0.4, 0.6), (4, 0.80, 76, 0.4, 0.55), (4, 1.30, 77, 0.8, 0.62), (4, 1.80, 76, 0.3, 0.5),
    (4, 2.50, 74, 0.6, 0.55),
    (5, 0.50, 71, 0.5, 0.55), (5, 1.05, 74, 0.5, 0.55), (5, 1.55, 77, 0.7, 0.6), (5, 2.55, 76, 0.3, 0.5),
    (5, 2.80, 74, 0.5, 0.5),
    (6, 0.50, 76, 0.5, 0.6), (6, 1.05, 79, 0.5, 0.6), (6, 1.55, 76, 0.5, 0.55), (6, 2.05, 74, 0.4, 0.52),
    (6, 2.55, 72, 0.6, 0.55),
    (7, 0.50, 69, 0.5, 0.55), (7, 1.05, 72, 0.4, 0.52), (7, 1.55, 76, 0.6, 0.6), (7, 2.30, 74, 0.3, 0.5),
    (7, 2.55, 72, 0.5, 0.52),
    (8, 0.50, 74, 0.4, 0.58), (8, 0.80, 77, 0.4, 0.58), (8, 1.30, 81, 0.8, 0.62), (8, 1.80, 79, 0.4, 0.55),
    (8, 2.50, 77, 0.6, 0.55),
    (9, 0.50, 76, 0.5, 0.58), (9, 1.05, 74, 0.5, 0.54), (9, 1.55, 71, 0.9, 0.58),
    (10, 0.00, 72, 0.8, 0.62), (10, 0.55, 76, 0.8, 0.58), (10, 1.30, 79, 1.2, 0.62), (10, 2.05, 76, 0.8, 0.5),
    (11, 0.00, 77, 1.4, 0.62), (11, 0.30, 81, 1.4, 0.55), (11, 0.60, 84, 1.8, 0.55), (11, 0.95, 88, 1.8, 0.42),
]


def build_music():
    b_keys = Bus("keys")
    b_bass = Bus("bass")
    b_drum = Bus("drums")
    b_mel = Bus("melody")
    b_pad = Bus("pad")
    rng = np.random.default_rng(4242)

    for bar, name in enumerate(PROG):
        ch = CHORDS[name]
        t_bar = bar * BAR
        final = (bar == len(PROG) - 1)

        # ---- электро-пианино: синкопированная «компировка» ----
        if final:
            hits = [(0.00, 1.9, 0.85)]
        elif bar == 0:
            hits = [(0.00, 1.3, 0.8), (1.30, 0.6, 0.6)]
        else:
            hits = [(0.00, 0.62, 0.85), (0.80, 0.34, 0.56), (1.30, 0.62, 0.70)]
        for (off, dur, vel) in hits:
            for k, note in enumerate(ch["notes"]):
                st = off + 0.011 * k + rng.uniform(-0.006, 0.006)
                sig = ep_tone(midi(note), dur, vel * (0.92 + 0.08 * rng.random()), seed=bar * 31 + k)
                b_keys.add(sig, t_bar + st, gain=0.16, pan=-0.28 + 0.1 * (k % 3), send=0.55)
        # верхняя «искорка» на сильную долю
        top = ch["notes"][-1] + 12
        b_keys.add(ep_tone(midi(top), 0.5, 0.5, seed=bar * 17), t_bar + 0.005, gain=0.07, pan=0.25, send=0.8)

        # ---- контрабас ----
        root = ch["bass"]
        nroot = CHORDS[PROG[(bar + 1) % len(PROG)]]["bass"]
        if final:
            bn = [(0.00, root, 1.1, 1.0), (1.00, root + 7, 1.7, 0.8)]
        else:
            approach = nroot - 2 if nroot <= root else nroot + 2
            if approach == root:
                approach = nroot + 2
            bn = [(0.00, root, 0.85, 1.0), (0.80, root + 7, 0.36, 0.72),
                  (1.00, root, 0.72, 0.9), (1.80, approach, 0.28, 0.62)]
        for (off, m, dur, vel) in bn:
            b_bass.add(bass_tone(midi(m), dur, vel), t_bar + off + rng.uniform(-0.004, 0.004),
                       gain=0.42, pan=0.0, send=0.05)

        # ---- барабаны (со 2-го такта) ----
        if bar >= 1:
            sw = 0.30   # свинг: восьмая после доли — через 0.30 с
            kicks = [(0.00, 0.95), (0.80, 0.62)] if not final else [(0.00, 1.0)]
            for (off, v) in kicks:
                b_drum.add(kick(v), t_bar + off + rng.uniform(-0.003, 0.003), gain=0.52, pan=0.0, send=0.04)
            if not final:
                for i, off in enumerate((0.50, 1.50)):
                    if bar % 2 == 1:
                        b_drum.add(snare(0.85, seed=bar * 5 + i), t_bar + off + 0.006, gain=0.26, pan=0.08, send=0.18)
                    else:
                        b_drum.add(snare(0.55, seed=bar * 5 + i), t_bar + off + 0.006, gain=0.22, pan=0.08, send=0.18)
                        b_drum.add(rim(0.7, seed=bar * 7 + i), t_bar + off + 0.006, gain=0.22, pan=-0.2, send=0.2)
                # хай-хэт: свингующие восьмые + шейкер на 16-х
                for b in range(4):
                    tb = b * BEAT
                    b_drum.add(hat(0.9 if b % 2 == 0 else 0.7, seed=bar * 11 + b), t_bar + tb, gain=0.115, pan=0.22, send=0.1)
                    off = tb + sw
                    b_drum.add(hat(0.62, open_=(b == 2), seed=bar * 11 + b + 50), t_bar + off + rng.uniform(-0.006, 0.006),
                               gain=0.095, pan=0.22, send=0.1)
                    for k in range(2):
                        ts = tb + k * 0.25 + sw * (0.5 if k == 1 else 0.0) - 0.0
                        ts = tb + (0.15 if k == 1 else 0.0)
                        b_drum.add(shaker(0.5 + 0.2 * ((b + k) % 2), seed=bar * 13 + b * 2 + k), t_bar + ts,
                                   gain=0.075, pan=-0.3, send=0.08)
                if bar in (5, 9):   # лёгкий клэп на 4-й доле для «вкуса»
                    b_drum.add(clap(0.5, seed=bar), t_bar + 1.50, gain=0.3, pan=0.05, send=0.25)

        # ---- пэд (вступление/финал) ----
        if bar in (0, 10, 11):
            b_pad.add(pad_tone([midi(m) for m in ch["notes"][:4]], BAR - 0.1, attack=0.5, release=0.7,
                               cutoff=1100.0), t_bar, gain=0.11, pan=0.0, send=0.5)

    # ---- мелодия (вибрафон) ----
    for (bar, off, m, dur, vel) in MELODY:
        b_mel.add(bell_tone(midi(m), dur, vel, seed=bar * 41 + int(off * 100)), bar * BAR + off,
                  gain=0.20, pan=0.12 if (bar % 2 == 0) else -0.12, send=0.6)
    # ---- «искры» после ПОП (5.0): короткое арпеджио вверх ----
    for k, m in enumerate((84, 88, 91, 96)):
        b_mel.add(bell_tone(midi(m), 0.35, 0.5, seed=900 + k, tau=0.3), T_POP + 0.02 + k * 0.045,
                  gain=0.12, pan=0.3 - 0.2 * k, send=0.7)

    keys = with_reverb(b_keys, 0.85)
    bass = with_reverb(b_bass, 0.85)
    drums = with_reverb(b_drum, 0.85)
    mel = with_reverb(b_mel, 0.9)
    pad = with_reverb(b_pad, 0.9)
    return keys + bass + drums + mel + pad


# ============================================================================
#  Звуковые эффекты
# ============================================================================
def click(rng, dur=0.022, f1=2400, f2=7000, tau=0.004, peak=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = bp(rng.normal(size=n), f1, f2, 2) * np.exp(-t / tau)
    s += 0.35 * np.sin(2 * np.pi * (f1 * 0.62) * t) * np.exp(-t / 0.006)
    return norm(s, peak)


def bloop(f1, f2, dur=0.24, tau=0.065, peak=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    fenv = f2 + (f1 - f2) * np.exp(-t / 0.032)
    ph = 2 * np.pi * np.cumsum(fenv) / SR
    s = np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.10 * np.sin(3 * ph)
    env = (1 - np.exp(-t / 0.003)) * np.exp(-t / tau)
    return norm(s * env, peak)


def chime(freq, dur=1.1, tau=0.35, bright=0.35, peak=1.0):
    n = int((dur + 0.2) * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * freq * t) * np.exp(-t / tau)
    s += bright * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t / (tau * 0.45))
    s += bright * 0.5 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-t / (tau * 0.22))
    s *= (1 - np.exp(-t / 0.002))
    return norm(s, peak)


def buzz_wave(n, base=100.0, rng=None, seed=1):
    r = np.random.default_rng(seed)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k in range(1, 14):
        s += np.sin(2 * np.pi * base * k * t + r.uniform(0, 6.28)) / (k ** 0.85)
    s = bp(s, 260, 3200, 2)
    # лёгкая «дрожь» и потрескивание
    am = 0.78 + 0.22 * np.sin(2 * np.pi * 17.0 * t + r.uniform(0, 6.28))
    crack = np.zeros(n)
    for _ in range(max(1, n // (SR // 22))):
        i = r.integers(0, max(1, n - 200))
        crack[i:i + 120] += r.normal(size=120) * np.exp(-np.arange(120) / 22.0)
    return norm(lp(s * am + 0.5 * hp(crack, 2500, 2), 4200, 2), 1.0)


def build_sfx():
    sfx = Bus("sfx")
    rng = np.random.default_rng(9001)

    # ---------------- УЛИЦА 0–3.0 ----------------
    # гул города: коричневатый шум + далёкий «трафик»
    n_st = int(3.25 * SR)
    t_st = np.arange(n_st) / SR
    city = lp(rng.normal(size=n_st), 190, 2) + 0.35 * bp(rng.normal(size=n_st), 220, 520, 2)
    city *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.23 * t_st + 0.6)
    env_st = np.clip(t_st / 0.25, 0, 1) * np.clip((3.02 - t_st) / 0.25, 0, 1)
    city *= env_st
    city_r = lp(rng.normal(size=n_st), 190, 2) + 0.3 * bp(rng.normal(size=n_st), 200, 480, 2)
    city_r *= (0.75 + 0.25 * np.sin(2 * np.pi * 0.19 * t_st + 2.0)) * env_st
    sfx.add_stereo(norm(city, 0.05), norm(city_r, 0.05), 0.0, gain=1.0, send=0.05)
    # ветер/воздух вечера
    air = bp(rng.normal(size=n_st), 700, 2400, 2) * env_st * (0.6 + 0.4 * np.sin(2 * np.pi * 0.31 * t_st + 1.1))
    sfx.add(norm(air, 0.012), 0.0, gain=1.0, pan=-0.1, send=0.1)

    # гудение неоновой вывески (100 Гц с гармониками)
    hum = buzz_wave(int(3.05 * SR), 100.0, seed=5)
    th = np.arange(len(hum)) / SR
    hum_env = np.clip(th / 0.12, 0, 1) * np.clip((3.02 - th) / 0.06, 0, 1)
    sfx.add(hum * hum_env, 0.0, gain=0.050, pan=0.05, send=0.08)

    # щелчки подмигивания «m» на вывеске
    for i, (a, b) in enumerate(WINK_STREET):
        sfx.add(click(rng, 0.03, 2000, 6000, 0.005, 1.0), a, gain=0.115, pan=0.18, send=0.12)
        sfx.add(chime(1480.0, 0.12, 0.022, 0.3, 1.0), a, gain=0.036, pan=0.18, send=0.15)
        sfx.add(click(rng, 0.035, 2600, 7500, 0.006, 1.0), b, gain=0.135, pan=0.18, send=0.12)
        sfx.add(chime(1976.0, 0.16, 0.03, 0.35, 1.0), b, gain=0.052, pan=0.18, send=0.2)

    # нарастающий whoosh наезда камеры (2.05–3.0)
    t0w, t1w = 2.05, 3.0
    nw = int((t1w - t0w) * SR)
    tw = np.arange(nw) / SR
    u = tw / (t1w - t0w)
    wn = rng.normal(size=nw)
    lo = bp(wn, 160, 520, 2)
    mid = bp(wn, 420, 1500, 2)
    hi = bp(wn, 1200, 3600, 2)
    sweep = lo * (1 - u) ** 1.5 * 0.9 + mid * np.sin(np.pi * u) ** 1.2 * 1.1 + hi * u ** 2.2 * 1.3
    env = u ** 2.4
    # мягкое стерео-расширение: два слегка разных шумовых потока
    wl = sweep * env
    wr = (bp(rng.normal(size=nw), 160, 520, 2) * (1 - u) ** 1.5 * 0.9 +
          bp(rng.normal(size=nw), 420, 1500, 2) * np.sin(np.pi * u) ** 1.2 * 1.1 +
          bp(rng.normal(size=nw), 1200, 3600, 2) * u ** 2.2 * 1.3) * env
    pk = max(np.max(np.abs(wl)), np.max(np.abs(wr)))
    fade_end = np.clip((t1w - (t0w + tw)) / 0.03, 0, 1)
    sfx.add_stereo(norm(wl * fade_end, 0.20), norm(wr * fade_end, 0.20), t0w, gain=1.0, send=0.15)

    # ---------------- СКЛЕЙКА 3.0: дверь ----------------
    # мягкий «толчок» двери
    n_th = int(0.35 * SR)
    t_th = np.arange(n_th) / SR
    thump = np.sin(2 * np.pi * (58 + 50 * np.exp(-t_th / 0.03)) * t_th) * np.exp(-t_th / 0.09)
    sfx.add(norm(thump, 0.30), T_CUT_IN, gain=1.0, pan=0.0, send=0.25)
    # колокольчик над дверью: «дзынь-дон» (G5 -> E5)
    sfx.add(chime(midi(79), 1.3, 0.42, 0.42, 1.0), T_CUT_IN + 0.0, gain=0.15, pan=-0.12, send=0.6)
    sfx.add(chime(midi(76), 1.5, 0.5, 0.42, 1.0), T_CUT_IN + 0.17, gain=0.14, pan=0.12, send=0.6)
    # шорох открывающейся двери
    n_d = int(0.45 * SR)
    t_d = np.arange(n_d) / SR
    door = bp(rng.normal(size=n_d), 260, 1100, 2) * np.sin(np.pi * np.clip(t_d / 0.45, 0, 1)) ** 1.5
    sfx.add(norm(door, 0.06), T_CUT_IN, gain=1.0, pan=0.0, send=0.3)

    # ---------------- ФОН БАРА 3.0–24.0 ----------------
    n_bar = int((SECONDS - T_CUT_IN) * SR)
    tb = np.arange(n_bar) / SR
    tone = lp(rng.normal(size=n_bar), 260, 2) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.13 * tb))
    tone_r = lp(rng.normal(size=n_bar), 260, 2) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.11 * tb + 1.3))
    env_b = np.clip(tb / 0.4, 0, 1) * np.clip((SECONDS - T_CUT_IN - tb) / 0.6, 0, 1)
    sfx.add_stereo(norm(tone * env_b, 0.020), norm(tone_r * env_b, 0.020), T_CUT_IN, gain=1.0)

    # ---------------- НАБОР ТЕКСТА И БЛУПЫ СООБЩЕНИЙ ----------------
    char_spec = {
        "rus": dict(pan=-0.36, f1=262.0, f2=392.0),
        "vlad": dict(pan=0.0, f1=330.0, f2=494.0),
        "nov": dict(pan=0.36, f1=415.0, f2=622.0),
    }
    # индикатор набора над пустым 3-м местом (Новичок)
    a, b, who = PRE_POP_TYPING
    k = 0
    tc = a
    while tc < b - 0.004:
        sfx.add(click(rng, 0.02, 1500, 5200, 0.005, 1.0), tc, gain=0.16, pan=0.36, send=0.1)
        tc += 0.085
        k += 1
    # индикаторы перед каждой репликой
    for bt in BEATS_X:
        sp = char_spec[bt["who"]]
        ts = bt["t0"] - TYPING_LEAD
        for j, off in enumerate((0.0, 0.10, 0.20)):
            sfx.add(click(rng, 0.018, 1700, 5600, 0.0045, 1.0), ts + off, gain=0.115, pan=sp["pan"], send=0.1)
        # блуп сообщения
        sfx.add(click(rng, 0.014, 2200, 6000, 0.003, 1.0), bt["t0"], gain=0.15, pan=sp["pan"], send=0.1)
        sfx.add(bloop(sp["f1"], sp["f2"], 0.26, 0.07, 1.0), bt["t0"], gain=0.31, pan=sp["pan"], send=0.3)
        sfx.add(bell_tone(sp["f2"] * 2.0, 0.25, 0.5, seed=77, tau=0.18), bt["t0"] + 0.01, gain=0.075,
                pan=sp["pan"], send=0.4)

    # ---------------- ПОП! 5.0 ----------------
    tp = T_POP
    # 1) низкий «бвуп»
    n1 = int(0.32 * SR)
    t1 = np.arange(n1) / SR
    f = 68.0 + 270.0 * np.exp(-t1 / 0.036)
    ph = 2 * np.pi * np.cumsum(f) / SR
    bwoop = np.sin(ph) * np.exp(-t1 / 0.085) * (1 - np.exp(-t1 / 0.0015))
    sfx.add(norm(bwoop, 0.60), tp, gain=1.0, pan=0.18, send=0.25)
    # 2) «п!» — шумовой хлопок
    n2 = int(0.09 * SR)
    t2 = np.arange(n2) / SR
    pah = bp(rng.normal(size=n2), 900, 4200, 2) * np.exp(-t2 / 0.018)
    sfx.add(norm(pah, 0.34), tp, gain=1.0, pan=0.20, send=0.3)
    # 3) пружинка-«боинг»
    n3 = int(0.34 * SR)
    t3 = np.arange(n3) / SR
    f3 = 360.0 + 190.0 * (1 - np.exp(-t3 / 0.06)) + 55.0 * np.sin(2 * np.pi * 13.0 * t3) * np.exp(-t3 / 0.12)
    spring = np.sin(2 * np.pi * np.cumsum(f3) / SR) * np.exp(-t3 / 0.11) * (1 - np.exp(-t3 / 0.004))
    sfx.add(norm(spring, 0.16), tp + 0.025, gain=1.0, pan=0.22, send=0.35)
    # 4) искры-звёздочки
    for k, m in enumerate((84, 88, 91, 96, 100)):
        sfx.add(bell_tone(midi(m), 0.3, 0.55, seed=500 + k, tau=0.26), tp + 0.03 + k * 0.04,
                gain=0.075, pan=0.30 - 0.12 * k, send=0.6)
    # 5) «чпок»-возврат через 0.42 с (лёгкий)
    sfx.add(bloop(300.0, 520.0, 0.16, 0.04, 1.0), tp + POP_DUR - 0.02, gain=0.055, pan=0.28, send=0.3)

    # ---------------- ФИНАЛ: неон, подпись, места ----------------
    # зажигание заголовка
    seq = [(0.00, 0.05), (0.10, 0.17), (0.27, 0.34), (0.43, 0.70)]
    for i, (a, b) in enumerate(seq):
        nz = int((b - a) * SR)
        bz = buzz_wave(nz, 100.0, seed=40 + i)
        tz = np.arange(nz) / SR
        envz = np.clip(tz / 0.008, 0, 1) * np.clip((b - a - tz) / 0.02, 0, 1)
        sfx.add(bz * envz, T_TITLE_IN + a, gain=0.10 if i < 3 else 0.075, pan=0.0, send=0.15)
        sfx.add(click(rng, 0.02, 2400, 7000, 0.004, 1.0), T_TITLE_IN + a, gain=0.16, pan=-0.15 + 0.1 * i, send=0.15)
        if i < 3:
            sfx.add(click(rng, 0.02, 2000, 6000, 0.004, 1.0), T_TITLE_IN + b, gain=0.13, pan=0.15 - 0.1 * i, send=0.15)
    # «дзынь» стабилизации неона
    sfx.add(chime(1568.0, 0.9, 0.30, 0.35, 1.0), T_TITLE_IN + 0.43, gain=0.085, pan=-0.25, send=0.5)
    sfx.add(chime(2093.0, 0.9, 0.28, 0.35, 1.0), T_TITLE_IN + 0.47, gain=0.07, pan=0.25, send=0.5)
    # мягкий «вжух» включения
    n_v = int(0.5 * SR)
    t_v = np.arange(n_v) / SR
    vsh = bp(rng.normal(size=n_v), 500, 2600, 2) * np.sin(np.pi * np.clip(t_v / 0.5, 0, 1)) ** 2
    sfx.add(norm(vsh, 0.05), T_TITLE_IN, gain=1.0, pan=0.0, send=0.3)
    # подмигивания «m» в заголовке
    for (a, b) in WINK_TITLE:
        sfx.add(click(rng, 0.028, 2000, 6000, 0.005, 1.0), a, gain=0.11, pan=-0.05, send=0.2)
        sfx.add(chime(1480.0, 0.12, 0.022, 0.3, 1.0), a, gain=0.036, pan=-0.05, send=0.2)
        sfx.add(click(rng, 0.032, 2600, 7500, 0.006, 1.0), b, gain=0.13, pan=-0.05, send=0.2)
        sfx.add(chime(1976.0, 0.16, 0.03, 0.35, 1.0), b, gain=0.046, pan=-0.05, send=0.25)
    # подпись: поп + три нотки занятых мест
    sfx.add(bloop(392.0, 784.0, 0.16, 0.035, 1.0), T_TAGLINE_IN, gain=0.19, pan=0.0, send=0.3)
    sfx.add(click(rng, 0.016, 2200, 6500, 0.003, 1.0), T_TAGLINE_IN, gain=0.13, pan=0.0, send=0.15)
    for k, (tt, m) in enumerate(zip(PIP_TIMES, (84, 88, 91))):
        sfx.add(bell_tone(midi(m), 0.4, 0.6, seed=600 + k, tau=0.30), tt, gain=0.125,
                pan=-0.12 + 0.12 * k, send=0.5)
        sfx.add(click(rng, 0.014, 2400, 6000, 0.003, 1.0), tt, gain=0.085, pan=-0.12 + 0.12 * k, send=0.15)
    # семь свободных мест: тихий «шшш»
    n_s = int(0.22 * SR)
    t_s = np.arange(n_s) / SR
    shh = bp(rng.normal(size=n_s), 2600, 7500, 2) * np.sin(np.pi * np.clip(t_s / 0.22, 0, 1)) ** 1.6
    sfx.add(norm(shh, 0.085), PIPS_REST_T, gain=1.0, pan=0.05, send=0.2)
    sfx.add(bloop(196.0, 147.0, 0.14, 0.04, 1.0), PIPS_REST_T, gain=0.09, pan=0.0, send=0.2)

    return with_reverb(sfx, 0.9)


# ============================================================================
#  Сборка микса
# ============================================================================
def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def build_mix():
    music = build_music()
    # громкость музыки: RMS в диалоге (6–18 с) -> 0.115
    seg = music[int(6 * SR):int(18 * SR)]
    rms = float(np.sqrt(np.mean(seg ** 2)))
    music *= (0.115 / rms)

    t = np.arange(N) / SR
    # приглушение «из-за стены» до 3.0 и открытие на склейке
    muff = np.stack([lp(music[:, 0], 640.0, 3), lp(music[:, 1], 640.0, 3)], axis=1)
    low_gain = 0.62
    mix_curve = smoothstep((t - 2.93) / 0.20)          # 0 = приглушено, 1 = открыто
    bed = muff * (low_gain * (1 - mix_curve))[:, None] + music * mix_curve[:, None]
    # лёгкий подъём громкости после двери, чтобы комната «раскрылась»
    open_curve = 0.86 + 0.14 * smoothstep((t - 2.95) / 0.45)
    bed *= open_curve[:, None]

    sfx = build_sfx()
    mix = bed + sfx

    # общее затухание в конце + мягкий старт
    fade_out = 1.0 - smoothstep((t - 23.05) / (SECONDS - 0.02 - 23.05))
    fade_in = smoothstep(t / 0.18)
    mix *= (fade_out * fade_in)[:, None]

    # мягкое насыщение (аналог мягкого лимитера): поджимает пики «ПОП!»,
    # чтобы линейная нормализация громкости не упиралась в потолок true peak
    drive = 0.68
    mix = drive * np.tanh(mix / drive)
    return mix, music, sfx


def write_wav(path, data):
    """Записать стерео-файл 48 кГц (32-бит float WAV через soundfile, иначе 16-бит PCM)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.clip(np.asarray(data, dtype=np.float64), -1.0, 1.0)
    try:
        import soundfile as sf
        sf.write(str(path), x.astype(np.float32), SR, subtype="FLOAT")
        return
    except Exception:
        pass
    pcm = np.round(x * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    mix, music, sfx = build_mix()
    write_wav(AUDIO / "mix_raw.wav", mix)
    write_wav(AUDIO / "music_raw.wav", music * 0.5)
    rms = float(np.sqrt(np.mean(mix ** 2)))
    print("mix_raw.wav:", mix.shape, "peak=%.3f" % float(np.max(np.abs(mix))), "rms=%.4f (%.1f dBFS)" % (rms, 20 * math.log10(rms)))
    for (a, b) in [(0, 3), (3, 5), (5, 6), (6, 10), (10, 17.7), (17.7, 20), (20, 22), (22, 23.2), (23.2, 24)]:
        seg = mix[int(a * SR):int(b * SR)]
        r = float(np.sqrt(np.mean(seg ** 2)))
        pk = float(np.max(np.abs(seg)))
        print("  %5.1f-%5.1f  rms %6.1f dBFS  peak %6.1f dBFS" % (a, b, 20 * math.log10(max(r, 1e-9)), 20 * math.log10(max(pk, 1e-9))))
