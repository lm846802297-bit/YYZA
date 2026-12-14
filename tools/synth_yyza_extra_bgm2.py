"""Render three more original YYZA loops using only synthesized instruments.

Usage:
    & "C:\\yyza_tts\\.venv\\Scripts\\python.exe" tools/synth_yyza_extra_bgm2.py

Requires NumPy, soundfile and pyloudnorm. The target files must not already
exist; this script never overwrites an existing track.
"""
import argparse
from pathlib import Path

import pyloudnorm as pyln
import soundfile as sf

from synth_yyza_extra_bgm import SR, normalize, render

# Same restrained gothic palette, three different rooms:
# dinner table, cold storage, and a lamp-lit book.
SCORES = (
    ("bgm_yyza_dinner", "长桌余温", 62, 4, "felt",
     [(45, 52, 57, 60), (41, 48, 53, 57), (43, 50, 55, 59), (38, 45, 50, 53),
      (45, 52, 57, 62), (40, 47, 52, 55), (41, 48, 53, 56), (43, 50, 55, 58)],
     [[(0.5, 72), (2.5, 69)], [(1.5, 65)], [(0.5, 71), (3, 67)], [(2, 64)],
      [(0.5, 74), (2.5, 69)], [(1.5, 67)], [(0.5, 68), (3, 63)], [(2, 65)]]),
    ("bgm_yyza_storage", "尘埃计时", 52, 4, "pluck",
     [(33, 40, 45, 48), (31, 38, 43, 46), (29, 36, 41, 44), (33, 40, 45, 50),
      (28, 35, 40, 43), (31, 38, 43, 47), (29, 36, 41, 45), (33, 40, 45, 48)],
     [[(0.5, 76), (1.5, 79), (2.5, 76), (3.5, 72)],
      [(0.5, 74), (1.5, 77), (2.5, 74), (3.5, 70)],
      [(0.5, 72), (1.5, 75), (2.5, 72), (3.5, 68)],
      [(0.5, 76), (1.5, 79), (2.5, 74), (3.5, 71)],
      [(0.5, 71), (1.5, 74), (2.5, 71), (3.5, 67)],
      [(0.5, 74), (1.5, 77), (2.5, 74), (3.5, 70)],
      [(0.5, 72), (1.5, 75), (2.5, 72), (3.5, 68)],
      [(0.5, 76), (1.5, 79), (2.5, 76), (3.5, 72)]]),
    ("bgm_yyza_study", "灯下书页", 48, 4, "bell",
     [(38, 45, 50, 53), (36, 43, 48, 52), (34, 41, 46, 50), (33, 40, 45, 48),
      (38, 45, 50, 55), (31, 38, 43, 46), (36, 43, 48, 51), (33, 40, 45, 48)],
     [[(0.5, 74), (2.5, 69)], [(1.5, 72)], [(0.5, 70), (3, 65)], [(2, 67)],
      [(0.5, 77), (2.5, 72)], [(1.5, 70)], [(0.5, 72), (3, 67)], [(2, 69)]]),
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path,
                    default=Path(__file__).resolve().parents[1] / "YYZA/game/audio/bgm")
    opt = ap.parse_args()
    opt.output.mkdir(parents=True, exist_ok=True)
    for score in SCORES:
        key, title, *_ = score
        out = opt.output / (key + ".ogg")
        if out.exists():
            raise FileExistsError(out)
        y = normalize(render(score))
        # Bounded blocks avoid the libsndfile ctypes stack overflow.
        with sf.SoundFile(out, "w", samplerate=SR, channels=2,
                          format="OGG", subtype="VORBIS") as f:
            for i in range(0, len(y), 65536):
                f.write(y[i:i + 65536].astype("float32"))
        meter = pyln.Meter(SR)
        print(key, round(len(y) / SR, 2), "seconds", out.stat().st_size, "bytes",
              round(meter.integrated_loudness(y), 2), "LUFS")


if __name__ == "__main__":
    main()