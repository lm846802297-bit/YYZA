# -*- coding: utf-8 -*-
"""局部精修：木更津右下裤腿破洞恢复；静马包带缝隙青绿残留清除。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"

def despill(rgb):
    R,G,B=rgb[...,0].copy(),rgb[...,1].copy(),rgb[...,2].copy()
    rb=np.maximum(R,B)
    G=np.minimum(G,rb+3)
    return np.dstack([R,G,B])

# ---- 木更津：恢复右下被误删的暗色裤腿 ----
kp=os.path.join(base,"cut_木更津悠也_大衣_去背.png")
kr=os.path.join(base,"kisarazu_new.png")
cut=np.asarray(Image.open(kp).convert("RGBA")).astype(int)
raw=np.asarray(Image.open(kr).convert("RGB")).astype(int)
h,w=cut.shape[:2]; yy,xx=np.mgrid[0:h,0:w]
roi=(xx>=760)&(yy>=840)
mx=raw.max(2); gr=raw[...,1]-raw[...,0]
# ROI内：当前被删(alpha<250) 且 原图是暗色(裤子) 且 非高饱和绿幕 -> 恢复
recover=roi&(cut[...,3]<250)&(mx<115)&(gr<35)
fixed_rgb=despill(raw)
cut[...,0]=np.where(recover,fixed_rgb[...,0],cut[...,0])
cut[...,1]=np.where(recover,fixed_rgb[...,1],cut[...,1])
cut[...,2]=np.where(recover,fixed_rgb[...,2],cut[...,2])
cut[...,3]=np.where(recover,255,cut[...,3])
print("木更津恢复裤腿像素:",recover.sum())
Image.fromarray(cut.astype(np.uint8),"RGBA").save(kp)

# ---- 静马：清除包带缝隙青绿残留 ----
sp=os.path.join(base,"cut_今镜静马_厚外套旅行包_去背.png")
s=np.asarray(Image.open(sp).convert("RGBA")).astype(int)
h2,w2=s.shape[:2]; yy2,xx2=np.mgrid[0:h2,0:w2]
gap=(xx2>=110)&(xx2<=260)&(yy2>=490)&(yy2<=800)
R,G,B,A=s[...,0],s[...,1],s[...,2],s[...,3]
cool=gap&(A>0)&((G>=R+4)|(B>=R+8))   # 偏冷青绿=缝隙背景；皮革/大衣偏暖不受影响
s[...,3]=np.where(cool,0,A)
print("静马清除缝隙像素:",cool.sum())
Image.fromarray(s.astype(np.uint8),"RGBA").save(sp)
print("done")
