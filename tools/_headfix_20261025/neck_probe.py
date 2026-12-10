# -*- coding: utf-8 -*-
r"""反例：用「轮廓宽度局部极小」找颈线 → 为什么不可用（2026-10-25 实测）。

结论：每组每张图都有 20-81 个局部极小，没有唯一解。
任何「取第 k 个极小」的规则都是拍脑袋，换一批素材必崩。

运行（须用有 cv2 的解释器）：
  & "C:\Users\84680\.workbuddy\binaries\python\envs\default\Scripts\python.exe" \
      tools/_headfix_20261025/neck_probe.py
"""
import glob
import os
import sys

import cv2
import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, "美术", "透明底人物立绘")

GROUPS = [
    ("辻村警部", "本轮成果_祗圆_辻村/辻村警部/表情差分"),
    ("夕颜", "夕颜_透明底_成果包/表情差分"),
    ("河原町祗圆", "本轮成果_祗圆_辻村/河原町祗圆/表情差分"),
    ("今镜菅彦", "本轮成果_菅彦_雾绘/今镜菅彦/表情差分"),
]


def load(p):
    """⚠️ 不能用 cv2.imread —— Windows 下读不了中文路径。"""
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_UNCHANGED)


def neck_candidates(p, k=15, win=20, ratio=0.75):
    im = load(p)
    if im is None:
        return None
    a = im[:, :, 3]
    ys = np.where((a > 8).any(axis=1))[0]
    if len(ys) == 0:
        return None
    w = []
    for y in range(ys[0], ys[-1] + 1):
        xs = np.where(a[y] > 8)[0]
        w.append((xs[-1] - xs[0] + 1) if len(xs) else 0)
    w = np.array(w, dtype=float)
    W = w.max()
    if W <= 0:
        return None
    sm = np.convolve(w, np.ones(k) / k, mode="same")
    cands = []
    for i in range(30, len(sm) - win):
        if sm[i] < sm[i - win] and sm[i] < sm[i + win] and sm[i] < ratio * W:
            cands.append(i)
    return cands


def main():
    print("颈线局部极小候选数（理想应每组每张 1~2 个；实测 20-81 ⇒ 不可用）\n")
    for t, rel in GROUPS:
        d = os.path.join(BASE, rel)
        if not os.path.isdir(d):
            continue
        print("===", t)
        for p in sorted(x for x in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in x)[:5]:
            c = neck_candidates(p)
            if c is None:
                continue
            print("  %-18s 候选数=%2d 前6个=%s"
                  % (os.path.basename(p)[:16], len(c), c[:6]))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
