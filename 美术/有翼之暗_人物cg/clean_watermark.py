# -*- coding: utf-8 -*-
"""批量清除立绘图右下角「AI 生成」水印。

原理
----
水印是叠加在画面右下角的半透明浅色文字，两批样式/尺寸不同：

  · 旧批（除有马外的 360 张，元宝 / AI生成）
      实测边界：x 89.5%~97.4%   y 94.2%~97.7%（图像 1057×1400）
  · 新批（今镜有马 20 张，AI生成 / WORKBUDDY）
      实测边界：x 70.1%~99.1%   y 86.9%~99.4%（图像 933×1400）

做法
----
不依赖像素检测（水印半透明，暗部会漏检），改为**按区域全覆盖打掩膜**：

  1. 在右下角 ROI 内用「亮度高于局部背景」进一步筛选，得到实际水印形状
     （避免把 ROI 内与画面融为一体的部分一起抹掉）
  2. 若筛选结果过于稀疏，则回退为 ROI 全掩膜，确保水印被清除干净
  3. OpenCV INPAINT_TELEA 做内容感知填充，再用双边滤波消除接缝

不改动原始文件；输出到新目录，保留原图。
"""
import os
import sys
import glob
import argparse

import cv2
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')

BASE = os.path.dirname(os.path.abspath(__file__))

# ---- 两批水印的区域（相对宽高比例），留 1% 余量 ----
ROI_SMALL = (0.87, 0.915, 1.00, 1.00)   # 旧批：小水印，贴右下角
ROI_LARGE = (0.66, 0.845, 1.00, 1.00)   # 新批：大水印，占右下大块

# 判定阈值
BRIGHT_DELTA = 22      # 高于局部背景的亮度差
BRIGHT_MIN = 108       # 绝对亮度下限


def _imread_unicode(path):
    """OpenCV imread 在 Windows 不支持中文路径。"""
    data = np.fromfile(path, dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def _imwrite_unicode(path, img, quality=92):
    ext = os.path.splitext(path)[1] or '.jpg'
    ok, buf = cv2.imencode(ext, img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        return False
    buf.tofile(path)
    return True


def pick_roi(img):
    """按图像宽高比判断属于哪一批。

    旧批 1057×1400（宽高比 0.755），新批 933×1400（0.666）。
    """
    h, w = img.shape[:2]
    return ROI_LARGE if (w / h) < 0.70 else ROI_SMALL


def build_mask(img, dilate=4):
    """在 ROI 内检测水印像素；过稀则回退为全 ROI 掩膜。"""
    h, w = img.shape[:2]
    rx0, ry0, rx1, ry1 = pick_roi(img)
    x0, y0 = int(w * rx0), int(h * ry0)
    x1, y1 = int(w * rx1), int(h * ry1)
    roi = img[y0:y1, x0:x1]

    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
    k = max(15, (min(roi.shape[:2]) // 5) | 1)
    bg = cv2.medianBlur(gray.astype(np.uint8), k).astype(np.float32)

    m = (((gray - bg) > BRIGHT_DELTA) & (gray > BRIGHT_MIN)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))

    # 面积太少 → 说明水印与背景融合（或本来就淡），直接用整个 ROI
    area = m.sum()
    if area < roi.shape[0] * roi.shape[1] * 0.004:
        m = np.ones(roi.shape[:2], np.uint8)

    m = cv2.dilate(m, np.ones((dilate, dilate), np.uint8), iterations=1)

    full = np.zeros((h, w), np.uint8)
    full[y0:y1, x0:x1] = m
    return full


def clean_one(src, dst, mode='auto'):
    img = _imread_unicode(src)
    if img is None:
        return 'READ_FAIL'

    if mode == 'full':
        # 整块 ROI 直接修复（最彻底）
        h, w = img.shape[:2]
        rx0, ry0, rx1, ry1 = pick_roi(img)
        mask = np.zeros((h, w), np.uint8)
        mask[int(h * ry0):, int(w * rx0):] = 1
    else:
        mask = build_mask(img)

    n = int(mask.sum())
    if n == 0:
        _imwrite_unicode(dst, img)
        return 'NO_WM(0)'

    out = cv2.inpaint(img, mask, 5, cv2.INPAINT_TELEA)
    out = cv2.bilateralFilter(out, 5, 30, 30)
    _imwrite_unicode(dst, out)
    return 'OK(%d)' % n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.join(BASE, '05_现有立绘全量'))
    ap.add_argument('--dst', default=os.path.join(BASE, '17_立绘_去水印版'))
    ap.add_argument('--mode', default='auto', choices=['auto', 'full'])
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--roles', default='')
    args = ap.parse_args()

    roles_filter = [x.strip() for x in args.roles.split(',') if x.strip()]
    files = sorted(glob.glob(os.path.join(args.src, '*', '*.jpg')))
    if roles_filter:
        files = [f for f in files
                 if os.path.basename(os.path.dirname(f)) in roles_filter]
    if args.limit:
        files = files[:args.limit]

    stats = {}
    for i, f in enumerate(files, 1):
        rel = os.path.relpath(f, args.src)
        out = os.path.join(args.dst, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        r = clean_one(f, out, args.mode)
        k = r.split('(')[0]
        stats[k] = stats.get(k, 0) + 1
        if i % 40 == 0 or i == len(files):
            print('  已处理 %d / %d' % (i, len(files)))

    print('完成：', stats)
    print('输出：', args.dst)


if __name__ == '__main__':
    main()
