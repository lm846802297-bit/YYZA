# -*- coding: utf-8 -*-
"""17张服装差分深色底缩略总览，用于最终复核。"""
import numpy as np
from PIL import Image
import os
BASE=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
SKIP={"_修复新图","_质检放大","_修复前备份"}
items=[]
for root,_,files in os.walk(BASE):
    if any(s in root for s in SKIP): continue
    for f in sorted(files):
        if f.endswith("_去背.png"): items.append(os.path.join(root,f))
items.sort()
cols=5; thumb_w=240; thumb_h=330; pad=8
rows=(len(items)+cols-1)//cols
sheet=Image.new("RGB",(cols*(thumb_w+pad)+pad,rows*(thumb_h+28+pad)+pad),(20,20,24))
from PIL import ImageDraw
dr=ImageDraw.Draw(sheet)
for i,p in enumerate(items):
    im=Image.open(p).convert("RGBA")
    g=np.full((im.height,im.width,3),45,np.uint8)
    bg=Image.fromarray(g,"RGB").convert("RGBA"); bg.alpha_composite(im)
    bg.thumbnail((thumb_w,thumb_h),Image.LANCZOS)
    cx=pad+(i%cols)*(thumb_w+pad); cy=pad+(i//cols)*(thumb_h+28+pad)
    sheet.paste(bg,(cx+(thumb_w-bg.width)//2,cy))
    name=os.path.basename(p).replace("_去背.png","")
    dr.text((cx+2,cy+thumb_h+4),name[:14],fill=(230,230,230))
out=os.path.join(BASE,"_修复新图","_最终总览.jpg")
sheet.save(out,quality=90)
print(out,len(items),"张")
