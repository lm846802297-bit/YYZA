# -*- coding: utf-8 -*-
"""全量扫描17张服装差分：白晕亮边率 + 半透明比例，找出异常图。"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image
import os

BASE = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘\服装差分"

rows = []
for root, _, files in os.walk(BASE):
    for f in sorted(files):
        if not f.endswith(".png"): continue
        p = os.path.join(root, f)
        im = Image.open(p).convert("RGBA")
        w, h = im.size
        px = im.load()
        mid = halo = edge_total = 0
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                r,g,b,a = px[x,y]
                if 0 < a < 250:
                    mid += 1
                    if r>230 and g>230 and b>230: halo += 1
        name = f.replace("_去背.png","")
        halo_rate = halo/max(mid,1)*100
        flag = " <<< 白晕" if halo > 1500 else ""
        rows.append((name, mid, halo, f"{halo_rate:.0f}%", flag))

print(f"{'角色服装':<28}{'半透明点':>8}{'亮白点':>8}{'亮白/半透':>10}")
for n,m,h_,r,fl in rows:
    print(f"{n:<28}{m:>8}{h_:>8}{r:>10}  {fl}")
