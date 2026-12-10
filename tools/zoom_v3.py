# -*- coding: utf-8 -*-
import numpy as np
from PIL import Image
import os
base=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分\_修复新图"
def checker(im):
    w,h=im.size; yy,xx=np.mgrid[0:h,0:w]
    m=((xx//12+yy//12)%2==0)
    g=np.where(m,160,225).astype(np.uint8)
    bg=np.dstack([g,g,g,np.full_like(g,255)])
    bg=Image.fromarray(bg,"RGBA"); bg.alpha_composite(im); return bg
# 静马包带三角
s=Image.open(os.path.join(base,"cut_今镜静马_厚外套旅行包_去背.png")).convert("RGBA")
c=s.crop((60,360,300,720)); checker(c).resize((c.width*2,c.height*2),Image.NEAREST).save(os.path.join(base,"z_shizuma_bag.png"))
# 木更津右下裤腿
k=Image.open(os.path.join(base,"cut_木更津悠也_大衣_去背.png")).convert("RGBA")
c=k.crop((820,900,1024,1408)); checker(c).resize((int(c.width*1.6),int(c.height*1.6)),Image.NEAREST).save(os.path.join(base,"z_kisa_pants.png"))
# 木更津手部
c=k.crop((380,720,760,1000)); checker(c).resize((int(c.width*1.8),int(c.height*1.8)),Image.NEAREST).save(os.path.join(base,"z_kisa_hand.png"))
print("ok")
