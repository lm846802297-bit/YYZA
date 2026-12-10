# -*- coding: utf-8 -*-
"""透明底 PNG 立绘右下角水印清除（保留 alpha）。

处理顺序（关键）
----------------
1. 检测右下 ROI 水印掩膜
2. 按「掩膜外侧邻域 alpha」逐像素分类：
     clear  = 邻域透明（字漂在透明底）
     inpaint= 邻域不透明（字压在衣服/场景上）
3. **先**在原图上对 inpaint 区做 TELEA/NS（此时透明区尚未清零，
   不会采到黑底）
4. **再**把 clear 区 RGBA 整像素清零
5. 收尾：inpaint 结果里若仍落在「四周几乎全透」的像素，强制清零
   （防止跨边界分量把透明侧修成「黑字+高 alpha」）

不缩放、不转 JPEG、不覆盖源文件。
"""
from __future__ import annotations

import argparse
import os
import sys

import cv2
import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROI = (0.82, 0.900, 1.00, 1.00)

BRIGHT_MIN = 78
BRIGHT_DELTA = 11
SPARSE_RATIO = 0.0006

BG_CLEAR = 60          # 邻域 alpha 低于此 → clear
INPAINT_RADIUS = 9
DILATE_DETECT = 3
NEIGHBOR_K = 35

SKIP_DIR_TOKENS = ("_中间图", "_check", "__pycache__")
SKIP_NAME_PREFIX = ("预览", "_预览", "_check", "_处理", "probe_", "_mask_")


def _imread_rgba(path: str):
    data = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
    if img is None:
        return None
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
    elif img.shape[2] == 3:
        img = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
    elif img.shape[2] != 4:
        return None
    return img


def _imwrite_png(path: str, img: np.ndarray) -> bool:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        return False
    buf.tofile(path)
    return True


def _roi_box(h, w, roi=ROI):
    rx0, ry0, rx1, ry1 = roi
    x0, y0 = int(w * rx0), int(h * ry0)
    x1, y1 = int(w * rx1), int(h * ry1)
    x0 = max(0, min(x0, w - 1))
    y0 = max(0, min(y0, h - 1))
    x1 = max(x0 + 1, min(x1, w))
    y1 = max(y0 + 1, min(y1, h))
    return x0, y0, x1, y1


def build_wm_mask(img: np.ndarray, roi=ROI):
    h, w = img.shape[:2]
    x0, y0, x1, y1 = _roi_box(h, w, roi)
    bgr = img[y0:y1, x0:x1, :3]
    a = img[y0:y1, x0:x1, 3].astype(np.float32)

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    k = max(15, (min(gray.shape) // 5) | 1)
    bg = cv2.medianBlur(gray.astype(np.uint8), k).astype(np.float32)
    b, g, r = cv2.split(bgr.astype(np.float32))

    m_bright = ((gray - bg) > BRIGHT_DELTA) & (gray > BRIGHT_MIN)
    m_pink = (r > 115) & (b > 95) & (g > 85) & (gray > 90) & ((gray - bg) > 5)
    m_hot = gray > 155
    m_on_air = (a < 35) & (gray > 55)

    m = (m_bright | m_pink | m_hot | m_on_air).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))

    rh = m.shape[0]
    y_abs = (y0 + np.arange(rh)).astype(np.int32)
    hard = (y_abs >= int(h * 0.915))[:, None].astype(np.uint8)
    soft = ((y_abs >= int(h * 0.895)) & (y_abs < int(h * 0.915)))[:, None].astype(np.uint8)
    m_hard = m * hard
    grown = cv2.dilate(m_hard, np.ones((7, 7), np.uint8), iterations=3)
    m = np.maximum(m_hard, m * soft * (grown > 0).astype(np.uint8))

    if int(m.sum()) < max(16, int(m.shape[0] * m.shape[1] * SPARSE_RATIO)):
        yy0 = max(0, int(h * 0.925) - y0)
        xx0 = max(0, int(w * 0.85) - x0)
        m2 = np.zeros_like(m)
        sg, sa, sb = gray[yy0:, xx0:], a[yy0:, xx0:], bg[yy0:, xx0:]
        m2[yy0:, xx0:] = (
            (((sg - sb) > 9) & (sg > 80)) | ((sa < 45) & (sg > 50))
        ).astype(np.uint8)
        if int(m2.sum()) >= 10:
            m = m2
        else:
            full = np.zeros((h, w), np.uint8)
            return full, (x0, y0, x1, y1), 0

    m = cv2.dilate(m, np.ones((DILATE_DETECT, DILATE_DETECT), np.uint8), iterations=1)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8), iterations=1)

    full = np.zeros((h, w), np.uint8)
    full[y0:y1, x0:x1] = m
    return full, (x0, y0, x1, y1), int(full.sum())


