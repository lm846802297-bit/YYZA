# -*- coding: utf-8 -*-
"""绿幕抠图 v3：边缘flood + 形态学填洞(删被前景包围的内部背景空隙) + 软alpha + despill。"""
import numpy as np
from PIL import Image
import os
from collections import deque

def flood_from_edge(mask):
    h,w=mask.shape; seen=np.zeros((h,w),bool); dq=deque()
    for x in range(w):
        for y in (0,h-1):
            if mask[y,x] and not seen[y,x]: seen[y,x]=1; dq.append((y,x))
    for y in range(h):
        for x in (0,w-1):
            if mask[y,x] and not seen[y,x]: seen[y,x]=1; dq.append((y,x))
    while dq:
        y,x=dq.popleft()
        for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
            ny,nx=y+dy,x+dx
            if 0<=ny<h and 0<=nx<w and mask[ny,nx] and not seen[ny,nx]:
                seen[ny,nx]=1; dq.append((ny,nx))
    return seen

def fill_holes(fg):
    """fg=False 的区域里，不与边缘连通的部分=被前景包围的洞 -> 返回应额外删除的洞mask。"""
    outside = flood_from_edge(~fg)   # 背景中连边缘的部分
    holes = (~fg) & (~outside)       # 剩下的背景=内部洞
    return holes

def cutout(src,dst):
    im=Image.open(src).convert("RGB")
    a=np.asarray(im).astype(np.int16); h,w,_=a.shape
    R,G,B=a[...,0],a[...,1],a[...,2]
    gr,gb=G-R,G-B
    green=(gr>18)&(gb>6)
    ext_bg=flood_from_edge(green)     # 外部绿幕
    fg=~ext_bg
    holes=fill_holes(fg)              # 内部背景洞
    bg=ext_bg|holes
    # 软 alpha：背景外扩2圈按绿色强度过渡
    alpha=np.full((h,w),255,np.uint8)
    strength=np.clip(((gr-18)+(gb-6))/2.0,0,26)
    dil=bg.copy()
    for _ in range(2):
        b=dil.copy()
        b[1:,:]|=dil[:-1,:]; b[:-1,:]|=dil[1:,:]
        b[:,1:]|=dil[:,:-1]; b[:,:-1]|=dil[:,1:]
        dil=b
    edge=dil&~bg
    sa=(255*(1-strength/26)).clip(0,255).astype(np.uint8)
    alpha[bg]=0
    alpha[edge]=np.minimum(alpha[edge],sa[edge])
    alpha[edge&(strength>=26)]=0
    # despill 压绿溢
    out=a.copy(); rbmax=np.maximum(out[...,0],out[...,2])
    out[...,1]=np.where(gr>8,np.minimum(out[...,1],rbmax+3),out[...,1])
    rgba=np.dstack([out.astype(np.uint8),alpha])
    Image.fromarray(rgba,"RGBA").save(dst)
    print(f"{os.path.basename(src)}: 外背景{ext_bg.mean()*100:.1f}% 内洞{holes.sum()}px 软边{edge.sum()} -> {os.path.basename(dst)}")

jobs=[
 ("tashima_new.png","cut_今镜多侍摩_病榻服_去背.png"),
 ("arima_new.png","cut_今镜有马_正装_去背.png"),
 ("kisarazu_new.png","cut_木更津悠也_大衣_去背.png"),
 ("kozuki_new.png","cut_香月实朝_披长袍_去背.png"),
 ("shizuma_new.png","cut_今镜静马_厚外套旅行包_去背.png"),
]
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
for s,d in jobs:
    cutout(os.path.join(base,s),os.path.join(base,d))
