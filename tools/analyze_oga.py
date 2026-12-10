# -*- coding: utf-8 -*-
"""分析 OpenGameArt CC0 候选曲目，为 P1 选曲提供客观依据（2026-10-25）。

⛔ 不凭标题判断曲风：OGA 上 "shrine" 可能只是电子氛围曲。
本脚本用 ffmpeg 解码 + numpy 频谱分析，输出可判断的量：

  · 时长 / 是否自带 loop 友好结尾（首尾能量接近）
  · 频谱重心（Hz）：太低=闷、太高=刺
  · 频带能量占比（sub/low/mid/hi/air）
  · 打击瞬态密度（能量突变次数/秒）—— 祭典太鼓 vs 持续氛围的分野
  · 音高稳定度（自相关峰）：乐音 vs 噪声

用法：python tools/analyze_oga.py [目录]
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import glob
import subprocess
import json

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = r"C:\yyza_vendor\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"
FFPROBE = r"C:\yyza_vendor\ffmpeg-master-latest-win64-gpl\bin\ffprobe.exe"
SR = 22050


def decode(path, max_sec=90):
    """解成 mono float32（限长，避免大文件拖慢）。"""
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", path,
           "-t", str(max_sec), "-ac", "1", "-ar", str(SR),
           "-f", "s16le", "-"]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=180).stdout
    except Exception:
        return None
    if not out:
        return None
    return np.frombuffer(out, dtype="<i2").astype(np.float64) / 32768.0


def dur_of(path):
    try:
        out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", path],
                             capture_output=True, text=True, timeout=60).stdout.strip()
        return float(out)
    except Exception:
        return 0.0


def analyze(x, sr=SR):
    if x is None or len(x) < sr // 2:
        return None
    # 频谱
    n = min(len(x), sr * 60)
    seg = x[:n] * np.hanning(min(len(x), n))
    X = np.abs(np.fft.rfft(seg))
    f = np.fft.rfftfreq(len(seg), 1.0 / sr)
    tot = X.sum() + 1e-12
    band = lambda lo, hi: 100.0 * X[(f >= lo) & (f < hi)].sum() / tot
    centroid = float((f * X).sum() / tot)

    # 瞬态密度：短窗能量包络的突变
    win = 512
    m = len(x) // win
    if m > 10:
        env = np.array([np.sqrt(np.mean(x[i * win:(i + 1) * win] ** 2)) for i in range(m)])
        env = env / (env.max() + 1e-9)
        d = np.abs(np.diff(env))
        thr = d.mean() + 1.5 * d.std()
        onsets = int((d > thr).sum())
        onset_rate = onsets / (len(x) / sr)
    else:
        onset_rate = 0.0

    # 音高稳定度：取中段自相关最大峰
    mid = x[len(x) // 3: len(x) // 3 + sr * 2]
    if len(mid) > sr // 2:
        mid = mid - mid.mean()
        ac = np.correlate(mid[:sr], mid[:sr], mode="full")[sr - 1:]
        ac = ac / (ac[0] + 1e-9)
        lo, hi = int(sr / 1000), int(sr / 60)
        peak = float(ac[lo:hi].max()) if hi > lo else 0.0
    else:
        peak = 0.0

    # loop 友好度：首尾 0.5s 能量比
    e = int(sr * 0.5)
    head = np.sqrt(np.mean(x[:e] ** 2)) if len(x) > e else 0
    tail = np.sqrt(np.mean(x[-e:] ** 2)) if len(x) > e else 0
    loop_ratio = float(min(head, tail) / (max(head, tail) + 1e-9))

    return dict(sub=band(20, 80), low=band(80, 250), mid=band(250, 2000),
                hi=band(2000, 6000), air=band(6000, 11000),
                centroid=centroid, onset_rate=onset_rate,
                pitch_peak=peak, loop_ratio=loop_ratio,
                peak=float(np.max(np.abs(x))))


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "outputs", "_oga_cc0")
    files = sorted(glob.glob(os.path.join(d, "*.*")))
    files = [f for f in files if os.path.splitext(f)[1].lower() in (".ogg", ".mp3", ".wav", ".flac")]
    if not files:
        print("目录里没有音频: %s" % d)
        return 2

    rows = []
    print("%-34s %7s %6s %6s %6s %6s %7s %7s %6s %6s" %
          ("曲目", "时长", "sub", "low", "mid", "hi", "重心", "瞬态/s", "音高", "loop"))
    for p in files:
        x = decode(p)
        a = analyze(x)
        if not a:
            print("%-34s 解码失败" % os.path.basename(p)[:34])
            continue
        name = os.path.basename(p).split("__")[0][:32]
        rows.append((name, dur_of(p), a))
        print("%-34s %6.0fs %6.1f %6.1f %6.1f %6.1f %7.0f %7.2f %6.2f %6.2f" %
              (name, rows[-1][1], a["sub"], a["low"], a["mid"], a["hi"],
               a["centroid"], a["onset_rate"], a["pitch_peak"], a["loop_ratio"]))

    print("\n判读参考：")
    print("  · 祭典/太鼓类：瞬态/s 应 > 1.5（有明确鼓点）")
    print("  · 终局/氛围类：音高稳定 > 0.25（是乐音不是噪声）且瞬态 < 1.5")
    print("  · 可 loop：loop_ratio > 0.55（首尾能量接近）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
