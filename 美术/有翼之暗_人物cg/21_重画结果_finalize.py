# -*- coding: utf-8 -*-
"""重画图收尾 v2：紧凑 ROI 整块去水印 -> 缩最长边 1400 -> JPEG q90。

水印实测范围 x 0.88-0.995, y 0.955-0.995（右下角小方块），
用紧凑 ROI 整块 TELEA 修复，只占画面约 1%，避免大 ROI 糊掉一大片。
不覆盖 21_重画结果/ 的原始 PNG。
"""
import os
import glob
import sys

import cv2
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')

PROJ = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
SRC = os.path.join(PROJ, "21_重画结果")
DST = os.path.join(PROJ, "21_重画结果_去水印")
MAXEDGE = 1400

# 紧凑水印 ROI：x0, y0, x1, y1（相对比例），留约 3% 余量
WM_ROI = (0.85, 0.93, 1.00, 1.00)


def imread_u(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def save_jpg(path, img, q=90):
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, q])
    if not ok:
        raise RuntimeError('encode fail: ' + path)
    buf.tofile(path)


def main():
    files = sorted(glob.glob(os.path.join(SRC, '*', '*.png')))
    for f in files:
        role = os.path.basename(os.path.dirname(f))
        name = os.path.splitext(os.path.basename(f))[0]
        img = imread_u(f)
        if img is None:
            print('READ_FAIL', f)
            continue
        h, w = img.shape[:2]

        y0, y1 = int(h * WM_ROI[1]), h
        x0, x1 = int(w * WM_ROI[0]), w
        mask = np.zeros((h, w), np.uint8)
        mask[y0:y1, x0:x1] = 1

        out = cv2.inpaint(img, mask, 7, cv2.INPAINT_TELEA)

        # 仅在 ROI 及其邻域做双边滤波，柔化接缝
        pad = int(min(h, w) * 0.03)
        yy0 = max(0, y0 - pad)
        xx0 = max(0, x0 - pad)
        sub = out[yy0:y1, xx0:x1]
        sub = cv2.bilateralFilter(sub, 5, 25, 25)
        out[yy0:y1, xx0:x1] = sub

        h2, w2 = out.shape[:2]
        s = MAXEDGE / max(h2, w2)
        if s < 1:
            out = cv2.resize(out, (int(round(w2 * s)), int(round(h2 * s))),
                             interpolation=cv2.INTER_AREA)

        od = os.path.join(DST, role)
        os.makedirs(od, exist_ok=True)
        save_jpg(os.path.join(od, name + '.jpg'), out)

        ch, cwid = out.shape[:2]
        crop = out[int(ch * 0.85):, int(cwid * 0.75):]
        crop = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        cv2.imencode('.png', crop)[1].tofile(
            os.path.join(DST, '_check_' + role + '_' + name + '_corner.png'))

        print('%-36s -> %dx%d' % (os.path.basename(f), out.shape[1], out.shape[0]))

    print('\n输出目录：', DST)


if __name__ == '__main__':
    main()
