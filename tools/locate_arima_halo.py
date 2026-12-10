# -*- coding: utf-8 -*-
"""定位有马正装半透明亮边像素的空间分布，输出九宫格分区计数 + 生成标记图。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image
import os

BASE = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
p = os.path.join(BASE, r"今镜有马\今镜有马_正装_去背.png")
im = Image.open(p).convert("RGBA")
w, h = im.size
px = im.load()

# 3x3 分区计数
grid = [[0]*3 for _ in range(3)]
mark = im.copy()
mp = mark.load()
for y in range(h):
    for x in range(w):
        r, g, b, a = mp[x, y]
        if 0 < a < 250 and r > 230 and g > 230 and b > 230:
            gy = min(2, y*3//h); gx = min(2, x*3//w)
            grid[gy][gx] += 1
            mp[x, y] = (255, 0, 0, 255)  # 红色标记
print("半透明亮边 3x3 分区（上→下，左→右）:")
for row in grid:
    print("  ", row)

# 额外：全透明区域里是否混入近白不透明块（残留白底）
white_in_bg = 0
for y in range(0, h, 1):
    for x in range(0, w, 1):
        r,g,b,a = px[x,y]
        if a>=250 and r>243 and g>243 and b>243:
            white_in_bg += 1
print("不透明近白像素总数:", white_in_bg)

out = os.path.join(BASE, r"_质检放大\zoom_arima_halo_mark.png")
mark.save(out)
print("标记图:", out)
