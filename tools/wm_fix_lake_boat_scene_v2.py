# -*- coding: utf-8 -*-
"""cg_lake_boat_scene_v2 去水印（2026-10-29 · C-1 修 · 主人裁定 B）。

背景
----
`generate_image` 直出的图在**右下角**带「AI 生成」浅色水印。旧工具
`tools/wm_remove.py` 用的是 2048x1152 的**固定框** (1927,1064)-(2016,1116)，
本图为 2048x1152 但水印实际落在 x[1947,2023] y[1105,1127]（实测），
偏出旧框右下 7px、且字形高度只有 22px ⇒ 旧框套不住，必须按实测重定位。

方法
----
1. **不假定固定框**：在右下 ROI 内以「min-channel（三通道最小值）> 阈值」
   检出偏白笔画像素，再以外扩 padding 得到修复掩码。水印所在背景为暗部
   （区域 mean ≈ 50），阈值 100 只圈到笔画、不会误圈木纹高光（实测
   `--diag` 会打印检出数与 bbox，供人工核对）。
2. 掩码内做**迭代扩散修复**（Laplace/Jacobi 平滑，边界为真值）——
   与旧工具 cv2.inpaint(Telea) 同类，本机无 cv2 故用 numpy 实现。
   暗部平滑背景上扩散修复无可见接缝；⛔ 不用「整块贴补丁」以免留下矩形边界。
3. 原图先备份，⛔ 不覆盖原始直出文件。

用法
----
    python tools/wm_fix_lake_boat_scene_v2.py --diag     # 只诊断，打印检出与 bbox
    python tools/wm_fix_lake_boat_scene_v2.py --dry      # 处理到 _tmp_wm_out/，不覆盖
    python tools/wm_fix_lake_boat_scene_v2.py --apply    # 写入目标路径（先备份）

阳性对照（判据 35oh 要求「探针先证明能报 FAIL」）
----------------------------------------------------
    python tools/wm_fix_lake_boat_scene_v2.py --selftest
      ① 造一张「已知带水印」的合成图（暗底 + 白字笔画）⇒ 修复后笔画像素必须归零；
      ② 造一张「已知干净」的暗底图 ⇒ 修复前后必须逐像素一致（不误伤）。
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import datetime as dt

import numpy as np
from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SRC = os.path.join(BASE, "YYZA", "game", "images", "cg", "cg_lake_boat_scene_v2.jpg")
DRAFT = os.path.join(BASE, "_qa_crop", "cg_lake_boat_scene_v2_draft.png")
TMP_OUT = os.path.join(BASE, "_tmp_wm_out")

# 右下角搜索 ROI（归一化）：只在这个范围内找水印，避免误伤画面主体
ROI = (0.90, 0.92, 1.00, 1.00)
MIN_CH_TH = 100      # min-channel 阈值（实测：水印笔画 ≥100，暗部背景 ≈50）
PADDING = 6          # 掩码外扩（覆盖抗锯齿边）
ITERS = 400          # 扩散迭代次数


def find_bbox(img: "Image.Image"):
    """在 ROI 内按 min-channel 阈值找水印笔画；返回 (x0,y0,x1,y1, n_px) 或 None。"""
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    h, w, _ = a.shape
    rx0, ry0 = int(ROI[0] * w), int(ROI[1] * h)
    rx1, ry1 = int(ROI[2] * w), int(ROI[3] * h)
    sub = a[ry0:ry1, rx0:rx1]
    mn = sub.min(axis=2)
    ys, xs = np.nonzero(mn > MIN_CH_TH)
    if len(xs) == 0:
        return None
    return (rx0 + int(xs.min()), ry0 + int(ys.min()),
            rx0 + int(xs.max()), ry0 + int(ys.max()), len(xs))


def inpaint(arr: np.ndarray, mask: np.ndarray, iters: int = ITERS) -> np.ndarray:
    """掩码内填充：**精确**解 Laplace 方程（调和插值），不是迭代近似。

    🔴 2026-10-29 实测教训（本函数前三版都错，全靠数值断言逐个抓住）：
      ① `np.roll` 取邻居 ⇒ 图像四边环绕，边界像素读到对侧像素；
      ② 邻居计数 `cnt` 把掩码内邻居也算进去（其初值 0）⇒ 结果被往 0 拉，
         收敛到 ≈3，画面留下**纯黑矩形块**（视觉代理当场报出）；
      ③ 只修 ② 之后仍不够：Jacobi 每轮只传播一格，掩码 ~94×40 ⇒ 需上万轮
         才能影响中心，其实测「残留亮像素 1600/1600」＝中心根本没变。
         ⇒ 改成**直接解线性方程组**（五行差分 + Dirichlet 边界），
         一次求解即得精确调和解，与迭代次数无关。

    做法：对掩码内每个像素建方程 `4*u - Σu_neighbor = Σ(边界真值)`，
    掩码外邻居移到右端；用 `scipy.sparse.linalg.spsolve` 求解（区域仅数千像素）。
    退化为 `scipy` 不可用时回退到足量 Jacobi（iters 按区域尺寸放大）。
    """
    out = arr.astype(np.float32).copy()
    m = mask
    h, w = m.shape
    ys, xs = np.nonzero(m)
    n = len(ys)
    if n == 0:
        return np.clip(out, 0, 255).astype(np.uint8)

    idx = -np.ones((h, w), dtype=np.int64)
    idx[ys, xs] = np.arange(n)

    try:
        from scipy.sparse import coo_matrix
        from scipy.sparse.linalg import spsolve
    except Exception:                                   # pragma: no cover
        # 回退：足量 Jacobi（每轮传播一格 ⇒ 次数需 ≳ 区域对角线长度²）
        need = max(iters, 4 * (max(h, w) if n < 4000 else int(np.sqrt(n) * 40)))
        for _ in range(need):
            acc = np.zeros((n, 3), np.float32)
            cnt = np.zeros(n, np.float32)
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = ys + dy, xs + dx
                ok = (ny >= 0) & (ny < h) & (nx >= 0) & (nx < w)
                nyc, nxc = np.clip(ny, 0, h - 1), np.clip(nx, 0, w - 1)
                ins = m[nyc, nxc] | (~ok)
                acc += out[nyc, nxc] * (~ins)[:, None]
                cnt += (~ins).astype(np.float32)
            good = cnt > 0
            out[ys[good], xs[good]] = acc[good] / cnt[good][:, None]
        return np.clip(out, 0, 255).astype(np.uint8)

    rows, cols, vals = [], [], []
    rhs = np.zeros((n, 3), np.float32)
    for k in range(n):
        y, x = ys[k], xs[k]
        deg = 0
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if ny < 0 or ny >= h or nx < 0 or nx >= w:
                continue
            deg += 1
            if m[ny, nx]:
                rows.append(k); cols.append(int(idx[ny, nx])); vals.append(-1.0)
            else:
                rhs[k] += out[ny, nx]
        rows.append(k); cols.append(k); vals.append(float(deg))
    A = coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
    for ch in range(3):
        sol = spsolve(A, rhs[:, ch].astype(np.float64))
        out[ys, xs, ch] = np.asarray(sol, dtype=np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)


def repair(img: "Image.Image", pad: int = PADDING, iters: int = ITERS, solid: bool = True):
    bb = find_bbox(img)
    if bb is None:
        return img, None
    x0, y0, x1, y1, n = bb
    arr = np.asarray(img.convert("RGB")).astype(np.uint8)
    h, w = arr.shape[:2]
    mask = np.zeros(arr.shape[:2], dtype=bool)
    if solid:
        # 🔴 实心矩形掩码（2026-10-29 实测教训）：只圈「亮笔画」会漏掉字的**深色描边**，
        #   修复后描边原地留下断续暗痕＋暗带（代理目检当场判「未去除」）。
        #   水印含白笔画＋深描边＋阴影，必须整块覆盖。
        sx0, sx1 = max(0, x0 - pad - 2), min(w, x1 + 1 + pad + 3)
        sy0, sy1 = max(0, y0 - pad - 2), min(h, y1 + 1 + pad + 3)
        mask[sy0:sy1, sx0:sx1] = True
    else:
        ry0, ry1 = int(ROI[1] * h), int(ROI[3] * h)
        sx0, sx1 = max(0, x0 - pad), min(w, x1 + 1 + pad)
        sy0, sy1 = max(ry0, y0 - pad), min(ry1, y1 + 1 + pad)
        mn = arr[sy0:sy1, sx0:sx1].min(axis=2)
        mask[sy0:sy1, sx0:sx1] = mn > (MIN_CH_TH - 40)
    fixed = inpaint(arr, mask, iters)
    return Image.fromarray(fixed), bb


def selftest() -> int:
    """阳性对照 ＋ 阴性对照。①②任一不成立 ⇒ rc=1。"""
    ok = True
    # ① 阳性：暗底 + 白笔画，必须修掉
    base = np.full((200, 300, 3), 50, dtype=np.uint8)
    pos = base.copy()
    pos[150:170, 200:280] = 240          # 模拟水印笔画
    pos_img = Image.fromarray(pos)
    # 放宽 ROI 到全域以便自测（临时替换）
    global ROI, MIN_CH_TH
    old_roi, old_th = ROI, MIN_CH_TH
    ROI, MIN_CH_TH = (0.0, 0.0, 1.0, 1.0), 100
    fixed, bb = repair(pos_img)
    ROI, MIN_CH_TH = old_roi, old_th
    fa = np.asarray(fixed)
    left = int((fa[150:170, 200:280].min(axis=2) > 150).sum())
    print("[① 阳性对照] 检出 bbox=%s ｜ 修复后残留亮像素=%d（须为 0）" % (bb, left))
    if left != 0:
        ok = False
        print("   ❌ 修复未清干净")
    # ② 阴性：干净暗底，必须逐字节不变
    neg = Image.fromarray(base)
    ROI_bak = ROI
    ROI, MIN_CH_TH = (0.0, 0.0, 1.0, 1.0), 100
    fixed2, bb2 = repair(neg)
    ROI = ROI_bak
    same = np.array_equal(np.asarray(neg), np.asarray(fixed2))
    print("[② 阴性对照] 检出 bbox=%s ｜ 逐像素一致=%s（须 True）" % (bb2, same))
    if not same:
        ok = False
        print("   ❌ 误伤了干净图")

    # ③ 扩散正确性：均匀场里挖一块，修复后必须收敛回原值（不是 0、不是黑块）
    flat = np.full((60, 120, 3), 50, dtype=np.uint8)
    mask3 = np.zeros((60, 120), dtype=bool)
    mask3[10:50, 20:115] = True
    r3 = inpaint(flat, mask3, iters=500)
    mean3 = float(r3[mask3].mean())
    good3 = abs(mean3 - 50.0) < 1.0
    print("[③ 扩散收敛] 均匀场(50) 修复后掩码内均值=%.2f（须≈50）" % mean3)
    if not good3:
        ok = False
        print("   ❌ 扩散把暗值往下拉（暗块/黑洞缺陷）")

    print("自测结论：%s" % ("✅ 通过" if ok else "❌ 失败"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--diag", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--src", default=DRAFT if os.path.exists(DRAFT) else SRC)
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    src = args.src
    if not os.path.exists(src):
        print("❌ 源图不存在：%s" % src)
        return 2
    img = Image.open(src).convert("RGB")
    bb = find_bbox(img)
    print("源图：%s  %dx%d" % (src, img.width, img.height))
    print("水印检出：%s" % (bb,))
    if bb is None:
        print("⚠️ 未检出（ROI=%s 阈值=%d）——可能已干净，或阈值需调" % (ROI, MIN_CH_TH))
        return 2
    if args.diag:
        return 0

    fixed, bb2 = repair(img)
    fa = np.asarray(fixed)
    left = int((fa[:, :, :].min(axis=2) > 100)[int(ROI[1]*fa.shape[0]):, int(ROI[0]*fa.shape[1]):].sum())
    print("修复后 ROI 内 min-channel>100 像素数=%d（应远小于修复前）" % left)

    if args.dry:
        os.makedirs(TMP_OUT, exist_ok=True)
        out = os.path.join(TMP_OUT, os.path.basename(src))
        fixed.save(out, quality=95)
        print("已写（dry）：%s" % out)
        return 0

    if args.apply:
        dst = SRC
        if os.path.exists(dst):
            tag = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            bak = dst + ".bak_wm_" + tag
            shutil.copy2(dst, bak)
            print("已备份：%s" % bak)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        fixed.save(dst, quality=95)
        print("已写（apply）：%s  %dx%d" % (dst, fixed.width, fixed.height))
        return 0

    print("未指定动作（--diag / --dry / --apply / --selftest）")
    return 2


if __name__ == "__main__":
    sys.exit(main())
