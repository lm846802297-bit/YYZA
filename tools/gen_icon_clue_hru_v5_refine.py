#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
★ 当前版本（gen_icon_clue_hru 族）——改本族请改这里；历史版本仅存档，⛔ 勿改。
tools/gen_icon_clue_hru_v5_refine.py —— G7 图标 v5：AI 精修轮（2026-09-18）

v4.3 成套一致性识图挑出三处 → 以 v4.3 为锚点针对性 AI 重绘（v5）：
  1. 光源统一左上（v4.3 问号高光在右上，与另两枚不一致）
  2. 钥匙齿部改几何钩形（v4.3 AI 把齿刻成了"JK"字母形状）
  3. 问号改哑光紫金属（v4.3 偏粉、有杂色，与金属语言不搭）
后处理链（整合 v4.1~v4.3 全部教训，全自动）：
  列剖面切分 → max 通道色键（自适应）→ 紧裁方 pad → 48/24
  → 问号体量对齐 42px → 24 版硬化（gamma 0.45）＋ 1px 投影
输出：outputs/icons_小样_20260918_v5/ ＋ outputs/icons_小样对比_20260918_v5.png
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
                      "ui-1-2-3-5a3a5a-875787-000000-1789729018443-1.jpg")
V43 = os.path.join(BASE, "outputs", "icons_小样_20260918_v43")
UI_DIR = os.path.join(BASE, "YYZA", "game", "images", "ui")
OUT = os.path.join(BASE, "outputs", "icons_小样_20260918_v5")
os.makedirs(OUT, exist_ok=True)
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"

TARGET_H = 42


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


def soft_extract(img_rgb, box):
    crop = img_rgb.crop(box).convert("RGB")
    arr = np.array(crop).astype(float)
    mx = arr.max(axis=2)
    body = mx[mx > 60]
    hi = max(80.0, float(np.percentile(body, 85)) if body.size else 80.0)
    lo = min(35.0, hi * 0.35)
    alpha = np.clip((mx - lo) / (hi - lo), 0, 1) * 255
    a_img = Image.fromarray(alpha.astype(np.uint8), "L")
    a_img = a_img.filter(ImageFilter.MedianFilter(5))
    a_img = a_img.filter(ImageFilter.GaussianBlur(0.6))
    rgba = crop.convert("RGBA")
    rgba.putalpha(a_img)
    return rgba


