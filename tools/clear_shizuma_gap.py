# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
p=os.path.join(base,"cut_今镜静马_厚外套旅行包_去背.png")
s=np.asarray(Image.open(p).convert("RGBA")).astype(int)
h,w=s.shape[:2]; yy,xx=np.mgrid[0:h,0:w]
R,G,B,A=[s[...,i] for i in range(4)]
# 窄三角缝隙ROI，青蓝缝隙特征：G、B明显>R 且中等明度；暖色皮革/暗色大衣不满足
roi=(xx>=246)&(xx<=296)&(yy>=570)&(yy<=788)
gap=roi&(A>0)&(G>R+14)&(B>R+14)&(G>=66)&(B>=60)
s[...,3]=np.where(gap,0,A)
print("清除缝隙像素:",gap.sum())
Image.fromarray(s.astype(np.uint8),"RGBA").save(p)
# 复核放大
cut=Image.open(p).convert("RGBA")
gg=np.full((cut.height,cut.width,3),70,np.uint8)
bg=Image.fromarray(gg,"RGB").convert("RGBA"); bg.alpha_composite(cut)
bg.crop((230,580,340,860)).resize((440,1120),Image.NEAREST).save(os.path.join(base,"z_gap_after.png"))
print("done")
