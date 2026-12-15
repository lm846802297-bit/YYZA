"""Check original YYZA loop boundaries without starting Ren'Py.

Run: python tools/check_yyza_bgm_loops.py
Requires NumPy and soundfile. This checks a sample discontinuity, not audibility
or the artistic quality of a transition. Files and saves are not modified.
"""
import re
import sys
from pathlib import Path

try:
    import numpy as np
    import soundfile as sf
except ImportError as exc:  # 判据 35st：环境不满足 ⇒ rc=3，⛔ 不算循环违规
    print("ENV: %s" % exc, file=sys.stderr)
    raise SystemExit(3)

GAME = Path(__file__).resolve().parents[1] / "YYZA" / "game"
if "--root" in sys.argv:
    GAME = Path(sys.argv[sys.argv.index("--root") + 1]).resolve() / "YYZA" / "game"
# Flag only a measurable jump that is also large against nearby waveform steps.
MIN_JUMP = 0.006
MAX_STEP_RATIO = 6.0


def boundary(stream):
    n = min(stream.samplerate // 2, len(stream) // 2)
    if n < 2:
        raise ValueError("audio is too short to evaluate")
    head = stream.read(n, always_2d=True)
    stream.seek(len(stream) - n)
    tail = stream.read(n, always_2d=True)
    if len(head) != n or len(tail) != n:
        raise ValueError("incomplete decode")
    steps = np.concatenate((np.diff(head, axis=0), np.diff(tail, axis=0)))
    jump = np.max(np.abs(head[0] - tail[-1]))
    rms = np.sqrt(np.mean(steps ** 2))
    return float(jump), float(jump / max(rms, 1e-12))


def main():
    mix = (GAME / "data/audio_levels.rpy").read_text(encoding="utf-8-sig")
    entries = set(re.findall(r'"audio/bgm/(bgm_yyza_[a-z0-9_]+\.ogg)"\s*:', mix))
    if not entries:
        print("No original score entries found.", file=sys.stderr)
        return 1
    failed = 0
    for name in sorted(entries):
        path = GAME / "audio" / "bgm" / name
        try:
            with sf.SoundFile(path) as stream:
                if (stream.samplerate, stream.channels, stream.subtype) != (44100, 2, "VORBIS"):
                    raise ValueError("expected 44.1 kHz stereo Vorbis")
                jump, ratio = boundary(stream)
                if not np.isfinite([jump, ratio]).all():
                    raise ValueError("nonfinite samples near loop boundary")
                if jump >= MIN_JUMP and ratio >= MAX_STEP_RATIO:
                    raise ValueError(f"loop jump {jump:.6f} ({ratio:.2f} times local RMS step)")
        except (OSError, RuntimeError, ValueError) as exc:
            failed += 1
            print(f"FAIL {name}: {exc}")
        else:
            print(f"OK {name}: jump={jump:.6f}, ratio={ratio:.2f}")
    print(f"{len(entries) - failed}/{len(entries)} original loop assets passed")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
