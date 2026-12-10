# -*- coding: utf-8 -*-
"""03/08 面部特写对照：裁头部区放大，v1 / v2 / 基准01 三列。"""
import os
import cv2, numpy as np

PROJ = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
DST  = os.path.join(PROJ, "21_重画结果_去水印", "麦卡托鲇")
REF  = os.path.join(PROJ, "17_立绘_去水印版", "麦卡托鲇", "麦卡托鲇_01_玄关扶帽檐.jpg")

def imread_u(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)

def head_crop(img, box):
    h, w = img.shape[:2]
    x0, y0, x1, y1 = [int(v * (w if i % 2 == 0 else h)) for i, v in enumerate(box)]
    c = img[y0:y1, x0:x1]
    return cv2.resize(c, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)

# 头部区域比例 (x0,y0,x1,y1)
BOX = {"03": (0.28, 0.01, 0.80, 0.34), "08": (0.28, 0.06, 0.78, 0.40)}

ref = imread_u(REF)
def bar(txt, w):
    b = np.full((46, w, 3), (20, 20, 24), np.uint8)
    cv2.putText(b, txt, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (235, 235, 235), 2)
    return b

ORIG = {"03": os.path.join(PROJ, "17_立绘_去水印版", "麦卡托鲇", "麦卡托鲇_03_沙龙壁炉讥诮.jpg"),
        "08": os.path.join(PROJ, "17_立绘_去水印版", "麦卡托鲇", "麦卡托鲇_08_礼拜堂长椅.jpg")}

CANDS = {
    "03": [("原图", ORIG["03"]),
           ("v1", os.path.join(DST, "麦卡托鲇_03_沙龙壁炉讥诮_v1.jpg")),
           ("v2", os.path.join(DST, "麦卡托鲇_03_沙龙壁炉讥诮_v2.jpg")),
           ("v3(本次)", os.path.join(DST, "麦卡托鲇_03_沙龙壁炉讥诮.jpg"))],
    "08": [("原图", ORIG["08"]),
           ("v1", os.path.join(DST, "麦卡托鲇_08_礼拜堂长椅_v1.jpg")),
           ("v2(本次)", os.path.join(DST, "麦卡托鲇_08_礼拜堂长椅.jpg"))],
}

for k, box in BOX.items():
    cols = []
    for lb, p in CANDS[k]:
        im = imread_u(p)
        if im is None:
            print("MISS", lb, p); continue
        cols.append((lb, head_crop(im, box)))
    cf = head_crop(ref, box)
    cols.append(("基准01", cf))
    H = min(c.shape[0] for _, c in cols)
    def fit(c):
        s = H / c.shape[0]
        return cv2.resize(c, (int(c.shape[1] * s), H))
    cols = [(lb, fit(c)) for lb, c in cols]
    cols = [(lb, np.vstack([bar(lb, c.shape[1]), c])) for lb, c in cols]
    W = sum(c.shape[1] for _, c in cols) + 14 * (len(cols) - 1)
    canvas = np.full((H + 46, W, 3), 255, np.uint8)
    x = 0
    for _, c in cols:
        canvas[:, x:x + c.shape[1]] = c
        x += c.shape[1] + 14
    out = os.path.join(DST, "_面部特写_%s_v1v2ref.jpg" % k)
    cv2.imencode('.jpg', canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(out)
    print("saved", out)
