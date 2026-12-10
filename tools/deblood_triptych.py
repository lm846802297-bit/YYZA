# -*- coding: utf-8 -*-
"""
三态图去血迹后处理（确定性，非生成）
================================================
为什么需要：三轮 prompt 正向禁红 + 负面词都没能压住血迹——
断头台/储柜这类题材对生图模型是强血腥先验，文字约束不可靠。
本脚本改为**像素级后处理**：分割红色 → 用最近有效像素补洞，结果可量化、可复验。

判别式（第三版：HSV **色相**——暗血与木色的 R/G 比值仍重叠，色相才分得开）：
    血：R ≥ 30 且 饱和度 S = (max-min)/max ≥ 0.45 且 色相 ∈ [0,14) ∪ (346,360]
    实测依据：
      暗血 (89,28,21) hue=6.2°  S=0.76 ✓ 命中     木色 (84,40,25) hue=15.3° ✗
      暗血 (70,13,12) hue=1.0°  S=0.83 ✓ 命中     肤色 (198,162,136) hue=25° S=0.31 ✗
      暗血 (58,2,3)   hue=359°  S=0.97 ✓ 命中     琥珀 (184,146,74) hue=39° ✗
      暗血 (76,28,20) hue=8.6°  S=0.74 ✓ 命中     灰粉 (157,104,103) S=0.34 ✗
      淡红痕 (160,85,74) hue=7.7° S=0.54 ✓ 命中（0.55 阈值时曾漏判 → 降至 0.50）
    注：G<B 时色相为负 → 归一到 (346,360] 区间，避免漏掉偏紫的暗血。

补洞：
    优先 scipy 的 distance_transform_edt 找最近有效像素（一次成像，边缘融合好）；
    无 scipy 则回退 numpy 迭代传播（同样可用，边缘略硬）。

用法：
    python tools/deblood_triptych.py            # 处理目录内全部 png（含 *_s0/s1/s2）
    python tools/deblood_triptych.py --dir <d>
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import argparse
import glob
import os

import numpy as np
from PIL import Image


def red_mask(a):
    """HSV 色相判别：血=近正红（0–14° 或 346–360°）且足够饱和；木15°/肤25°/琥珀39°均排除。"""
    R = a[..., 0].astype(np.float64)
    G = a[..., 1].astype(np.float64)
    B = a[..., 2].astype(np.float64)
    mx = np.maximum(np.maximum(R, G), B)
    mn = np.minimum(np.minimum(R, G), B)
    d = mx - mn
    safe = d > 0
    # 色相（红色主导分支）
    hue = np.zeros_like(mx)
    hue = np.where(safe & (mx == R), (60.0 * (G - B) / np.where(safe, d, 1)) % 360.0, hue)
    hue = np.where(safe & (mx == G), (60.0 * (B - R) / np.where(safe, d, 1) + 120.0), hue)
    hue = np.where(safe & (mx == B), (60.0 * (R - G) / np.where(safe, d, 1) + 240.0), hue)
    sat = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0.0)
    near_red = (hue < 14.0) | (hue > 346.0)
    return (R >= 30) & (sat >= 0.45) & near_red


def dilate(mask, iters=2):
    """扩张 1-2px，把血迹边缘的过渡红晕也纳入。"""
    m = mask.copy()
    for _ in range(iters):
        p = np.pad(m, 1, constant_values=False)
        m = (p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | m)
    return m


def inpaint(img, mask):
    """把 mask 处用最近的有效像素替换。"""
    try:
        from scipy.ndimage import distance_transform_edt
        h, w = mask.shape
        # 返回每个 mask 点最近的【非 mask 点】坐标
        idx = distance_transform_edt(mask, return_distances=False, return_indices=True)
        out = img.copy()
        out[mask] = img[idx[0][mask], idx[1][mask]]
        return out, "scipy最近邻"
    except Exception:
        pass
    # 回退：numpy 迭代传播（每次把 masked 点替换为四邻平均，直到收敛）
    out = img.astype(np.float64)
    valid = ~mask
    for _ in range(600):
        if not mask.any():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(mask.shape, dtype=np.float64)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sh = np.roll(np.roll(out, dy, 0), dx, 1)
            sv = np.roll(np.roll(valid, dy, 0), dx, 1)
            acc += sh * sv[..., None]
            cnt += sv
        upd = mask & (cnt > 0)
        if not upd.any():
            break
        newvals = acc[upd] / cnt[upd][:, None]
        out[upd] = newvals
        valid = valid | upd
        mask = mask & ~upd
    return np.clip(out, 0, 255).astype(np.uint8), "numpy迭代"


def process(path, iters=2):
    a = np.asarray(Image.open(path).convert("RGB"))
    raw = red_mask(a)
    m = dilate(raw, iters)
    n_before = int(raw.sum())
    if n_before == 0:
        print(f"  [clean] {os.path.basename(path)}")
        return 0
    before_mean = a[raw].mean(axis=0).astype(int) if n_before else [0, 0, 0]
    out, method = inpaint(a, m)
    after = int(red_mask(out).sum())
    Image.fromarray(out).save(path, "PNG", optimize=True)
    print(f"  [fix ] {os.path.basename(path):46s} 红 {n_before:6d}px → {after:4d}px "
          f"(原均色 RGB{tuple(int(x) for x in before_mean)}, {method})")
    return after


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=r"generated-images\triptych_20261001")
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(a.dir, "*.png")))
    print(f"处理 {len(files)} 个文件")
    total = 0
    for p in files:
        total += process(p)
    print(f"残余红色像素合计：{total}")


if __name__ == "__main__":
    main()
