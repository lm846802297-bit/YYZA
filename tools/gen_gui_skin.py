#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""程序化生成《有翼之暗》暗金哥特 GUI 皮肤，替换 Ren'Py 默认蓝色皮肤。

策略：遍历 gui/ 下全部 png，按文件名判断元素类型，读取现有尺寸，
      重画同尺寸暗金哥特版并覆盖保存（尺寸天然正确 → 九宫格 borders 一定对得上）。

运行前已备份默认蓝色皮肤到 assets_archive/gui_default_blue_backup_20260913/。

调色板与 gui.rpy 一致：
  accent #b8924a / hover #e8cf9a / idle #9a8f7a / text #ece7dd / 暗底 #0d0a08 系。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image, ImageDraw
import os

GUI = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game\gui"

# ---- 调色板 ----
GOLD       = (184, 146, 74)     # #b8924a 描边
GOLD_HI    = (217, 184, 106)    # #d9b86a 高亮
GOLD_HOVER = (232, 207, 154)    # #e8cf9a hover
IDLE       = (154, 143, 122)    # #9a8f7a idle
TEXT       = (236, 231, 221)    # #ece7dd
DARK_BG    = (13, 10, 8)        # #0d0a08
PANEL      = (18, 16, 9)        # #121009
PANEL2     = (6, 5, 4)          # #060504


