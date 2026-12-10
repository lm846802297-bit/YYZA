#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（gen_icon_clue_hru 族）——已被 `gen_icon_clue_hru_v5_refine.py` 取代，⛔ 勿改（仅存档/溯源用）。
tools/gen_icon_clue_hru_v43_uresize.py —— G7 图标 v4.3：问号视觉体量修正（2026-09-18）

主人目检：「问号感觉有点小了」。实测（v4.2 48px）：
  H bbox 32×42 墨量 19.1% ／ R bbox 18×42 墨量 11.5% ／ U bbox 13×25 墨量 3.0%
  → 问号高度只有 H/R 的 60%、墨量 1/4～1/6，视觉掉队实锤。
修正：问号高度对齐 42px（缩放 1.68×，LANCZOS），笔画同步变粗与钥匙柄平衡；
  24px 版从新 48 重缩＋硬化＋投影（链与 v4.2 一致）。
输出：outputs/icons_小样_20260918_v43/ ＋ outputs/icons_小样对比_20260918_v43.png
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V42 = os.path.join(BASE, "outputs", "icons_小样_20260918_v42")
V3_DIR = os.path.join(BASE, "outputs", "icons_小样_20260918_v3")
UI_DIR = os.path.join(BASE, "YYZA", "game", "images", "ui")
OUT = os.path.join(BASE, "outputs", "icons_小样_20260918_v43")
os.makedirs(OUT, exist_ok=True)
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"

TARGET_H = 42          # 与 H/R 的 bbox 高度对齐
CANVAS = 48


