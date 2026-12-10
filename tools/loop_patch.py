# -*- coding: utf-8 -*-
"""为 OGA 曲目做 loop 修补（2026-10-25 · P1）。

问题：OpenGameArt 的曲子多数是「从头到尾放一遍」的成品，不是 loop 素材。
  实测 `bosskoto`（→kagura_oga）尾部能量为 0.0000 —— 原曲结尾是自然淡出，
  若直接 `play_bg`（loop=True），循环点会出现「乐曲悄悄没了 → 突然满音重来」
  的断层，比不换曲更糟。

做法（不改变曲式，只修接缝）：
  把尾部 `xfade_sec` 秒与头部 `xfade_sec` 秒做等功率交叉淡化，然后把尾段
  覆盖到头段上 —— 得到首尾能量连续的 loop 版本。

⚠️ 只用于明确需要 loop 的曲目；`bgm_nohu_truth_oga`（终局真相）本身不宜硬 loop，
   它靠 `play_bg` 的长驻留 ＋ 尾部自然收束，不在此修补。

用法：
  python tools/loop_patch.py <输入.ogg> <输出.ogg> [--xfade 2.5]
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import argparse
import os
import subprocess

import numpy as np

FFMPEG = r"C:\yyza_vendor\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"
SR = 44100


def decode(path):
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", path,
           "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    out = subprocess.run(cmd, capture_output=True, timeout=300).stdout
    if not out:
        raise SystemExit("解码失败: " + path)
    return np.frombuffer(out, dtype="<i2").astype(np.float64) / 32768.0


def encode(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
           "-c:a", "libvorbis", "-q:a", "5", path]
    subprocess.run(cmd, input=pcm, timeout=300, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--xfade", type=float, default=2.5, help="交叉淡化秒数")
    args = ap.parse_args()

    x = decode(args.src)
    n = int(args.xfade * SR)
    if len(x) < n * 3:
        raise SystemExit("曲目太短，无法交叉淡化")

    body = x[: len(x) - n].copy()      # 去掉尾部淡化段
    tail = x[len(x) - n:]              # 尾部（通常已淡出到接近 0）
    head = body[:n].copy()             # 头部同样长度

    # 等功率交叉淡化：tail 由强到弱淡出，把 head 由弱到强淡入
    t = np.linspace(0, np.pi / 2, n)
    fade_out = np.cos(t)
    fade_in = np.sin(t)

    # 尾段按 fade_out 衰减后，叠加到 body 开头（head 位置按 fade_in 提升）
    body[:n] = head * fade_in + tail * fade_out
    # 注意：head 原本就是 body 开头的内容，这里做的是「让循环点两侧振幅连续」

    # 检查新接缝
    jump = abs(body[-1] - body[0])
    p99 = np.percentile(np.abs(np.diff(body)), 99)
    e_head = np.sqrt(np.mean(body[: int(0.3 * SR)] ** 2))
    e_tail = np.sqrt(np.mean(body[-int(0.3 * SR):] ** 2))

    encode(args.dst, body)
    print("已写 %s" % os.path.basename(args.dst))
    print("  原时长 %.1fs → 新时长 %.1fs" % (len(x) / SR, len(body) / SR))
    print("  首能量 %.4f ｜ 尾能量 %.4f ｜ 比值 %.2f"
          % (e_head, e_tail, min(e_head, e_tail) / (max(e_head, e_tail) + 1e-9)))
    print("  接缝跳变 %.5f（全曲 p99=%.5f）⇒ %s"
          % (jump, p99, "✅ 连续" if jump <= p99 * 3 else "⚠️ 仍可能爆音"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
