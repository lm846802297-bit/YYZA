# -*- coding: utf-8 -*-
"""通用轮廓去品红边：仅在alpha边缘4px环带内，把品红/紫边灰度化，外层半透明鲜艳毛刺删除。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
BASE=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
JOBS=[(r"今镜多侍摩","今镜多侍摩_军装_去背.png"),
      (r"今镜畝傍","今镜畝傍_白衬衣开衫_去背.png"),
      (r"久保日纱","久保日纱_安娜斯塔西亚公主服_去背.png")]

def edge_ring(A,width=4):
    solid=A>0; tr=A==0; d=tr.copy()
    for _ in range(width):
        n=d.copy()
        n[1:,:]|=d[:-1,:]; n[:-1,:]|=d[1:,:]
        n[:,1:]|=d[:,:-1]; n[:,:-1]|=d[:,1:]
        d=n
    return solid&d

for sub,f in JOBS:
    p=os.path.join(BASE,sub,f)
    a=np.asarray(Image.open(p).convert("RGBA")).astype(int)
    R,G,B,Al=[a[...,i].copy() for i in range(4)]
    ring=edge_ring(Al,4)
    mag=ring&(G<B-4)&(R>G+14)
    outer=mag&(Al<150); Al[outer]=0
    fix=mag&(Al>=150)
    med=np.median(np.dstack([R,G,B]),axis=2).astype(int)
    R[fix]=med[fix];G[fix]=med[fix];B[fix]=med[fix]
    Image.fromarray(np.dstack([R,G,B,Al]).astype(np.uint8),"RGBA").save(p)
    print(f,"灰度化",fix.sum(),"删除",outer.sum())
print("done")
