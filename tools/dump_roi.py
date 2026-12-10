# -*- coding: utf-8 -*-
import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
p=os.path.join(base,"cut_今镜静马_厚外套旅行包_去背.png")
s=np.asarray(Image.open(p).convert("RGBA")).astype(int)
# 沿若干水平线扫描 x240-300，打印非透明像素
for y in [620,660,700,740,780]:
    row=[]
    for x in range(238,300,3):
        r,g,b,a=s[y,x]
        if a>30: row.append((x,int(r),int(g),int(b),int(a)))
    print("y=",y,row)
