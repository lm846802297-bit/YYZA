#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/gen_logo.py — 《有翼之暗》主 Logo / 小 Logo 生成器（程序化，零 AI 痕迹）

依据：design/art-bible/v3.6_phase4_UI总设计_20260912.md §2.1
      design/art-bible/v3.3_phase4_字体与色盲规格.md（思源宋体 Light/Regular）

落位：
    YYZA/game/images/ui/ui_logo_main.png  (1200×280, PNG-24 alpha)
    YYZA/game/images/ui/ui_logo_small.png  ( 400×100, PNG-24 alpha)

用法：
    python tools/gen_logo.py
"""
from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---------- 路径 ----------
ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "YYZA" / "game"
FONT_LIGHT = GAME / "fonts" / "SourceHanSerifSC-Light.otf"
FONT_REGULAR = GAME / "fonts" / "SourceHanSerifSC-Regular.otf"
OUT_UI = GAME / "images" / "ui"
OUT_PREVIEW = ROOT / "outputs"
OUT_UI.mkdir(parents=True, exist_ok=True)
OUT_PREVIEW.mkdir(parents=True, exist_ok=True)

# ---------- 规格 ----------
MAIN_W, MAIN_H = 1200, 280
SMALL_W, SMALL_H = 400, 100

COLOR_TEXT = "#ece7dd"
COLOR_GOLD = "#b8924a"

TITLE    = "有翼之暗"
SUBTITLE = "DARK WINGS · THE MANOR MYSTERY"

# 主 Logo 视觉参数
TITLE_FONTSIZE = 140
SUB_FONTSIZE   = 22
WING_HALFSPAN  = 170   # 单侧翼展（横向，从中心到翼尖）
WING_LEN       = 46    # 单侧纵向高度（root 到 tip 的距离，即翅膀高度）
WING_TOP       = 8     # 翅膀最高点 y（tip 位置）
WING_FEATHERS  = 9     # 内部羽毛线条数
WING_GAP       = 44    # 两翼中央间隙
WING_TOP_BULGE = 22    # 上缘拱出量（越大越拱）
WING_BOT_BULGE = 12    # 下缘凸出量（越大越饱满）
TITLE_TY       = 96    # 主标题顶端 y
SUB_Y          = 236   # 副标题中线 y
DECOR_Y        = 264   # 底部装饰线 y
DECOR_L        = 340
DECOR_R        = 860


# =============================================================================
# 羽翼：填充的翅膀轮廓 + 内部羽毛线条
# =============================================================================
def _bezier(p0, p1, p2, n=32):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0]
        y = (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1]
        pts.append((x, y))
    return pts


def draw_wings(img, cx, top, half_span, wing_len,
               feather_count=12, color=COLOR_GOLD,
               gap=44, top_bulge=26, bot_bulge=14,
               ss=4):
    """一对对称的羽翼剪影，翼尖朝下：
    - 翼根 (root)：(cx+gap, top)              在上方，靠近中心
    - 翼尖 (tip)：(cx+half_span, top+wing_len) 在下方，远离中心
    - 上缘：从 root → tip  向上拱（top_bulge 越大上缘越拱）
    - 下缘：从 tip → root  向下凸（bot_bulge 越大翅膀越饱满）
    """
    layer = Image.new("RGBA", (img.width * ss, img.height * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    layer_cx = cx * ss
    layer_top = top * ss

    # 右翼关键点：翼根在上、翼尖在下
    root_x = layer_cx + gap * ss
    root_y = layer_top                        # 上方内侧（翼根）
    tip_x  = layer_cx + half_span * ss
    tip_y  = layer_top + wing_len * ss        # 下方外侧（翼尖）

    # 上缘：从 root → tip，控制点在直线上（向上拱）
    mid_x = (root_x + tip_x) / 2
    mid_y_straight = (root_y + tip_y) / 2
    top_ctrl = (mid_x, mid_y_straight - top_bulge * ss)
    top_curve = _bezier((root_x, root_y), top_ctrl, (tip_x, tip_y), 32)

    # 下缘：从 tip → root，控制点在直线下方（向下凸）
    bot_ctrl = (mid_x, mid_y_straight + bot_bulge * ss)
    bot_curve = _bezier((tip_x, tip_y), bot_ctrl, (root_x, root_y), 32)

    right_poly = top_curve + bot_curve
    d.polygon(right_poly, fill=color)

    # 左翼镜像
    left_poly = [(2 * layer_cx - x, y) for (x, y) in right_poly]
    d.polygon(left_poly, fill=color)

    # 内部羽毛线条（模拟羽枝，沿翼中轴向"下凸"方向偏离）
    line_w = max(1, int(1.2 * ss))
    for i in range(1, feather_count):
        t = i / feather_count
        x0 = root_x + (tip_x - root_x) * t
        y0 = root_y + (tip_y - root_y) * t
        x1 = root_x + (tip_x - root_x) * t * 0.98
        y1 = y0 + bot_bulge * ss * 0.30 * (1 - t) * (1 - (1 - t))
        d.line([(x0, y0), (x1, y1)], fill=color, width=line_w)
        d.line([(2 * layer_cx - x0, y0), (2 * layer_cx - x1, y1)],
               fill=color, width=line_w)

    layer = layer.resize((img.width, img.height), Image.LANCZOS)
    img.alpha_composite(layer)


# =============================================================================
# 底部装饰：细金线 + 两端小菱形 + 右侧鸦剪影
# =============================================================================
def draw_decorator(img, y, left, right, color=COLOR_GOLD, ss=4):
    layer = Image.new("RGBA", (img.width*ss, img.height*ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lw = 2 * ss

    # 鸦锚点：右侧线端内侧 26 px
    crow_x = right - 26
    gap    = 20

    # 装饰线（左半 + 右半，鸦的位置留空）
    d.line([(left*ss, y*ss),         ((crow_x-gap)*ss, y*ss)], fill=color, width=lw)
    d.line([((crow_x+gap)*ss, y*ss), (right*ss, y*ss)],       fill=color, width=lw)

    # 两端小菱形
    for ex in (left, right):
        d.polygon([
            ((ex-5)*ss, y*ss), (ex*ss, (y-5)*ss),
            ((ex+5)*ss, y*ss), (ex*ss, (y+5)*ss),
        ], fill=color)

    # 鸦剪影：身 + 尾扇 + 头 + 喙 + 羽冠
    # 身（略扁椭圆）
    d.ellipse([((crow_x-10)*ss, (y-4)*ss),
               ((crow_x+10)*ss, (y+4)*ss)], fill=color)
    # 尾扇
    d.polygon([
        ((crow_x+6)*ss, y*ss),
        ((crow_x+18)*ss, (y-4)*ss),
        ((crow_x+16)*ss, (y-2)*ss),
        ((crow_x+14)*ss, (y+2)*ss),
        ((crow_x+10)*ss, (y+3)*ss),
    ], fill=color)
    # 头
    d.ellipse([((crow_x-16)*ss, (y-6)*ss),
               ((crow_x-2)*ss,  (y+2)*ss)], fill=color)
    # 喙
    d.polygon([
        ((crow_x-16)*ss, y*ss),
        ((crow_x-24)*ss, (y+1)*ss),
        ((crow_x-16)*ss, (y+3)*ss),
    ], fill=color)
    # 羽冠
    d.polygon([
        ((crow_x-11)*ss, (y-6)*ss),
        ((crow_x-9)*ss,  (y-10)*ss),
        ((crow_x-7)*ss,  (y-5)*ss),
    ], fill=color)

    layer = layer.resize((img.width, img.height), Image.LANCZOS)
    img.alpha_composite(layer)


# =============================================================================
# 主 Logo
# =============================================================================
def build_main_logo():
    img = Image.new("RGBA", (MAIN_W, MAIN_H), (0, 0, 0, 0))

    draw_wings(img, cx=MAIN_W//2, top=WING_TOP,
               half_span=WING_HALFSPAN, wing_len=WING_LEN,
               feather_count=WING_FEATHERS,
               gap=WING_GAP,
               top_bulge=WING_TOP_BULGE, bot_bulge=WING_BOT_BULGE)

    d = ImageDraw.Draw(img)

    # 主标题
    font_title = ImageFont.truetype(str(FONT_LIGHT), TITLE_FONTSIZE)
    bbox = d.textbbox((0, 0), TITLE, font=font_title)
    tw = bbox[2] - bbox[0]
    tx = (MAIN_W - tw) // 2 - bbox[0]
    ty = TITLE_TY - bbox[1]
    d.text((tx, ty), TITLE, font=font_title,
           fill=COLOR_TEXT, stroke_width=3, stroke_fill=COLOR_GOLD)

    # 副标题
    font_sub = ImageFont.truetype(str(FONT_REGULAR), SUB_FONTSIZE)
    d.text((MAIN_W // 2, SUB_Y), SUBTITLE, font=font_sub,
           fill=COLOR_GOLD, anchor="mm", spacing=3)

    # 装饰
    draw_decorator(img, y=DECOR_Y, left=DECOR_L, right=DECOR_R)
    return img


# =============================================================================
# 小 Logo
# =============================================================================
def build_small_logo():
    img = Image.new("RGBA", (SMALL_W, SMALL_H), (0, 0, 0, 0))
    draw_wings(img, cx=SMALL_W//2, top=2,
               half_span=54, wing_len=20, feather_count=8,
               gap=14, top_bulge=8, bot_bulge=4)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(FONT_LIGHT), 50)
    bbox = d.textbbox((0, 0), TITLE, font=font)
    tw = bbox[2] - bbox[0]
    tx = (SMALL_W - tw) // 2 - bbox[0]
    ty = 36 - bbox[1]
    d.text((tx, ty), TITLE, font=font,
           fill=COLOR_TEXT, stroke_width=1, stroke_fill=COLOR_GOLD)
    draw_decorator(img, y=88, left=110, right=290)
    return img


# =============================================================================
# 预览：叠在 title_bg 上 + 棋盘格小 Logo
# =============================================================================
def make_preview(main, small):
    bg_path = GAME / "images" / "ui" / "ui_title_bg.png"
    W = MAIN_W
    H = MAIN_H + 40 + SMALL_H + 40
    if bg_path.exists():
        bg = Image.open(bg_path).convert("RGBA").resize((W, MAIN_H), Image.LANCZOS)
        canvas = Image.new("RGBA", (W, H), (12, 10, 7, 255))
        canvas.alpha_composite(bg, (0, 0))
    else:
        canvas = Image.new("RGBA", (W, H), (18, 16, 9, 255))
    canvas.alpha_composite(main, (0, 0))

    y_off = MAIN_H + 20
    sq = 14
    d = ImageDraw.Draw(canvas)
    for yy in range(0, SMALL_H + 20, sq):
        for xx in range(0, W, sq):
            if ((xx // sq) + (yy // sq)) % 2 == 0:
                continue
            d.rectangle([(xx, y_off+yy), (xx+sq-1, y_off+yy+sq-1)],
                        fill=(26, 22, 14, 255))
    canvas.alpha_composite(small, ((W-SMALL_W)//2, y_off+10))
    return canvas


def main():
    m = build_main_logo()
    p1 = OUT_UI / "ui_logo_main.png"
    m.save(p1)
    print(f"[OK] 主 Logo → {p1}  ({m.width}×{m.height})")

    s = build_small_logo()
    p2 = OUT_UI / "ui_logo_small.png"
    s.save(p2)
    print(f"[OK] 小 Logo → {p2}  ({s.width}×{s.height})")

    prev = make_preview(m, s)
    pp = OUT_PREVIEW / "logo_preview.png"
    prev.save(pp)
    print(f"[OK] 预览 → {pp}  ({prev.width}×{prev.height})")


if __name__ == "__main__":
    main()
