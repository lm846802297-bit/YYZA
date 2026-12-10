# -*- coding: utf-8 -*-
import numpy as np
from PIL import Image
import os
BASE=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"
OUT=os.path.join(BASE,"_修复新图")
def dark_view(sub,f,box,name,scale=2):
    im=Image.open(os.path.join(BASE,sub,f)).convert("RGBA")
    g=np.full((im.height,im.width,3),40,np.uint8)
    bg=Image.fromarray(g,"RGB").convert("RGBA"); bg.alpha_composite(im)
    c=bg.crop(box); c=c.resize((c.width*scale,c.height*scale),Image.NEAREST)
    c.save(os.path.join(OUT,name))
dark_view(r"今镜多侍摩","今镜多侍摩_军装_去背.png",(250,0,900,500),"v_tashima_uniform_head.png",2)
dark_view(r"今镜畝傍","今镜畝傍_白衬衣开衫_去背.png",(60,0,720,700),"v_unebi.png",2)
print("ok")
