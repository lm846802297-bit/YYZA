#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（gen_ui_cuts 族）——已被 `gen_ui_cuts_p1.py` 取代，⛔ 勿改（仅存档/溯源用）。
tools/gen_ui_cuts.py —— 《有翼之暗》UI 切图（程序化生成版, 2026-09-12）

背景：ImageGen 额度 429 全局耗尽 → UI 切图改由本脚本 PIL 程序化生成（零积分、像素级可控）。
规格：docs/02_系统设计/UI切图规格清单.md；落位 YYZA/game/images/ui/；
风格锚点：暗黑哥特写实 · 低饱和暗色 · 暗金(#b8924a/#d9b86a)描边做旧 · 黑铁/羊皮纸材质。
本批产出 P0 级（对话底框/名牌/标题与主菜单背景/手帐面板/页签/详情卡/按钮）+ 终局 vignette。
AI 厚涂纹理版（同名替换）待配额恢复后可无缝覆盖。

命名全部符合清单：ui_{模块}_{元素}_{状态}.png（全 ASCII）。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "YYZA", "game", "images", "ui")

# ---- 调色板（与 gui.rpy accent #b8924a 严格一致）----
GOLD = (184, 146, 74)
GOLD_LIGHT = (217, 184, 106)
GOLD_DARK = (107, 84, 48)
PARCH = (233, 226, 210)
DARK_BG = (18, 16, 9)
DARK_2 = (30, 26, 16)

rng = random.Random(1234)  # 固定种子，可复现


def grain(arr, strength=6):
    """羊皮纸/皮革噪点做旧（numpy 固定种子，可复现）"""
    npr = np.random.default_rng(20260912)
    noise = (npr.integers(0, 256, arr.shape[:2], dtype=np.int32) - 127.5) * strength / 127.5
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c].astype(float) + noise, 0, 255)
    return np.clip(arr, 0, 255).astype(np.uint8)