def new_canvas(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def rr(d, box, r, fill=None, outline=None, width=1):
    """圆角矩形封装"""
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


# ================= 元素生成函数（输入尺寸，输出 Image） =================

def gen_button(w, h, hover=False, quick=False):
    """通用按钮底：暗底 + 金色描边；hover 更亮 + 顶高光线"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    r = max(4, h // 4)
    edge = GOLD_HOVER if hover else GOLD
    width = 2 if hover else 1
    # 底部微微垫一层更深的影
    rr(d, (1, 2, w - 1, h - 1), r, fill=PANEL, outline=edge, width=width)
    if hover:
        # 顶部高光细线
        rr(d, (3, 2, w - 3, h // 2), r, outline=GOLD_HI, width=1)
    return im


def gen_choice(w, h, hover=False):
    """选择支：左右大留白（150px 羽翼装饰区）+ 中央圆角条"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    edge = GOLD_HOVER if hover else IDLE
    width = 2 if hover else 1
    pad = 150
    r = max(6, h // 3)
    rr(d, (pad, 2, w - pad, h - 2), r, fill=PANEL, outline=edge, width=width)
    # 左右羽翼装饰：三根向上翘的短羽线
    for side in (pad, w - pad):
        sx = -1 if side == pad else 1   # 左翼向左，右翼向右
        for i in range(3):
            y0 = h // 2 + (i - 1) * (h // 5)
            x0 = side + sx * 5
            x1 = side + sx * (16 + i * 7)
            y1 = h // 2 - (i - 1) * (h // 6) - 4
            d.line((x0, y0, x1, y1), fill=edge, width=2)
    return im


def gen_slot(w, h, hover=False):
    """存档槽：大圆角框 + 内缩略图区"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    edge = GOLD_HOVER if hover else GOLD
    width = 2 if hover else 1
    rr(d, (1, 1, w - 1, h - 1), 12, fill=PANEL2, outline=edge, width=width)
    # 内部缩略图占位区（暗色，略缩进）
    rr(d, (15, 15, w - 15, h - 15), 8, fill=DARK_BG, outline=IDLE, width=1)
    return im


def gen_check(w, h, selected=False):
    """勾选框（图标区 27px 宽，右侧 6px 边）"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    cx, cy = w // 2, h // 2
    s = min(w, h) // 3  # 方框半边长
    box = (cx - s, cy - s, cx + s, cy + s)
    if selected:
        rr(d, box, 3, fill=GOLD, outline=GOLD_HI, width=1)
        # 勾
        d.line((cx - s * 0.5, cy, cx - s * 0.15, cy + s * 0.4, cx + s * 0.5, cy - s * 0.4),
               fill=DARK_BG, width=max(2, s // 3), joint="curve")
    else:
        rr(d, box, 3, outline=IDLE, width=2)
    return im


def gen_radio(w, h, selected=False):
    """单选圆点"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    cx, cy = w // 2, h // 2
    r = min(w, h) // 4
    if selected:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=GOLD, outline=GOLD_HI, width=1)
        d.ellipse((cx - r // 3, cy - r // 3, cx + r // 3, cy + r // 3), fill=DARK_BG)
    else:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=IDLE, width=2)
    return im


def gen_bar(w, h):
    """进度条边框：暗轨道 + 金色描边"""
    horizontal = w >= h
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    r = min(w, h) // 6
    rr(d, (0, 0, w - 1, h - 1), r, fill=DARK_BG, outline=GOLD, width=1)
    return im


def gen_scrollbar_bar(w, h, hover=False):
    """滚动条轨道：细暗条"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    r = min(w, h) // 2
    fill = (30, 26, 20) if hover else (24, 20, 15)
    rr(d, (0, 0, w - 1, h - 1), r, fill=fill, outline=IDLE, width=1)
    return im


def gen_scrollbar_thumb(w, h, hover=False):
    """滚动条滑块：金色圆角条"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    r = min(w, h) // 2
    fill = GOLD_HOVER if hover else GOLD
    rr(d, (1, 1, w - 2, h - 2), r, fill=fill, outline=GOLD_HI if hover else GOLD_HI, width=1)
    return im


def gen_slider_bar(w, h, hover=False):
    """滑块轨道：略宽暗条 + 金色描边"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    r = min(w, h) // 2
    fill = (34, 30, 22) if hover else (26, 22, 16)
    rr(d, (0, 0, w - 1, h - 1), r, fill=fill, outline=GOLD, width=1)
    return im


def gen_slider_thumb(w, h, hover=False):
    """滑块手柄：金色窄条 + 高光"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    r = max(2, min(w, h) // 3)
    fill = GOLD_HOVER if hover else GOLD
    rr(d, (1, 1, w - 2, h - 2), r, fill=fill, outline=GOLD_HI, width=1)
    return im


def gen_frame(w, h):
    """通用框：暗底 + 金色描边"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    rr(d, (1, 1, w - 1, h - 1), 8, fill=PANEL, outline=GOLD, width=1)
    return im


def gen_textbox(w, h):
    """对话框底：半透明暗底 + 顶边金色细线（被 ui_dialog_box 替代，保持一致）"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, h), fill=(13, 10, 8, 150))
    d.line((0, 0, w, 0), fill=GOLD, width=2)
    return im


def gen_namebox(w, h):
    """人名框：小牌"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    rr(d, (1, 1, w - 1, h - 1), 5, fill=PANEL, outline=GOLD, width=1)
    return im


def gen_bubble(w, h, thought=False):
    """气泡 / 思考气泡"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    if thought:
        # 三个递减小圆
        for i, r in enumerate((14, 10, 7)):
            cx = w - 18 - i * 2
            cy = h - 12 + i * 6
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=GOLD, fill=PANEL, width=1)
    else:
        # 椭圆主体 + 尾巴
        d.ellipse((2, 2, w - 18, h - 18), outline=GOLD, fill=PANEL, width=2)
        d.polygon(((w - 22, h - 22), (w - 8, h - 8), (w - 16, h - 4)), fill=PANEL, outline=GOLD)
    return im


def gen_overlay(w, h, alpha=140):
    """全屏遮罩：暗色，中心略透"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, h), fill=(8, 6, 5, alpha))
    return im


def gen_notify(w, h):
    """通知框"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    rr(d, (1, 1, w - 1, h - 1), 8, fill=PANEL, outline=GOLD_HI, width=2)
    return im


def gen_skip(w, h):
    """跳过指示框"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    rr(d, (1, 1, w - 1, h - 1), 8, fill=PANEL2, outline=GOLD, width=1)
    return im


def gen_nvl(w, h):
    """NVL 全屏底"""
    im = new_canvas(w, h)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, h), fill=(10, 8, 6, 160))
    return im


def gen_window_icon(size):
    """窗口图标：哥特「翼 + 暗月」"""
    im = new_canvas(size, size)
    d = ImageDraw.Draw(im)
    # 深色圆角方形底
    rr(d, (0, 0, size - 1, size - 1), size // 5, fill=DARK_BG, outline=GOLD, width=3)
    cx = size // 2
    # 中央暗月（金色描边圆）
    mr = size // 6
    d.ellipse((cx - mr, cx - mr, cx + mr, cx + mr), outline=GOLD_HI, width=2)
    # 双翼：左右对称三根羽
    for side in (-1, 1):
        for i in range(3):
            y = size // 2 + (i - 1) * size // 8
            x0 = cx + side * (mr + 4)
            x1 = cx + side * (size // 2 - 6 - i * 6)
            y1 = size // 2 - (i - 1) * size // 7
            d.line((x0, y, x1, y1), fill=GOLD, width=3)
    return im


# ================= 类型判定 + 生成 =================

def classify(rel):
    """根据相对路径返回 (类型关键字, hover标志, 特殊标志)"""
    b = os.path.basename(rel)
    d = os.path.dirname(rel)
    hover = "hover" in b
    sel = "selected" in b

    if b == "window_icon.png":
        return ("icon", False, False)
    if d.endswith("button"):
        if "check" in b:
            return ("check", False, sel)
        if "radio" in b:
            return ("radio", False, sel)
        if "choice" in b:
            return ("choice", hover, False)
        if "slot" in b:
            return ("slot", hover, False)
        if "quick" in b:
            return ("quick", hover, False)
        return ("button", hover, False)
    if "/bar/" in d or d.endswith("/bar") or "bar/" in rel:
        if "bar/" in rel:
            return ("bar", False, False)
    if "scrollbar/" in rel:
        if b.endswith("_thumb.png"):
            return ("scroll_thumb", hover, False)
        return ("scroll_bar", hover, False)
    if "slider/" in rel:
        if b.endswith("_thumb.png"):
            return ("slider_thumb", hover, False)
        return ("slider_bar", hover, False)
    if b == "frame.png":
        return ("frame", False, False)
    if b == "textbox.png":
        return ("textbox", False, False)
    if b == "namebox.png":
        return ("namebox", False, False)
    if b == "bubble.png":
        return ("bubble", False, False)
    if b == "thoughtbubble.png":
        return ("thought", False, False)
    if b == "notify.png":
        return ("notify", False, False)
    if b == "skip.png":
        return ("skip", False, False)
    if b == "nvl.png":
        return ("nvl", False, False)
    if "overlay/" in rel:
        return ("overlay", False, False)
    if b in ("game_menu.png", "main_menu.png"):
        return ("overlay", False, False)
    return ("unknown", False, False)


def generate(kind, w, h, hover, sel):
    if kind == "button":
        return gen_button(w, h, hover)
    if kind == "quick":
        return gen_button(w, h, hover, quick=True)
    if kind == "choice":
        return gen_choice(w, h, hover)
    if kind == "slot":
        return gen_slot(w, h, hover)
    if kind == "check":
        return gen_check(w, h, sel)
    if kind == "radio":
        return gen_radio(w, h, sel)
    if kind == "bar":
        return gen_bar(w, h)
    if kind == "scroll_bar":
        return gen_scrollbar_bar(w, h, hover)
    if kind == "scroll_thumb":
        return gen_scrollbar_thumb(w, h, hover)
    if kind == "slider_bar":
        return gen_slider_bar(w, h, hover)
    if kind == "slider_thumb":
        return gen_slider_thumb(w, h, hover)
    if kind == "frame":
        return gen_frame(w, h)
    if kind == "textbox":
        return gen_textbox(w, h)
    if kind == "namebox":
        return gen_namebox(w, h)
    if kind == "bubble":
        return gen_bubble(w, h, thought=False)
    if kind == "thought":
        return gen_bubble(w, h, thought=True)
    if kind == "notify":
        return gen_notify(w, h)
    if kind == "skip":
        return gen_skip(w, h)
    if kind == "nvl":
        return gen_nvl(w, h)
    if kind == "overlay":
        return gen_overlay(w, h)
    if kind == "icon":
        return gen_window_icon(w)
    return None


def main():
    count = 0
    unknown = []
    for root, dirs, files in os.walk(GUI):
        for f in sorted(files):
            if not f.endswith(".png"):
                continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, GUI).replace(os.sep, "/")
            im = Image.open(p)
            w, h = im.size
            kind, hover, sel = classify(rel)
            img = generate(kind, w, h, hover, sel)
            if img is None:
                unknown.append(rel)
                continue
            img.save(p)
            count += 1
    print(f"已生成 {count} 张暗金哥特皮肤")
    if unknown:
        print("未识别（跳过）:", unknown)


if __name__ == "__main__":
    main()
