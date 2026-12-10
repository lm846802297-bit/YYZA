# -*- coding: utf-8 -*-
from PIL import Image
import os
BASE = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
p = os.path.join(BASE, r"木更津悠也\木更津悠也_大衣_去背.png")
im = Image.open(p).convert("RGBA")
# 棋盘格合成，直观看白晕
w,h = im.size
bg = Image.new("RGBA",(w,h))
bp = bg.load()
step=16
for y in range(h):
    for x in range(w):
        c = 180 if ((x//step+y//step)%2==0) else 235
        bp[x,y]=(c,c,c,255)
bg.alpha_composite(im)
out1=os.path.join(BASE,r"_质检放大\zoom_kisarazu_checker.png")
bg.save(out1)
# 红标
mark=im.copy(); mp=mark.load()
for y in range(h):
    for x in range(w):
        r,g,b,a=mp[x,y]
        if 0<a<250 and r>230 and g>230 and b>230:
            mp[x,y]=(255,0,0,255)
out2=os.path.join(BASE,r"_质检放大\zoom_kisarazu_mark.png")
mark.save(out2)
print(out1); print(out2)
