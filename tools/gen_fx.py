# -*- coding: utf-8 -*-
"""生成 L5 胶片颗粒 / L6 红笔改稿 两张 alpha PNG。"""
import random
from PIL import Image, ImageDraw, ImageFilter

W, H = 1280, 720
random.seed(20261002)

# ---------- 1) fx_photo_grain.png：细腻胶片颗粒 ----------
grain = Image.new("RGBA", (W, H), (0, 0, 0, 0))
px = grain.load()
for y in range(H):
    for x in range(W):
        # 随机亮/暗细点，alpha 很低（只在原画面上撒颗粒，不糊）
        a = random.randint(6, 22)
        v = random.randint(0, 255)
        # 偏暖灰白颗粒
        px[x, y] = (v, v, v, a)
grain.save(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game\images\ui\fx_photo_grain.png")
print("grain ok")

# ---------- 2) fx_redline_edit.png：红笔删除线 + 手绘圈 ----------
red = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(red)
# 删除线：斜划两道，粗、略抖
d.line([(180, 560), (1100, 500)], fill=(190, 40, 40, 200), width=4)
d.line([(200, 590), (1080, 530)], fill=(190, 40, 40, 160), width=3)
# 右上角一个手绘圈（圈改一处）
d.ellipse([(900, 120), (1080, 230)], outline=(190, 40, 40, 210), width=4)
# 一条插入箭头
d.line([(700, 300), (760, 250)], fill=(190, 40, 40, 180), width=3)
d.polygon([(760, 250), (748, 268), (772, 266)], fill=(190, 40, 40, 180))
red = red.filter(ImageFilter.GaussianBlur(0.6))  # 让线条像手画，不锐利
red.save(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game\images\ui\fx_redline_edit.png")
print("redline ok")
