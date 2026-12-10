# -*- coding: utf-8 -*-
"""裁剪问题区域放大，棋盘格底便于看透明。"""
from PIL import Image
import os

BASE = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
OUT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_质检放大"
os.makedirs(OUT, exist_ok=True)

CHECKER = True
def checker_bg(w, h, step=16):
    bg = Image.new("RGBA", (w, h))
    px = bg.load()
    for y in range(h):
        for x in range(w):
            c = 200 if ((x//step + y//step) % 2 == 0) else 255
            px[x, y] = (c, c, c, 255)
    return bg

def crop(name, rel, box, scale=2):
    p = os.path.join(BASE, rel)
    im = Image.open(p).convert("RGBA")
    c = im.crop(box)
    if CHECKER:
        bg = checker_bg(c.width, c.height)
        bg.alpha_composite(c)
        c = bg
    c = c.resize((c.width*scale, c.height*scale), Image.NEAREST)
    out = os.path.join(OUT, name)
    c.save(out)
    print("saved", out, c.size)

# 多侍摩头顶（白发疑似白斑）：图 1024x1408，头顶约在上方中央
crop("zoom_tashima_head.png", r"今镜多侍摩\今镜多侍摩_病榻服_去背.png", (300, 0, 724, 360), 2)
# 夕颜右侧头发缺口
crop("zoom_yugao_rhair.png", r"今镜夕颜\今镜夕颜_卧床憔悴服_去背.png", (640, 300, 1024, 1000), 2)
# 有马头顶/右肩外残留
crop("zoom_arima_head.png", r"今镜有马\今镜有马_正装_去背.png", (480, 0, 1024, 520), 2)
# 伊都头顶紫红边
crop("zoom_ito_head.png", r"今镜伊都\今镜伊都_青色睡袍_去背.png", (300, 0, 820, 320), 2)
