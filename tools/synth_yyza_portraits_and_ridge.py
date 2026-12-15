"""Compose linked scene loops with motifs from the existing YYZA scores."""
import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from synth_yyza_extra_bgm import SR, normalize, render

SCORES = (
    # A-F, the salon theme's two-note opening, slightly displaced over D minor.
    ("bgm_yyza_portraits", "portraits", 69, 3, "felt",
     [(50,57,62,65),(46,53,58,62),(43,50,55,58),(45,52,57,61),
      (50,57,62,64),(44,51,56,59),(46,53,57,65),(45,52,55,61)],
     [[(.25,69),(1.75,65)],[(1.0,64)],[(.75,62),(2.1,65)],[],
      [(.25,69),(1.75,65)],[(1.0,63)],[(.75,65),(2.1,62)],[(1.5,61)]]),
    # D-Eb-G is heard within the first two seconds; Mirror River stretches it.
    ("bgm_yyza_nohu_ridge", "ridge", 72, 3, "bell",
     [(38,45,50,55),(43,50,55,57),(46,53,58,62),(38,45,51,55),
      (38,45,50,57),(43,50,55,58),(46,53,55,58),(38,45,51,55)],
     [[(.35,62),(1.0,63),(1.85,67)],[(1.0,63),(2.15,62)],[],[(1.6,55)],
      [(.35,62),(1.0,63),(1.85,67)],[(1.0,70),(2.15,67)],[(1.2,63)],[]]),
    # A restrained, asymmetric plucked ostinato under the spoken deduction.
    ("bgm_yyza_hidden_in_plain_sight", "lecture", 78, 4, "pluck",
     [(45,52,57,60),(48,55,60,64),(41,48,53,57),(40,47,52,56),
      (45,52,57,62),(43,50,55,59),(41,48,53,60),(40,47,50,56)],
     [[(1,69),(2.75,64)],[(1.5,67)],[(.75,65),(3.0,64)],[],
      [(1,69),(2.75,62)],[(1.5,67)],[(.75,65),(3.0,60)],[(2.5,56)]]),
    # Hear G-Eb-D in the distance: the ridge / river motif in reverse.
    ("bgm_yyza_nohu_slope_shrine", "shrine", 56, 3, "bell",
     [(43,50,55,58),(38,45,50,51),(46,53,58,62),(43,50,55,57),
      (43,50,55,58),(38,45,50,55),(46,53,58,63),(38,45,51,55)],
     [[(.5,67),(1.4,63),(2.35,62)],[(1.5,55)],[],[(1.7,58)],
      [(.5,67),(1.4,63),(2.35,62)],[(1.5,57)],[],[(1.75,55)]]),
    # E-B, played against a quiet pedal; answers the dusk corridor cue.
    ("bgm_yyza_corridor_warning", "warning", 67, 3, "felt",
     [(40,47,52,55),(40,48,52,60),(40,46,53,58),(40,47,54,59),
      (40,47,52,57),(40,48,52,55),(40,46,53,58),(40,47,51,56)],
     [[(.55,64),(2.0,59)],[],[(1.2,65)],[(1.65,59)],
      [(.55,64),(2.0,59)],[(1.45,60)],[],[(1.85,56)]]),
    # D-G, then a delayed Eb: the ridge motif opens up over the pond.
    ("bgm_yyza_nohu_heron_pond", "heron", 60, 3, "bell",
     [(38,45,50,57),(43,50,55,62),(46,53,58,62),(38,45,55,60),
      (43,50,55,62),(46,53,57,62),(38,45,51,55),(38,45,50,55)],
     [[(.45,62),(1.85,67)],[],[(1.4,70)],[(1.6,67)],
      [(.45,62),(1.85,67)],[],[(1.3,63)],[(1.8,62)]]),
    # A held D and the salon's A-F motif with longer pauses.
    ("bgm_yyza_yugao_wait", "yugao_wait", 61, 3, "felt",
     [(38,45,50,53),(38,45,50,57),(38,46,53,57),(38,45,50,52),
      (38,45,50,53),(38,45,51,56),(38,43,50,55),(38,45,50,52)],
     [[(.4,69),(2.0,65)],[],[(1.4,64)],[],
      [(.4,69),(2.0,65)],[(1.2,63)],[],[(2.15,64)]]),
    # D-Eb-G and its mirrored D-Db-A gesture over a retained low D.
    ("bgm_yyza_nohu_crest", "crest", 64, 3, "bell",
     [(38,45,50,55),(38,45,51,55),(38,43,50,55),(38,45,49,57),
      (38,45,50,55),(38,45,51,56),(38,45,49,57),(38,45,50,55)],
     [[(.4,62),(1.1,63),(2.0,67)],[],[(1.5,67)],[(.4,62),(1.1,61),(2.0,57)],
      [],[(1.8,63)],[(.4,62),(1.1,61),(2.0,57)],[(1.65,62)]]),
    # The still lake: sparse falling intervals leave room for speech and water.
    ("bgm_yyza_lake_still", "lake", 58, 3, "felt",
     [(40,47,52,55),(40,48,53,57),(40,47,50,55),(40,46,52,58),
      (40,47,52,59),(40,48,53,57),(40,47,50,55),(40,47,51,56)],
     [[(.55,64),(2.1,59)],[],[(1.1,62)],[],[(.55,64),(2.1,59)],[(1.5,60)],[],[(1.8,56)]]),
    # The pond returns at dawn: D-G is stretched, then an exposed Eb is left hanging.
    ("bgm_yyza_nohu_heron_dawn", "dawn", 52, 3, "bell",
     [(38,45,50,55),(38,45,50,55),(38,46,51,58),(38,45,50,57),
      (38,45,50,55),(38,43,51,55),(38,45,51,58),(38,45,50,55)],
     [[(.65,62)],[(1.7,67)],[(1.35,63)],[],[(.65,62)],[(1.65,67)],[(1.35,63)],[]]),
    # Salon A-F is answered in a lower register, with a warmer F-major center.
    ("bgm_yyza_portrait_memory", "portrait_memory", 59, 3, "felt",
     [(41,48,53,57),(38,45,50,53),(46,53,58,62),(40,47,52,55),
      (41,48,53,57),(38,45,50,57),(43,50,55,58),(41,48,52,55)],
     [[(.5,57),(1.9,53)],[],[(1.15,62)],[(1.7,55)],
      [(.5,57),(1.9,53)],[(1.3,50)],[],[(2.1,52)]]),
    # Isolated notes over low D; keep transients sparse so the stream is audible.
    ("bgm_yyza_nohu_underfloor", "underfloor", 57, 3, "bell",
     [(38,45,50,55),(38,45,50,57),(38,45,51,55),(38,43,50,55),
      (38,45,50,55),(38,45,49,57),(38,45,51,55),(38,45,50,55)],
     [[(.55,62)],[],[(1.35,63)],[(2.0,67)],
      [(.55,62)],[],[(1.35,63)],[(2.0,55)]]),
    # D-F from the reunion, in an open 3/4 phrase with an incomplete cadence.
    ("bgm_yyza_arashiyama", "arashiyama", 79, 3, "felt",
     [(38,45,50,53),(41,48,53,57),(46,53,58,62),(45,52,57,60),
      (38,45,50,53),(41,48,53,57),(43,50,55,58),(45,52,57,60)],
     [[(.5,62),(1.85,65)],[(1.1,69)],[(.6,65),(1.8,62)],[(2,60)],
      [(.5,62),(1.85,65)],[(1.1,69)],[(.6,67),(1.8,62)],[(2,64)]]),
    # Retain only the D-Eb gesture from the pond, leaving its answer to the rain.
    ("bgm_yyza_nohu_rain_gate", "rain_gate", 55, 3, "bell",
     [(38,45,50,55),(38,45,51,58),(38,45,51,55),(38,45,50,57),
      (38,45,50,55),(38,45,51,58),(38,43,50,55),(38,45,50,57)],
     [[(.8,62)],[(1.2,63)],[],[],[(.8,62)],[(1.2,63)],[],[]]),
    # Open fifths and a low D-F recollection; no bell competing with the scene SFX.
    ("bgm_yyza_church_steps", "church_steps", 54, 3, "felt",
     [(38,45,50,53),(34,41,46,50),(43,50,55,58),(33,40,45,52),
      (38,45,50,53),(34,41,46,53),(43,50,55,58),(33,40,45,52)],
     [[(.75,50),(2.05,53)],[],[(1.7,55)],[],[(.75,50),(2.05,53)],[(1.6,58)],[],[(2.1,52)]]),
    # The distant shrine's descending cell is compressed as the crest comes into view.
    ("bgm_yyza_nohu_palace_hall", "palace_hall", 63, 3, "bell",
     [(38,45,50,55),(38,45,51,55),(43,50,55,62),(38,45,49,57),
      (38,45,50,55),(38,45,51,58),(43,50,55,60),(38,45,51,55)],
     [[(.35,67),(.96,63),(1.7,62)],[],[(1.25,62)],[(1.7,61)],
      [(.35,67),(.96,63),(1.7,62)],[(2.05,63)],[],[(1.55,55)]]),
    # The title's E-C descent returns, but its expected A settles a semitone low.
    ("bgm_yyza_wrong_conclusion", "wrong_conclusion", 48, 3, "felt",
     [(45,52,57,60),(41,48,53,57),(44,51,56,59),(40,47,52,55),
      (45,52,57,60),(41,48,53,57),(44,51,56,59),(40,47,51,55)],
     [[(.35,64),(1.55,60)],[],[(1.65,56)],[],[(.35,64),(1.55,60)],[],[(1.65,56)],[(2.0,59)]]),
    # G-Eb-D is spread over the first three bars, like the far shrine receding.
    ("bgm_yyza_nohu_palace_dusk", "palace_dusk", 51, 3, "bell",
     [(43,50,55,58),(38,45,51,55),(38,45,50,57),(43,50,55,60),
      (43,50,55,58),(38,45,51,55),(38,45,50,55),(38,45,50,57)],
     [[(.65,67)],[(1.25,63)],[(1.6,62)],[],[(.65,67)],[(1.25,63)],[(1.6,62)],[]]),
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path,
                    default=Path(__file__).resolve().parents[1] / "YYZA/game/audio/bgm")
    ap.add_argument("--track", choices=tuple(s[1] for s in SCORES))
    opt = ap.parse_args()
    scores = [s for s in SCORES if opt.track is None or s[1] == opt.track]
    files = [opt.output / (s[0] + ".ogg") for s in scores]
    if any(p.exists() for p in files):
        raise FileExistsError("Output exists; choose another directory.")
    for score, path in zip(scores, files):
        x = render(score)
        n = round(.035 * SR)
        fade = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
        x[:n] *= fade[:, None]
        x[-n:] *= fade[::-1, None]
        x = normalize(x)
        with path.open("x+b") as raw:
            with sf.SoundFile(raw, "w", samplerate=SR, channels=2,
                              format="OGG", subtype="VORBIS") as out:
                for i in range(0, len(x), 65536):
                    out.write(x[i:i + 65536].astype("float32"))
        print(path.name, round(len(x) / SR, 2), path.stat().st_size)


if __name__ == "__main__":
    main()
