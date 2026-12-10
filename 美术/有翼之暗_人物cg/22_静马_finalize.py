# -*- coding: utf-8 -*-
"""静马重画收尾：去 WORKBUDDY 水印 + 缩到 max 1400 + JPG q90。
用法: python 22_静马_finalize.py <src_png> <dst_jpg>
若 dst 已存在，自动改名备份为 <dst>_prev.jpg
"""
import cv2, numpy as np, sys, os

WM_ROI = (0.85, 0.93, 1.00, 1.00)   # x0,y0,x1,y1 (归一化) 紧凑 ROI
TARGET_MAX = 1400
Q = 90

def load(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)

def dewmark(img):
    h, w = img.shape[:2]
    x0, y0, x1, y1 = (int(WM_ROI[0]*w), int(WM_ROI[1]*h),
                      int(WM_ROI[2]*w), int(WM_ROI[3]*h))
    mask = np.zeros((h, w), np.uint8)
    mask[y0:y1, x0:x1] = 255
    res = cv2.inpaint(img, mask, 7, cv2.INPAINT_TELEA)
    sub = res[y0:y1, x0:x1]
    sub = cv2.bilateralFilter(sub, 5, 25, 25)
    res[y0:y1, x0:x1] = sub
    return res

def finalize(src, dst):
    im = load(src)
    im = dewmark(im)
    h, w = im.shape[:2]
    s = TARGET_MAX / max(h, w)
    im = cv2.resize(im, (int(round(w*s)), int(round(h*s))), interpolation=cv2.INTER_AREA)
    if os.path.exists(dst):
        base, ext = os.path.splitext(dst)
        os.replace(dst, base + "_prev.jpg")
        print("backed up previous ->", base + "_prev.jpg")
    cv2.imencode(".jpg", im, [int(cv2.IMWRITE_JPEG_QUALITY), Q])[1].tofile(dst)
    print("saved", dst, im.shape)

if __name__ == "__main__":
    finalize(sys.argv[1], sys.argv[2])
