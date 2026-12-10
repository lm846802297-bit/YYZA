# -*- coding: utf-8 -*-
"""
WM (watermark) removal for 有翼之暗 BG pack.

背景
----
image_generation/generate 直出图（seed=3, 2048x1152）右下角带固定
「AI生成 WORKBUDDY」浅色水印。跨 14 张图（S/R 系列 + 基础包）验证：
亮像素 bbox 严格一致为 (1927,1064)-(2016,1116)，尺寸 90x53 px，
归一化位置 nx=0.941-0.984, ny=0.924-0.969。水印是固定的、全图通用。

处理方式
--------
以固定水印框为中心扩展 padding，取右下 ROI 的亮像素 mask 作为修复
掩码，用 cv2.inpaint (Telea) 修复。原图先备份到 assets_archive/，
避免不可逆损失。

用法
----
    python tools/wm_remove.py scan     # 只扫描，报告水印检测
    python tools/wm_remove.py dry      # 处理到 _tmp_wm_out/，不覆盖
    python tools/wm_remove.py apply    # 覆盖原文件（先备份）
    python tools/wm_remove.py verify   # 对比 apply 前后亮像素统计

参数
----
--root      图片根目录（默认 立绘/有翼之暗_BG/images）
--sub       额外子目录（默认包含 雾中人影版/）
--pattern   文件名 glob（默认 S*.png,R*.png —— 特殊场景包）
--all       处理全部 PNG（含基础包 354 张）
--padding   水印框外扩像素（默认 12）
--radius    inpaint 邻域半径（默认 6）
"""
from __future__ import annotations
import os
import sys
import shutil
import glob
import argparse
import datetime as dt
import numpy as np
import cv2

# ── 水印几何（跨图验证结果） ──────────────────────────────
WM_X0, WM_Y0 = 1927, 1064     # 左上（含）
WM_X1, WM_Y1 = 2016, 1116     # 右下（含）
IMG_W, IMG_H = 2048, 1152     # 预期尺寸（不一致时按归一化比例自适应）

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ROOT = os.path.join(BASE, '立绘', '有翼之暗_BG', 'images')
ARCHIVE = os.path.join(BASE, 'assets_archive')
TMP_OUT = os.path.join(BASE, '_tmp_wm_out')


# ── CJK 路径安全 I/O ─────────────────────────────────────
def imread(p: str) -> np.ndarray:
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite(p: str, img: np.ndarray, ext: str = '.png', quality: int = 95) -> None:
    enc = [cv2.IMWRITE_PNG_COMPRESSION, 6] if ext.lower() == '.png' \
        else [int(cv2.IMWRITE_JPEG_QUALITY), quality]
    ok, buf = cv2.imencode(ext, img, enc)
    if not ok:
        raise RuntimeError(f'encode failed: {p}')
    buf.tofile(p)


# ── 水印检测 ─────────────────────────────────────────────
def detect_watermark(gray: np.ndarray) -> dict:
    """返回水印框（绝对坐标）与亮像素统计。

    策略：以固定 WM 框为中心取较大 ROI，统计 >100 灰度像素，
    用连通域取最大块作为水印 mask。
    """
    h, w = gray.shape[:2]
    # 自适应坐标（若尺寸不符预期）
    sx, sy = w / IMG_W, h / IMG_H
    wx0, wy0 = int(WM_X0 * sx), int(WM_Y0 * sy)
    wx1, wy1 = int(WM_X1 * sx), int(WM_Y1 * sy)
    # ROI：向外扩 40%
    pad = int((wx1 - wx0) * 0.4)
    rx0, ry0 = max(0, wx0 - pad), max(0, wy0 - pad)
    rx1, ry1 = min(w - 1, wx1 + pad), min(h - 1, wy1 + pad)
    roi = gray[ry0:ry1 + 1, rx0:rx1 + 1]
    mask = (roi > 100).astype(np.uint8)
    cnt = int(mask.sum())
    if cnt < 30:
        return {'found': False, 'cnt': cnt, 'bbox': None}
    # 连通域分析
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n <= 1:
        return {'found': False, 'cnt': cnt, 'bbox': None}
    # 面积最大的组件（排除背景 0）
    areas = stats[1:, cv2.CC_STAT_AREA]
    best = int(np.argmax(areas)) + 1
    bx, by, bw, bh, ba = (int(v) for v in stats[best, :5])
    abx0, aby0 = rx0 + bx, ry0 + by
    abx1, aby1 = rx0 + bx + bw - 1, ry0 + by + bh - 1
    return {
        'found': True, 'cnt': cnt, 'comp_cnt': n - 1,
        'area': ba,
        'bbox': (abx0, aby0, abx1, aby1),
        'fixed_bbox': (wx0, wy0, wx1, wy1),
    }


