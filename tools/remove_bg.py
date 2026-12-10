# -*- coding: utf-8 -*-
"""
AI 生成"透明底"PNG 背景去除脚本（安全版）
问题：image_edit 生成的图实际是浅灰背景 + alpha=255，不是真正透明。
方法：角落采样背景色 → 颜色距离阈值 → 边缘 flood fill → 安全内部洞检测（颜色均匀性验证）→ 边缘羽化。
用法：python remove_bg.py <输入文件或目录> [--out <输出目录>] [--threshold 40] [--feather 2]
"""


import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
import argparse
import numpy as np
from PIL import Image, ImageFilter
from collections import deque


def sample_bg_color(arr: np.ndarray, sample_size: int = 30) -> np.ndarray:
    """从四个角采样背景色，返回 RGB 中位数。"""
    h, w = arr.shape[:2]
    s = min(sample_size, h // 4, w // 4)
    corners = np.concatenate([
        arr[:s, :s, :3].reshape(-1, 3),
        arr[:s, -s:, :3].reshape(-1, 3),
        arr[-s:, :s, :3].reshape(-1, 3),
        arr[-s:, -s:, :3].reshape(-1, 3),
    ])
    return np.median(corners, axis=0)


def flood_fill_from_edges(mask: np.ndarray) -> np.ndarray:
    """从图像四边缘开始，对 mask=True 的区域做 flood fill。"""
    h, w = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    q = deque()
    for x in range(w):
        if mask[0, x] and not visited[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if mask[h - 1, x] and not visited[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if mask[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if mask[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))
    while q:
        y, x = q.popleft()
        for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visited[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    return visited


def _connected_components(mask: np.ndarray):
    """对 mask=True 的像素做连通区域标记，返回 (labels, 区域信息列表)。"""
    h, w = mask.shape
    labels = np.zeros_like(mask, dtype=np.int32)
    regions = []
    label_id = 0
    for y in range(h):
        for x in range(w):
            if mask[y, x] and labels[y, x] == 0:
                label_id += 1
                labels[y, x] = label_id
                q = deque([(y, x)])
                pixels = []
                while q:
                    cy, cx = q.popleft()
                    pixels.append((cy, cx))
                    for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and labels[ny, nx] == 0:
                            labels[ny, nx] = label_id
                            q.append((ny, nx))
                regions.append((label_id, pixels))
    return labels, regions


def fill_internal_holes_safe(candidate_bg: np.ndarray, external_bg: np.ndarray,
                              arr: np.ndarray, bg_color: np.ndarray,
                              strict_threshold: float = 12.0,
                              max_color_std: float = 8.0,
                              min_area: int = 500,
                              max_hole_ratio: float = 0.02) -> np.ndarray:
    """安全检测被人物包围的内部背景洞。
    三重验证防止误删人物浅色衣物：
    1. 颜色非常接近背景色（距离 < strict_threshold）
    2. 区域颜色均匀（RGB 标准差 < max_color_std，背景残留均匀，衣物有纹理）
    3. 面积在 min_area ~ max_hole_ratio*总面积 之间
    """
    h, w = candidate_bg.shape
    total = h * w

    # 严格颜色阈值
    diff = arr[:, :, :3] - bg_color
    dist = np.sqrt((diff ** 2).sum(axis=2))
    strict_candidate = dist < strict_threshold

    # 剩余的严格候选背景（未被边缘flood fill覆盖）
    remaining = strict_candidate & ~external_bg
    if not remaining.any():
        return external_bg

    _, regions = _connected_components(remaining)
    for label_id, pixels in regions:
        count = len(pixels)
        if count < min_area or count > total * max_hole_ratio:
            continue
        # 颜色均匀性检测：计算该区域 RGB 的标准差
        ys = np.array([p[0] for p in pixels])
        xs = np.array([p[1] for p in pixels])
        region_rgb = arr[ys, xs, :3]
        color_std = region_rgb.std(axis=0).mean()  # 三通道标准差的均值
        # 背景残留颜色均匀（std小），人物衣物有纹理（std大）
        if color_std < max_color_std:
            external_bg[ys, xs] = True

    return external_bg


def remove_background(img: Image.Image, threshold: float = 40.0, feather: int = 2,
                      force: bool = False) -> Image.Image:
    """去除浅灰背景，返回真正透明底 RGBA 图。安全版：内部洞检测带颜色均匀性验证。"""
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    arr = np.array(img, dtype=np.float32)
    h, w = arr.shape[:2]

    existing_alpha = arr[:, :, 3]
    has_transparent = (existing_alpha == 0).sum() > h * w * 0.05
    if has_transparent and not force:
        return img

    # force 模式：从边缘非透明像素采样背景色填充透明区域
    if has_transparent and force:
        edge_pixels = []
        for region in [arr[:30, :, :], arr[-30:, :, :], arr[:, :30, :], arr[:, -30:, :]]:
            mask = (region[:, :, 3] > 200) & (region[:, :, 0] > 180)
            if mask.any():
                edge_pixels.append(region[mask, :3])
        bg_fill = np.median(np.concatenate(edge_pixels), axis=0) if edge_pixels else np.array([245., 245., 245.])
        transparent_mask = existing_alpha < 8
        arr[transparent_mask, 0] = bg_fill[0]
        arr[transparent_mask, 1] = bg_fill[1]
        arr[transparent_mask, 2] = bg_fill[2]
        arr[transparent_mask, 3] = 255

    bg_color = sample_bg_color(arr)
    diff = arr[:, :, :3] - bg_color
    dist = np.sqrt((diff ** 2).sum(axis=2))

    # 外部背景
    candidate_bg = dist < threshold
    bg_mask = flood_fill_from_edges(candidate_bg)

    # 安全内部洞检测（带颜色均匀性验证）
    bg_mask = fill_internal_holes_safe(candidate_bg, bg_mask, arr, bg_color)

    # 生成 alpha
    alpha = np.where(bg_mask, 0.0, 255.0).astype(np.uint8)
    alpha_img = Image.fromarray(alpha, mode="L")
    if feather > 0:
        alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(radius=feather))

    alpha = np.array(alpha_img, dtype=np.float32)
    result = arr.copy()
    result[:, :, 3] = alpha
    bg_pixels = alpha < 8
    result[bg_pixels, 0] = 0
    result[bg_pixels, 1] = 0
    result[bg_pixels, 2] = 0
    result[bg_pixels, 3] = 0

    return Image.fromarray(result.astype(np.uint8), mode="RGBA")


def process_path(path: str, out_dir: str | None, threshold: float, feather: int,
                 force: bool = False):
    if os.path.isfile(path):
        files = [path]
        base_dir = os.path.dirname(path)
    else:
        files = []
        for root, _, names in os.walk(path):
            for n in names:
                if n.lower().endswith(".png"):
                    files.append(os.path.join(root, n))
        base_dir = path

    if not files:
        print("未找到 PNG 文件")
        return

    print(f"共 {len(files)} 张 PNG，开始去背...")
    ok = skipped = failed = 0
    for i, fp in enumerate(files, 1):
        try:
            img = Image.open(fp)
            arr = np.array(img.convert("RGBA"))
            if not force and (arr[:, :, 3] == 0).sum() > arr.shape[0] * arr.shape[1] * 0.05:
                skipped += 1
                continue
            result = remove_background(img, threshold=threshold, feather=feather, force=force)
            out_path = os.path.join(out_dir, os.path.relpath(fp, base_dir)) if out_dir else fp
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            result.save(out_path, "PNG")
            ok += 1
            if i % 20 == 0 or i == len(files):
                print(f"  [{i}/{len(files)}] 处理 {ok}，跳过 {skipped}")
        except Exception as e:
            failed += 1
            print(f"  [FAIL] {fp}: {e}")

    print(f"完成：去背 {ok}，跳过 {skipped}，失败 {failed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="输入 PNG 文件或目录")
    parser.add_argument("--out", default=None, help="输出目录（不填则原地覆盖）")
    parser.add_argument("--threshold", type=float, default=40.0, help="背景色距离阈值")
    parser.add_argument("--feather", type=int, default=2, help="边缘羽化半径")
    parser.add_argument("--force", action="store_true", help="强制处理已有透明像素的图")
    args = parser.parse_args()
    process_path(args.path, args.out, args.threshold, args.feather, force=args.force)
