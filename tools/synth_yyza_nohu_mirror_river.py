"""Render Mirror River, a sampled-instrument-free cue for the Crow DLC."""
from pathlib import Path
import argparse

import numpy as np
import soundfile as sf
from synth_yyza_extra_bgm import SR, normalize

KEY = "bgm_yyza_nohu_mirror_river"
BEAT = 60 / 64
# D / E-flat / G / A / B-flat. Deliberately leave bars 4 and 12 to the rain.
ROOTS = (38, 38, 43, 38, 46, 43, 38, 45, 38, 38, 43, 38, 46, 43, 45, 38)
PHRASES = (
    ((.75, 62, 1.1), (2.0, 63, .9), (3.0, 67, 1.5)),
    ((1.25, 63, 1.25), (3.0, 62, 1.4)),
    ((1.0, 67, 1.1), (2.75, 69, 1.55)), (),
    ((.5, 70, 1.25), (2.0, 69, 1.7)),
    ((0.75, 67, 1.6), (2.75, 63, 1.3)),
    ((1.0, 62, 2.1),), ((2.75, 57, 1.3),),
    ((.75, 62, 1.1), (2.0, 63, .9), (3.0, 67, 1.5)),
    ((1.25, 63, 1.25), (3.0, 62, 1.45)),
    ((1.0, 55, 1.15), (2.75, 57, 1.55)), (),
    ((.5, 58, 1.2), (2.0, 57, 1.6)),
    ((.75, 55, 1.7), (2.75, 51, 1.35)),
    ((1.0, 57, 2.0),), ((1.25, 50, 1.6),),
)


def render():
    y = np.zeros((round(16 * 4 * BEAT * SR), 2))
    rng = np.random.default_rng(32026)

    def add(at, length, pitch, gain, pan, voice):
        t = np.arange(round(length * BEAT * SR)) / SR
        f = 440 * 2 ** ((pitch - 69) / 12)
        phase = 2 * np.pi * f * t
        if voice == "flute":
            # A short pitch scoop and independently synthesized breath.
            phase += 2*np.pi*.23*np.exp(-t/.095) + .18*np.sin(2*np.pi*4.15*t)
            w = rng.normal(0, 1, len(t))
            breath = np.convolve(w, np.hanning(21) / 10, mode="same")
            s = np.sin(phase) + .16*np.sin(2*phase) + .038*np.sin(3*phase) + .11*breath
            attack, release = .16, .24
        elif voice == "string":
            s = (np.sin(phase) + .28*np.exp(-2.8*t)*np.sin(2.006*phase)
                 + .10*np.exp(-5.2*t)*np.sin(3.018*phase)) * np.exp(-2.1*t)
            attack, release = .011, .21
        else:
            s = np.sin(phase) + .10*np.sin(2*phase + .1*np.sin(t))
            attack, release = .75, .86
        env = np.sin(.5*np.pi*np.clip(t/attack, 0, 1))**2
        env *= np.sin(.5*np.pi*np.clip((t[-1]-t)/release, 0, 1))**2
        idx = (round(at*BEAT*SR) + np.arange(len(t))) % len(y)
        y[idx] += (gain*s*env)[:, None] * np.sqrt([.5-pan/2, .5+pan/2])

    for j, (bass, phrase) in enumerate(zip(ROOTS, PHRASES)):
        b = j*4
        add(b-.3, 4.4, bass, .075, -.18, "drone")
        if j not in (3, 11):
            fifth = 45 if bass == 38 else 50 if bass in (43, 46) else 51
            add(b+.18, 1.6, bass+12, .105, -.36, "string")
            add(b+2.45, 1.3, fifth+12, .066, .38, "string")
        for at, pitch, length in phrase:
            add(b+at, length, pitch, .104, .16, "flute")
    wet = y.copy()
    for delay, gain in ((.089,.16),(.164,.105),(.289,.064),(.477,.032)):
        wet += gain * np.roll(y[:, ::-1], round(delay*SR), axis=0)
    wet -= wet.mean(axis=0)
    n = round(.035*SR)
    fade = np.sin(np.linspace(0, np.pi/2, n))**2
    wet[:n] *= fade[:, None]
    wet[-n:] *= fade[::-1, None]
    return normalize(wet)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path,
                    default=Path(__file__).resolve().parents[1] / "YYZA/game/audio/bgm")
    path = ap.parse_args().output / (KEY + ".ogg")
    y = render()
    with path.open("x+b") as raw:
        with sf.SoundFile(raw, "w", samplerate=SR, channels=2, format="OGG", subtype="VORBIS") as fd:
            for n in range(0, len(y), 65536):
                fd.write(y[n:n + 65536].astype("float32"))
    print(path.name, len(y) / SR, path.stat().st_size)


if __name__ == "__main__":
    main()
