# -*- coding: utf-8 -*-
"""诊断服装差分 PNG 的 alpha 通道：统计全透明/半透明/不透明像素，定位残留与空洞。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image
import os

BASE = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"

targets = [
    r"今镜多侍摩\今镜多侍摩_病榻服_去背.png",
    r"今镜有马\今镜有马_正装_去背.png",
    r"今镜夕颜\今镜夕颜_卧床憔悴服_去背.png",
    r"今镜伊都\今镜伊都_青色睡袍_去背.png",
    r"对照组_辻村警部\辻村警部_风衣_去背.png",
    r"辻村警部\辻村警部_风衣_去背.png",
]

def analyze(path):
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    px = im.load()
    n_zero = n_mid = n_full = 0
    # 半透明白色残留（alpha 1..200 且 RGB 都很亮）
    n_halo = 0
    # 不透明纯白斑块（疑似白发被填白）
    n_white_full = 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b, a = px[x, y]
            if a == 0:
                n_zero += 1
            elif a >= 250:
                n_full += 1
                if r > 245 and g > 245 and b > 245:
                    n_white_full += 1
            else:
                n_mid += 1
                if r > 230 and g > 230 and b > 230:
                    n_halo += 1
    tot = n_zero + n_mid + n_full
    print(f"\n=== {os.path.basename(path)} ===")
    print(f"尺寸: {w}x{h}")
    print(f"全透明(a=0): {n_zero/tot*100:5.1f}% | 半透明(1-249): {n_mid/tot*100:5.1f}% ({n_mid}) | 不透明(>=250): {n_full/tot*100:5.1f}%")
    print(f"半透明亮边(疑似白晕残留): {n_halo} 采样点 | 不透明纯白(疑似填白斑块): {n_white_full} 采样点")

for t in targets:
    p = os.path.join(BASE, t)
    if os.path.exists(p):
        analyze(p)
    else:
        print(f"[skip 不存在] {t}")
