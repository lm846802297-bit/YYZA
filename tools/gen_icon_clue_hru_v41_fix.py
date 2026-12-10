#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（gen_icon_clue_hru 族）——已被 `gen_icon_clue_hru_v5_refine.py` 取代，⛔ 勿改（仅存档/溯源用）。
tools/gen_icon_clue_hru_v41_fix.py —— G7 图标 v4.1：24px 发糊修复轮（2026-09-18）

主人目检发现：v4 条带③ 24px AI 版发糊（问号几乎隐形）。根因三 diagnosed：
  A.（主因·bug）v4 软抠底用「亮度色键」22~90 过渡区——暗紫问号 #5A3A5A 亮度约 71
    正落区间内，主体 alpha 被压至 ~70%，缩 24 后惨淡。→ 改「最大通道色键」
    （黑底 max 通道 <40，问号 max=90、钥匙 max=154、放大镜 max=232，对暗色公平），
    且按每枚图标本体 max 值自适应上限。
  B. 厚涂渐变边缩 24 被平均化成雾。→ 24 版专项：alpha 主体硬化（gamma）＋
    UnsharpMask 轻锐化，48 版保留原质感。
  C. 边缘柔化 GaussianBlur 1.2 在小尺寸占比过大。→ 降为 0.6。
输出：outputs/icons_小样_20260918_v41/ ＋ outputs/icons_小样对比_20260918_v41.png
（v4 目录原样留档）
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AI_SRC = os.path.join(BASE, "outputs", "icons_小样_20260918_v4", "_ai_raw.jpg")
V4_DIR = os.path.join(BASE, "outputs", "icons_小样_20260918_v4")
V3_DIR = os.path.join(BASE, "outputs", "icons_小样_20260918_v3")
OUT = os.path.join(BASE, "outputs", "icons_小样_20260918_v41")
os.makedirs(OUT, exist_ok=True)

UI_DIR = os.path.join(BASE, "YYZA", "game", "images", "ui")
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"


# ---- 切分（与 v4 同逻辑）----
def segment_three(img):
    arr = np.array(img.convert("RGB")).astype(int)
    col_score = (arr.max(axis=2) > 45).sum(axis=0)
    smooth = np.convolve(col_score, np.ones(15) / 15, mode="same")
    active = smooth > max(3, smooth.max() * 0.06)
    segs, start = [], None
    for i, v in enumerate(active):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start > img.size[0] * 0.08:
                segs.append((start, i))
            start = None
    if start is not None:
        segs.append((start, len(active)))
    merged = []
    for s in segs:
        if merged and s[0] - merged[-1][1] < img.size[0] * 0.03:
            merged[-1] = (merged[-1][0], s[1])
        else:
            merged.append(list(s))
    merged = [tuple(m) for m in merged if m[1] - m[0] > img.size[0] * 0.08]
    assert len(merged) == 3, f"切分出 {len(merged)} 段：{merged}"
    return merged


# ---- v4.1 核心修复：最大通道色键 ----
def soft_extract_v41(img_rgb, box):
    """max 通道色键（对暗色图标公平）＋轻柔化。"""
    crop = img_rgb.crop(box).convert("RGB")
    arr = np.array(crop).astype(float)
    mx = arr.max(axis=2)                       # 每像素三通道最大值
    # 自适应上限：该区段内非黑主体（mx>60）的 85 分位 max 值，至少 80
    body = mx[mx > 60]
    hi = max(80.0, float(np.percentile(body, 85)) if body.size else 80.0)
    lo = min(35.0, hi * 0.35)                  # 黑底噪点 <35 全透
    alpha = np.clip((mx - lo) / (hi - lo), 0, 1) * 255
    a_img = Image.fromarray(alpha.astype(np.uint8), "L")
    a_img = a_img.filter(ImageFilter.MedianFilter(5))
    a_img = a_img.filter(ImageFilter.GaussianBlur(0.6))   # C：柔化减半
    rgba = crop.convert("RGBA")
    rgba.putalpha(a_img)
    return rgba


def harden_24(img24):
    """24 版专项：alpha 主体硬化（半透明雾 → 实心）＋颜色轻锐化。"""
    arr = np.array(img24).astype(float)
    a = arr[:, :, 3] / 255.0
    # gamma 0.55：0.7 → 0.84，0.5 → 0.68；主体（≥0.9）基本拉满
    a = np.power(a, 0.55)
    a = np.clip((a - 0.25) / 0.75, 0, 1)       # 底部截断残雾
    arr[:, :, 3] = a * 255
    out = Image.fromarray(arr.astype(np.uint8), "RGBA")
    # 颜色锐化（只动 RGB 通道观感，不碰 alpha）
    rgb = out.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.2, percent=90, threshold=2))
    out = rgb.convert("RGBA")
    out.putalpha(Image.fromarray(arr[:, :, 3].astype(np.uint8), "L"))
    return out


