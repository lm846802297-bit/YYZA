# -*- coding: utf-8 -*-
"""畝傍/多侍摩军装 全图去品红补清（暖色服装，品红判据不误伤肤色/金饰）。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
BASE=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
JOBS=[(r"今镜多侍摩","今镜多侍摩_军装_去背.png"),(r"今镜畝傍","今镜畝傍_白衬衣开衫_去背.png")]
for sub,f in JOBS:
    p=os.path.join(BASE,sub,f)
    a=np.asarray(Image.open(p).convert("RGBA")).astype(int)
    R,G,B,Al=[a[...,i].copy() for i in range(4)]
    mag=(Al>0)&(G<B-3)&(R>G+12)
    outer=mag&(Al<150); Al[outer]=0
    fix=mag&(Al>=150)
    med=np.median(np.dstack([R,G,B]),axis=2).astype(int)
    R[fix]=med[fix];G[fix]=med[fix];B[fix]=med[fix]
    Image.fromarray(np.dstack([R,G,B,Al]).astype(np.uint8),"RGBA").save(p)
    print(f,"补清灰度化",fix.sum(),"删除",outer.sum())