def resize_u(img48):
    """问号紧裁 → 高度缩放到 42 → 居中 pad 48。"""
    a = np.array(img48)[:, :, 3]
    ys, xs = np.where(a > 10)
    crop = img48.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    w, h = crop.size
    nw = max(1, round(w * TARGET_H / h))
    up = crop.resize((nw, TARGET_H), Image.LANCZOS)
    sq = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    sq.alpha_composite(up, ((CANVAS - nw) // 2, (CANVAS - TARGET_H) // 2))
    return sq


def harden(img24, gamma=0.45, floor=0.35):
    arr = np.array(img24).astype(float)
    a = arr[:, :, 3] / 255.0
    a = np.power(a, gamma)
    a = np.clip((a - floor) / (1 - floor), 0, 1)
    arr[:, :, 3] = a * 255
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def add_shadow(img24, alpha_scale=0.30, dy=1):
    w, h = img24.size
    arr = np.array(img24)
    sh = Image.new("RGBA", (w, h + dy), (0, 0, 0, 0))
    mask = Image.fromarray((arr[:, :, 3].astype(float) * alpha_scale).astype(np.uint8), "L")
    black = Image.new("RGBA", (w, h), (0, 0, 0, 90))
    sh.paste(black, (0, dy), mask)
    sh.alpha_composite(img24, (0, 0))
    return sh.crop((0, 0, w, h))


def make_all():
    made = {}
    for tag in ["h", "r"]:
        for fin in (48, 24):
            src = Image.open(os.path.join(V42, f"icon_clue_{tag}_{fin}_ai.png"))
            src.save(os.path.join(OUT, f"icon_clue_{tag}_{fin}_ai.png"))
            made[f"{tag}_{fin}"] = os.path.join(OUT, f"icon_clue_{tag}_{fin}_ai.png")
    # U：放大重出
    u48_old = Image.open(os.path.join(V42, "icon_clue_u_48_ai.png"))
    u48 = resize_u(u48_old)
    u48.save(os.path.join(OUT, "icon_clue_u_48_ai.png"))
    made["u_48"] = os.path.join(OUT, "icon_clue_u_48_ai.png")
    # 校验打印
    a = np.array(u48)[:, :, 3]
    ys, xs = np.where(a > 128)
    ink = (a > 128).sum() / (48 * 48) * 100
    print(f"U 新尺寸: bbox {xs.max()-xs.min()+1}×{ys.max()-ys.min()+1} 墨量 {ink:.1f}%（旧 13×25 / 3.0%）")
    u24 = harden(u48.resize((24, 24), Image.LANCZOS))
    u24 = add_shadow(u24)
    u24.save(os.path.join(OUT, "icon_clue_u_24_ai.png"))
    made["u_24"] = os.path.join(OUT, "icon_clue_u_24_ai.png")
    return made


def _font(size):
    return ImageFont.truetype(FONT_PATH, size)


def make_contact_sheet():
    v42_48 = {k: Image.open(os.path.join(V42, n)) for k, n in
              [("H", "icon_clue_h_48_ai.png"), ("RA", "icon_clue_r_48_ai.png"), ("U", "icon_clue_u_48_ai.png")]}
    v43_48 = {k: Image.open(os.path.join(OUT, n)) for k, n in
              [("H", "icon_clue_h_48_ai.png"), ("RA", "icon_clue_r_48_ai.png"), ("U", "icon_clue_u_48_ai.png")]}
    v43_24 = {k: Image.open(os.path.join(OUT, n)) for k, n in
              [("H", "icon_clue_h_24_ai.png"), ("RA", "icon_clue_r_24_ai.png"), ("U", "icon_clue_u_24_ai.png")]}
    v3 = {k: Image.open(os.path.join(V3_DIR, n)) for k, n in
          [("H", "icon_clue_h_48.png"), ("RA", "icon_clue_r_48.png"), ("U", "icon_clue_u_48.png")]}
    labels = {"H": "H 放大镜", "RA": "R 钥匙", "U": "U 问号"}

    W, strip_h, title_h = 1720, 260, 56
    sheet = Image.new("RGBA", (W, title_h + strip_h * 3 + 20), (18, 15, 10, 255))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), "G7 图标 v4.3 · 问号体量修正（高度 25→42px 对齐 H/R）· 2026-09-18",
           font=_font(27), fill=(220, 200, 150))

    def row(y, keys, src, x0, gap=170):
        x = x0
        for k in keys:
            sheet.alpha_composite(src[k], (x, y))
            d.text((x - 4, y + src[k].size[1] + 5), labels[k], font=_font(15), fill=(200, 190, 160))
            x += max(gap, src[k].size[0] + 20)

    y0 = title_h
    d.text((20, y0 + 4), "① 48px：上排 v4.2（问号偏小）／ 下排 v4.3（问号放大 1.68×）",
           font=_font(24), fill=(235, 210, 150))
    row(y0 + 36, ["H", "RA", "U"], v42_48, 30)
    row(y0 + 130, ["H", "RA", "U"], v43_48, 30)

    y1 = y0 + strip_h
    d.text((20, y1 + 4), "② 24px 三方（色卡上）：v4.2 旧 ／ v4.3 修正 ／ v3 参照",
           font=_font(24), fill=(235, 210, 150))
    x = 30
    for src_set, tag, col in [(v42_48, "v4.2", (160, 120, 110)), (v43_24, "v4.3", (150, 180, 130)), (v3, "v3", (150, 140, 110))]:
        d.text((x, y1 + 42), f"[{tag}]", font=_font(15), fill=col)
        xx = x
        for k in ["H", "RA", "U"]:
            card = Image.new("RGBA", (32, 32), (28, 24, 17, 255))
            card.alpha_composite(src_set[k].resize((24, 24), Image.LANCZOS), (4, 4))
            sheet.alpha_composite(card, (xx, y1 + 66))
            xx += 40
        x += 190

    y2 = y1 + strip_h
    d.text((20, y2 + 4), "③ v4.3 页签合成（idle 底 · 24px）",
           font=_font(24), fill=(235, 210, 150))
    tab = Image.open(os.path.join(UI_DIR, "ui_notebook_tab_idle.png")).convert("RGBA")
    x = 30
    for k, label in [("H", "案件线索"), ("RA", "推理钥匙"), ("U", "未解之物")]:
        t = tab.copy()
        t.alpha_composite(v43_24[k].resize((24, 24), Image.LANCZOS), (16, 16))
        ImageDraw.Draw(t).text((52, 14), label, font=_font(24), fill=(214, 200, 160))
        sheet.alpha_composite(t, (x, y2 + 46))
        x += 250

    p = os.path.join(BASE, "outputs", "icons_小样对比_20260918_v43.png")
    sheet.convert("RGB").save(p)
    return p


if __name__ == "__main__":
    made = make_all()
    for k, v in made.items():
        print("生成:", v)
    print("对比图:", make_contact_sheet())
