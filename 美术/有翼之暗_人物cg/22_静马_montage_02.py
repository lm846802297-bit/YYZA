# -*- coding: utf-8 -*-
import cv2, numpy as np

BASE = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"

# (path, label)  -- label 用作白底编号条
cells = [
    (f"{BASE}/17_立绘_去水印版/今镜静马/今镜静马_02_门口瞪视侦探.jpg",
     "1 原图02 (赛璐璐平涂, 走偏)"),
    (f"{BASE}/21_重画结果_去水印/今镜静马/今镜静马_02_门口瞪视侦探.jpg",
     "2 v1 尝试1: img1=02,img2=05,fid=medium (保构图/弱风格)"),
    (f"{BASE}/21_重画结果/今镜静马/Restyle_this_image_while_prese_2026-09-10T14-27-45.png",
     "3 v3 尝试3: img1=02,img2=05,fid=low (保构图/换渲染)"),
    (f"{BASE}/21_重画结果/今镜静马/Restyle_this_character_illustr_2026-09-10T14-30-55.png",
     "4 v4 尝试4: img1=02,img2=雾绘01,fid=low+强文本 (混合)"),
    (f"{BASE}/21_重画结果/今镜静马/The_same_young_man_as_the_refe_2026-09-10T14-26-52.png",
     "5 v2 尝试2: img1=img2=05 自融合 (强风格/构图被带跑)"),
    (f"{BASE}/17_立绘_去水印版/今镜静马/今镜静马_05_窗边吸烟.jpg",
     "6 基准05 (半写实冷调, 目标风格)"),
]

def load(p):
    a = np.fromfile(p, dtype=np.uint8)
    b = cv2.imdecode(a, cv2.IMREAD_COLOR)
    if b is None:
        raise RuntimeError(f"decode fail: {p}")
    return b

W = 380
H_IMG = 560
loaded = [(load(p), lab) for p, lab in cells]
resized = [(cv2.resize(im, (W, H_IMG), interpolation=cv2.INTER_AREA), lab) for im, lab in loaded]

# caption bar
bar_h = 54
def make_bar(label):
    bar = np.full((bar_h, W, 3), 245, np.uint8)
    # wrap text into up to 2 lines by simple split
    words = label.split(" ")
    lines = []
    cur = ""
    for wd in words:
        if len(cur) + len(wd) + 1 <= 52:
            cur = (cur + " " + wd).strip()
        else:
            lines.append(cur); cur = wd
    if cur: lines.append(cur)
    lines = lines[:2]
    y = 22
    for ln in lines:
        cv2.putText(bar, ln, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (20,20,20), 1, cv2.LINE_AA)
        y += 24
    return bar

cols = []
for im, lab in resized:
    cell = np.vstack([im, make_bar(lab)])
    cols.append(cell)

# 2 rows x 3 cols
row1 = np.hstack(cols[0:3])
row2 = np.hstack(cols[3:6])
grid = np.vstack([row1, row2])

out = f"{BASE}/22_静马_风格排查/02_静马风格统一_4方案对照.jpg"
cv2.imencode(".jpg", grid, [int(cv2.IMWRITE_JPEG_QUALITY), 90])[1].tofile(out)
print("saved:", out, "shape:", grid.shape)
