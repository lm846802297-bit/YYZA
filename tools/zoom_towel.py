# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
p=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\今镜静马\今镜静马_浴室浴巾_去背.png"
im=Image.open(p).convert("RGBA")
print("size",im.size)
g=np.full((im.height,im.width,3),45,np.uint8)
bg=Image.fromarray(g,"RGB").convert("RGBA"); bg.alpha_composite(im)
# 左腰区域
c=bg.crop((40,700,420,1150)); c=c.resize((int(c.width*1.8),int(c.height*1.8)))
c.save(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图\z_towel.png")
# alpha检查该区域
a=np.asarray(im).astype(int)
sub=a[700:1150,40:420,3]
print("该区域 alpha=0占比%",(sub==0).mean()*100," alpha<250占比%",(sub<250).mean()*100)
