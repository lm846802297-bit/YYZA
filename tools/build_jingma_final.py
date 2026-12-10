# -*- coding: utf-8 -*-
import sys, os, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from cutout_gen import cutout
from PIL import Image
import numpy as np

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
STAGE = os.path.join(ROOT, r"tools\_gen_jingma\raw")
OUT = os.path.join(ROOT, r"美术\透明底人物立绘\本轮成果_静马_堀井\今镜静马\表情差分")
FINAL = (1062, 1400)
os.makedirs(STAGE, exist_ok=True); os.makedirs(OUT, exist_ok=True)

ITEMS = [
    ("01_普通_去背", "oUFnHBZEPi"),
    ("02_嗤笑_去背", "zXzw4KUueI"),
    ("03_震惊_去背", "hvsBFLILnL"),
    ("04_颓丧_去背", "ZUkg4EjmqB"),
    ("05_微笑_去背", "oMEpPM1HOl"),
    ("06_暴怒_去背", "g4y0I0eNv9"),
    ("07_紧张_去背", "JVCDVmKO5g"),
    ("08_害羞_去背", "aAgya6oz7r"),
]
for name, code in ITEMS:
    raw = os.path.join(STAGE, name + "_raw.png")
    urllib.request.urlretrieve(f"https://aka.doubaocdn.com/s/{code}", raw)
    im = Image.open(raw).convert("RGBA"); im.load()
    co = cutout(im).resize(FINAL, Image.LANCZOS)
    a = np.array(co)[..., 3]
    co.save(os.path.join(OUT, name + ".png"), "PNG")
    print(f"{name}: {co.size} transparent={(a==0).mean():.3f} semi={((a>=8)&(a<245)).mean():.4f}", flush=True)
print("DONE", OUT)
