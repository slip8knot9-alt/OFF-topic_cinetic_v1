# -*- coding: utf-8 -*-
"""Рендер фильма «OFF-topic» (cinetic_v1) через stage.py из скилла cinetic-studio.

Шаги (можно запускать по отдельности):
  python tools/render_film.py picture            # work/picture.mp4 (H.264, 1440 кадров)
  python tools/render_film.py audio              # audio/mix_raw.wav + audio/music_raw.wav
  python tools/render_film.py finish             # final/Favorite_mumbite_cinetic_v1.mp4 (видео + звук)
  python tools/render_film.py all                # всё подряд

Пути и параметры — в film/config.py и константах ниже. Повторный запуск не
перезаписывает существующие файлы (stage.render/finish требуют новый путь):
удалите старый файл или укажите --picture/--out.
"""
import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILM = ROOT / "film"
sys.path.insert(0, str(FILM))

SKILL_SCRIPTS = Path(os.environ.get("CINETIC_STAGE", ""))
if not SKILL_SCRIPTS or not SKILL_SCRIPTS.exists():
    raise SystemExit("Set CINETIC_STAGE env var to cinetic-studio scripts directory")
sys.path.insert(0, str(SKILL_SCRIPTS))

import numpy as np
import static_ffmpeg

static_ffmpeg.add_paths()          # ffmpeg/ffprobe в PATH (ffmpeg обязателен для stage)

import stage                       # noqa: E402  (после add_paths)
import audio_synth                 # noqa: E402
import film                        # noqa: E402
from config import (SECONDS, FPS, W, H, WORK, FINAL, AUDIO, T_CUT_IN,  # noqa: E402
                    T_PUSH0, T_PUSH1, T_POP, T_PULL, T_PULL_END)

CUTS = (int(round(T_CUT_IN * FPS)),)      # 180 — начало новой сцены (бар)
PICTURE = WORK / "picture.mp4"
FINAL_MOVIE = FINAL / "OFF-topic_cinetic_v1.mp4"
LUFS_TARGET = -15.0
FADE = 0.25            # финальное затухание уже вшито в audio_synth (23.05–24.0)


def do_picture(picture=PICTURE, crf=15, threads=4, start=0, stop=None):
    picture = Path(picture)
    if picture.exists():
        raise FileExistsError(picture)
    print("[picture] %s  %dx%d@%d, %d кадров, crf=%d" % (picture.name, W, H, FPS, int(SECONDS * FPS), crf))
    t0 = time.time()
    scene = film.Film()
    stage.render(scene, str(picture), SECONDS, W, H, FPS, samples=1, shutter=0.42,
                 crf=crf, start=start, stop=stop, cuts=CUTS, threads=threads)
    print("[picture] готово за %.1f c -> %s" % (time.time() - t0, picture))


def do_audio():
    mix, music, sfx = audio_synth.build_mix()
    wav = AUDIO / "mix_raw.wav"
    audio_synth.write_wav(wav, mix)
    audio_synth.write_wav(AUDIO / "music_raw.wav", music * 0.5)
    rms = float(np.sqrt(np.mean(mix ** 2)))
    print("[audio] %s: %s, peak=%.3f, rms=%.1f dBFS" % (
        wav.name, mix.shape, float(np.max(np.abs(mix))), 20 * np.log10(max(rms, 1e-9))))
    return mix


def do_finish(picture=PICTURE, out=FINAL_MOVIE, lufs=LUFS_TARGET):
    picture, out = Path(picture), Path(out)
    if out.exists():
        raise FileExistsError(out)
    bed = do_audio()
    assert bed.shape == (int(round(SECONDS * 48000)), 2), bed.shape
    print("[finish] %s -> %s (цель %.1f LUFS, fade=%.2f c)" % (picture.name, out.name, lufs, FADE))
    t0 = time.time()
    info = stage.finish(picture, str(out), SECONDS, FPS, bed, fade=FADE, lufs=lufs)
    print("[finish] готово за %.1f c: %s" % (time.time() - t0, info))
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["picture", "audio", "finish", "all"])
    ap.add_argument("--picture", default=str(PICTURE))
    ap.add_argument("--out", default=str(FINAL_MOVIE))
    ap.add_argument("--crf", type=int, default=15)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--lufs", type=float, default=LUFS_TARGET)
    a = ap.parse_args()
    if a.step in ("picture", "all"):
        do_picture(a.picture, a.crf, a.threads)
    if a.step == "audio":
        do_audio()
    if a.step in ("finish", "all"):
        do_finish(a.picture, a.out, a.lufs)


if __name__ == "__main__":
    main()
