# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
a=np.asarray(Image.open(os.path.join(base,"kisarazu_new.png")).convert("RGB")).astype(int)
R,G,B=a[...,0],a[...,1],a[...,2]; gr,gb=G-R,G-B
def stat(name,mask):
    if mask.sum()==0: print(name,"空"); return
    print(f"{name}: n={mask.sum()} R[{R[mask].min()}-{R[mask].max()}] G[{G[mask].min()}-{G[mask].max()}] B[{B[mask].min()}-{B[mask].max()}] gr[{gr[mask].min()}-{gr[mask].max()}]")
# 纯背景绿幕（左上角一块）
stat("左上背景", (np.indices(gr.shape)[0]<200)&(np.indices(gr.shape)[1]<150)&(gr>10))
# 右下裤腿问题区 x900-1024 y950-1300
yy,xx=np.indices(gr.shape)
pants=(xx>900)&(yy>950)&(yy<1320)
stat("右下裤腿区-偏绿像素", pants&(gr>10))
# 臂下内洞 x300-500 y550-750
hole=(xx>280)&(xx<520)&(yy>540)&(yy<780)
stat("臂下区域-偏绿像素", hole&(gr>10))
