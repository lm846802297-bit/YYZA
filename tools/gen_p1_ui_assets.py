# -*- coding: utf-8 -*-
"""P1 切图程序化产出（2026-11-17）
- P1-2 章节页背景 ui_chapter_bg.png（1920×1080 PNG-24 RGB）
  规格 v3.4 §3 P1-2 二选一里的「全屏底」方案：
  900×160 标题带实测不可行——标题块墨迹 453..602，距 meta 行仅 9px，
  160px 带必然压字或边框贴字；改全屏纸底（石纹压印＋四角纹章＋暗角），
  screen 的既有金线压在上面，文字层零改动。
- P1-1 十砖墙已退役（m04890），本脚本不产 brick 四态。
用法：python tools/gen_p1_ui_assets.py [--out DIR]
"""
import argparse, os
import numpy as np
from PIL import Image, ImageDraw

W, H = 1920, 1080
BASE = (26, 20, 12)      # #1a140c（与 screen 原 Solid 同色）
VIGNETTE = (10, 8, 4)
GOLD = (184, 146, 74)    # #b8924a


def build_chapter_bg() -> Image.Image:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2) / (W / 2)
    ny = (yy - H / 2) / (H / 2)
    r2 = nx * nx * 0.85 + ny * ny

    # 暗角：中心 0、四角 ~46 alpha
    vig = np.clip(r2 - 0.15, 0, 1) ** 1.25 * 46

    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[..., 0], arr[..., 1], arr[..., 2] = BASE
    for i in range(3):
        arr[..., i] = arr[..., i] * (1 - vig / 255) + VIGNETTE[i] * (vig / 255)

    # 石纹压印：极淡的不等长横纹（避让中间文字区）
    d_lines = [(150, 240, 720, 6), (196, 300, 640, 5), (262, 260, 560, 5),
               (826, 220, 700, 5), (884, 320, 760, 6), (940, 260, 600, 5),
               (96, 1200, 1700, 4), (990, 1180, 1660, 4)]
    for (y, xs, xe, a) in d_lines:
        arr[y:y + 1, xs:xe, 0] += (GOLD[0] - BASE[0]) * a / 255 * 4
        arr[y:y + 1, xs:xe, 1] += (GOLD[1] - BASE[1]) * a / 255 * 4
        arr[y:y + 1, xs:xe, 2] += (GOLD[2] - BASE[2]) * a / 255 * 4

    # 纸感：不用逐像素噪声（PNG 体积会到 2MB 级），改低频斑块＋细横纹
    ys = np.arange(H, dtype=np.float32)[:, None]
    xs = np.arange(W, dtype=np.float32)[None, :]
    mottle = (np.sin(xs / 210.0) * np.sin(ys / 160.0)) * 1.4
    arr = np.clip(arr + mottle[..., None], 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB").convert("RGBA")

    # 四角纹章：内框（72px 内缩）以内的 L 形刻线 ＋ 小菱形
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for (ax, ay, dx, dy) in ((96, 96, 1, 1), (W - 96, 96, -1, 1),
                             (96, H - 96, 1, -1), (W - 96, H - 96, -1, -1)):
        d.line([(ax, ay), (ax + dx * 26, ay)], fill=GOLD + (54,), width=1)
        d.line([(ax, ay), (ax, ay + dy * 26)], fill=GOLD + (54,), width=1)
        cx, cy = ax + dx * 40, ay + dy * 40
        r = 7
        d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)],
                  outline=GOLD + (36,), width=1)

    return Image.alpha_composite(img, layer).convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join("tools", "_p1_chapter_preview"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    p = os.path.join(a.out, "ui_chapter_bg.png")
    build_chapter_bg().save(p, "PNG", optimize=True)
    im = Image.open(p)
    print("OK", p, im.size, im.mode, os.path.getsize(p), "B")


if __name__ == "__main__":
    main()
