# -*- coding: utf-8 -*-
"""白底/灰底 立绘 → 真 alpha（v2 抠底 · 根治「白边」）。

为什么必须重写旧版：旧版是**二值亮度判据**
`alpha = 255 if 不接近纯白(>=205) else 0`，留下两族病：
  ① 主体附近的背景**接触阴影只有 205~235** ⇒ 判不成背景 ⇒ 留 2~8px 灰白条（= 白边）
  ② 过渡带 RGB 里混着背景色但没做反预乘 ⇒ 深色底上一圈淡雾
实测 `generated-images/nohu_spr/CH-07` 原始出图：四角背景 ≈ (224,224,221)，不是纯白；
全图最常见色有两种（≈224 与 ≈248）——**背景本身是渐变**，单一背景色阈值天然不适配。

v2 五步（见 SKILL.md §三·E）：
  ① 边框估背景色（中位数）
  ② GrabCut 粗 alpha —— ⛔ 必须 `GC_INIT_WITH_RECT`（用 MASK 但只给 BGD 样本会断言崩：initGMMs）
  ③ 局部背景反预乘：取「最近背景像素的原始颜色」当 bg_local ⇒ 渐变背景也对得上
  ④ 收缩 1px + 过渡带内色替换（最近的收缩后前景色）⇒ 不吃掉主体、不留白圈
  ⑤ 保护：与背景同色、宽（开运算 disk7）、且不与边框连通 ⇒ 内容白（白衣服/白兔）强制不透明；
     被围住的同色大块只 WARN 列 bbox 交人工（0g2 硬边界，不自动决定）

用法：
  python white_bg_to_alpha.py <raw.png> --outdir <dir> [--check <dir>] [--report]
  python white_bg_to_alpha.py <dir> --outdir <dir> --report
"""
import os
import sys
import glob
import argparse

import cv2
import numpy as np
from scipy import ndimage

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def imread_u(path):
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)


def imwrite_u(path, img):
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        return False
    buf.tofile(path)
    return True


def _disk(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def estimate_bg(bgr, frame=12):
    h, w = bgr.shape[:2]
    strips = np.concatenate([
        bgr[:frame, :, :].reshape(-1, 3),
        bgr[-frame:, :, :].reshape(-1, 3),
        bgr[:, :frame, :].reshape(-1, 3),
        bgr[:, -frame:, :].reshape(-1, 3),
    ])
    return np.median(strips, axis=0)


def grabcut_fg(bgr, iters=5, border=0.02):
    h, w = bgr.shape[:2]
    b = max(2, int(min(h, w) * border))
    rect = (b, b, w - 2 * b, h - 2 * b)
    mask = np.zeros((h, w), np.uint8)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(bgr, mask, rect, bgd, fgd, iters, cv2.GC_INIT_WITH_RECT)
    fg = np.isin(mask, [cv2.GC_FGD, cv2.GC_PR_FGD]).astype(np.uint8)
    k = _disk(2)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, k)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, k)
    return fg


