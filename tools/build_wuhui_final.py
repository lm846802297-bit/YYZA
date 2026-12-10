# -*- coding: utf-8 -*-
import sys, os, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from cutout_green import green_cutout
from PIL import Image
import numpy as np

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
STAGE = os.path.join(ROOT, r"tools\_gen_wuhui\raw")
OUT = os.path.join(ROOT, r"美术\透明底人物立绘\本轮成果_菅彦_雾绘\今镜雾绘\表情差分")
FINAL = (655, 1400)  # 与底图一致
os.makedirs(STAGE, exist_ok=True); os.makedirs(OUT, exist_ok=True)

ITEMS = [
    ("01_普通_去背", "ufXCVcR0el"),
    ("02_微笑_去背", "00ScHXGtUU"),
    ("03_惊讶_去背", "fVwga4HrMM"),
    ("04_咳嗽_去背", "AYx1EEcfxV"),
    ("05_悲伤_去背", "bBNQUjgORH"),
    ("06_害羞_去背", "m0ogGMF128"),
    ("07_恐惧_去背", "Zdk7k4q39p"),
    ("08_平静_去背", "2UN1LyLrTS"),
]
for name, code in ITEMS:
    raw = os.path.join(STAGE, name + "_raw.png")
    urllib.request.urlretrieve(f"https://aka.doubaocdn.com/s/{code}", raw)
    im = Image.open(raw).convert("RGBA"); im.load()
    co = green_cutout(im).resize(FINAL, Image.LANCZOS)
    a = np.array(co)[..., 3]
    co.save(os.path.join(OUT, name + ".png"), "PNG")
    print(f"{name}: {co.size} transparent={(a==0).mean():.3f} semi={((a>=8)&(a<245)).mean():.4f}", flush=True)
print("DONE", OUT)
