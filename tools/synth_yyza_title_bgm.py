"""Render the original YYZA title theme using only synthesized instruments.

Usage:
    & "C:\\yyza_tts\\.venv\\Scripts\\python.exe" tools/synth_yyza_title_bgm.py

Requires NumPy, soundfile and pyloudnorm. The target file must not already
exist; this script never overwrites an existing track.
"""
import argparse
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

from synth_yyza_extra_bgm import SR, normalize, render

# A slow, sparse title loop: low strings under a distant bell. The first eight
# bars state the manor's minor-key motif; render() answers them with a darker
# inversion for the second half.
SCORES = (
    ("bgm_yyza_title", "有翼之暗", 46, 4, "bell",
     [(45, 52, 57, 60), (41, 48, 53, 57), (43, 50, 55, 59), (38, 45, 50, 53),
      (45, 52, 57, 62), (40, 47, 52, 55), (41, 48, 53, 56), (43, 50, 55, 58)],
     [[(0.5, 76), (2.5, 72)], [(1.5, 69)], [(0.5, 74), (3, 69)], [(2, 65)],
      [(0.5, 77), (2.5, 72)], [(1.5, 67)], [(0.5, 72), (3, 67)], [(2, 69)]]),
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
        y = render(score)
        n = round(.035 * SR)
        fade = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
        y[:n] *= fade[:, None]
        y[-n:] *= fade[::-1, None]
        y = normalize(y)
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