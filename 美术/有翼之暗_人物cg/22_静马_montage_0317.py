# -*- coding: utf-8 -*-
import cv2, numpy as np

BASE = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
ORI = f"{BASE}/17_立绘_去水印版/今镜静马"
FIN = f"{BASE}/21_重画结果_去水印/今镜静马"

def load(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)

W, H_IMG, BAR = 380, 560, 50
def prep(im, lab):
    im = cv2.resize(im, (W, H_IMG), interpolation=cv2.INTER_AREA)
    bar = np.full((BAR, W, 3), 245, np.uint8)
    cv2.putText(bar, lab, (8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (20,20,20), 1, cv2.LINE_AA)
    return np.vstack([im, bar])

bench = load(f"{ORI}/今镜静马_05_窗边吸烟.jpg")

cells = [
    prep(load(f"{ORI}/今镜静马_03_楼梯扶手旁冷笑.jpg"), "03 原图 (赛璐璐走偏)"),
    prep(load(f"{FIN}/今镜静马_03_楼梯扶手旁冷笑.jpg"), "03 v4 (混合手法)"),
    prep(bench, "基准05 (目标风格)"),
    prep(load(f"{ORI}/今镜静马_17_雪地独行.jpg"), "17 原图 (冷灰皮草走偏)"),
    prep(load(f"{FIN}/今镜静马_17_雪地独行.jpg"), "17 v4 (混合手法)"),
    prep(bench, "基准05 (目标风格)"),
]
row1 = np.hstack(cells[0:3])
row2 = np.hstack(cells[3:6])
grid = np.vstack([row1, row2])

out = f"{BASE}/22_静马_风格排查/03_静马0317_v4验证对照.jpg"
cv2.imencode(".jpg", grid, [int(cv2.IMWRITE_JPEG_QUALITY), 90])[1].tofile(out)
print("saved", out, grid.shape)
