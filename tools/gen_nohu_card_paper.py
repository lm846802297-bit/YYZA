# -*- coding: utf-8 -*-
"""tools/gen_nohu_card_paper.py —— 生成《鸦》入场卡的 4K 纸纹／墨晕底。

用法（本机主解释器即可，需 numpy + Pillow）：
    python tools/gen_nohu_card_paper.py            # 直接写 YYZA/game/images/ui/nohu_card_paper.png
    python tools/gen_nohu_card_paper.py --preview  # 另出 1920x1080 预览到 tools/

调参（都在 BASE/AMP 一带，改完重跑即可，⛔ 不必改 .rpy）：
    AMP_LOW   大块纸面不匀（默认 2.6）——调大＝更"云斑"
    AMP_MID   中频肌理（默认 1.5）
    AMP_FIBER 横向纤维（默认 1.3）
    AMP_GRAIN 细颗粒（默认 2.0）——调小＝更干净，调大＝更像胶片噪点
    HALO_RGB  中心墨晕强度（默认 4.5/3.2/1.6）——极淡，故只抬不压
    VIG       边缘暗角（默认 4.0，负值）

⚠️ 输出必须是 3840x2160；引擎侧靠 transform 的 `zoom 0.5` 铺满 1920x1080 舞台
   （Ren'Py ⛔ 不自动缩图）。⛔ 不要把缩放写进 `image` 语句的 Transform——本机
   实测会让 `renpy lint` 直接 0xC0000005。
"""

import os
import sys

import numpy as np
from PIL import Image

W, H = 3840, 2160
SEED = 20261211

AMP_LOW = 2.6
AMP_MID = 1.5
AMP_FIBER = 1.3
AMP_GRAIN = 2.0
HALO_RGB = (4.5, 3.2, 1.6)
VIG = 4.0
BASE = 9.0

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "YYZA", "game", "images", "ui", "nohu_card_paper.png")


def smooth(rng, shape, amp):
    a = rng.normal(0, 1, shape).astype(np.float32)
    lo, hi = a.min(), a.max()
    img = Image.fromarray(((a - lo) / (hi - lo) * 255).astype(np.uint8))
    img = img.resize((W, H), Image.BICUBIC)
    return (np.asarray(img, dtype=np.float32) / 255.0 - 0.5) * 2.0 * amp


def main():
    rng = np.random.default_rng(SEED)

    base = np.full((H, W), BASE, np.float32)
    base += smooth(rng, (54, 96), AMP_LOW)
    base += smooth(rng, (135, 240), AMP_MID)

    # 纸纤维：横向拉长的 1D 噪声
    fib = rng.normal(0, 1, (H, 24)).astype(np.float32)
    fi = Image.fromarray(((fib - fib.min()) / (fib.max() - fib.min()) * 255).astype(np.uint8))
    fi = fi.resize((W, H), Image.BICUBIC)
    base += (np.asarray(fi, dtype=np.float32) / 255.0 - 0.5) * 2.0 * AMP_FIBER

    # 细颗粒：半分辨率随机 → 2px 方块 → 轻模糊
    g = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    gi = Image.fromarray(((g - g.min()) / (g.max() - g.min()) * 255).astype(np.uint8))
    gi = gi.resize((W, H), Image.NEAREST)
    from PIL import ImageFilter
    gi = gi.filter(ImageFilter.GaussianBlur(0.8))
    base += (np.asarray(gi, dtype=np.float32) / 255.0 - 0.5) * 2.0 * AMP_GRAIN

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * 0.5, H * 0.42
    d = np.sqrt(((xx - cx) / (W * 0.30)) ** 2 + ((yy - cy) / (H * 0.32)) ** 2)
    halo = np.exp(-(d ** 2) * 1.2)

    dv = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = -VIG * np.clip(dv - 0.55, 0, 1) / 0.45

    arr = np.stack([
        np.clip(base + halo * HALO_RGB[0] + vig, 0, 255),
        np.clip(base + halo * HALO_RGB[1] + vig, 0, 255),
        np.clip(base + halo * HALO_RGB[2] + vig, 0, 255),
    ], -1)
    tex = Image.fromarray(arr.astype(np.uint8), "RGB")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tex.save(OUT, optimize=True)
    print("wrote %s  %.2fMB" % (OUT, os.path.getsize(OUT) / 1048576.0))

    if "--preview" in sys.argv:
        pv = tex.resize((1920, 1080), Image.LANCZOS)
        p = os.path.join(ROOT, "tools", "_nohu_card_paper_preview.png")
        pv.save(p)
        print("preview %s" % p)


if __name__ == "__main__":
    main()
