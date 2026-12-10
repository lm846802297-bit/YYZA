#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（gen_icon_clue_hru 族）——已被 `gen_icon_clue_hru_v5_refine.py` 取代，⛔ 勿改（仅存档/溯源用）。
tools/gen_icon_clue_hru_v42_fix.py —— G7 图标 v4.2：问号对比度收尾补丁（2026-09-18）

v4.1 识图遗留三项（集中在问号）：
  1. 问号对比度不足（暗紫在深底先天吃亏）→ 问号 RGB 整体提亮 ×1.5（色相保持，
     #5A3A5A → ≈#875787）＋三枚统一加 1px 下沉投影（v3 验证过的浮起/剥离感）。
  2. 问号边缘雾感 → 24 版 alpha 硬化收紧（gamma 0.55→0.45、底截断 0.25→0.35）。
  3. 放大镜线条偏细 → 全枚 alpha MaxFilter(3) 统一增重 1px（钥匙钩齿同步目检）。
输出：outputs/icons_小样_20260918_v42/ ＋ outputs/icons_小样对比_20260918_v42.png
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V41 = os.path.join(BASE, "outputs", "icons_小样_20260918_v41")
V3_DIR = os.path.join(BASE, "outputs", "icons_小样_20260918_v3")
UI_DIR = os.path.join(BASE, "YYZA", "game", "images", "ui")
OUT = os.path.join(BASE, "outputs", "icons_小样_20260918_v42")
os.makedirs(OUT, exist_ok=True)
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"


