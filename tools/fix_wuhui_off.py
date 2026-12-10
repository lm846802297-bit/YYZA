# -*- coding: utf-8 -*-
"""雾绘无烟雾：从备份还原其 8 张表情，用 smoke_off（=首版算法）重跑并原地覆盖，
最大化补回白裙被削薄处。输出 BEFORE/AFTER 深底对比到 tune3。"""
import sys, io, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from PIL import Image
from repair_alpha import repair

CUR = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘"
BAK = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘_修复前备份_20260914"
OUT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\tools\_verify_sheets\tune3"
os.makedirs(OUT, exist_ok=True)
ex = r"本轮成果_菅彦_雾绘\今镜雾绘\表情差分"
names = ["01_普通_去背.png","02_微笑_去背.png","03_惊讶_去背.png","04_咳嗽_去背.png",
         "05_悲伤_去背.png","06_害羞_去背.png","07_恐惧_去背.png","08_平静_去背.png"]
for n in names:
    rel = os.path.join(ex, n); bak=os.path.join(BAK,rel); cur=os.path.join(CUR,rel)
    before=Image.open(bak).convert("RGBA"); t0=time.time()
    fixed,log=repair(before.copy(), smoke_off=True)
    fixed.save(cur,"PNG")
    b=Image.alpha_composite(Image.new("RGBA",before.size,(60,140,90,255)),before).convert("RGB")
    a=Image.alpha_composite(Image.new("RGBA",fixed.size,(24,24,30,255)),fixed).convert("RGB")
    h=min(b.height,900)
    b=b.resize((int(b.width*h/b.height),h)); a=a.resize((int(a.width*h/a.height),h))
    s=Image.new("RGB",(b.width+a.width,h),(0,0,0)); s.paste(b,(0,0)); s.paste(a,(b.width,0))
    s.save(os.path.join(OUT,n.replace(".png","_off.jpg")),quality=86)
    print(f"{time.time()-t0:5.1f}s {log} {n}",flush=True)
print("done")
