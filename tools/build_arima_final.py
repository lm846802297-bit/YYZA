# -*- coding: utf-8 -*-
import sys, os, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from cutout_gen import cutout
from PIL import Image
import numpy as np

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
STAGE = os.path.join(ROOT, r"tools\_gen_arima\raw")
OUT = os.path.join(ROOT, r"美术\透明底人物立绘\本轮成果_多侍摩_有马\今镜有马\表情差分")
os.makedirs(STAGE, exist_ok=True); os.makedirs(OUT, exist_ok=True)

ITEMS = [
    ("01_普通_去背", "NV2eWAnLSs"),
    ("02_大笑_去背", "suaeLNeJ9Q"),
    ("03_惊讶_去背", "UccrU7hn8S"),
    ("04_愤怒_去背", "v3jcTwVVrU"),
    ("05_嘲讽_去背", "jY0nJvDpPF"),
    ("06_疲惫_去背", "FVQKlou1Yq"),
    ("07_坚定_去背", "EegJilAoyN"),
    ("08_冷静_去背", "t9HUnrX3iP"),
]
for name, code in ITEMS:
    url = f"https://aka.doubaocdn.com/s/{code}"
    raw = os.path.join(STAGE, name + "_raw.png")
    urllib.request.urlretrieve(url, raw)
    im = Image.open(raw).convert("RGBA"); im.load()
    co = cutout(im)
    a = np.array(co)[..., 3]
    fp = os.path.join(OUT, name + ".png")
    co.save(fp, "PNG")
    print(f"{name}: size={co.size} transparent={ (a==0).mean():.3f} semi={((a>=8)&(a<245)).mean():.4f}", flush=True)
print("DONE ->", OUT)
