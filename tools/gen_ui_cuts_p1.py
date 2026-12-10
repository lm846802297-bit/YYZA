#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
★ 当前版本（gen_ui_cuts 族）——改本族请改这里；历史版本仅存档，⛔ 勿改。
tools/gen_ui_cuts_p1.py —— 《有翼之暗》UI 切图补全 P1/P2（2026-09-15）

风格与 tools/gen_ui_cuts.py 完全同源（复用其 make_panel / grain / 调色板），
补齐 docs/02_系统设计/UI切图规格清单.md 剩余缺口：
  ui_slot / ui_page_btn_{idle,hover} / ui_pref_panel / ui_slider(+thumb)
  ui_check_{off,on} / ui_history_panel / ui_confirm_panel / ui_quick_{idle,hover}
  ui_timeline_panel / ui_genealogy_panel / ui_scrollbar(+thumb) / ui_bar

风格锚点（v3 美术圣经 §1 + UI切图规格清单 §二）：
  暗黑哥特写实厚涂 · 低饱和暗色 · 暗金(#b8924a/#d9b86a)描边做旧 · 黑铁/羊皮纸材质。
落位 YYZA/game/images/ui/（命名 ui_{模块}_{元素}_{状态}.png，全 ASCII）。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import numpy as np
from PIL import Image, ImageDraw

# 复用既有切图脚本的风格函数与调色板（import 顶层无副作用，main 受 __main__ 保护）
from gen_ui_cuts import make_panel, grain, GOLD, GOLD_LIGHT, GOLD_DARK, DARK_BG

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "YYZA", "game", "images", "ui")


def capsule_bar(w, h, fill, line=GOLD, line_w=1, pad=2):
    """横向胶囊条（滑块底槽 / 进度条）：暗底 + 暗金细描边 + 羊皮纸噪点"""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = h // 2
    d.rounded_rectangle((pad, pad, w - 1 - pad, h - 1 - pad), radius=r,
                        fill=fill, outline=line, width=line_w)
    arr = np.array(img)
    m = arr[:, :, 3] > 0
    npr = np.random.default_rng(20260912 + w * h)
    noise = (npr.integers(0, 256, arr.shape[:2], dtype=np.int32) - 127.5) * 5 / 127.5
    for c in range(3):
        arr[m, c] = np.clip(arr[m, c].astype(float) + noise[m], 0, 255)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def v_scrollbar(w=12, h=240):
    """纵向滚动条底槽：竖直胶囊 + 上下圆端"""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = w // 2
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius=r, fill=(26, 22, 14, 220),
                        outline=GOLD_DARK, width=1)
    return Image.fromarray(grain(np.array(img).astype(float), strength=5))


def v_scrollbar_thumb(w=12, h=60):
    """纵向滚动条滑块柄：暗金圆端条"""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = w // 2
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius=r, fill=(41, 33, 19, 245),
                        outline=GOLD, width=2)
    return Image.fromarray(grain(np.array(img).astype(float), strength=5))