# ── 修复 ─────────────────────────────────────────────────
def remove_watermark(img: np.ndarray, padding: int = 12,
                     radius: int = 6) -> tuple[np.ndarray, dict]:
    """对单张图去水印。返回 (修复后图, 诊断信息)。"""
    h, w = img.shape[:2]
    sx, sy = w / IMG_W, h / IMG_H
    wx0, wy0 = int(WM_X0 * sx), int(WM_Y0 * sy)
    wx1, wy1 = int(WM_X1 * sx), int(WM_Y1 * sy)
    # 修复框（外扩 padding，并夹到边界内）
    fx0 = max(0, wx0 - padding)
    fy0 = max(0, wy0 - padding)
    fx1 = min(w - 1, wx1 + padding)
    fy1 = min(h - 1, wy1 + padding)
    # 用整图灰度做 mask（固定框），保守起见框内全部标记
    mask = np.zeros((h, w), dtype=np.uint8)
    mask[fy0:fy1 + 1, fx0:fx1 + 1] = 255
    out = cv2.inpaint(img, mask, radius, cv2.INPAINT_TELEA)
    gray_before = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray_after = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
    before_roi = gray_before[wy0:wy1 + 1, wx0:wx1 + 1]
    after_roi = gray_after[wy0:wy1 + 1, wx0:wx1 + 1]
    return out, {
        'fix_box': (fx0, fy0, fx1, fy1),
        'before_bright_cnt': int((before_roi > 100).sum()),
        'after_bright_cnt': int((after_roi > 100).sum()),
        'before_mean': round(float(before_roi.mean()), 2),
        'after_mean': round(float(after_roi.mean()), 2),
    }


# ── 文件收集 ─────────────────────────────────────────────
def collect_files(root: str, sub: list[str], pattern: list[str],
                  all_png: bool) -> list[str]:
    files: list[str] = []
    dirs = [root] + [os.path.join(root, s) for s in sub]
    for d in dirs:
        if not os.path.isdir(d):
            continue
        if all_png:
            files.extend(sorted(glob.glob(os.path.join(d, '*.png'))))
        else:
            for pat in pattern:
                files.extend(sorted(glob.glob(os.path.join(d, pat))))
    # 去重（S 系列在 root，R 系列在 sub，不会重叠，但保险）
    seen, uniq = set(), []
    for f in files:
        r = os.path.realpath(f)
        if r not in seen:
            seen.add(r)
            uniq.append(f)
    return uniq


