#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（gen_icon_clue_hru 族）——已被 `gen_icon_clue_hru_v5_refine.py` 取代，⛔ 勿改（仅存档/溯源用）。
tools/gen_icon_clue_hru_v4_airework.py —— G7 图标 v4：AI 重绘后处理轮（2026-09-18）

管线（与项目 AI 补图/光标重绘惯例同源：锚点参考 → AI 出图 → 抠底 → 缩放 → 识图校验）：
  1. 读 AI 重绘稿（generated-images/...jpg，已识图确认：三枚齐全顺序对配色对、
     钥匙头 AI 自由发挥为三孔花形、右下角有水印）
  2. 列亮度剖面自动切分三枚（不硬编码坐标，抗 AI 构图漂移）
  3. 软抠底：亮度色键 alpha＋中值滤波去孤立噪点＋黑场裁切（水印在角落，切分框排除）
  4. 紧裁 + 正方形 pad → LANCZOS 缩 48/24
  5. 合成 v3 程序化 vs v4 AI 重绘对比图交主人裁夺
输出：outputs/icons_小样_20260918_v4/ ＋ outputs/icons_小样对比_20260918_v4.png
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AI_SRC = os.path.join(BASE, "generated-images",
                      "ui-1-45-2-3-e8dfc8-b8924a-5a3a5a-4-00000-1789727701239-1.jpg")
V3_DIR = os.path.join(BASE, "outputs", "icons_小样_20260918_v3")
OUT = os.path.join(BASE, "outputs", "icons_小样_20260918_v4")
os.makedirs(OUT, exist_ok=True)

FIN = 48


# ---- 1-2. 列剖面切分 ----
def segment_three(img):
    """按列非黑像素计数找三枚图标的水平区段（低谷为界）。"""
    arr = np.array(img.convert("RGB")).astype(int)
    col_score = (arr.max(axis=2) > 45).sum(axis=0)
    # 平滑
    k = 15
    kernel = np.ones(k) / k
    smooth = np.convolve(col_score, kernel, mode="same")
    active = smooth > max(3, smooth.max() * 0.06)
    # 连续区段
    segs, start = [], None
    for i, v in enumerate(active):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start > img.size[0] * 0.08:      # 忽略窄噪声段
                segs.append((start, i))
            start = None
    if start is not None:
        segs.append((start, len(active)))
    # 合并过近区段、取前三
    merged = []
    for s in segs:
        if merged and s[0] - merged[-1][1] < img.size[0] * 0.03:
            merged[-1] = (merged[-1][0], s[1])
        else:
            merged.append(list(s))
    merged = [tuple(m) for m in merged if m[1] - m[0] > img.size[0] * 0.08]
    assert len(merged) == 3, f"切分出 {len(merged)} 段，期望 3 段：{merged}"
    return merged


# ---- 3. 软抠底 ----
def soft_extract(img_rgb, box):
    """切分框内：亮度色键 alpha + 中值去噪 + 黑场拉伸。"""
    crop = img_rgb.crop(box).convert("RGB")
    arr = np.array(crop).astype(float)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    lo, hi = 22.0, 90.0                                  # 黑底噪点 <22；图标主体 >90
    alpha = np.clip((lum - lo) / (hi - lo), 0, 1) * 255
    a_img = Image.fromarray(alpha.astype(np.uint8), "L")
    a_img = a_img.filter(ImageFilter.MedianFilter(5))    # 去孤立噪点
    a_img = a_img.filter(ImageFilter.GaussianBlur(1.2))  # 边缘柔化（厚涂边更自然）
    rgba = crop.convert("RGBA")
    rgba.putalpha(a_img)
    return rgba


