# -*- coding: utf-8 -*-
"""水印位置探针：定位未知水印的真实包围盒。

用途
----
拿到一批新水印图（新工具 / 新批次 / 未测过），先跑本脚本量真实 bbox，
再把量得的 ROI 写进 clean_watermark.py 的常量或传 --roi 参数。

原理
----
在图像右下角区域用「亮度 - 局部中值背景 > 阈值」提取水印候选像素，
多阈值跑一遍，输出每个阈值下水印的相对比例 bbox。同时输出 3× 放大角部图
供目视核验。

用法
----
  # 探测目录下所有图片
  python wm_probe.py --src ./raw

  # 只探测某几张（用相对路径或 basename）
  python wm_probe.py --src ./raw --target 角色A/图片1.png 角色B/图片2.jpg

  # 调整角部探针区（默认 x 30%、y 12%）
  python wm_probe.py --src ./raw --corner 0.20,0.15
"""
import os
import sys
import glob
import argparse

import cv2
import numpy as np

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass


def imread_u(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def probe_one(path, x_frac=0.30, y_frac=0.12, out_dir=None):
    """对单张图做角部探针。返回相对 bbox 列表。"""
    img = imread_u(path)
    if img is None:
        return None, 'READ_FAIL'
    h, w = img.shape[:2]

    # 角部探针区：右下 x_frac × y_frac
    x0, y0 = int(w * (1 - x_frac)), int(h * (1 - y_frac))
    roi = img[y0:h, x0:w]
    g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
    k = max(15, (min(roi.shape[:2]) // 3) | 1)
    bg = cv2.medianBlur(g.astype(np.uint8), k).astype(np.float32)
    diff = g - bg

    results = []
    for thr in (4, 6, 10, 15, 20):
        m = (diff > thr).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        ys, xs = np.where(m > 0)
        if len(xs):
            bx0 = (xs.min() + x0) / w
            bx1 = (xs.max() + x0) / w
            by0 = (ys.min() + y0) / h
            by1 = (ys.max() + y0) / h
            results.append((thr, bx0, bx1, by0, by1, len(xs)))
        else:
            results.append((thr, None, None, None, None, 0))

    # 角部 3× 放大图
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        crop = img[y0:h, x0:w]
        crop = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        ok, buf = cv2.imencode('.png', crop)
        if ok:
            buf.tofile(os.path.join(out_dir, '_probe_' +
                                     os.path.splitext(os.path.basename(path))[0] +
                                     '_corner.png'))
    return results, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='.')
    ap.add_argument('--target', nargs='*', default=None,
                    help='要探测的具体文件（相对 --src 或绝对路径）')
    ap.add_argument('--corner', default='0.30,0.12',
                    help='角部探针区比例：x_frac,y_frac（默认 0.30,0.12）')
    ap.add_argument('--out', default=None, help='角部图输出目录（默认源目录下 _probe/）')
    args = ap.parse_args()

    x_frac, y_frac = [float(x) for x in args.corner.split(',')]

    out_dir = args.out or os.path.join(args.src, '_probe')

    if args.target:
        files = []
        for t in args.target:
            if os.path.isabs(t):
                files.append(t)
            else:
                files.append(os.path.join(args.src, t))
    else:
        files = []
        for ext in ('*.jpg', '*.jpeg', '*.png'):
            files.extend(glob.glob(os.path.join(args.src, '*', ext)))
            files.extend(glob.glob(os.path.join(args.src, ext)))
        files = sorted(set(files))[:5]   # 默认只探 5 张

    print('探针目标：', len(files), '张')
    print('-' * 78)
    for f in files:
        name = os.path.relpath(f, args.src) if not os.path.isabs(f) else os.path.basename(f)
        print('◆ %s' % name)
        res, err = probe_one(f, x_frac, y_frac, out_dir)
        if err:
            print('  ', err)
            continue
        for thr, bx0, bx1, by0, by1, n in res:
            if bx0 is None:
                print('  diff>%2d  none' % thr)
            else:
                print('  diff>%2d  bbox  x %.3f-%.3f  y %.3f-%.3f  n=%d'
                      % (thr, bx0, bx1, by0, by1, n))
        print()

    # 汇总建议
    print('建议：取 diff>6~10 且 n>200 那行的 bbox，外扩 2~3% 余量作为 ROI。')
    print('角部放大图已存至：', out_dir)


if __name__ == '__main__':
    main()
