# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
dst=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图\cut_今镜伊都_青色睡袍_去背.png"
a=np.asarray(Image.open(dst).convert("RGBA")).astype(int)
R,G,B,A=[a[...,i] for i in range(4)]
mag=(A>0)&(R>G+25)&(B>G+15)
print("after 强品红残留:",mag.sum())
pink=(A>0)&(R>G+18)&(R>B+8)
print("after 偏红粉残留:",pink.sum())
if mag.sum():
    v=np.dstack([R,G,B,A])[mag]
    print("样例:",v[:10].tolist())
    print("A分布:",np.bincount(A[mag].clip(0,255))[::32])