def tight_square(img, pad_ratio=0.06):
    """按 alpha 紧裁 + 正方形 pad。"""
    bbox = img.getchannel("A").getbbox()
    if not bbox:
        return img
    img = img.crop(bbox)
    w, h = img.size
    side = int(max(w, h) * (1 + pad_ratio * 2))
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.alpha_composite(img, ((side - w) // 2, (side - h) // 2))
    return sq


def make_all():
    src = Image.open(AI_SRC)
    segs = segment_three(src)
    print("切分区段:", segs)

    tags = ["h", "r", "u"]
    made = {}
    for (x0, x1), tag in zip(segs, tags):
        # 纵向紧裁在软抠后做；切分框纵向取全高（水印在角落，靠紧裁排除）
        rgba = soft_extract(src, (x0, 0, x1, src.size[1]))
        sq = tight_square(rgba)
        for fin in (48, 24):
            p = os.path.join(OUT, f"icon_clue_{tag}_{fin}_ai.png")
            sq.resize((fin, fin), Image.LANCZOS).save(p)
            made[f"{tag}_{fin}"] = p
    # AI 原图留档
    shutil.copy2(AI_SRC, os.path.join(OUT, "_ai_raw.jpg"))
    return made


# ---- 5. 对比图 ----
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"
GOLD = "#B8924A"
CREAM = "#E8DFC8"
PURPLE = "#5A3A5A"


def make_contact_sheet(made):
    v3 = {k: Image.open(os.path.join(V3_DIR, n))
          for k, n in [("H", "icon_clue_h_48.png"), ("RA", "icon_clue_r_48.png"),
                       ("U", "icon_clue_u_48.png")]}
    v4 = {k: Image.open(os.path.join(OUT, n))
          for k, n in [("H", "icon_clue_h_48_ai.png"), ("RA", "icon_clue_r_48_ai.png"),
                       ("U", "icon_clue_u_48_ai.png")]}
    v4_24 = {k: Image.open(os.path.join(OUT, n))
             for k, n in [("H", "icon_clue_h_24_ai.png"), ("RA", "icon_clue_r_24_ai.png"),
                          ("U", "icon_clue_u_24_ai.png")]}

    W, strip_h, title_h = 1720, 230, 56
    sheet = Image.new("RGBA", (W, title_h + strip_h * 4 + 20), (18, 15, 10, 255))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), "G7 图标 v4 · AI 重绘（锚点=v3 程序化稿）vs v3 对比 · 2026-09-18",
           font=ImageFont.truetype(FONT_PATH, 27), fill=(220, 200, 150))
    labels = {"H": "H 放大镜", "RA": "R 钥匙", "U": "U 问号"}

    def row(y, keys, src, x0=30, gap=170, sub=""):
        x = x0
        for k in keys:
            sheet.alpha_composite(src[k], (x, y))
            d.text((x - 4, y + src[k].size[1] + 5), labels[k] + sub,
                   font=ImageFont.truetype(FONT_PATH, 16), fill=(200, 190, 160))
            x += max(gap, src[k].size[0] + 24)

    y0 = title_h
    d.text((20, y0 + 4), "① 48px 并排：上=v3 程序化线条版 ／ 下=v4 AI 厚涂重绘版", 24,
           fill=(235, 210, 150)) if False else d.text(
        (20, y0 + 4), "① 48px：上排 v3 程序化 ／ 下排 v4 AI 重绘（同底对齐）",
        font=ImageFont.truetype(FONT_PATH, 24), fill=(235, 210, 150))
    row(y0 + 40, ["H", "RA", "U"], v3, gap=200)
    row(y0 + 110, ["H", "RA", "U"], v4, gap=200, sub=" ·AI")

    # ② 页签底合成对比
    y1 = y0 + strip_h
    d.text((20, y1 + 4), "② 真实页签切图合成（idle 底 · 左 v3 / 右 v4）",
           font=ImageFont.truetype(FONT_PATH, 24), fill=(235, 210, 150))
    tab = Image.open(os.path.join(BASE, "YYZA", "game", "images", "ui",
                                  "ui_notebook_tab_idle.png")).convert("RGBA")
    tx, ty = 30, y1 + 44
    for tag_src, tag in [(v3, "v3"), (v4, "v4")]:
        d.text((tx, ty), f"[{tag}]", font=ImageFont.truetype(FONT_PATH, 15),
               fill=(150, 140, 110))
        x = tx
        for k, label in [("H", "案件线索"), ("RA", "推理钥匙"), ("U", "未解之物")]:
            t = tab.copy()
            mini = tag_src[k].resize((24, 24), Image.LANCZOS)
            t.alpha_composite(mini, (16, 16))
            ImageDraw.Draw(t).text((52, 14), label,
                                   font=ImageFont.truetype(FONT_PATH, 24), fill=(214, 200, 160))
            sheet.alpha_composite(t, (x, ty + 20))
            x += 250
        ty += 82

    # ③ 24px AI 版
    y2 = y1 + strip_h
    d.text((20, y2 + 4), "③ v4 AI 版 24px 实际显示（厚涂在 24px 下的表现）",
           font=ImageFont.truetype(FONT_PATH, 24), fill=(235, 210, 150))
    x = 30
    for k in ["H", "RA", "U"]:
        sheet.alpha_composite(v4_24[k], (x, y2 + 46))
        x += 60
    x += 30
    for k in ["H", "RA", "U"]:
        big = v4_24[k].resize((96, 96), Image.NEAREST)
        sheet.alpha_composite(big, (x, y2 + 22))
        x += 116

    # ④ 纯底大图检视
    y3 = y2 + strip_h
    d.text((20, y3 + 4), "④ v4 大图检视（128px · 看清厚涂细节与 AI 瑕疵）",
           font=ImageFont.truetype(FONT_PATH, 24), fill=(235, 210, 150))
    x = 30
    for k in ["H", "RA", "U"]:
        big = v4[k].resize((128, 128), Image.LANCZOS)
        card = Image.new("RGBA", (136, 136), (28, 24, 17, 255))
        card.alpha_composite(big, (4, 4))
        sheet.alpha_composite(card, (x, y3 + 40))
        x += 150

    p = os.path.join(BASE, "outputs", "icons_小样对比_20260918_v4.png")
    sheet.convert("RGB").save(p)
    return p


if __name__ == "__main__":
    made = make_all()
    for k, v in made.items():
        print("生成:", v)
    print("对比图:", make_contact_sheet(made))
