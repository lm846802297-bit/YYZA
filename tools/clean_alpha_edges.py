# -*- coding: utf-8 -*-
"""
透明底立绘 alpha 边缘清理脚本
- Unmultiply：对半透明像素除以 alpha，去除灰边色污染
- Alpha Erode：对 alpha 通道做 1px 腐蚀，收缩可能被污染的外缘
- 低 alpha 清零：alpha < 8 的像素 RGBA 全清零
用法：python clean_alpha_edges.py <输入目录或文件> [--out <输出目录>] [--erode 1]
"""


import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
import argparse
import numpy as np
from PIL import Image, ImageFilter


def clean_alpha(img: Image.Image, erode_px: int = 1, low_alpha: int = 8) -> Image.Image:
    """对单张 RGBA 图做 alpha 边缘清理。"""
    if img.mode != "RGBA":
        img = img.convert("RGBA")

    arr = np.array(img, dtype=np.float32)
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]

    # ---- 1. Unmultiply：半透明像素去色污染 ----
    # 灰边成因：边缘 RGB = 物体色 * alpha + 背景灰 * (1-alpha)
    # 还原：RGB = RGB / (alpha/255)，只对半透明区域做
    alpha_norm = a / 255.0
    # 只处理 alpha 在 low_alpha~245 之间的半透明像素
    mask_semi = (a > low_alpha) & (a < 245)
    safe_alpha = np.where(mask_semi, np.maximum(alpha_norm, 0.02), 1.0)
    r_semi = np.clip(r / safe_alpha, 0, 255)
    g_semi = np.clip(g / safe_alpha, 0, 255)
    b_semi = np.clip(b / safe_alpha, 0, 255)
    r = np.where(mask_semi, r_semi, r)
    g = np.where(mask_semi, g_semi, g)
    b = np.where(mask_semi, b_semi, b)

    # ---- 2. Alpha Erode：腐蚀 1px ----
    if erode_px > 0:
        a_img = Image.fromarray(a.astype(np.uint8), mode="L")
        # MinFilter 3x3 = 1px 腐蚀；size=5 = 2px
        fsize = 3 if erode_px == 1 else 5
        a_eroded = a_img.filter(ImageFilter.MinFilter(size=fsize))
        a = np.array(a_eroded, dtype=np.float32)

    # ---- 3. 低 alpha 清零 ----
    mask_low = a < low_alpha
    a[mask_low] = 0
    r[mask_low] = 0
    g[mask_low] = 0
    b[mask_low] = 0

    arr[..., 0] = r
    arr[..., 1] = g
    arr[..., 2] = b
    arr[..., 3] = a

    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def process_path(path: str, out_dir: str | None, erode_px: int, low_alpha: int):
    """处理文件或目录下所有 PNG。"""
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

    print(f"共 {len(files)} 张 PNG，开始清理...")
    ok = 0
    for i, fp in enumerate(files, 1):
        try:
            img = Image.open(fp)
            cleaned = clean_alpha(img, erode_px=erode_px, low_alpha=low_alpha)
            if out_dir:
                rel = os.path.relpath(fp, base_dir)
                out_path = os.path.join(out_dir, rel)
            else:
                out_path = fp  # 原地覆盖
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            cleaned.save(out_path, "PNG")
            ok += 1
            if i % 20 == 0 or i == len(files):
                print(f"  [{i}/{len(files)}] {os.path.basename(fp)}")
        except Exception as e:
            print(f"  [FAIL] {fp}: {e}")

    print(f"完成：成功 {ok}/{len(files)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="输入 PNG 文件或目录")
    parser.add_argument("--out", default=None, help="输出目录（不填则原地覆盖）")
    parser.add_argument("--erode", type=int, default=1, help="alpha 腐蚀像素数（0/1/2）")
    parser.add_argument("--low-alpha", type=int, default=8, help="低于此 alpha 值清零")
    args = parser.parse_args()
    process_path(args.path, args.out, args.erode, args.low_alpha)
