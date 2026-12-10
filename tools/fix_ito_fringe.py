# -*- coding: utf-8 -*-
"""去除伊都品红色边 v3：品红特征=G为最小通道(G<B)，肤色特征=B最小(B<G)，全图安全去色。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
src=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复前备份\今镜伊都_青色睡袍_去背.png"
dst=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图\cut_今镜伊都_青色睡袍_去背.png"
im=Image.open(src).convert("RGBA"); a=np.asarray(im).astype(int)
R,G,B,A=[a[...,i].copy() for i in range(4)]
# 品红/玫红：G 是最小通道且明显低于 R；肤色 B 最小，不会命中
mag=(A>0)&(G<B-4)&(R>G+18)
outer=mag&(A<160)
A[outer]=0
fix=mag&(A>=160)
med=np.median(np.dstack([R,G,B]),axis=2).astype(int)
R[fix]=med[fix]; G[fix]=med[fix]; B[fix]=med[fix]
Image.fromarray(np.dstack([R,G,B,A]).astype(np.uint8),"RGBA").save(dst)
print("品红灰度化:",fix.sum()," 半透明毛刺删除:",outer.sum())
def head(img,name):
    g=np.full((img.height,img.width,3),240,np.uint8)
    bg=Image.fromarray(g,"RGB").convert("RGBA"); bg.alpha_composite(img)
    bg.crop((300,0,820,320)).resize((1040,640),Image.NEAREST).save(name)
head(Image.open(dst).convert("RGBA"),r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图\z_ito_fringe_after.png")
# 深色底版本，看是否还有色边
def head_dark(img,name):
    g=np.full((img.height,img.width,3),35,np.uint8)
    bg=Image.fromarray(g,"RGB").convert("RGBA"); bg.alpha_composite(img)
    bg.crop((300,0,820,320)).resize((1040,640),Image.NEAREST).save(name)
head_dark(Image.open(dst).convert("RGBA"),r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图\z_ito_fringe_dark.png")
print("done")
