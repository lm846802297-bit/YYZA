"""Render the finale dialogue cue. No external recordings are sampled."""
import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from synth_yyza_extra_bgm import SR, normalize, render

KEY = "bgm_yyza_quiet_requiem"
# Open D-F-Eb, reprising the night cue, then answer it in a lower register.
SCORE = (
    KEY, KEY, 54, 3, "felt",
    [(38,45,50,53),(34,41,46,51),(31,38,43,46),(33,40,45,49),
     (38,45,50,53),(36,43,48,51),(34,41,46,50),(33,40,45,49)],
    [[(0,62),(.75,65),(1.75,63)],[(1.5,58)],[(.5,55),(2,58)],[(1,61)],
     [(0,50),(.75,53),(1.75,51)],[(1.5,55)],[(0,58),(2,57)],[(1,49)]],
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parents[1] / "YYZA/game/audio/bgm")
    path = parser.parse_args().output / (KEY + ".ogg")
    x = render(SCORE)
    n = round(.035 * SR)
    fade = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    x[:n] *= fade[:, None]
    x[-n:] *= fade[::-1, None]
    x = normalize(x)
    with path.open("x+b") as raw:
        with sf.SoundFile(raw, "w", samplerate=SR, channels=2, format="OGG", subtype="VORBIS") as dest:
            for i in range(0, len(x), 65536):
                dest.write(x[i:i + 65536].astype("float32"))
    print(path.name, round(len(x) / SR, 2), path.stat().st_size)


if __name__ == "__main__":
    main()