def nearest(src_bgr, sel):
    """对每个像素，返回「sel 内最近像素」的坐标映射值（用于取局部背景色/内层色）。"""
    inv = (~sel).astype(np.uint8)
    _, lab = cv2.distanceTransformWithLabels(inv, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(sel)
    if len(ys) == 0:
        return None
    idx = np.clip(lab - 1, 0, len(ys) - 1)
    return src_bgr[ys[idx], xs[idx]].astype(np.float32)


def to_alpha(bgr, iters=5, soft=22.0, wide_r=7, thin_r=10, report=None):
    bgc0 = estimate_bg(bgr).astype(np.float32)
    fg = grabcut_fg(bgr, iters)
    p = bgr.astype(np.float32)

    bg_px = fg == 0
    if not bg_px.any() or fg.mean() < 0.02:
        raise RuntimeError("GrabCut 结果退化（前景占比 %.3f）" % fg.mean())
    bg_local = nearest(p, bg_px)          # 局部背景色（渐变也能对上）
    if bg_local is None:
        bg_local = np.broadcast_to(bgc0, p.shape)

    # ⑤ 内容白保护：与背景同色、宽、且不与边框连通
    same = np.abs(p - bg_local).max(axis=2) < soft
    wide = cv2.morphologyEx(same.astype(np.uint8), cv2.MORPH_OPEN, _disk(wide_r)) > 0
    seed = np.zeros_like(same)
    seed[:2, :] = seed[-2:, :] = True
    seed[:, :2] = seed[:, -2:] = True
    seed &= same
    border_conn = ndimage.binary_propagation(seed, mask=same) if seed.any() else np.zeros_like(same)
    content_white = wide & ~border_conn & (fg > 0)
    fg = np.where(content_white, 1, fg)

    if report is not None:
        dt = cv2.distanceTransform(same.astype(np.uint8), cv2.DIST_L2, 5)
        enclosed_wide = same & ~border_conn & (fg == 0) & (dt > thin_r) & ~content_white
        if enclosed_wide.any():
            n, lab, st, _ = cv2.connectedComponentsWithStats(enclosed_wide.astype(np.uint8), connectivity=8)
            boxes = [(int(st[i, 0]), int(st[i, 1]), int(st[i, 2]), int(st[i, 3]), int(st[i, 4]))
                     for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 400]
            if boxes:
                report["warn_boxes"] = boxes

    # ④ 收缩 1px + 过渡带内色替换
    fg2 = cv2.erode(fg, np.ones((3, 3), np.uint8))
    if fg2.sum() < 100:
        fg2 = fg
    inner = nearest(p, fg2 > 0)
    band = (cv2.dilate(fg2, _disk(2)) > 0) & (fg2 == 0)
    a = np.where(fg2 > 0, 1.0, 0.0).astype(np.float32)
    d_bg = np.abs(p - bg_local).max(axis=2)
    a[band] = np.clip(d_bg[band] / soft, 0, 1) * 0.5

    # ③ 反预乘
    af = np.clip(a, 1.0 / 255, 1.0)[:, :, None]
    C = np.clip((p - (1.0 - af) * bg_local) / af, 0, 255)
    C[band] = inner[band]                       # 混合比不可知的过渡带：直接用内层色
    C[a < 0.02] = 0                             # 全透明处 RGB 清零（防缩放插值出白边）

    rgba = np.dstack([C.astype(np.uint8), (a * 255).astype(np.uint8)])
    stats = dict(bg=[round(float(x), 1) for x in bgc0], fg=float(fg.mean()),
                 semi=float(((a > 0.02) & (a < 0.98)).mean()),
                 content_white=int(content_white.sum()), band=int(band.sum()))
    return rgba, stats


def compose(rgba, color):
    a = (rgba[:, :, 3].astype(np.float32) / 255.0)[:, :, None]
    return np.clip(rgba[:, :, :3].astype(np.float32) * a +
                   np.array(color, np.float32).reshape(1, 1, 3) * (1 - a), 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--check", default=None)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--iters", type=int, default=5)
    ap.add_argument("--soft", type=float, default=22.0)
    ap.add_argument("--wide-r", type=int, default=7)
    ap.add_argument("--thin-r", type=float, default=10.0)
    args = ap.parse_args()

    targets = []
    for p in args.inputs:
        if os.path.isdir(p):
            targets += sorted(glob.glob(os.path.join(p, "*.png")))
        else:
            targets += sorted(glob.glob(p))
    if not targets:
        print("no input")
        return 2

    os.makedirs(args.outdir, exist_ok=True)
    if args.check:
        os.makedirs(args.check, exist_ok=True)
    for src in targets:
        img = imread_u(src)
        if img is None:
            print("READ_FAIL", src)
            continue
        if img.ndim == 3 and img.shape[2] == 4:
            print("SKIP 已带 alpha（本器吃白底原始出图）:", os.path.basename(src))
            continue
        bgr = img[:, :, :3]
        rep = {}
        try:
            rgba, stats = to_alpha(bgr, args.iters, args.soft, args.wide_r, args.thin_r, rep)
        except RuntimeError as e:
            print("FAIL", os.path.basename(src), e)
            continue
        name = os.path.splitext(os.path.basename(src))[0]
        dst = os.path.join(args.outdir, name + ".png")
        if not imwrite_u(dst, rgba):            # rgba 内部已是 BGRA 通道序（输入就是 BGR）
            print("WRITE_FAIL", dst)
            continue
        if args.check:
            imwrite_u(os.path.join(args.check, name + "_on_dark.png"),
                      compose(rgba, (20, 22, 28)))   # 已是 BGR
        if args.report:
            warn = rep.get("warn_boxes")
            print("%-44s bg=%s fg=%.3f semi=%.3f 内容白=%d 过渡带=%d%s"
                  % (name, stats["bg"], stats["fg"], stats["semi"],
                     stats["content_white"], stats["band"],
                     ("  ⚠️ 围合同色大块(人工看): %s" % (warn[:3],)) if warn else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
