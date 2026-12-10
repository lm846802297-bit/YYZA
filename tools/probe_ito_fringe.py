# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
p=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复前备份\今镜伊都_青色睡袍_去背.png"
im=Image.open(p).convert("RGBA"); a=np.asarray(im).astype(int)
h,w=a.shape[:2]
R,G,B,A=[a[...,i] for i in range(4)]
# 品红边：R、B 明显高于 G
mag=(A>0)&(R>G+25)&(B>G+15)
print("品红样像素数",mag.sum(),"占比%",mag.mean()*100)
ys,xs=np.where(mag)
if len(xs):
    print("x",xs.min(),xs.max(),"y",ys.min(),ys.max())
    vals=np.dstack([R[mag],G[mag],B[mag],A[mag]]).reshape(-1,4)
    for q in [0,25,50,75,100]:
        print("P%d"%q,np.percentile(vals,q,axis=0).astype(int))
# 放大头顶
g=np.full((h,w,3),240,np.uint8); bg=Image.fromarray(g,"RGB").convert("RGBA"); bg.alpha_composite(im)
bg.crop((300,0,820,320)).resize((1040,640),Image.NEAREST).save(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图\z_ito_fringe_before.png")
print("ok")
