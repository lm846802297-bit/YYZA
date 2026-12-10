# -*- coding: utf-8 -*-
"""锁定式对照：人工指定裁切框，避免自动定位漂移。用于 03/04/17 性质裁定。"""
import os
import numpy as np
import cv2

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
SRC = os.path.join(ROOT, "17_立绘_去水印版", "麦卡托鲇")
OUT = os.path.join(ROOT, "19_全角色画风排查")


def imread(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite(p, img, q=93):
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), q])
    if ok:
        buf.tofile(p)


def head_tile(p, size=300, ry0=0.03, ry1=0.40, rx0=0.17, rx1=0.83):
    img = imread(p)
    h, w = img.shape[:2]
    sub = img[int(h * ry0):int(h * ry1), int(w * rx0):int(w * rx1)]
    return cv2.resize(sub, (size, size), interpolation=cv2.INTER_AREA)


def strip(items, size, outfile, cols=None, title=""):
    n = len(items)
    cols = cols or n
    rows = int(np.ceil(n / cols))
    pad = 6
    W = cols * (size + pad) + pad
    H = 40 + rows * (size + pad + 24) + pad
    cvv = np.full((H, W, 3), 22, np.uint8)
    if title:
        cv2.putText(cvv, title, (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (238, 228, 202), 1, cv2.LINE_AA)
    for i, (lab, p, y0, y1) in enumerate(items):
        r, c = divmod(i, cols)
        t = head_tile(p, size, y0, y1)
        x = pad + c * (size + pad)
        y = 40 + r * (size + pad + 24)
        cv2.putText(cvv, lab, (x + 6, y + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                   (255, 255, 255), 1, cv2.LINE_AA)
        cvv[y + 24:y + 24 + size, x:x + size] = t
    imwrite(outfile, cvv)
    print("->", outfile)


def P(n):
    return os.path.join(SRC, "麦卡托鲇_%s_%s.jpg" % (n, SCENES[n]))


SCENES = {}
for f in os.listdir(SRC):
    if f.endswith(".jpg"):
        SCENES[f.split("_")[1]] = f[len(f.split("_")[0]) + 1 + 2 + 1:-4]

# 组1：A 组新增嫌疑（03/04/17）+ 基准 01
strip([
    ("01 BASELINE", P("01"), .03, .40),
    ("03 ?", P("03"), .03, .40),
    ("04 ?", P("04"), .03, .62),
    ("17 ?", P("17"), .03, .55),
], 330, os.path.join(OUT, "_裁定_03_04_17_vs_01.jpg"), cols=4,
    title="Mcator: 03 / 04 / 17 vs BASELINE 01")

# 组2：B 组（06/08/10/19/20）+ 基准 01
strip([
    ("01 BASE", P("01"), .03, .40),
    ("06", P("06"), .03, .55),
    ("08", P("08"), .03, .42),
    ("10", P("10"), .03, .45),
    ("19", P("19"), .03, .45),
    ("20", P("20"), .03, .42),
], 300, os.path.join(OUT, "_裁定_B组_vs_01.jpg"), cols=6,
    title="Mcator: B-group vs BASELINE 01")
