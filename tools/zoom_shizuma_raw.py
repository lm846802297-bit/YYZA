# -*- coding: utf-8 -*-
import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
# 原图包带区域（更大）
raw=Image.open(os.path.join(base,"shizuma_new.png")).convert("RGB")
raw.crop((40,380,360,760)).resize((640,760)).save(os.path.join(base,"z_shizuma_raw_bag.png"))
# cut版本同区域
cut=Image.open(os.path.join(base,"cut_今镜静马_厚外套旅行包_去背.png")).convert("RGBA")
g=np.full((cut.height,cut.width,3),60,np.uint8)
bg=Image.fromarray(g,"RGB").convert("RGBA"); bg.alpha_composite(cut)
bg.crop((40,380,360,760)).resize((640,760)).save(os.path.join(base,"z_shizuma_cut_bag.png"))
print("ok", raw.size, cut.size)
