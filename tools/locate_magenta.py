# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
BASE=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
for sub,f in [(r"今镜多侍摩","今镜多侍摩_军装_去背.png"),(r"今镜畝傍","今镜畝傍_白衬衣开衫_去背.png"),(r"久保日纱","久保日纱_安娜斯塔西亚公主服_去背.png")]:
    p=os.path.join(BASE,sub,f)
    a=np.asarray(Image.open(p).convert("RGBA")).astype(int)
    R,G,B,Al=[a[...,i] for i in range(4)]
    mag=(Al>0)&(G<B-4)&(R>G+18)
    ys,xs=np.where(mag)
    print("\n",f,"品红",mag.sum(),"x",(xs.min(),xs.max()) if len(xs) else '-',"y",(ys.min(),ys.max()) if len(ys) else '-')
    # 标记图：品红点标红，其余压暗
    mark=(a[...,:3].astype(float)*0.35).astype(np.uint8)
    mark[mag]=[255,0,0]
    Image.fromarray(mark).save(os.path.join(BASE,"_修复新图","magloc_"+f.replace(".png",".png")))
print("done")
