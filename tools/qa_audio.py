# -*- coding: utf-8 -*-
"""Проверка синхронности звука в готовом ролике: декодирует AAC-дорожку и
сравнивает энергию до/после каждой ключевой точки таймлайна.

python tools/qa_audio.py [movie]
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
import static_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "film"))
static_ffmpeg.add_paths()

from config import (T_CUT_IN, T_POP, T_TITLE_IN, T_TAGLINE_IN, PIP_TIMES,  # noqa: E402
                    PIPS_REST_T)
from show import BEATS_X  # noqa: E402

SR = 48000
movie = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "final" / "Favorite_mumbite_cinetic_v1.mp4"
raw = subprocess.check_output(
    ["ffmpeg", "-hide_banner", "-v", "error", "-i", str(movie), "-map", "0:a:0",
     "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"])
x = np.frombuffer(raw, dtype="<f4").reshape(-1, 2).astype(np.float64)
mono = x.mean(axis=1)
print("decoded: %.3f s, peak %.3f, rms %.1f dBFS" % (len(mono) / SR, np.abs(x).max(),
                                                       20 * np.log10(np.sqrt(np.mean(x ** 2)))))


def db(a):
    return 20 * np.log10(max(1e-9, float(np.sqrt(np.mean(a ** 2)))))


def band(sig, lo, hi):
    spec = np.fft.rfft(sig)
    f = np.fft.rfftfreq(len(sig), 1.0 / SR)
    keep = (f >= lo) & (f <= hi)
    return np.fft.irfft(spec * keep, len(sig))


events = [("дверь/колокольчик", T_CUT_IN, 500, 1700),
          ("ПОП!", T_POP, 60, 500),
          ("подпись", T_TAGLINE_IN, 300, 900)]
events += [("реплика %d (%s)" % (i + 1, b["who"]), b["t0"], 200, 800) for i, b in enumerate(BEATS_X)]
events += [("зажигание неона", T_TITLE_IN, 1500, 6000)]
# нотки мест: C6 (1046 Гц), E6 (1318 Гц), G6 (1568 Гц) — у каждой своя полоса
events += [("место %d" % (k + 1), t, 950 + 140 * k, 1200 + 200 * k) for k, t in enumerate(PIP_TIMES)]
for name, t, lo, hi in events:
    b = band(mono, lo, hi)
    i = int(round(t * SR))
    pre = db(b[max(0, i - int(0.12 * SR)):max(1, i - int(0.015 * SR))])
    post = db(b[i:i + int(0.09 * SR)])
    pk = 20 * np.log10(max(1e-9, float(np.abs(x[i:i + int(0.09 * SR)]).max())))
    print("  %-22s t=%6.2f c  до %6.1f dB -> после %6.1f dB  (Δ %+5.1f)  peak %6.1f dBFS"
          % (name, t, pre, post, post - pre, pk))
