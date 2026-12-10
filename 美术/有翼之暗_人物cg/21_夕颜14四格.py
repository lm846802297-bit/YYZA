# -*- coding: utf-8 -*-
"""夕颜 14 四格对照：原图 / v1 / v2备选 / 基准01。"""
import os
import sys

import cv2
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')

PROJ = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
OLD = os.path.join(PROJ, "17_立绘_去水印版", "今镜夕颜")
NEW = os.path.join(PROJ, "21_重画结果_去水印", "今镜夕颜")


def imread_u(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def fit(img, W, H, bg=28):
    h, w = img.shape[:2]
    s = min(W / w, H / h)
    r = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    c = np.full((H, W, 3), bg, np.uint8)
    y = (H - r.shape[0]) // 2
    x = (W - r.shape[1]) // 2
    c[y:y + r.shape[0], x:x + r.shape[1]] = r
    return c


def lab(img, t):
    cv2.putText(img, t, (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, t, (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
    return img


W, H, G = 360, 540, 8
cells = [
    fit(lab(imread_u(os.path.join(OLD, "今镜夕颜_14_静马死后卧床憔悴.jpg")), "BEFORE 14"), W, H),
    fit(lab(imread_u(os.path.join(NEW, "今镜夕颜_14_静马死后卧床憔悴.jpg")), "AFTER v1"), W, H),
    fit(lab(imread_u(os.path.join(NEW, "今镜夕颜_14_v2备选.jpg")), "AFTER v2"), W, H),
    fit(lab(imread_u(os.path.join(OLD, "今镜夕颜_01_肖像画前.jpg")), "REF 01"), W, H),
]
parts = []
for i, c in enumerate(cells):
    parts.append(c)
    if i < len(cells) - 1:
        parts.append(np.full((H, G, 3), 28, np.uint8))
row = np.hstack(parts)
cv2.imencode('.jpg', row, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(
    os.path.join(NEW, "_对照_夕颜14_四格_原v1v2基准.jpg"))
print('ok', row.shape)
