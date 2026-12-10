# -*- coding: utf-8 -*-
"""03/08 全身演进对照：原图 | v1 | v2 | (v3) | 基准01。"""
import os
import cv2, numpy as np

PROJ = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
DST  = os.path.join(PROJ, "21_重画结果_去水印", "麦卡托鲇")
ORIG = os.path.join(PROJ, "17_立绘_去水印版", "麦卡托鲇")
REF  = os.path.join(ORIG, "麦卡托鲇_01_玄关扶帽檐.jpg")

def imread_u(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
def bar(txt, w):
    b = np.full((46, w, 3), (20, 20, 24), np.uint8)
    cv2.putText(b, txt, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.82, (238, 238, 238), 2)
    return b

def stack(cols, H=860, gap=14):
    out = []
    for lb, p in cols:
        im = imread_u(p)
        if im is None:
            print("MISS", lb); continue
        h, w = im.shape[:2]
        s = H / h
        im = cv2.resize(im, (int(round(w * s)), H), interpolation=cv2.INTER_AREA)
        out.append(np.vstack([bar(lb, im.shape[1]), im]))
    W = sum(c.shape[1] for c in out) + gap * (len(out) - 1)
    canvas = np.full((H + 46, W, 3), 255, np.uint8)
    x = 0
    for c in out:
        canvas[:, x:x + c.shape[1]] = c
        x += c.shape[1] + gap
    return canvas

JOBS = {
 "03": [("原图", os.path.join(ORIG, "麦卡托鲇_03_沙龙壁炉讥诮.jpg")),
        ("v1", os.path.join(DST, "麦卡托鲇_03_沙龙壁炉讥诮_v1.jpg")),
        ("v2", os.path.join(DST, "麦卡托鲇_03_沙龙壁炉讥诮_v2.jpg")),
        ("v3(本次)", os.path.join(DST, "麦卡托鲇_03_沙龙壁炉讥诮.jpg")),
        ("基准01", REF)],
 "08": [("原图", os.path.join(ORIG, "麦卡托鲇_08_礼拜堂长椅.jpg")),
        ("v1", os.path.join(DST, "麦卡托鲇_08_礼拜堂长椅_v1.jpg")),
        ("v2(本次)", os.path.join(DST, "麦卡托鲇_08_礼拜堂长椅.jpg")),
        ("基准01", REF)],
}

for k, cols in JOBS.items():
    m = stack(cols)
    out = os.path.join(DST, "_对照_0308_%s_演进.jpg" % k)
    cv2.imencode('.jpg', m, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tofile(out)
    print("saved", out, m.shape)
