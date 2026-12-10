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
zone=(xx>=120)&(xx<=240)&(yy>=500)&(yy<=760)&(s[...,3]>0)
z=s[zone]
print("zone内不透明像素",z.shape[0])
if z.shape[0]:
    for ch,nm in zip(range(4),"RGBA"):
        print(nm,"min/med/max",z[:,ch].min(),int(np.median(z[:,ch])),z[:,ch].max())
    # 找最“冷”的像素
    R,G,B,A=z[:,0],z[:,1],z[:,2],z[:,3]
    coldness=np.maximum(G-R,B-R)
    idx=np.argsort(-coldness)[:12]
    for i in idx: print("样例 RGBA=",z[i].tolist()," G-R=",G[i]-R[i]," B-R=",B[i]-R[i])
