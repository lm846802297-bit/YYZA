# -*- coding: utf-8 -*-
"""用边缘flood得到前景，统计前景内部偏绿像素(裤子/毛发绿反光)的gr/gb上界，
并统计内部绿洞(被前景包围、未连边缘)的gr/gb下界，求可分阈值。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
from collections import deque
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"

def flood(mask):
    h,w=mask.shape; seen=np.zeros((h,w),bool); dq=deque()
    for x in range(w):
        for y in (0,h-1):
            if mask[y,x]: seen[y,x]=1; dq.append((y,x))
    for y in range(h):
        for x in (0,w-1):
            if mask[y,x]: seen[y,x]=1; dq.append((y,x))
    while dq:
        y,x=dq.popleft()
        for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
            ny,nx=y+dy,x+dx
            if 0<=ny<h and 0<=nx<w and mask[ny,nx] and not seen[ny,nx]:
                seen[ny,nx]=1; dq.append((ny,nx))
    return seen

for f in ["kisarazu_new.png","shizuma_new.png","arima_new.png"]:
    a=np.asarray(Image.open(os.path.join(base,f)).convert("RGB")).astype(int)
    R,G,B=a[...,0],a[...,1],a[...,2]; gr,gb=G-R,G-B
    lo=(gr>14)&(gb>4)
    edge_bg=flood(lo)          # 连边缘的背景
    fg=~edge_bg
    greenish=(gr>8)&(gb>2)
    fg_green=fg&greenish       # 前景里偏绿=反光/溢色，不该删
    # 内部绿洞：偏绿但未连边缘（被前景包围）
    inner=greenish&edge_bg
    hole=(~flood(greenish))&greenish
    def pct(m,q):
        if m.sum()==0: return None
        return np.percentile(gr[m],q), np.percentile(gb[m],q)
    print("\n",f)
    print("  前景绿反光 n=%d  gr P50/P95=%s  gb P95=%s"%(fg_green.sum(),pct(fg_green,50),pct(fg_green,95)))
    print("  内部绿洞   n=%d  gr P5/P50=%s  gb P5=%s"%(hole.sum(),pct(hole,5),pct(hole,5)))
