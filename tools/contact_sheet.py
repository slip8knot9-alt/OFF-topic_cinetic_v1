# -*- coding: utf-8 -*-
"""Контактный лист из готового ролика (для визуальной приёмки).

python tools/contact_sheet.py [movie] [out.png]
Извлекает 24 кадра на заданных моментах (включая обе стороны склейки и «ПОП!»)
и собирает сетку 4x6 (каждый кадр 640x360, NEAREST-уменьшение).
"""
import subprocess
import sys
from pathlib import Path

import static_ffmpeg

static_ffmpeg.add_paths()

ROOT = Path(__file__).resolve().parents[1]
movie = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "final" / "Favorite_mumbite_cinetic_v1.mp4"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "work" / "stills" / "final_contact_sheet.png"

TIMES = [0.30, 0.58, 1.55, 2.70, 3.00, 3.12, 4.00, 4.85, 5.00, 5.06, 5.30, 6.70,
         8.60, 10.80, 12.90, 15.20, 17.20, 18.00, 19.50, 20.45, 20.90, 21.20, 21.60, 22.30]

frames = sorted(set(int(round(t * 60)) for t in TIMES))
sel = "+".join("eq(n\\,%d)" % f for f in frames)
vf = "select='%s',scale=640:360:flags=neighbor,tile=4x%d" % (sel, (len(frames) + 3) // 4)
out.parent.mkdir(parents=True, exist_ok=True)
r = subprocess.run(
    ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(movie), "-vf", vf,
     "-frames:v", "1", "-update", "1", str(out)],
    stderr=subprocess.PIPE,
)
if r.returncode != 0:
    raise SystemExit(r.stderr.decode("utf8", "replace"))
print("saved", out, "frames:", frames)
