# -*- coding: utf-8 -*-
"""白边量化诊断：对 RGBA 立绘批量量「轮廓白边」四类指标（修前修后对账 + 阴性对照标定）。

配合 white_edge_clean.py / white_bg_to_alpha.py 使用：先量出谁有病，再动手。

指标定义（全部 1:1 像素级，不看缩略图）：
  semi_white  过渡带(1<=a<=249)中「近白且低饱和」像素占比
  outer_white 紧贴 alpha==0 的过渡带像素里的近白占比（= 视觉上的白边主体）
  hard_white  alpha>=250 但直接邻接 alpha==0 且近白 —— 完全不透明的白硬边（去污改不到）
  luma_edge   过渡带平均亮度（白边会把它抬高）
用法： python diag_white_edge.py "spr/*.png" ｜ python diag_white_edge.py <dir>
"""
import sys, os, glob
import numpy as np, cv2
from PIL import Image

WHITE_MIN = 185   # RGB 三通道最小值的近白阈值
SAT_MAX = 30      # max-min 允许的低饱和宽度


def measure(path):
    arr = np.asarray(Image.open(path).convert("RGBA"))
    a = arr[:, :, 3]
    rgb = arr[:, :, :3].astype(np.int16)
    mn = rgb.min(axis=2)
    mx = rgb.max(axis=2)
    whitish = (mn >= WHITE_MIN) & ((mx - mn) <= SAT_MAX)

    semi = (a >= 1) & (a <= 249)
    opaque = (a >= 250)
    if semi.sum() == 0:
        return None
    k = np.ones((3, 3), np.uint8)
    near_trans = cv2.dilate((a == 0).astype(np.uint8), k) > 0     # 紧贴透明处
    near_zero = cv2.dilate(((a >= 1) & (a <= 249)).astype(np.uint8), k) > 0

    semi_white = float(whitish[semi].mean())
    outer = semi & near_trans
    outer_white = float(whitish[outer].mean()) if outer.sum() else 0.0
    hard = opaque & near_zero & whitish
    hard_white = int(hard.sum())
    luma = float(rgb[semi].mean())
    return dict(n_semi=int(semi.sum()), semi_white=semi_white, outer_white=outer_white,
                hard_white=hard_white, luma_edge=luma, opaque=int(opaque.sum()),
                whitish_px=int(whitish.sum()))


def main():
    pats = sys.argv[1:]
    files = []
    for p in pats:
        files += sorted(glob.glob(p))
    rows = []
    for f in files:
        r = measure(f)
        if r:
            rows.append((os.path.basename(f), r))
    if not rows:
        print("no rgba file"); return
    print(f"{'file':44s} {'semi':>10s} {'semiW':>6s} {'outerW':>7s} {'hardW':>6s} {'luma':>6s}")
    for n, r in rows:
        print(f"{n:44s} {r['n_semi']:10d} {r['semi_white']:6.3f} {r['outer_white']:7.3f} {r['hard_white']:6d} {r['luma_edge']:6.1f}")
    sv = [r['semi_white'] for _, r in rows]
    ov = [r['outer_white'] for _, r in rows]
    hv = [r['hard_white'] for _, r in rows]
    print(f"\n=== {len(rows)} 张 | semi_white 中位 {np.median(sv):.3f} 最大 {max(sv):.3f}"
          f" | outer_white 中位 {np.median(ov):.3f} 最大 {max(ov):.3f}"
          f" | hard_white 合计 {sum(hv)} 最大 {max(hv)}")


if __name__ == "__main__":
    main()
