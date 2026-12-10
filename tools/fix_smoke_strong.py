# -*- coding: utf-8 -*-
"""对指定吸烟立绘：从备份还原原图 -> repair(smoke_strong=True) -> 原地覆盖；
并输出 BEFORE/AFTER 深绿对比图到 _verify_sheets/tune2。"""
import sys, io, os, shutil, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from PIL import Image
from repair_alpha import repair

CUR = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘"
BAK = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘_修复前备份_20260914"
OUT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\tools\_verify_sheets\tune2"
os.makedirs(OUT, exist_ok=True)
ex = r"本轮成果-麦卡托-香月\表情差分_香月实朝"
rels = [os.path.join(ex, f"{i:02d}_{n}.png") for i, n in [
    (2, "微笑_去背"), (3, "惊讶_去背"), (4, "困惑_去背"),
    (5, "嘲讽_去背"), (6, "愤怒_去背"), (8, "冷静_去背")]]

for rel in rels:
    bak = os.path.join(BAK, rel); cur = os.path.join(CUR, rel)
    before = Image.open(bak).convert("RGBA")
    t0 = time.time()
    fixed, log = repair(before.copy(), smoke_strong=True)
    fixed.save(cur, "PNG")
    # 对比图
    b = Image.alpha_composite(Image.new("RGBA", before.size, (60, 140, 90, 255)), before).convert("RGB")
    a = Image.alpha_composite(Image.new("RGBA", fixed.size, (24, 24, 30, 255)), fixed).convert("RGB")
    h = min(b.height, 900)
    def rs(im):
        w = int(im.width * h / im.height); return im.resize((w, h))
    b, a = rs(b), rs(a)
    sheet = Image.new("RGB", (b.width + a.width, h), (0, 0, 0))
    sheet.paste(b, (0, 0)); sheet.paste(a, (b.width, 0))
    sheet.save(os.path.join(OUT, os.path.basename(rel).replace(".png", "_strong.jpg")), quality=88)
    print(f"{time.time()-t0:5.1f}s {log} {rel}", flush=True)
print("done")
