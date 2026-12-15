"""Render three original YYZA loops using only synthesized instruments.
Usage: python tools/synth_yyza_main_bgm.py --ffmpeg PATH
Requires NumPy and ffmpeg with libvorbis. No files are overwritten.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess

import numpy as np

SR = 44100
TAU = 2 * np.pi
# 3/4 salon: restrained chamber waltz; testimony: low pulses;
# window: longer, suspended phrases and a descending bell motif.
SCORES = (
    ("bgm_yyza_salon", "窗畔余烬", 76, 3, "felt",
     [(50,57,62,65),(46,53,57,62),(43,50,58,62),(45,52,55,61),
      (50,57,62,64),(48,55,60,64),(46,53,58,62),(45,52,59,61)],
     [[(0,69),(1.5,65)],[(1,64)],[(0,62),(2,65)],[(1.5,64)],
      [(0,69),(1,72),(2.5,69)],[(1,67)],[(0,65),(2,62)],[(1,61)]]),
    ("bgm_yyza_questioning", "纸上的刻度", 84, 4, "pluck",
     [(45,52,57,60),(46,53,58,60),(41,48,57,60),(44,51,56,59),
      (45,52,57,64),(48,55,60,62),(46,53,58,62),(44,51,56,59)],
     [[(1,69),(2.75,64)],[(1,70)],[(1,69),(3,65)],[(2,63)],
      [(1,72),(2.75,64)],[(1,67)],[(1,65),(3,62)],[(2,63)]]),
    ("bgm_yyza_window", "寒窗微光", 63, 4, "bell",
     [(47,54,59,62),(43,50,57,59),(50,57,61,64),(45,52,57,59),
      (47,54,59,61),(40,47,55,59),(43,50,58,62),(42,49,57,61)],
     [[(0.5,78),(2.5,74)],[(1.5,71)],[(0.5,73)],[(2,69)],
      [(0,78),(2.5,76)],[(1,74)],[(0.5,70),(3,74)],[(2,73)]]),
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
            s = (np.sin(phi) * np.exp(-1.55*t)
                 + .14*np.sin(2.74*phi)*np.exp(-3.9*t)
                 + .05*np.sin(4.06*phi)*np.exp(-7*t))
            attack, release = .034, .36
        else:
            brightness = .26 if voice == "pluck" else .16
            s = (np.sin(phi) + brightness * np.sin(2.002*phi) * np.exp(-2*t)
                 + .073 * np.sin(3.007*phi) * np.exp(-4*t)
                 + .12 * np.sin(1.0015*phi))
            s *= np.exp((-2.65 if voice == "pluck" else -1.45) * t)
            attack, release = .02, .22
        env = np.sin(.5*np.pi*np.clip(t/attack, 0, 1)) ** 2
        env *= np.sin(.5*np.pi*np.clip((t[-1]-t)/release, 0, 1)) ** 2
        ix = (offset + np.arange(len(t))) % n
        y[ix] += (gain * s * env)[:, None] * np.sqrt([.5-pan/2, .5+pan/2])

    for b, (root, fifth, third, color) in enumerate(chords):
        j = b * beats
        if style == "felt":
            note(j-.2, 3.45, root, .16, -.2, "bow")
            for k in (1, 2):
                note(j+k, 1.55, fifth if k == 1 else third, .105, -.26, "felt")
                note(j+k+.025, 1.3, color, .067, .22, "felt")
        elif style == "pluck":
            for k, pitch in ((0, root), (1.5, fifth), (2.5, root), (3.25, third)):
                note(j+k, 1.1, pitch, .16 if k == 0 else .115, -.28, "pluck")
            note(j-.15, 4.44, color, .048, .32, "bow")
        else:
            for k, pitch, gain, pan in ((0, root, .17, -.24), (.14, fifth, .09, .18),
                                        (.60, third, .065, -.40), (.90, color, .072, .42)):
                note(j+k-.4, 4.32-k, pitch, gain, pan, "bow")
        for k, pitch in motifs[b]:
            note(j+k, 2.1 if style == "felt" else 1.8, pitch, .13 if style == "bell" else .15,
                 .26 if b % 2 else .12, style)

    # Circular early reflections preserve the loop and leave space for speech.
    wet = y.copy()
    for delay, gain in ((.071, .15), (.127, .11), (.23, .07), (.38, .035), (.61, .022)):
        wet += gain * np.roll(y[:, ::-1], round(delay * SR), axis=0)
    return wet - wet.mean(axis=0)


def ffmpeg_call(exe, args, pcm, check=True):
    return subprocess.run([exe, "-nostdin", "-hide_banner", *args], input=pcm,
                          capture_output=True, check=check)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ffmpeg", default=os.environ.get("YYZA_FFMPEG", "ffmpeg"))
    ap.add_argument("--output", type=Path,
                    default=Path(__file__).resolve().parents[1]/"YYZA/game/audio/bgm")
    opt = ap.parse_args()
    raw = ["-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0"]
    opt.output.mkdir(parents=True, exist_ok=True)
    for score in SCORES:
        key, title, *_ = score
        out = opt.output / (key + ".ogg")
        if out.exists():
            raise FileExistsError(out)
        y = render(score)
        if key in ("bgm_yyza_questioning", "bgm_yyza_window"):
            n = round(.035 * SR)
            fade = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
            y[:n] *= fade[:, None]
            y[-n:] *= fade[::-1, None]
        pcm = y.astype("<f4").tobytes()
        report = ffmpeg_call(opt.ffmpeg, raw + [
            "-af", "ebur128=peak=true", "-f", "null", "-"], pcm).stderr.decode(errors="replace")
        i = float(re.findall(r"\bI:\s*(-?[0-9.]+) LUFS", report)[-1])
        peak = float(re.findall(r"\bPeak:\s*(-?[0-9.]+) dBFS", report)[-1])
        db = min(-21.0-i, -3.0-peak)
        result = ffmpeg_call(opt.ffmpeg, raw + ["-loglevel", "error", "-af", f"volume={db}dB",
            "-metadata", f"title={title}", "-metadata", "artist=YYZA original soundtrack",
            "-c:a", "libvorbis", "-q:a", "6", "-f", "ogg", "pipe:1"], pcm)
        with out.open("xb") as f:
            f.write(result.stdout)
        print(key, round(len(y)/SR, 2), "seconds", len(result.stdout), "bytes")


if __name__ == "__main__":
    main()
