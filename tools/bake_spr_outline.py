# -*- coding: utf-8 -*-
"""bake_spr_outline.py —— 为立绘烘焙「暗金描边」PNG（mm_cast 未解锁剪影用）

输入：images/spr/spr_<code>_01.png（RGBA 透明底）
输出：images/spr/outline/spr_<code>_01_outline.png（RGBA，透明底 + 暗金描边）

描边结构（由人物 alpha 通道向外膨胀求差）：
  内沿 2px 核心描边（深暗金 #5c4820，实）
  外沿 2px 柔光晕（亮金 #92702c，半透明渐变）
效果：未解锁角色的剪影在深色背景下带一圈暗金光，提示「可交互」。

用法：
    python tools/bake_spr_outline.py            # 烘焙 19 个 _01 立绘
    python tools/bake_spr_outline.py kozuki     # 只烘焙指定角色
    python tools/bake_spr_outline.py --force    # 覆盖已存在输出
"""


import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from PIL import Image, ImageChops, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPR = os.path.join(ROOT, "YYZA", "game", "images", "spr")
OUT = os.path.join(SPR, "outline")

ALL = ["arima", "hiasa", "horii", "ito", "kanae", "kawaramachi",
       "kisarazu", "kozuki", "makkato", "marie", "mitsue", "nakamori",
       "shiizuki", "shizuma", "sugihiko", "tashima", "tsujimura", "unebi",
       "yamabe", "yugao"]

CORE = (92, 72, 32, 235)     # 深暗金（核心描边）
SOFT = (146, 112, 48, 120)   # 亮金柔晕


def bake(code, force=False):
    src = os.path.join(SPR, "spr_{}_01.png".format(code))
    if not os.path.exists(src):
        print("  [skip] {} 无 _01.png".format(code))
        return False
    dst = os.path.join(OUT, "spr_{}_01_outline.png".format(code))
    if os.path.exists(dst) and not force:
        print("  [skip] {} 已存在（--force 覆盖）".format(code))
        return False

    im = Image.open(src)
    a = im.split()[3]

    a2 = a.filter(ImageFilter.MaxFilter(5))    # 膨胀 +2px
    a3 = a2.filter(ImageFilter.MaxFilter(9))   # 再膨胀 +2px（外晕）
    ring_core = ImageChops.subtract(a2, a)      # 内沿 2px 核心环
    ring_soft = ImageChops.subtract(a3, a2)     # 外沿 2px 晕

    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(Image.new("RGBA", im.size, CORE), (0, 0), ring_core)
    out.paste(Image.new("RGBA", im.size, SOFT), (0, 0), ring_soft)

    os.makedirs(OUT, exist_ok=True)
    out.save(dst)
    print("  [ok]   {} -> {}".format(code, dst))
    return True


if __name__ == "__main__":
    force = "--force" in sys.argv
    targets = [a for a in sys.argv[1:] if not a.startswith("--")] or ALL
    for c in targets:
        bake(c, force=force)
    print("done.")