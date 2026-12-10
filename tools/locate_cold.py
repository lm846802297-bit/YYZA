# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
s=np.asarray(Image.open(os.path.join(base,"cut_今镜静马_厚外套旅行包_去背.png")).convert("RGBA")).astype(int)
h,w=s.shape[:2]; yy,xx=np.mgrid[0:h,0:w]
R,G,B,A=[s[...,i] for i in range(4)]
cold=(A>40)&(B>R+6)&(G>R+3)
ys,xs=np.where(cold)
print("冷色像素数",cold.sum())
if len(xs):
    print("x范围",xs.min(),xs.max(),"y范围",ys.min(),ys.max())
    # 聚类大致位置：按x分桶
    for x0 in range(0,w,80):
        m=(xs>=x0)&(xs<x0+80)
        if m.sum(): print(f"  x{x0}-{x0+80}: {m.sum()} 个, y {ys[m].min()}-{ys[m].max()}")
    k=cold
    print("样例:",np.dstack([R[k],G[k],B[k],A[k]]).reshape(-1,4)[:8].tolist())