def background_alpha(a: np.ndarray, mask: np.ndarray, ksize: int = NEIGHBOR_K) -> np.ndarray:
    m = (mask > 0).astype(np.uint8)
    ring = cv2.dilate(m, np.ones((15, 15), np.uint8), iterations=1)
    outside = (ring == 0).astype(np.float32)
    a_f = a.astype(np.float32)

    pad = ksize // 2
    a_pad = cv2.copyMakeBorder(a_f, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    o_pad = cv2.copyMakeBorder(outside, pad, pad, pad, pad, cv2.BORDER_REPLICATE)

    ia = cv2.integral(a_pad * o_pad)
    iw = cv2.integral(o_pad)
    H, W = a.shape
    yy, xx = np.meshgrid(np.arange(H), np.arange(W), indexing="ij")
    y1, x1 = yy + ksize, xx + ksize
    sum_a = ia[y1, x1] - ia[yy, x1] - ia[y1, xx] + ia[yy, xx]
    sum_w = iw[y1, x1] - iw[yy, x1] - iw[y1, xx] + iw[yy, xx]

    bg = np.zeros((H, W), np.float32)
    good = sum_w >= max(12.0, ksize * ksize * 0.05)
    bg[good] = (sum_a[good] / np.maximum(sum_w[good], 1e-6)).astype(np.float32)
    if (~good).any():
        glo = outside > 0
        gmean = float(a_f[glo].mean()) if glo.any() else float(a_f.mean())
        bg[~good] = gmean
    return bg


def classify(mask: np.ndarray, a: np.ndarray, bg_a: np.ndarray):
    """逐像素分类 + 连通域微调。

    关键：是否「实体」看**邻域背景 alpha**，不看水印像素自身 alpha。
    漂在透明底上的「元宝」字自身 alpha 常 ≥200，但四周是空的——必须 clear。
    只有邻域也偏不透明时，才视为压在衣服/场景上 → inpaint。
    """
    m = mask > 0
    own = a.astype(np.float32)
    # 邻域不透明 = 真正的画面实体（衣摆等）
    on_solid_bg = bg_a >= 100
    on_air_bg = bg_a < BG_CLEAR

    clear = m & on_air_bg
    clear = clear | (m & (own < 35))
    # 禁止：邻域明显不透明时 clear（会咬衣角）
    clear = clear & ~on_solid_bg
    inpaint = m & ~clear

    lab = (m.astype(np.uint8))
    num, labels = cv2.connectedComponents(lab, connectivity=8)
    for i in range(1, num):
        comp = labels == i
        t_cnt = int(comp.sum())
        if t_cnt <= 0:
            continue
        c_cnt = int((comp & clear).sum())
        med_bg = float(np.median(bg_a[comp]))
        # 分量整体偏透 → 透明侧全 clear；实体侧（bg 高）保留 inpaint
        if c_cnt / t_cnt >= 0.25 or med_bg < 70:
            extra = comp & (bg_a < 110)
            # 邻域很实的像素仍 inpaint
            extra = extra & ~on_solid_bg
            clear = clear | extra
            inpaint = (comp & ~clear)
        elif c_cnt == 0:
            extra = comp & (bg_a < 50)
            if extra.any():
                clear = clear | extra
                inpaint = inpaint & ~extra

    clear = clear & m
    # 最后一道：bg 很高的像素强制 inpaint
    force_ip = m & (bg_a >= 120)
    clear = clear & ~force_ip
    inpaint = m & ~clear
    return clear, inpaint


def clean_one(src: str, dst: str, save_check: bool = False, check_dir: str | None = None):
    img = _imread_rgba(src)
    if img is None:
        return "READ_FAIL", 0

    h, w = img.shape[:2]
    mask, roi_box, n = build_wm_mask(img)
    if n == 0:
        _imwrite_png(dst, img)
        return "NO_WM(0)", 0

    bgr0 = img[:, :, :3].copy()
    a = img[:, :, 3].copy()
    bg_a = background_alpha(a, mask)
    clear_m, inpaint_m = classify(mask, a, bg_a)

    bgr = bgr0.copy()

    # ---- 1) 先 inpaint（基于原图，不碰 clear 区）----
    if inpaint_m.any():
        ip = inpaint_m.astype(np.uint8)
        ip = cv2.dilate(ip, np.ones((3, 3), np.uint8), iterations=2)
        # 不要扩张进明确 clear 核心
        core_clear = (clear_m & (bg_a < BG_CLEAR - 10)).astype(np.uint8)
        ip[core_clear > 0] = 0
        if ip.any():
            r1 = cv2.inpaint(bgr0, ip, INPAINT_RADIUS, cv2.INPAINT_TELEA)
            r2 = cv2.inpaint(bgr0, ip, INPAINT_RADIUS + 2, cv2.INPAINT_NS)
            mix = ((r1.astype(np.float32) + r2.astype(np.float32)) * 0.5).astype(np.uint8)
            bgr = np.where(ip[:, :, None] > 0, mix, bgr)

            x0, y0, x1, y1 = roi_box
            pad = int(min(h, w) * 0.03)
            yy0, xx0 = max(0, y0 - pad), max(0, x0 - pad)
            yy1, xx1 = min(h, y1 + pad), min(w, x1 + pad)
            sub = bgr[yy0:yy1, xx0:xx1]
            sub_f = cv2.bilateralFilter(sub, 7, 36, 36)
            loc = cv2.dilate(ip[yy0:yy1, xx0:xx1], np.ones((7, 7), np.uint8), iterations=1)
            wgt = (loc > 0)[:, :, None].astype(np.float32)
            bgr[yy0:yy1, xx0:xx1] = (
                sub.astype(np.float32) * (1.0 - wgt) + sub_f.astype(np.float32) * wgt
            ).astype(np.uint8)

    # ---- 2) 再 clear：可清「漂字」（含高自身 alpha）；禁止清邻域实体 ----
    if clear_m.any():
        cu = clear_m.astype(np.uint8)
        cu = cv2.dilate(cu, np.ones((3, 3), np.uint8), iterations=2)
        # 邻域背景不透明 → 保护（衣角）
        protect = bg_a >= 100
        cu[protect] = 0
        # 允许：原 mask / 邻域偏透 / 自身本就不实
        allow = (mask > 0) | (bg_a < BG_CLEAR + 35) | (a.astype(np.float32) < 140)
        cu = cu & allow.astype(np.uint8) & (~protect).astype(np.uint8)
        clear_m = cu > 0
        bgr[clear_m] = 0
        a[clear_m] = 0

    # ---- 3) 收尾强清扫：邻域偏透的一切残留（含高 alpha 黑/白字）----
    x0, y0, x1, y1 = roi_box
    roi_slice = np.zeros((h, w), np.uint8)
    roi_slice[max(y0, int(h * 0.88)):, max(0, int(w * 0.78)):] = 1

    a_f = a.astype(np.float32)
    gray_out = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)

    # 用「排除高 alpha 自身」的邻域：先把当前不透明点挖掉再 blur，近似 outside alpha
    air = (a_f < 20).astype(np.float32)
    pad = 17
    air_pad = cv2.copyMakeBorder(air, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    a_pad = cv2.copyMakeBorder(a_f * air, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    # 其实我们要的是「非自身连通不透明块」的邻域透明度：
    # 简化：局部平均 alpha；若自己是漂字，周围大多是 0，local 会被自己拉高——
    # 所以用「只统计 a<20 的权重」估 outside 透明占比
    o_pad = cv2.copyMakeBorder((a_f < 40).astype(np.float32), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    ones = np.ones_like(o_pad)
    ksz = 2 * pad + 1
    sum_air = cv2.boxFilter(o_pad, -1, (ksz, ksz), normalize=False)[pad:-pad, pad:-pad]
    sum_n = float(ksz * ksz)
    air_ratio = sum_air / sum_n

    # 周围 ≥55% 是近透明 → 视为漂在空中，整像素清零
    float_kill = (roi_slice > 0) & (a_f > 8) & (air_ratio >= 0.55)
    # 周围 ≥40% 透明且颜色偏亮/偏怪（字色）
    color_kill = (
        (roi_slice > 0)
        & (a_f > 8)
        & (air_ratio >= 0.40)
        & ((gray_out > 70) | (gray_out < 35))
    )
    # 小孤岛
    local = cv2.blur(a_f, (21, 21))
    alone = (roi_slice > 0) & (a_f > 10) & (local < 45) & (air_ratio >= 0.35)
    bin_a = ((a_f > 10) & (roi_slice > 0)).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(bin_a, connectivity=8)
    small = np.zeros((h, w), np.bool_)
    for i in range(1, num):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area == 0 or area > 400:
            continue
        comp = labels == i
        if float(np.median(air_ratio[comp])) >= 0.45:
            small[comp] = True

    kill = float_kill | color_kill | alone | small
    if kill.any():
        ku = cv2.dilate(kill.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=2)
        # 邻域几乎全实 → 保护衣角
        ku[air_ratio < 0.25] = 0
        kill = ku > 0
        bgr[kill] = 0
        a[kill] = 0
        clear_m = clear_m | kill

    # ---- 4) 暗色实体上的 inpaint 白斑：用邻域暗色中值回填（不改 alpha）----
    solid_now = a.astype(np.float32) >= 180
    if inpaint_m.any() and solid_now.any():
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        x0, y0, x1, y1 = roi_box
        yy0 = max(y0, int(h * 0.90))
        xx0 = max(x0, int(w * 0.80))
        sub_g = g[yy0:y1, xx0:x1]
        if sub_g.size > 0:
            kk = max(15, (min(sub_g.shape) // 5) | 1)
            sub_bg = cv2.medianBlur(sub_g.astype(np.uint8), kk).astype(np.float32)
            sub_a = a[yy0:y1, xx0:x1].astype(np.float32)
            # 亮于局部、落在暗底不透明区
            rm = ((sub_g - sub_bg) > 22) & (sub_g > 90) & (sub_a >= 180) & (sub_bg < 95)
            rm = rm.astype(np.uint8)
            if int(rm.sum()) >= 8:
                rm = cv2.dilate(rm, np.ones((3, 3), np.uint8), iterations=1)
                full = np.zeros((h, w), np.uint8)
                full[yy0:y1, xx0:x1] = rm
                # 避开真正的 alpha 软边
                soft = (a.astype(np.float32) < 200).astype(np.uint8)
                soft = cv2.dilate(soft, np.ones((5, 5), np.uint8), iterations=1)
                full[soft > 0] = 0
                if full.any():
                    bf = bgr.astype(np.float32)
                    g0 = g
                    for _ in range(6):
                        known = (full == 0) & (a.astype(np.float32) > 200)
                        ys, xs = np.where(full > 0)
                        if len(ys) == 0:
                            break
                        nb = bf.copy()
                        chg = 0
                        for y, x in zip(ys, xs):
                            y0s, y1s = max(0, y - 18), min(h, y + 19)
                            x0s, x1s = max(0, x - 18), min(w, x + 19)
                            kn = known[y0s:y1s, x0s:x1s]
                            pg = g0[y0s:y1s, x0s:x1s]
                            sel = kn & (pg < 65)
                            if int(sel.sum()) < 10:
                                sel = kn & (pg < 95)
                            if int(sel.sum()) < 8:
                                continue
                            nb[y, x] = np.median(bf[y0s:y1s, x0s:x1s][sel], axis=0)
                            chg += 1
                        bf = nb
                        if chg == 0:
                            break
                    bgr = bf.astype(np.uint8)

    out = np.dstack([bgr, a])
    _imwrite_png(dst, out)

    if save_check and check_dir:
        os.makedirs(check_dir, exist_ok=True)
        crop = out[int(h * 0.85):, int(w * 0.70):].copy()
        ch, cw = crop.shape[:2]
        vis = np.zeros((ch, cw, 3), np.uint8)
        vis[:] = (0, 160, 0)
        ca = crop[:, :, 3].astype(np.float32) / 255.0
        for c in range(3):
            vis[:, :, c] = (
                crop[:, :, c].astype(np.float32) * ca
                + vis[:, :, c].astype(np.float32) * (1.0 - ca)
            ).astype(np.uint8)
        vis = cv2.resize(vis, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        _imwrite_png(
            os.path.join(check_dir, "_check_" + os.path.splitext(os.path.basename(dst))[0] + "_corner.png"),
            vis,
        )
        mvis = img[:, :, :3].copy()
        ov = mvis.copy()
        ov[clear_m] = (0, 0, 255)
        ov[inpaint_m] = (0, 255, 255)
        mvis = cv2.addWeighted(mvis, 0.55, ov, 0.45, 0)
        mcrop = cv2.resize(
            mvis[int(h * 0.85):, int(w * 0.70):],
            None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST,
        )
        _imwrite_png(
            os.path.join(check_dir, "_mask_" + os.path.splitext(os.path.basename(dst))[0] + "_corner.png"),
            mcrop,
        )

    return f"OK({n}|c{int(clear_m.sum())}|i{int(inpaint_m.sum())})", n


def iter_pngs(src: str):
    for dp, dns, fns in os.walk(src):
        if any(tok in dp for tok in SKIP_DIR_TOKENS):
            continue
        dns[:] = [d for d in dns if "_中间图" not in d]
        for f in fns:
            if not f.lower().endswith(".png"):
                continue
            if f.startswith(SKIP_NAME_PREFIX):
                continue
            yield os.path.join(dp, f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--save-check", action="store_true")
    ap.add_argument("--roi", default="")
    args = ap.parse_args()

    global ROI
    if args.roi:
        parts = [float(x) for x in args.roi.split(",")]
        if len(parts) != 4:
            print("ERROR: --roi needs 4 floats")
            sys.exit(1)
        ROI = tuple(parts)

    files = sorted(iter_pngs(args.src))
    if args.limit:
        files = files[: args.limit]
    if not files:
        print("未找到 PNG：", args.src)
        return

    os.makedirs(args.dst, exist_ok=True)
    check_dir = os.path.join(args.dst, "_checks") if args.save_check else None
    stats = {}
    for i, f in enumerate(files, 1):
        rel = os.path.relpath(f, args.src)
        out = os.path.join(args.dst, os.path.splitext(rel)[0] + ".png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        status, _ = clean_one(f, out, save_check=args.save_check, check_dir=check_dir)
        stats[status.split("(")[0]] = stats.get(status.split("(")[0], 0) + 1
        print(f"[{i}/{len(files)}] {rel} -> {status}")

    print("完成：", stats)
    print("输出：", args.dst)


if __name__ == "__main__":
    main()
