"""Render three additional original YYZA loops using only synthesized instruments.

Usage:
    & "C:\\yyza_tts\\.venv\\Scripts\\python.exe" tools/synth_yyza_extra_bgm.py

Requires NumPy, soundfile and pyloudnorm. The target files must not already
exist; this script never overwrites an existing track.
"""
import argparse
import os
from pathlib import Path

import numpy as np
import soundfile as sf
import pyloudnorm as pyln

SR = 44100
TAU = 2 * np.pi
TARGET_LUFS = -21.0
PEAK_CEILING_DB = -3.0

# Three restrained loops in the same gothic / somber / classical-leaning
# palette as the existing YYZA originals. All material is synthesized.
SCORES = (
    ("bgm_yyza_crypt", "石棺之下", 54, 4, "bell",
     [(38, 45, 50, 53), (34, 41, 46, 50), (36, 43, 48, 51), (33, 40, 45, 48),
      (38, 45, 50, 55), (34, 41, 46, 53), (31, 38, 43, 46), (33, 40, 45, 48)],
     [[(0.5, 74), (2.5, 69)], [(1.5, 65)], [(0.5, 72), (3, 67)], [(2, 64)],
      [(0.5, 74), (2.5, 70)], [(1.5, 65)], [(0.5, 67), (3, 62)], [(2, 64)]]),
    ("bgm_yyza_snow", "雪落无声", 58, 4, "felt",
     [(43, 50, 55, 59), (38, 45, 50, 53), (41, 48, 53, 57), (36, 43, 48, 52),
      (43, 50, 55, 58), (34, 41, 46, 50), (38, 45, 50, 53), (36, 43, 48, 51)],
     [[(0, 74), (2, 70)], [(1, 67)], [(0.5, 72), (3, 67)], [(2, 64)],
      [(0, 74), (2.5, 69)], [(1.5, 65)], [(0.5, 70)], [(2, 67)]]),
    ("bgm_yyza_dusk", "暮色回廊", 70, 4, "pluck",
     [(40, 47, 52, 55), (36, 43, 48, 52), (38, 45, 50, 53), (33, 40, 45, 48),
      (41, 48, 53, 56), (38, 45, 50, 53), (36, 43, 48, 51), (40, 47, 52, 55)],
     [[(1, 71), (3, 64)], [(1.5, 67)], [(1, 72), (3, 65)], [(2, 64)],
      [(1, 71), (3, 68)], [(1.5, 65)], [(2, 63)], [(1, 67)]]),
)


def render(score):
    _, _, bpm, beats, style, chords, motifs = score
    # The second eight bars answer the first, with different harmony and rhythm.
    chords = chords + [chords[i] for i in (4, 2, 1, 7, 0, 5, 6, 3)]
    motifs = motifs + [[(min(k + .25, beats - .5), p - (12 if j in (0, 4) else 0))
                        for k, p in motifs[i]]
                       for j, i in enumerate((4, 2, 1, 7, 0, 5, 6, 3))]
    beat = 60 / bpm
    n = round(len(chords) * beats * beat * SR)
    y = np.zeros((n, 2))

    def note(start, dur, midi, gain, pan, voice):
        offset = round(start * beat * SR)
        t = np.arange(round(dur * beat * SR)) / SR
        f = 440 * 2 ** ((midi - 69) / 12)
        phi = TAU * f * t
        if voice == "bow":
            s = (.81 * np.sin(phi + .45 * np.sin(TAU * 4.3 * t))
                 + .13 * np.sin(2 * phi) + .06 * np.sin(3 * phi))
            attack, release = .30, .60
            s *= 1 - .13 * np.sin(TAU * .31 * t) ** 2
        elif voice == "bell":
            s = (np.sin(phi) * np.exp(-1.55 * t)
                 + .14 * np.sin(2.74 * phi) * np.exp(-3.9 * t)
                 + .05 * np.sin(4.06 * phi) * np.exp(-7 * t))
            attack, release = .034, .36
        else:
            brightness = .26 if voice == "pluck" else .16
            s = (np.sin(phi) + brightness * np.sin(2.002 * phi) * np.exp(-2 * t)
                 + .073 * np.sin(3.007 * phi) * np.exp(-4 * t)
                 + .12 * np.sin(1.0015 * phi))
            s *= np.exp((-2.65 if voice == "pluck" else -1.45) * t)
            attack, release = .02, .22
        env = np.sin(.5 * np.pi * np.clip(t / attack, 0, 1)) ** 2
        env *= np.sin(.5 * np.pi * np.clip((t[-1] - t) / release, 0, 1)) ** 2
        ix = (offset + np.arange(len(t))) % n
        y[ix] += (gain * s * env)[:, None] * np.sqrt([.5 - pan / 2, .5 + pan / 2])

    for b, (root, fifth, third, color) in enumerate(chords):
        j = b * beats
        if style == "felt":
            note(j - .2, 3.45, root, .16, -.2, "bow")
            for k in (1, 2):
                note(j + k, 1.55, fifth if k == 1 else third, .105, -.26, "felt")
                note(j + k + .025, 1.3, color, .067, .22, "felt")
        elif style == "pluck":
            for k, pitch in ((0, root), (1.5, fifth), (2.5, root), (3.25, third)):
                note(j + k, 1.1, pitch, .16 if k == 0 else .115, -.28, "pluck")
            note(j - .15, 4.44, color, .048, .32, "bow")
        else:
            for k, pitch, gain, pan in ((0, root, .17, -.24), (.14, fifth, .09, .18),
                                        (.60, third, .065, -.40), (.90, color, .072, .42)):
                note(j + k - .4, 4.32 - k, pitch, gain, pan, "bow")
        for k, pitch in motifs[b]:
            note(j + k, 2.1 if style == "felt" else 1.8, pitch,
                 .13 if style == "bell" else .15, .26 if b % 2 else .12, style)

    # Circular early reflections preserve the loop and leave space for speech.
    wet = y.copy()
    for delay, gain in ((.071, .15), (.127, .11), (.23, .07), (.38, .035), (.61, .022)):
        wet += gain * np.roll(y[:, ::-1], round(delay * SR), axis=0)
    return wet - wet.mean(axis=0)


def normalize(y):
    meter = pyln.Meter(SR)
    loudness = meter.integrated_loudness(y)
    gain_db = TARGET_LUFS - loudness
    y = y * (10 ** (gain_db / 20))
    peak = float(np.max(np.abs(y)))
    ceiling = 10 ** (PEAK_CEILING_DB / 20)
    if peak > ceiling:
        y = y * (ceiling / peak)
    return y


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
        if key in ("bgm_yyza_crypt", "bgm_yyza_snow"):
            n = round(.035 * SR)
            fade = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
            y[:n] *= fade[:, None]
            y[-n:] *= fade[::-1, None]
        y = normalize(y)
        # libsndfile's ctypes path can overflow the stack on a multi-million
        # frame array; write in bounded blocks instead.
        with sf.SoundFile(out, "w", samplerate=SR, channels=2,
                          format="OGG", subtype="VORBIS") as f:
            for i in range(0, len(y), 65536):
                f.write(y[i:i + 65536].astype("float32"))
        meter = pyln.Meter(SR)
        print(key, round(len(y) / SR, 2), "seconds", out.stat().st_size, "bytes",
              round(meter.integrated_loudness(y), 2), "LUFS")


if __name__ == "__main__":
    main()