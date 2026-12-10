# -*- coding: utf-8 -*-
"""静马 20 张通览 contact sheet（5 列 x 4 行）+ 点名 5 张 vs 基准01 对照。"""
import os
import cv2, numpy as np

P = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
SRC = os.path.join(P, "17_立绘_去水印版", "今镜静马")

def rd(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)

files = sorted(f for f in os.listdir(SRC) if f.startswith("今镜静马_") and f.endswith(".jpg"))

CW, CH = 300, 430
cols, rows = 5, 4
gap = 8
W = cols * CW + (cols + 1) * gap
H = rows * (CH + 34) + (rows + 1) * gap
canvas = np.full((H, W, 3), 245, np.uint8)

flagged = {"02", "03", "05", "07", "17"}
for i, fn in enumerate(files):
    r, c = divmod(i, cols)
    im = rd(os.path.join(SRC, fn))
    if im is None:
        continue
    h, w = im.shape[:2]
    s = min(CW / w, CH / h)
    im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    idx = fn.split("_")[1]
    x = gap + c * (CW + gap)
    y = gap + r * (CH + 34 + gap)
    # 居中贴到 CW x CH 内
    ox = x + (CW - im.shape[1]) // 2
    oy = y + 34 + (CH - im.shape[0]) // 2
    canvas[oy:oy + im.shape[0], ox:ox + im.shape[1]] = im
    tag = fn[:fn.rfind("_")]
    color = (0, 0, 220) if idx in flagged else (60, 60, 60)
    cv2.putText(canvas, tag, (x + 2, y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.44, color, 1)

out = os.path.join(P, "22_静马_风格排查", "01_静马_20张通览_红=点名需重画.jpg")
os.makedirs(os.path.dirname(out), exist_ok=True)
cv2.imencode('.jpg', canvas, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(out)
print("saved", out, canvas.shape, "files:", len(files))
