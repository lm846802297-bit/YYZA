"""Render the original YYZA first-arrival theme using only synthesized instruments.

Usage:
    & "C:\\yyza_tts\\.venv\\Scripts\\python.exe" tools/synth_yyza_arrival_bgm.py

Requires NumPy, soundfile and pyloudnorm. The target file must not already
exist; this script never overwrites an existing track.
"""
import argparse
from pathlib import Path

import pyloudnorm as pyln
import soundfile as sf

from synth_yyza_extra_bgm import SR, normalize, render

# The car has just passed the broken gate; the mansion appears at the end of
# the gravel drive. Low bowed strings carry the scale of the place, with a
# single distant bell for the roofline.
SCORES = (
    ("bgm_yyza_arrival", "苍鸦城", 56, 4, "bow",
     [(38, 45, 50, 53), (34, 41, 46, 50), (36, 43, 48, 51), (31, 38, 43, 46),
      (38, 45, 50, 55), (33, 40, 45, 48), (36, 43, 48, 52), (34, 41, 46, 49)],
     [[(1, 74), (3, 69)], [(1.5, 65)], [(1, 72), (3, 67)], [(2, 62)],
      [(1, 74), (3, 70)], [(1.5, 65)], [(2, 67)], [(1, 69)]]),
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