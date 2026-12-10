# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
# 木更津原图右下裤腿：暗色裤子 vs 亮绿幕
ko=np.asarray(Image.open(os.path.join(base,"kisarazu_new.png")).convert("RGB")).astype(int)
h,w=ko.shape[:2]
yy,xx=np.mgrid[0:h,0:w]
roi=(xx>=820)&(yy>=880)
mx=ko.max(2)
print("木更津右下ROI: 暗色(max<120)像素数",(roi&(mx<120)).sum()," 亮色(max>=120)",(roi&(mx>=120)).sum())
# 静马当前cut缝隙区颜色
sc_img=Image.open(os.path.join(base,"cut_今镜静马_厚外套旅行包_去背.png")).convert("RGBA")
sc=np.asarray(sc_img).astype(int); h2,w2=sc.shape[:2]
yy2,xx2=np.mgrid[0:h2,0:w2]
roi2=(xx2>=95)&(xx2<=205)&(yy2>=430)&(yy2<=600)
sub=sc[roi2]
op=sub[sub[...,3]>200]
print("静马缝隙不透明像素数",op.shape[0])
if op.shape[0]:
    print("  R",np.percentile(op[:,0],[5,50,95]),"G",np.percentile(op[:,1],[5,50,95]),"B",np.percentile(op[:,2],[5,50,95]))
