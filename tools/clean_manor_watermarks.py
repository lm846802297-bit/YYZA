# -*- coding: utf-8 -*-
"""
批量清理密室庄 4 张 bg 的水印（右下角白色文字）。

原图不保留，直接覆盖。使用 OpenCV inpaint (Telea 算法) 修复。
"""
from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import cv2
import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG_DIR = os.path.join(BASE, 'YYZA', 'game', 'images', 'bg')

# 4 张图文件名
TARGETS = [
    'bg_manor_living_day.jpg',
    'bg_manor_cellar.jpg',
    'bg_manor_kitchen_day.jpg',
    'bg_world_break.jpg',
]

def imread(p: str) -> np.ndarray:
    """支持中文路径的 cv2.imread"""
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)

def imwrite(p: str, img: np.ndarray, quality: int = 90) -> None:
    """支持中文路径的 cv2.imwrite"""
    enc = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
    ok, buf = cv2.imencode('.jpg', img, enc)
    if not ok:
        raise RuntimeError(f'encode failed: {p}')
    buf.tofile(p)

def clean_watermark(img_path: str) -> dict:
    """清理单张图片右下角水印"""
    if not os.path.exists(img_path):
        return {'status': 'missing', 'path': img_path}
    
    img = imread(img_path)
    if img is None:
        return {'status': 'decode_failed', 'path': img_path}
    
    h, w = img.shape[:2]
    
    # 水印区域：右下角 250x120（经验值，覆盖常见水印位置）
    wm_w, wm_h = 250, 120
    x0 = w - wm_w
    y0 = h - wm_h
    
    # 扩展修复区域（padding 15px）
    padding = 15
    fx0 = max(0, x0 - padding)
    fy0 = max(0, y0 - padding)
    fx1 = min(w - 1, w)
    fy1 = min(h - 1, h)
    
    # 创建 mask：标记水印区域
    mask = np.zeros((h, w), dtype=np.uint8)
    mask[fy0:fy1, fx0:fx1] = 255
    
    # Telea inpaint 修复
    out = cv2.inpaint(img, mask, inpaintRadius=7, flags=cv2.INPAINT_TELEA)
    
    # 诊断信息
    gray_before = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray_after = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
    roi_before = gray_before[y0:h, x0:w]
    roi_after = gray_after[y0:h, x0:w]
    
    bright_before = int((roi_before > 200).sum())
    bright_after = int((roi_after > 200).sum())
    
    # 覆盖原文件
    imwrite(img_path, out, quality=90)
    
    return {
        'status': 'ok',
        'path': img_path,
        'size': (w, h),
        'wm_region': (x0, y0, w, h),
        'bright_pixels_before': bright_before,
        'bright_pixels_after': bright_after,
        'reduction': bright_before - bright_after,
    }

def main():
    results = []
    print(f"开始清理密室庄 4 张 bg 水印...\n")
    
    for filename in TARGETS:
        img_path = os.path.join(BG_DIR, filename)
        print(f"处理: {filename}")
        res = clean_watermark(img_path)
        results.append(res)
        
        if res['status'] == 'ok':
            print(f"  ✓ 完成 - 尺寸 {res['size'][0]}x{res['size'][1]}")
            print(f"    水印区域高亮像素: {res['bright_pixels_before']} → {res['bright_pixels_after']} (减少 {res['reduction']})")
        else:
            print(f"  ✗ 失败 - {res['status']}")
        print()
    
    # 统计
    success = sum(1 for r in results if r['status'] == 'ok')
    print(f"\n处理完成: {success}/{len(TARGETS)} 张成功")
    
    # 写报告
    report_path = os.path.join(BASE, 'tools', '_clean_manor_watermarks_report.txt')
    with open(report_path, 'w', encoding='utf-8') as f:
        for res in results:
            f.write(f"{res.get('path', 'unknown')}\n")
            f.write(f"  status: {res['status']}\n")
            if res['status'] == 'ok':
                f.write(f"  size: {res['size']}\n")
                f.write(f"  bright_reduction: {res['reduction']}\n")
            f.write('\n')
    print(f"报告已写入: {report_path}")

if __name__ == '__main__':
    main()
