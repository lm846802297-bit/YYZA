# -*- coding: utf-8 -*-
"""静马 02 样张收尾 + 对照（原图｜重画｜静马05基准｜雾绘01风格参考）。"""
import os
import cv2, numpy as np

P = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
JING = os.path.join(P, "17_立绘_去水印版", "今镜静马")
WU   = os.path.join(P, "17_立绘_去水印版", "今镜雾绘")
RAWDIR = os.path.join(P, "21_重画结果", "今镜静马")
DST  = os.path.join(P, "21_重画结果_去水印", "今镜静马")
MAXEDGE = 1400
WM_ROI = (0.85, 0.93, 1.00, 1.00)

def rd(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
def save_jpg(p, im, q=90): cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tofile(p)

def clean_resize(img):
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
    return out

def bar(txt, w):
    b = np.full((46, w, 3), (20, 20, 24), np.uint8)
    cv2.putText(b, txt, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (238, 238, 238), 2)
    return b

raw = os.path.join(RAWDIR, "Unify_the_art_style_of_this_im_2026-09-10T14-25-36.png")
new = clean_resize(rd(raw))
os.makedirs(DST, exist_ok=True)
save_jpg(os.path.join(DST, "今镜静马_02_门口瞪视侦探.jpg"), new)

items = [("原图02", os.path.join(JING, "今镜静马_02_门口瞪视侦探.jpg")),
         ("重画(本次)", None),
         ("基准 静马05", os.path.join(JING, "今镜静马_05_窗边吸烟.jpg")),
         ("参考 雾绘01", os.path.join(WU, "今镜雾绘_01_白裙捧书.jpg"))]
H = 900
cols = []
for lb, p in items:
    im = new if p is None else rd(p)
    h, w = im.shape[:2]
    s = H/h
    im = cv2.resize(im, (int(round(w*s)), H), interpolation=cv2.INTER_AREA)
    cols.append(np.vstack([bar(lb, im.shape[1]), im]))
W = sum(c.shape[1] for c in cols) + 14*(len(cols)-1)
canvas = np.full((H+46, W, 3), 245, np.uint8)
x = 0
for c in cols:
    canvas[:, x:x+c.shape[1]] = c; x += c.shape[1]+14
out = os.path.join(DST, "_对照_静马02_原vs重画vs基准vs雾绘.jpg")
save_jpg(out, canvas, 90)
print("saved", out, canvas.shape)
