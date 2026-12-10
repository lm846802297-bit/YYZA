# -*- coding: utf-8 -*-
import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
cut=Image.open(os.path.join(base,"cut_今镜静马_厚外套旅行包_去背.png")).convert("RGBA")
g=np.full((cut.height,cut.width,3),70,np.uint8)
bg=Image.fromarray(g,"RGB").convert("RGBA"); bg.alpha_composite(cut)
box=(230,580,340,860)
c=bg.crop(box); c=c.resize((c.width*4,c.height*4),Image.NEAREST); c.save(os.path.join(base,"z_gap_exact.png"))
print(box)