def rounded_rect(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def make_panel(w, h, radius=14, bg=(24, 21, 13, 236), line=GOLD,
               line_w=2, inner="inner" ):
    """圆角暗金描边面板（含 alpha），带羊皮纸噪点"""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rounded_rect(d, (2, 2, w - 3, h - 3), radius, fill=bg, outline=line, width=line_w)
    if inner:
        rounded_rect(d, (line_w + 6, line_w + 6, w - line_w - 7, h - line_w - 7),
                     max(4, radius - 4), outline=GOLD_DARK, width=1)
    arr = np.array(img)
    # 噪点只加在不透明区
    m = arr[:, :, 3] > 0
    npr = np.random.default_rng(20260912 + w * h)
    noise = (npr.integers(0, 256, arr.shape[:2], dtype=np.int32) - 127.5) * 5 / 127.5
    for c in range(3):
        arr[m, c] = np.clip(arr[m, c].astype(float) + noise[m], 0, 255)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def corner_ornament(d, c, s, r, size):
    """四角暗金尖角纹饰"""
    o = 14
    pts = []
    if c == 0:  # 左上
        dst = (o, r); src = (o, r + size); top = (o, r - size)
        pts = [(dst[0], dst[1]), (dst[0] + size, dst[1]), (dst[0] + size, dst[1] - size * 0.5),
               (dst[0] + size * 0.5, dst[1]), (src[0] + size, src[1] + size * 0.5)]
    elif c == 1:  # 右上
        dst = (s - o, r); src = (s - o, r + size)
        pts = [(dst[0], dst[1]), (dst[0] - size, dst[1]), (dst[0] - size, dst[1] - size * 0.5),
               (dst[0] - size * 0.5, dst[1]), (src[0] - size, src[1] + size * 0.5)]
    elif c == 2:  # 左下
        dst = (o, r); src = (o, r - size)
        pts = [(dst[0], dst[1]), (dst[0] + size, dst[1]), (dst[0] + size, dst[1] + size * 0.5),
               (dst[0] + size * 0.5, dst[1]), (src[0] + size, src[1] - size * 0.5)]
    else:  # 右下
        dst = (s - o, r); src = (s - o, r - size)
        pts = [(dst[0], dst[1]), (dst[0] - size, dst[1]), (dst[0] - size, dst[1] + size * 0.5),
               (dst[0] - size * 0.5, dst[1]), (src[0] - size, src[1] - size * 0.5)]
    d.line(pts, fill=GOLD, width=2, joint="curve")


def make_bg(w=1920, h=1080, crest=True):
    """标题/主菜单背景：深渐变 + 暗金细框 + 四角纹饰 + 中央纹章圆环 + vignette + 噪点"""
    img = Image.new("RGB", (w, h), (0, 0, 0))
    a = np.array(img).astype(float)
    yy = np.linspace(0, 1, h)[:, None]
    ww = np.linspace(0, 1, w)[None, :]
    base = np.zeros((h, w, 3))
    base[:, :, 0] = 22 + 10 * (1 - yy)
    base[:, :, 1] = 19 + 9 * (1 - yy)
    base[:, :, 2] = 13 + 7 * (1 - yy)
    # 中央微亮（聚光）
    cx, cy = w / 2, h * 0.44
    d2 = ((ww * w - cx) ** 2 / (w * 0.55) ** 2 + (yy * h - cy) ** 2 / (h * 0.55) ** 2)
    glow = np.exp(-d2) * 14
    for c in range(3):
        base[:, :, c] += glow
    # vignette（四边压暗）
    vx = np.clip((ww * w - cx) ** 2 / (w * 0.62) ** 2, 0, 1)
    vy = np.clip((yy * h - cy) ** 2 / (h * 0.62) ** 2, 0, 1)
    v = np.clip(vx + vy, 0, 1)
    for c in range(3):
        base[:, :, c] *= (1 - 0.55 * v)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    # 暗金细框 + 四角纹饰
    m = 46
    d.rectangle((m, m, w - m, h - m), outline=GOLD_DARK, width=2)
    d.rectangle((m + 5, m + 5, w - m - 5, h - m - 5), outline=GOLD, width=1)
    for c in range(4):
        corner_ornament(d, c, w, m, 26)
    # 中央纹章：同心圆环 + 暗翼剪影（简化：两条弧线 + 圆环）
    if crest:
        cx0, cy0 = w // 2, int(h * 0.44)
        for r0, col in ((150, GOLD_DARK), (132, GOLD), (110, (62, 52, 32))):
            d.ellipse((cx0 - r0, cy0 - r0, cx0 + r0, cy0 + r0), outline=col, width=2)
        # 暗翼：左右两片（用椭圆切片近似）
        d.ellipse((cx0 - 240, cy0 - 120, cx0 - 60, cy0 + 120), outline=GOLD_DARK, width=3)
        d.ellipse((cx0 + 60, cy0 - 120, cx0 + 240, cy0 + 120), outline=GOLD_DARK, width=3)
        d.ellipse((cx0 - 40, cy0 - 40, cx0 + 40, cy0 + 40), outline=GOLD_DARK, width=2)
    img = Image.fromarray(grain(np.array(img).astype(float), strength=5)).convert("RGB")
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    r = {}
    def save(name, im):
        p = os.path.join(OUT, name)
        im.save(p)
        r[name] = im.size

    # ---- 全屏背景 ----
    save("ui_title_bg.png", make_bg(crest=True))
    save("ui_mainmenu_bg.png", make_bg(crest=False))
    save("ui_ending_vignette.png",
         (lambda im: im)(Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))))

    # ---- 对话底框（九宫格用整图：暗底 + 暗金上沿，下贴底）----
    tb = Image.new("RGBA", (1920, 420), (0, 0, 0, 0))
    dt = ImageDraw.Draw(tb)
    dt.rectangle((0, 0, 1919, 419), fill=(16, 14, 9, 228))
    dt.line((10, 2, 1910, 2), fill=GOLD, width=2)
    dt.line((10, 5, 1910, 5), fill=GOLD_DARK, width=1)
    # 四角小饰
    for x0 in (10, 1910 - 40):
        for y0 in (8, 8):
            dt.arc((x0, y0, x0 + 40, y0 + 26), 180, 270, fill=GOLD, width=2)
            dt.arc((x0 - 26 + 40, y0, x0 + 40 + 26, y0 + 26), 270, 360, fill=GOLD, width=2)
    tb = Image.fromarray(grain(np.array(tb).astype(float), strength=4))
    save("ui_dialog_box.png", tb)

    # ---- 名牌（小牌，alpha，暗金描边）----
    save("ui_name_box.png", make_panel(132, 56, radius=10, bg=(20, 17, 11, 234),
                                       line=GOLD, line_w=2))

    # ---- 手帐面板 / 页签 / 详情卡 ----
    save("ui_notebook_panel.png", make_panel(1180, 720, radius=16,
                                             bg=(18, 16, 10, 240), line=GOLD, line_w=2))
    save("ui_notebook_detail.png", make_panel(600, 560, radius=12,
                                              bg=(22, 19, 12, 236), line=GOLD_DARK, line_w=1))
    save("ui_notebook_tab_idle.png", make_panel(240, 56, radius=8,
                                                bg=(24, 20, 13, 220), line=(84, 68, 40, 255), line_w=1))
    save("ui_notebook_tab_sel.png", make_panel(240, 56, radius=8,
                                               bg=(34, 28, 16, 240), line=GOLD, line_w=2))

    # ---- 按钮 idle/hover/selected（暗金描边铜牌）----
    save("ui_title_btn_idle.png", make_panel(320, 58, radius=9, bg=(24, 20, 13, 220),
                                             line=(84, 68, 40, 255), line_w=1))
    save("ui_title_btn_hover.png", make_panel(320, 58, radius=9, bg=(36, 29, 17, 240),
                                              line=GOLD, line_w=2))
    save("ui_mm_btn_idle.png", make_panel(280, 54, radius=9, bg=(24, 20, 13, 220),
                                          line=(84, 68, 40, 255), line_w=1))
    save("ui_mm_btn_hover.png", make_panel(280, 54, radius=9, bg=(36, 29, 17, 240),
                                           line=GOLD, line_w=2))
    save("ui_mm_btn_selected.png", make_panel(280, 54, radius=9, bg=(41, 33, 19, 245),
                                              line=GOLD_LIGHT, line_w=2))

    for k, v in r.items():
        print(f"  {k}: {v[0]}x{v[1]}")
    print(f"\n共 {len(r)} 张 → {OUT}")


if __name__ == "__main__":
    main()