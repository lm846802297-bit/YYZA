# -*- coding: utf-8 -*-
"""最终QA：只扫正式角色目录的17张，统计白晕、品红边、透明比例。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
BASE=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
SKIP={"_修复新图","_质检放大","_修复前备份"}
print(f"{'文件':<26}{'透明%':>7}{'白晕点':>8}{'品红点':>8}")
for root,_,files in os.walk(BASE):
    if any(s in root for s in SKIP): continue
    for f in sorted(files):
        if not f.endswith("_去背.png"): continue
        a=np.asarray(Image.open(os.path.join(root,f)).convert("RGBA")).astype(int)
        R,G,B,Al=[a[...,i] for i in range(4)]
        tot=Al.size
        zero=(Al==0).mean()*100
        mid=(Al>0)&(Al<250)
        halo=(mid&(R>230)&(G>230)&(B>230)).sum()
        mag=((Al>0)&(G<B-4)&(R>G+18)).sum()
        flag=""
        if halo>1500: flag+=" ⚠白晕"
        if mag>1500: flag+=" ⚠品红"
        print(f"{f.replace('_去背.png',''):<26}{zero:>6.1f}%{halo:>8}{mag:>8}{flag}")
