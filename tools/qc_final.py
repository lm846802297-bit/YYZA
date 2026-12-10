# -*- coding: utf-8 -*-
"""修复后终检（只读）：对每张成品与备份对比，检测真实缺陷（不把白衣当残留）。"""
import sys, io, os, csv
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np
from PIL import Image

CUR = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘"
BAK = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘_修复前备份_20260914"
EX = {"_checks", "_修复前备份"}

def exterior_border(mask):
    h, w = mask.shape; seen = np.zeros_like(mask, bool); st = []
    for x in range(w):
        for y in (0, h-1):
            if mask[y, x] and not seen[y, x]: seen[y, x]=1; st.append((y, x))
    for y in range(h):
        for x in (0, w-1):
            if mask[y, x] and not seen[y, x]: seen[y, x]=1; st.append((y, x))
    while st:
        y, x = st.pop()
        for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)):
            ny,nx=y+dy,x+dx
            if 0<=ny<h and 0<=nx<w and mask[ny,nx] and not seen[ny,nx]:
                seen[ny,nx]=1; st.append((ny,nx))
    return seen

files=[]
for dp,dns,fns in os.walk(CUR):
    dns[:]=[d for d in dns if d not in EX]
    for n in fns:
        if n.lower().endswith('.png'): files.append(os.path.join(dp,n))
files.sort()
print("终检张数:", len(files))
flags=[]
for fp in files:
    rel=os.path.relpath(fp,CUR); note=[]
    im=Image.open(fp).convert("RGBA"); a=np.array(im)
    al=a[...,3].astype(np.float32); rgb=a[...,:3].astype(np.float32)
    h,w=al.shape; tot=h*w
    p0=(al==0).mean()
    # 1. 假透明底/全不透明
    if p0 < 0.005: note.append("NO_TRANSP")
    # 2. 全空
    if (al>8).mean() < 0.02: note.append("EMPTY")
    # 3. alpha=0 处 RGB 必须为 0
    z=(al==0)
    if z.any() and rgb[z].max() > 0:
        bad=(rgb[z].max(1)>0).mean()
        if bad>0.002: note.append(f"RGB_AT_A0:{bad*100:.1f}%")
    # 4. 外缘半透灰晕：只看与外部连通的半透像素，反推隐含背景 V
    semi=(al>12)&(al<240)
    ext=exterior_border(al<8)
    from PIL import Image as I, ImageFilter
    op=(al>240)
    ref=rgb.copy(); valid=op.copy(); ref[~valid]=0
    for _ in range(4):
        acc=np.zeros_like(ref); cnt=np.zeros_like(al)
        for dy,dx in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)):
            v=np.roll(np.roll(valid,dy,0),dx,1)
            acc+=np.roll(np.roll(ref,dy,0),dx,1)*v[...,None]; cnt+=v
        take=(cnt>0)&~valid; ref[take]=acc[take]/cnt[take][...,None]; valid=cnt>0
    ring=semi&ext
    halo=0.0
    if ring.sum()>200:
        an=al/255; den=(1-an)[...,None]
        imp=np.where(den>0.06,(rgb-ref*an[...,None])/np.maximum(den,0.06),np.nan)
        iv=imp.mean(2); isp=imp.max(2)-imp.min(2)
        cand=ring&(iv>190)&(isp<25)
        halo=cand.sum()/ring.sum()
        if halo>0.25: note.append(f"EXT_HALO:{halo*100:.0f}%")
    # 5. 与备份比不透明占比塌缩
    bfp=os.path.join(BAK,rel)
    ratio=""
    if os.path.exists(bfp):
        ba=np.array(Image.open(bfp).convert("RGBA"))[...,3]
        bo=(ba>240).mean(); co=(al>240).mean()
        ratio=co/max(bo,1e-6)
        if ratio < 0.88: note.append(f"OPAQUE_SHRINK:{ratio:.2f}")
        if ratio > 1.18: note.append(f"OPAQUE_GROW:{ratio:.2f}")
    if note:
        flags.append((rel, ";".join(note), f"{p0*100:.1f}", f"{ratio if ratio else ''}"))

print("\n=== 触发终检告警的文件 ===", len(flags))
for f,n,p,r in flags:
    print(f"[{n:28s}] t={p:>5} ratio={r:>5}  {f}")
if not flags: print("无")
