# -*- coding: utf-8 -*-
"""采样新生成原图（未去背）中绿幕与残留区域的RGB分布，确定两级阈值。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
for f in ["tashima_new.png","arima_new.png","kisarazu_new.png","shizuma_new.png","kozuki_new.png"]:
    a=np.asarray(Image.open(os.path.join(base,f)).convert("RGB")).astype(int)
    R,G,B=a[...,0],a[...,1],a[...,2]
    gr,g_b=G-R,G-B
    # 纯绿幕像素
    strong=(gr>40)&(g_b>25)
    print(f, "纯绿幕占比%5.1f%%"%(strong.mean()*100),
          "| R范围",R[strong].min() if strong.any() else '-',R[strong].max() if strong.any() else '-',
          "G",G[strong].min() if strong.any() else '-',G[strong].max() if strong.any() else '-',
          "B",B[strong].min() if strong.any() else '-',B[strong].max() if strong.any() else '-')