def tight_square(img, pad_ratio=0.05):
    bbox = img.getchannel("A").getbbox()
    if not bbox:
        return img
    img = img.crop(bbox)
    w, h = img.size
    side = int(max(w, h) * (1 + pad_ratio * 2))
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.alpha_composite(img, ((side - w) // 2, (side - h) // 2))
    return sq


def align_height(img48, target=TARGET_H):
    """按 alpha>10 bbox 高度对齐 target（问号体量修正，v4.3 同款）。"""
    a = np.array(img48)[:, :, 3]
    ys, xs = np.where(a > 10)
    crop = img48.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    w, h = crop.size
    nw = max(1, round(w * target / h))
    up = crop.resize((nw, target), Image.LANCZOS)
    sq = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    sq.alpha_composite(up, ((48 - nw) // 2, (48 - target) // 2))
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
    src = Image.open(AI_SRC)
    segs = segment_three(src)
    print("切分区段:", segs)
    made = {}
    for (x0, x1), tag in zip(segs, ["h", "r", "u"]):
        rgba = soft_extract(src, (x0, 0, x1, src.size[1]))
        sq = tight_square(rgba)
        if tag == "u":
            i48 = align_height(sq.resize((48, 48), Image.LANCZOS))
        else:
            i48 = sq.resize((48, 48), Image.LANCZOS)
        i48.save(os.path.join(OUT, f"icon_clue_{tag}_48_ai.png"))
        made[f"{tag}_48"] = os.path.join(OUT, f"icon_clue_{tag}_48_ai.png")
        i24 = add_shadow(harden(i48.resize((24, 24), Image.LANCZOS)))
        i24.save(os.path.join(OUT, f"icon_clue_{tag}_24_ai.png"))
        made[f"{tag}_24"] = os.path.join(OUT, f"icon_clue_{tag}_24_ai.png")
    shutil.copy2(AI_SRC, os.path.join(OUT, "_ai_raw.jpg"))
    return made


def _font(size):
    return ImageFont.truetype(FONT_PATH, size)


def make_contact_sheet():
    v43_48 = {k: Image.open(os.path.join(V43, n)) for k, n in
              [("H", "icon_clue_h_48_ai.png"), ("RA", "icon_clue_r_48_ai.png"), ("U", "icon_clue_u_48_ai.png")]}
    v5_48 = {k: Image.open(os.path.join(OUT, n)) for k, n in
             [("H", "icon_clue_h_48_ai.png"), ("RA", "icon_clue_r_48_ai.png"), ("U", "icon_clue_u_48_ai.png")]}
    v5_24 = {k: Image.open(os.path.join(OUT, n)) for k, n in
             [("H", "icon_clue_h_24_ai.png"), ("RA", "icon_clue_r_24_ai.png"), ("U", "icon_clue_u_24_ai.png")]}
    labels = {"H": "H 放大镜", "RA": "R 钥匙", "U": "U 问号"}

    W, strip_h, title_h = 1720, 260, 56
    sheet = Image.new("RGBA", (W, title_h + strip_h * 3 + 20), (18, 15, 10, 255))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), "G7 图标 v5 · AI 精修（光源统一左上 / 齿部去字母 / 问号紫金属）vs v4.3 · 2026-09-18",
           font=_font(26), fill=(220, 200, 150))

    def row(y, keys, src, x0, gap=170):
        x = x0
        for k in keys:
            sheet.alpha_composite(src[k], (x, y))
            d.text((x - 4, y + src[k].size[1] + 5), labels[k], font=_font(15), fill=(200, 190, 160))
            x += max(gap, src[k].size[0] + 20)

    y0 = title_h
    d.text((20, y0 + 4), "① 48px：上排 v4.3（保底）／ 下排 v5 精修（择优）",
           font=_font(24), fill=(235, 210, 150))
    row(y0 + 36, ["H", "RA", "U"], v43_48, 30)
    row(y0 + 130, ["H", "RA", "U"], v5_48, 30)

    y1 = y0 + strip_h
    d.text((20, y1 + 4), "② 24px 色卡对比：左 v4.3 ／ 右 v5",
           font=_font(24), fill=(235, 210, 150))
    x = 30
    for src_set, tag, col in [(v43_48, "v4.3", (150, 140, 110)), (v5_24, "v5", (150, 180, 130))]:
        d.text((x, y1 + 42), f"[{tag}]", font=_font(15), fill=col)
        xx = x
        for k in ["H", "RA", "U"]:
            card = Image.new("RGBA", (32, 32), (28, 24, 17, 255))
            card.alpha_composite(src_set[k].resize((24, 24), Image.LANCZOS), (4, 4))
            sheet.alpha_composite(card, (xx, y1 + 66))
            xx += 40
        x += 190

    y2 = y1 + strip_h
    d.text((20, y2 + 4), "③ v5 128px 大图检视（光源方向 / 齿部细节 / 问号材质）",
           font=_font(24), fill=(235, 210, 150))
    x = 30
    for k in ["H", "RA", "U"]:
        big = v5_48[k].resize((128, 128), Image.LANCZOS)
        card = Image.new("RGBA", (136, 136), (28, 24, 17, 255))
        card.alpha_composite(big, (4, 4))
        sheet.alpha_composite(card, (x, y2 + 40))
        x += 150
    tab = Image.open(os.path.join(UI_DIR, "ui_notebook_tab_idle.png")).convert("RGBA")
    x = 520
    for k, label in [("H", "案件线索"), ("RA", "推理钥匙"), ("U", "未解之物")]:
        t = tab.copy()
        t.alpha_composite(v5_24[k].resize((24, 24), Image.LANCZOS), (16, 16))
        ImageDraw.Draw(t).text((52, 14), label, font=_font(24), fill=(214, 200, 160))
        sheet.alpha_composite(t, (x, y2 + 70))
        x += 250

    p = os.path.join(BASE, "outputs", "icons_小样对比_20260918_v5.png")
    sheet.convert("RGB").save(p)
    return p


if __name__ == "__main__":
    made = make_all()
    for k, v in made.items():
        print("生成:", v)
    print("对比图:", make_contact_sheet())