def check_box(size=44, on=False):
    """开关：44×44 圆角方框 + 中心 ●（on 亮金 / off 暗灰）"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if on:
        bg = (38, 30, 17, 245)
        line = GOLD
        dot = GOLD_LIGHT
    else:
        bg = (26, 22, 14, 220)
        line = (84, 68, 40, 255)
        dot = (85, 85, 85, 255)
    d.rounded_rectangle((2, 2, size - 3, size - 3), radius=8, fill=bg, outline=line, width=2)
    d.ellipse((size // 2 - 6, size // 2 - 6, size // 2 + 6, size // 2 + 6), fill=dot)
    return Image.fromarray(grain(np.array(img).astype(float), strength=5))


def slot_box(w=414, h=309, line=GOLD, line_w=2, bg=(22, 19, 12, 238)):
    """存档槽位框：暗金描边面板 + 上方缩略图区（内框分隔线）"""
    img = make_panel(w, h, radius=10, bg=bg, line=line, line_w=line_w)
    d = ImageDraw.Draw(img)
    # 缩略图区（上 216px）内框：暗金暗线
    d.rounded_rectangle((14, 14, w - 15, 230), radius=6, outline=GOLD_DARK, width=1)
    # 缩略图区与信息区之间细饰线
    d.line((18, 240, w - 19, 240), fill=(107, 84, 48, 255), width=1)
    return img


ICON_SIZE = 48
ICON_W = 2


def icon_canvas():
    img = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def draw_icon(name):
    """快捷栏线描图标（暗金 2px，48 档，v3.6 §3.1.2）：几何线描，不引入新色相"""
    img, d = icon_canvas()
    c, c2 = GOLD, GOLD_LIGHT  # 主描边 / 高光
    if name == "back":            # 左向箭头
        d.line((38, 24, 12, 24), fill=c, width=ICON_W)
        d.polygon([(12, 24), (25, 12), (25, 36)], fill=c)
    elif name == "auto":          # 圆环 + 右三角
        d.ellipse((8, 8, 40, 40), outline=c, width=ICON_W)
        d.polygon([(27, 17), (38, 24), (27, 31)], fill=c2)
    elif name == "fastforward":   # 双右三角
        d.polygon([(12, 15), (28, 24), (12, 33)], fill=c)
        d.polygon([(25, 15), (41, 24), (25, 33)], fill=c2)
    elif name == "history":       # 时钟：圆 + 指针
        d.ellipse((8, 8, 40, 40), outline=c, width=ICON_W)
        d.line((24, 24, 24, 15), fill=c2, width=ICON_W)
        d.line((24, 24, 32, 28), fill=c2, width=ICON_W)
        d.ellipse((22, 22, 26, 26), fill=c2)
    elif name == "save":          # 软盘：矩形 + 顶部缺口 + 标签
        d.rounded_rectangle((9, 8, 39, 40), radius=3, outline=c, width=ICON_W)
        d.line((9, 20, 39, 20), fill=c, width=ICON_W)
        d.rectangle((20, 8, 28, 20), outline=c2, width=ICON_W)
        d.line((15, 28, 33, 28), fill=c, width=ICON_W)
        d.line((15, 34, 30, 34), fill=c, width=ICON_W)
    elif name == "load":          # 打开的文档：卷角页
        d.polygon([(10, 12), (33, 12), (38, 17), (38, 40), (10, 40)], outline=c, width=ICON_W)
        d.line((10, 12, 10, 40), fill=c, width=ICON_W)
        d.line((33, 12, 33, 17), fill=c, width=ICON_W)
        d.line((38, 17, 33, 17), fill=c, width=ICON_W)
        d.line((16, 22, 32, 22), fill=c2, width=ICON_W)
        d.line((16, 28, 32, 28), fill=c2, width=ICON_W)
        d.line((16, 34, 28, 34), fill=c2, width=ICON_W)
    elif name == "settings":      # 齿轮：圆环 + 四齿
        d.ellipse((12, 12, 36, 36), outline=c, width=ICON_W + 1)
        d.ellipse((20, 20, 28, 28), outline=c2, width=ICON_W)
        for (x0, y0, x1, y1) in ((21, 4, 27, 12), (36, 21, 44, 27),
                                 (21, 36, 27, 44), (4, 21, 12, 27)):
            d.rectangle((x0, y0, x1, y1), outline=c, width=ICON_W)
    elif name == "close":         # ✕
        d.line((13, 13, 35, 35), fill=c, width=ICON_W + 1)
        d.line((35, 13, 13, 35), fill=c, width=ICON_W + 1)
    elif name == "exit":          # 门框 + 右出箭头
        d.rounded_rectangle((8, 8, 40, 40), radius=3, outline=c, width=ICON_W)
        d.line((8, 22, 8, 40), fill=c, width=ICON_W)
        d.line((8, 22, 18, 22), fill=c, width=ICON_W)
        d.line((24, 24, 40, 24), fill=c2, width=ICON_W)
        d.polygon([(36, 24), (29, 17), (29, 31)], fill=c2)
    else:
        raise ValueError(f"unknown icon: {name}")
    return img


ICONS = ["back", "auto", "fastforward", "history", "save",
         "load", "settings", "close", "exit"]


def main():
    os.makedirs(OUT, exist_ok=True)
    r = {}
    def save(name, im):
        p = os.path.join(OUT, name)
        im.save(p)
        r[name] = im.size

    # ---- 存档 / 读档 ----
    save("ui_slot.png", slot_box(414, 309))
    save("ui_slot_hover.png", slot_box(414, 309, line=GOLD_LIGHT, line_w=2,
                                       bg=(28, 23, 14, 242)))
    save("ui_page_btn_idle.png", make_panel(60, 60, radius=8, bg=(24, 20, 13, 220),
                                            line=(84, 68, 40, 255), line_w=1))
    save("ui_page_btn_hover.png", make_panel(60, 60, radius=8, bg=(36, 29, 17, 240),
                                             line=GOLD, line_w=2))

    # ---- 设置 ----
    save("ui_pref_panel.png", make_panel(1180, 720, radius=16,
                                         bg=(18, 16, 10, 240), line=GOLD, line_w=2))
    save("ui_slider.png", capsule_bar(320, 14, fill=(42, 32, 24, 235)))
    save("ui_slider_thumb.png", make_panel(24, 38, radius=6, bg=(41, 33, 19, 245),
                                           line=GOLD, line_w=2))
    save("ui_check_off.png", check_box(44, on=False))
    save("ui_check_on.png", check_box(44, on=True))

    # ---- 历史 / 确认 ----
    save("ui_history_panel.png", make_panel(1000, 640, radius=14,
                                            bg=(18, 16, 10, 240), line=GOLD, line_w=2))
    save("ui_confirm_panel.png", make_panel(600, 240, radius=12,
                                            bg=(20, 17, 11, 242), line=GOLD, line_w=2))

    # ---- 快捷栏 ----
    save("ui_quick_idle.png", make_panel(96, 52, radius=8, bg=(24, 20, 13, 220),
                                         line=(84, 68, 40, 255), line_w=1))
    save("ui_quick_hover.png", make_panel(96, 52, radius=8, bg=(36, 29, 17, 240),
                                          line=GOLD, line_w=2))

    # ---- 手帐 · 时间轴 / 谱系图（替换 notebook.rpy 色块占位）----
    save("ui_timeline_panel.png", make_panel(900, 420, radius=14,
                                             bg=(18, 16, 10, 240), line=GOLD, line_w=2))
    save("ui_genealogy_panel.png", make_panel(760, 400, radius=14,
                                              bg=(18, 16, 10, 240), line=GOLD, line_w=2))

    # ---- 滚动条 / 进度条（尺寸对齐 gui.scrollbar_size=18 / gui.bar_size=38）----
    save("ui_scrollbar.png", v_scrollbar(18, 240))
    save("ui_scrollbar_thumb.png", v_scrollbar_thumb(18, 60))
    save("ui_bar.png", capsule_bar(320, 38, fill=(42, 32, 24, 235), line=GOLD_DARK))
    save("ui_bar_fill.png", capsule_bar(320, 38, fill=(74, 58, 30, 245), line=GOLD))

    # ---- 快捷栏图标（images/ui/icons/，v3.6 §3.1.3；放齐后 quick_icon_btn 自动启用）----
    ico_dir = os.path.join(OUT, "icons")
    os.makedirs(ico_dir, exist_ok=True)
    for name in ICONS:
        p = os.path.join(ico_dir, f"icon_{name}.png")
        draw_icon(name).save(p)
        r[f"icons/icon_{name}.png"] = (ICON_SIZE, ICON_SIZE)

    for k, v in r.items():
        print(f"  {k}: {v[0]}x{v[1]}")
    print(f"\n共 {len(r)} 张 → {OUT}")


if __name__ == "__main__":
    main()
