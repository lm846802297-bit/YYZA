# -*- coding: utf-8 -*-
"""03 v3 收尾：备份 v2 -> 去水印+缩 1400/q90 -> 覆盖正式名。"""
import os, shutil
import cv2, numpy as np

PROJ = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
DST  = os.path.join(PROJ, "21_重画结果_去水印", "麦卡托鲇")
RAW  = os.path.join(PROJ, "21_重画结果", "麦卡托鲇",
                    "Blend_edit__CHARACTER_and_FACI_2026-09-10T14-03-27.png")
NAME = "麦卡托鲇_03_沙龙壁炉讥诮.jpg"
MAXEDGE = 1400
WM_ROI = (0.85, 0.93, 1.00, 1.00)

def imread_u(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
def save_jpg(p, im, q=90): cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tofile(p)

img = imread_u(RAW)
h, w = img.shape[:2]
y0, y1, x0, x1 = int(h*WM_ROI[1]), h, int(w*WM_ROI[0]), w
mask = np.zeros((h, w), np.uint8); mask[y0:y1, x0:x1] = 1
out = cv2.inpaint(img, mask, 7, cv2.INPAINT_TELEA)
pad = int(min(h, w)*0.03)
yy0, xx0 = max(0, y0-pad), max(0, x0-pad)
out[yy0:y1, xx0:x1] = cv2.bilateralFilter(out[yy0:y1, xx0:x1], 5, 25, 25)
h2, w2 = out.shape[:2]
s = MAXEDGE/max(h2, w2)
if s < 1:
    out = cv2.resize(out, (int(round(w2*s)), int(round(h2*s))), interpolation=cv2.INTER_AREA)

cur = os.path.join(DST, NAME)
bak = os.path.join(DST, NAME[:-4] + "_v2.jpg")
if os.path.exists(cur) and not os.path.exists(bak):
    shutil.copy(cur, bak)
save_jpg(cur, out)
print("03 v3 -> %dx%d ; v2 backed up:" % (out.shape[1], out.shape[0]), os.path.exists(bak))