def brighten_u(img48, factor=1.5):
    """问号 RGB 提亮（色相保持）——只对 U 版调用。"""
    arr = np.array(img48).astype(float)
    arr[:, :, :3] = np.clip(arr[:, :, :3] * factor, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def thicken(img_src, radius_px=1):
    """alpha 膨胀增重（MaxFilter）——在 2x 尺寸上做再缩回，避免硬锯齿。"""
    up = img_src.resize((img_src.size[0] * 2, img_src.size[1] * 2), Image.LANCZOS)
    a = up.getchannel("A").filter(ImageFilter.MaxFilter(3))   # 2x 上 1px ≈ 终稿 0.5px
    rgb = up.convert("RGB")
    out = rgb.convert("RGBA")
    out.putalpha(a)
    return out.resize(img_src.size, Image.LANCZOS)


def add_shadow(img24, alpha_scale=0.30, dy=1):
    """1px 下沉投影：alpha 剪影垫底。"""
    w, h = img24.size
    arr = np.array(img24)
    sh = Image.new("RGBA", (w, h + dy), (0, 0, 0, 0))
    mask = Image.fromarray((arr[:, :, 3].astype(float) * alpha_scale).astype(np.uint8), "L")
    black = Image.new("RGBA", (w, h), (0, 0, 0, 90))
    sh.paste(black, (0, dy), mask)
    sh.alpha_composite(img24, (0, 0))
    return sh.crop((0, 0, w, h))


def harden(img24, gamma=0.45, floor=0.35):
    """alpha 硬化收紧（边缘雾感清除）。"""
    arr = np.array(img24).astype(float)
    a = arr[:, :, 3] / 255.0
    a = np.power(a, gamma)
    a = np.clip((a - floor) / (1 - floor), 0, 1)
    arr[:, :, 3] = a * 255
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def make_all():
    made = {}
    for tag in ["h", "r", "u"]:
        i48 = Image.open(os.path.join(V41, f"icon_clue_{tag}_48_ai.png"))
        i24 = Image.open(os.path.join(V41, f"icon_clue_{tag}_24_ai.png"))
        if tag == "u":
            i48 = brighten_u(i48)                 # 遗留 1：问号提亮
        i48t = thicken(i48)                       # 遗留 3：统一增重
        i48t.save(os.path.join(OUT, f"icon_clue_{tag}_48_ai.png"))
        made[f"{tag}_48"] = os.path.join(OUT, f"icon_clue_{tag}_48_ai.png")
        # 24 链：增重 → 硬化收紧（遗留 2）→ 投影
        i24t = thicken(i24)
        i24h = harden(i24t)
        i24s = add_shadow(i24h)
        i24s.save(os.path.join(OUT, f"icon_clue_{tag}_24_ai.png"))
        made[f"{tag}_24"] = os.path.join(OUT, f"icon_clue_{tag}_24_ai.png")
    return made


def _font(size):
    return ImageFont.truetype(FONT_PATH, size)


def make_contact_sheet():
    v41_24 = {k: Image.open(os.path.join(V41, n)) for k, n in
              [("H", "icon_clue_h_24_ai.png"), ("RA", "icon_clue_r_24_ai.png"), ("U", "icon_clue_u_24_ai.png")]}
    v42_48 = {k: Image.open(os.path.join(OUT, n)) for k, n in
              [("H", "icon_clue_h_48_ai.png"), ("RA", "icon_clue_r_48_ai.png"), ("U", "icon_clue_u_48_ai.png")]}
    v42_24 = {k: Image.open(os.path.join(OUT, n)) for k, n in
              [("H", "icon_clue_h_24_ai.png"), ("RA", "icon_clue_r_24_ai.png"), ("U", "icon_clue_u_24_ai.png")]}
    v3 = {k: Image.open(os.path.join(V3_DIR, n)) for k, n in
          [("H", "icon_clue_h_48.png"), ("RA", "icon_clue_r_48.png"), ("U", "icon_clue_u_48.png")]}
    labels = {"H": "H 放大镜", "RA": "R 钥匙", "U": "U 问号"}

    W, strip_h, title_h = 1720, 260, 56
    sheet = Image.new("RGBA", (W, title_h + strip_h * 3 + 20), (18, 15, 10, 255))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), "G7 图标 v4.2 · 问号提亮 + 边缘硬化 + 统一增重投影 · 2026-09-18",
           font=_font(27), fill=(220, 200, 150))

    def row(y, keys, src, x0, gap=170, scale=1):
        x = x0
        for k in keys:
            ic = src[k]
            if scale != 1:
                ic = ic.resize((ic.size[0] * scale, ic.size[1] * scale), Image.NEAREST)
            sheet.alpha_composite(ic, (x, y))
            d.text((x - 4, y + ic.size[1] + 5), labels[k], font=_font(15), fill=(200, 190, 160))
            x += max(gap, ic.size[0] + 20)

    y0 = title_h
    d.text((20, y0 + 4), "① 48px v4.2（问号提亮至 ≈#875787 · 全枚增重 0.5px）",
           font=_font(24), fill=(235, 210, 150))
    row(y0 + 44, ["H", "RA", "U"], v42_48, 30)

    y1 = y0 + strip_h
    d.text((20, y1 + 4), "② 24px 三方：v4.1 旧 / v4.2 修复 / v3 参照（各在页签色卡上）",
           font=_font(24), fill=(235, 210, 150))
    x = 30
    for src_set, tag, col in [(v41_24, "v4.1", (160, 120, 110)), (v42_24, "v4.2", (150, 180, 130)), (v3, "v3", (150, 140, 110))]:
        d.text((x, y1 + 42), f"[{tag}]", font=_font(15), fill=col)
        xx = x
        for k in ["H", "RA", "U"]:
            card = Image.new("RGBA", (32, 32), (28, 24, 17, 255))
            card.alpha_composite(src_set[k].resize((24, 24), Image.LANCZOS), (4, 4))
            sheet.alpha_composite(card, (xx, y1 + 66))
            xx += 40
        x += 190

    y2 = y1 + strip_h
    d.text((20, y2 + 4), "③ v4.2 24px 放大检视（96px NEAREST）＋ 页签合成",
           font=_font(24), fill=(235, 210, 150))
    x = 30
    for k in ["H", "RA", "U"]:
        sheet.alpha_composite(v42_24[k].resize((96, 96), Image.NEAREST), (x, y2 + 40))
        x += 112
    tab = Image.open(os.path.join(UI_DIR, "ui_notebook_tab_idle.png")).convert("RGBA")
    x = 400
    for k, label in [("H", "案件线索"), ("RA", "推理钥匙"), ("U", "未解之物")]:
        t = tab.copy()
        t.alpha_composite(v42_24[k].resize((24, 24), Image.LANCZOS), (16, 16))
        ImageDraw.Draw(t).text((52, 14), label, font=_font(24), fill=(214, 200, 160))
        sheet.alpha_composite(t, (x, y2 + 60))
        x += 250

    p = os.path.join(BASE, "outputs", "icons_小样对比_20260918_v42.png")
    sheet.convert("RGB").save(p)
    return p


if __name__ == "__main__":
    made = make_all()
    for k, v in made.items():
        print("生成:", v)
    print("对比图:", make_contact_sheet())
