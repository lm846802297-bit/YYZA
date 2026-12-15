"""Render the two linked Day 7 cues with the existing YYZA synthesizer."""
import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from synth_yyza_extra_bgm import SR, normalize, render

# The first phrase (D-F-A) returns as D-F-Eb in the night cue.
SCORES = (
    ("bgm_yyza_day7_return", 74, 3, "felt",
     [(50,57,62,65),(46,53,58,60),(41,48,57,60),(45,52,55,61),
      (50,57,62,64),(43,50,55,58),(46,53,57,62),(45,52,57,61)],
     [[(0,62),(.75,65),(1.75,69)],[(1.5,65)],[(.5,72),(2,69)],[(1,67)],
      [(0,62),(.75,65),(2,64)],[(1,62)],[(.5,65),(2,60)],[(1,61)]]),
    ("bgm_yyza_day7_night", 57, 4, "bell",
     [(38,45,50,51),(34,41,46,49),(31,38,43,46),(37,44,49,52),
      (38,45,51,53),(32,39,44,47),(34,41,46,48),(37,44,48,52)],
     [[(.5,62),(1.5,65),(3,63)],[],[(1.75,58)],[(2.5,64)],
      [(.5,62),(1.5,65),(3,63)],[(2,59)],[],[(1.5,61)]]),
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path,
                    default=Path(__file__).resolve().parents[1] / "YYZA/game/audio/bgm")
    ap.add_argument("--track", choices=("return", "night"))
    opt = ap.parse_args()
    out = opt.output
    scores = [cue for cue in SCORES if opt.track is None or cue[0].endswith("_" + opt.track)]
    files = [out / (cue[0] + ".ogg") for cue in scores]
    if any(p.exists() for p in files):
        raise FileExistsError("Day 7 output already exists; use a separate output directory.")
    for (name, *score), path in zip(scores, files):
        audio = render((name, name, *score))
        if name.endswith(("_return", "_night")):
            # A short, smooth taper under the room tone prevents a boundary click.
            n = round(.035 * SR)
            fade = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
            audio[:n] *= fade[:, None]
            audio[-n:] *= fade[::-1, None]
        audio = normalize(audio)
        with sf.SoundFile(path, "w", samplerate=SR, channels=2, format="OGG", subtype="VORBIS") as dest:
            for i in range(0, len(audio), 65536):
                dest.write(audio[i:i+65536].astype("float32"))
        print(path.name, round(len(audio) / SR, 2), path.stat().st_size)


if __name__ == "__main__":
    main()