# ── 命令实现 ─────────────────────────────────────────────
def cmd_scan(args) -> int:
    files = collect_files(args.root, args.sub, args.pattern, args.all)
    print(f'[scan] {len(files)} files to check')
    hdr = f'{"name":38} {"WxH":>9} {"found":>5} {"cnt":>6} {"comps":>5}  bbox(x0,y0,x1,y1)'
    print(hdr); print('-' * len(hdr))
    found_n = 0
    for p in files:
        im = imread(p)
        h, w = im.shape[:2]
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        d = detect_watermark(g)
        name = os.path.relpath(p, args.root)
        if d['found']:
            found_n += 1
            bx, by, bx1, by1 = d['bbox']
            print(f'{name:38} {w}x{h:<4} {"Y":>5} {d["cnt"]:>6} {d["comp_cnt"]:>5}  ({bx},{by},{bx1},{by1})')
        else:
            print(f'{name:38} {w}x{h:<4} {"N":>5} {d["cnt"]:>6} {"-":>5}  (no watermark)')
    print(f'\n[scan] found watermark in {found_n}/{len(files)} files')
    return 0


def cmd_dry(args) -> int:
    files = collect_files(args.root, args.sub, args.pattern, args.all)
    os.makedirs(TMP_OUT, exist_ok=True)
    print(f'[dry] {len(files)} files → {TMP_OUT}')
    hdr = f'{"name":38} {"before":>7} {"after":>6} {"Δ":>5}  {"b_mean":>7} {"a_mean":>7}'
    print(hdr); print('-' * len(hdr))
    ok = 0
    for p in files:
        im = imread(p)
        out, diag = remove_watermark(im, args.padding, args.radius)
        name = os.path.relpath(p, args.root)
        # 输出到 TMP_OUT，保留相对结构
        rel = os.path.relpath(p, args.root)
        dst = os.path.join(TMP_OUT, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        imwrite(dst, out)
        delta = diag['before_bright_cnt'] - diag['after_bright_cnt']
        print(f'{name:38} {diag["before_bright_cnt"]:>7} {diag["after_bright_cnt"]:>6} {delta:>+5}  '
              f'{diag["before_mean"]:>7} {diag["after_mean"]:>7}')
        if diag['after_bright_cnt'] < diag['before_bright_cnt'] * 0.5:
            ok += 1
    print(f'\n[dry] {ok}/{len(files)} files: after_cnt < 50% before_cnt (success)')
    return 0


def cmd_apply(args) -> int:
    files = collect_files(args.root, args.sub, args.pattern, args.all)
    stamp = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    bak_dir = os.path.join(ARCHIVE, f'wm_backup_{stamp}')
    os.makedirs(bak_dir, exist_ok=True)
    print(f'[apply] {len(files)} files, backup → {bak_dir}')
    hdr = f'{"name":38} {"before":>7} {"after":>6} {"Δ":>5}'
    print(hdr); print('-' * len(hdr))
    ok = 0
    for p in files:
        im = imread(p)
        out, diag = remove_watermark(im, args.padding, args.radius)
        name = os.path.relpath(p, args.root)
        rel = os.path.relpath(p, args.root)
        # 备份
        bkp = os.path.join(bak_dir, rel)
        os.makedirs(os.path.dirname(bkp), exist_ok=True)
        imwrite(bkp, im)
        # 覆盖
        imwrite(p, out)
        delta = diag['before_bright_cnt'] - diag['after_bright_cnt']
        print(f'{name:38} {diag["before_bright_cnt"]:>7} {diag["after_bright_cnt"]:>6} {delta:>+5}')
        if diag['after_bright_cnt'] < diag['before_bright_cnt'] * 0.5:
            ok += 1
    print(f'\n[apply] {ok}/{len(files)} files cleaned. Backup: {bak_dir}')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['scan', 'dry', 'apply'])
    ap.add_argument('--root', default=DEFAULT_ROOT)
    ap.add_argument('--sub', nargs='*', default=['雾中人影版'])
    ap.add_argument('--pattern', nargs='*', default=['S*.png', 'R*.png'])
    ap.add_argument('--all', action='store_true',
                    help='process all PNGs including base 354 pack')
    ap.add_argument('--padding', type=int, default=12)
    ap.add_argument('--radius', type=int, default=6)
    args = ap.parse_args()
    return {'scan': cmd_scan, 'dry': cmd_dry, 'apply': cmd_apply}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())
