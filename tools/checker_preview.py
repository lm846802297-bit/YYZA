# -*- coding: utf-8 -*-
"""把RGBA合成到棋盘格+深色两种底，拼接成质检对照图。"""
import numpy as np
from PIL import Image
import os

base = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
names = [
 "cut_今镜多侍摩_病榻服_去背.png",
 "cut_今镜有马_正装_去背.png",
 "cut_木更津悠也_大衣_去背.png",
 "cut_香月实朝_披长袍_去背.png",
 "cut_今镜静马_厚外套旅行包_去背.png",
]
def bg(w,h,kind):
    yy,xx=np.mgrid[0:h,0:w]
    if kind=="checker":
        m=((xx//20+yy//20)%2==0)
        arr=np.where(m[...,None],170,230).repeat(3,axis=2).astype(np.uint8)
    else:
        arr=np.full((h,w,3),30,np.uint8)
    return Image.fromarray(arr,"RGB").convert("RGBA")

for n in names:
    im=Image.open(os.path.join(base,n)).convert("RGBA")
    w,h=im.size
    c=bg(w,h,"checker"); c.alpha_composite(im)
    d=bg(w,h,"dark"); d.alpha_composite(im)
    combo=Image.new("RGB",(w*2+10,h),(255,0,255))
    combo.paste(c,(0,0)); combo.paste(d,(w+10,0))
    combo=combo.resize((w, h//2))
    out=os.path.join(base,"prev_"+n.replace(".png",".jpg"))
    combo.convert("RGB").save(out,quality=88)
    print(out)