def tight_square(img, pad_ratio=0.06):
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
    made = {}
    for (x0, x1), tag in zip(segs, ["h", "r", "u"]):
        rgba = soft_extract_v41(src, (x0, 0, x1, src.size[1]))
        sq = tight_square(rgba)
        i48 = sq.resize((48, 48), Image.LANCZOS)
        i24_src = sq.resize((64, 64), Image.LANCZOS).resize((24, 24), Image.LANCZOS)
        i24 = harden_24(i24_src)
        i48.save(os.path.join(OUT, f"icon_clue_{tag}_48_ai.png"))
        i24.save(os.path.join(OUT, f"icon_clue_{tag}_24_ai.png"))
        made[f"{tag}_48"], made[f"{tag}_24"] = (
            os.path.join(OUT, f"icon_clue_{tag}_48_ai.png"),
            os.path.join(OUT, f"icon_clue_{tag}_24_ai.png"))
    return made


def _font(size):
    return ImageFont.truetype(FONT_PATH, size)


def make_contact_sheet():
    v3 = {k: Image.open(os.path.join(V3_DIR, n)) for k, n in
          [("H", "icon_clue_h_48.png"), ("RA", "icon_clue_r_48.png"), ("U", "icon_clue_u_48.png")]}
    v4_old24 = {k: Image.open(os.path.join(V4_DIR, n)) for k, n in
                [("H", "icon_clue_h_24_ai.png"), ("RA", "icon_clue_r_24_ai.png"), ("U", "icon_clue_u_24_ai.png")]}
    v41_48 = {k: Image.open(os.path.join(OUT, n)) for k, n in
              [("H", "icon_clue_h_48_ai.png"), ("RA", "icon_clue_r_48_ai.png"), ("U", "icon_clue_u_48_ai.png")]}
    v41_24 = {k: Image.open(os.path.join(OUT, n)) for k, n in
              [("H", "icon_clue_h_24_ai.png"), ("RA", "icon_clue_r_24_ai.png"), ("U", "icon_clue_u_24_ai.png")]}
    labels = {"H": "H 放大镜", "RA": "R 钥匙", "U": "U 问号"}

    W, strip_h, title_h = 1720, 250, 56
    sheet = Image.new("RGBA", (W, title_h + strip_h * 3 + 20), (18, 15, 10, 255))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), "G7 图标 v4.1 · 24px 发糊修复（max 通道色键 + 主体硬化 + 轻锐化）· 2026-09-18",
           font=_font(27), fill=(220, 200, 150))

    def row(y, keys, src, x0, gap=150, sub=""):
        x = x0
        for k in keys:
            sheet.alpha_composite(src[k], (x, y))
            d.text((x - 4, y + src[k].size[1] + 5), labels[k] + sub,
                   font=_font(15), fill=(200, 190, 160))
            x += max(gap, src[k].size[0] + 20)

    y0 = title_h
    d.text((20, y0 + 4), "① 48px：v4.1 修复版（max 色键后暗色主体不再被压透明）",
           font=_font(24), fill=(235, 210, 150))
    row(y0 + 44, ["H", "RA", "U"], v41_48, 30, gap=170)

    y1 = y0 + strip_h
    d.text((20, y1 + 4), "② 24px 三方对比：左=v4 旧版（糊）· 中=v4.1 修复版 · 右=v3 程序化（参照）",
           font=_font(24), fill=(235, 210, 150))
    x = 30
    for src_set in [v4_old24, v41_24, v3]:
        for k in ["H", "RA", "U"]:
            card = Image.new("RGBA", (32, 32), (28, 24, 17, 255))
            card.alpha_composite(src_set[k].resize((24, 24), Image.LANCZOS), (4, 4))
            sheet.alpha_composite(card, (x, y1 + 44))
            x += 40
        x += 46
    d.text((30, y1 + 86), "← v4 旧(糊)", font=_font(14), fill=(160, 120, 110))
    d.text((196, y1 + 86), "← v4.1 修复", font=_font(14), fill=(150, 180, 130))
    d.text((362, y1 + 86), "← v3 参照", font=_font(14), fill=(150, 140, 110))

    y2 = y1 + strip_h
    d.text((20, y2 + 4), "③ 修复版 24px 放大检视（96px NEAREST）＋ 页签合成",
           font=_font(24), fill=(235, 210, 150))
    x = 30
    for k in ["H", "RA", "U"]:
        big = v41_24[k].resize((96, 96), Image.NEAREST)
        sheet.alpha_composite(big, (x, y2 + 40))
        x += 112
    tab = Image.open(os.path.join(UI_DIR, "ui_notebook_tab_idle.png")).convert("RGBA")
    x = 400
    for k, label in [("H", "案件线索"), ("RA", "推理钥匙"), ("U", "未解之物")]:
        t = tab.copy()
        t.alpha_composite(v41_24[k].resize((24, 24), Image.LANCZOS), (16, 16))
        ImageDraw.Draw(t).text((52, 14), label, font=_font(24), fill=(214, 200, 160))
        sheet.alpha_composite(t, (x, y2 + 60))
        x += 250

    p = os.path.join(BASE, "outputs", "icons_小样对比_20260918_v41.png")
    sheet.convert("RGB").save(p)
    return p


if __name__ == "__main__":
    made = make_all()
    for k, v in made.items():
        print("生成:", v)
    print("对比图:", make_contact_sheet())
