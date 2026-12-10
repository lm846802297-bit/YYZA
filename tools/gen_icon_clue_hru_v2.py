#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（gen_icon_clue_hru 族）——已被 `gen_icon_clue_hru_v5_refine.py` 取代，⛔ 勿改（仅存档/溯源用）。
tools/gen_icon_clue_hru_v2.py —— G7 线索图标小样 v2 优化轮（2026-09-18）

v1 → v2 优化点（主人口头反馈「可以优化一下」＋v1 识图校验结论）：
  1. U 栏主档重定：钦定原档 #3A1A3A 页签底上几乎不可见（v1 识图证实）→
     主档改为提亮一档 #5A3A5A（色相不变）；原档/二档保留作对照，裁定链交主人确认。
  2. H 放大镜精修：镜片内加左上玻璃高光短弧（同色低 alpha），做旧侦探镜质感。
  3. R 钥匙精修：头环加大 r26→30、柄加长，齿改「横杠＋末端上勾」古钥匙钩齿。
  4. U 问号精修：环 r42→45 加重心、圆点 r8→9，曲线更稳。
  5. 条带3 升级为真实切图底（ui_notebook_tab_idle/sel.png 直接合成，非纯色模拟）。
  6. 新增条带4 四态模拟（idle/hover/selected/insensitive），预演引擎四状态观感。

工艺不变：4× 超采样（192 画布→LANCZOS 48）＋参数化点列 joint="curve"＋圆头端点。
输出（验收前不落 game/images/）：
  outputs/icons_小样_20260918_v2/（v1 目录原样留档不动）
  outputs/icons_小样对比_20260918_v2.png
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import math
import os

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "icons_小样_20260918_v2")
os.makedirs(OUT, exist_ok=True)

UI_DIR = os.path.join(BASE, "YYZA", "game", "images", "ui")

# ---- 调色板（美术圣经五色基底 §2.1 + 深紫族）----
GOLD = "#B8924A"
CREAM = "#E8DFC8"
PURPLE_MAIN = "#5A3A5A"   # v2 新主档（提亮一档，色相不变）
PURPLE_ORIG = "#3A1A3A"   # 钦定原档（对照用）
PURPLE_B2 = "#7A5A7A"     # 提亮二档（对照用）
TAB_EDGE = (90, 78, 48)   # 页签描边实测近似

S = 4
FIN = 48
CAN = FIN * S
LW = 2 * S


# ---- 工艺函数（与 v1 同源）----
def _round_cap(d, xy, r, color):
    d.ellipse((xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r), fill=color)


def _polyline(d, pts, color, width=LW):
    d.line(pts, fill=color, width=width, joint="curve")
    _round_cap(d, pts[0], width / 2, color)
    _round_cap(d, pts[-1], width / 2, color)


def _ring(d, cx, cy, r, color, width=LW):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=width)


def _bezier(p0, p1, p2, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        out.append((x, y))
    return out


def new_canvas():
    return Image.new("RGBA", (CAN, CAN), (0, 0, 0, 0))


def downscale(img):
    return img.resize((FIN, FIN), Image.LANCZOS)


def _arc_pts(cx, cy, r, a0, a1, step=5):
    """圆弧点列（角度制，数学角，屏幕 y 翻转）。"""
    pts = []
    a = a0
    while a >= a1:
        rad = math.radians(a)
        pts.append((cx + r * math.cos(rad), cy - r * math.sin(rad)))
        a -= step
    return pts


# ---- 三个图形（v2 精修）----
def draw_magnifier(color):
    """🔍 放大镜：圆环镜片 + 左上玻璃高光短弧 + 右下斜柄。"""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    _ring(d, 84, 84, 46, color)
    # 玻璃高光：镜片内侧左上 200°→245° 短弧，线宽 6（终稿 1.5px），alpha 压低
    hi = tuple(list(color_rgb(color))[:3]) + (170,)
    d.line(_arc_pts(84, 84, 31, 243, 202, step=4),
           fill=hi, width=6, joint="curve")
    _polyline(d, [(117, 117), (152, 152)], color)
    return img


def draw_key(color):
    """🔑 古钥匙：圆环头 + 长柄 + 钩形双齿（横杠末端上勾）。"""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    _ring(d, 96, 52, 30, color)                     # 头环加大
    _polyline(d, [(96, 82), (96, 158)], color)      # 长柄
    _polyline(d, [(96, 124), (134, 124), (134, 112)], color)  # 上齿＋上勾
    _polyline(d, [(96, 146), (122, 146)], color)    # 下齿（短）
    return img


def _question_pts():
    """? 问号中心线：大弧（195°→-25°）+ 贝塞尔反弯 + 短竖柄（v2 环加粗重心调稳）。"""
    cx, cy, r = 96, 72, 45
    pts = _arc_pts(cx, cy, r, 195, -25, step=5)
    pts += _bezier((cx + 43, cy + 19), (cx + 28, cy + 48), (cx, cy + 46))
    pts.append((cx, cy + 66))
    return pts


def draw_question(color):
    """? 问号 + 独立圆点（v2 点 r9）。"""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    _polyline(d, _question_pts(), color)
    cx, cy, r = 96, 152, 9
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    return img


def color_rgb(hexstr):
    """'#RRGGBB' → (r,g,b)。"""
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---- 四态模拟（预演引擎 TintMatrix 观感）----
def tint_variant(img, mode):
    arr = __import__("numpy").array(img).astype(float)
    rgb, a = arr[:, :, :3], arr[:, :, 3:]
    if mode == "hover" or mode == "selected":
        # 引擎悬停=变亮（gui.hover_color 暖白方向）：提亮 1.3 倍并向暖偏移
        rgb = rgb * 1.3 + (18, 12, 2)
    elif mode == "insensitive":
        # 禁用态规范：暗金家族低亮度——压至 55%
        rgb = rgb * 0.55
    rgb = __import__("numpy").clip(rgb, 0, 255)
    return Image.fromarray(__import__("numpy").concatenate([rgb, a], axis=2).astype("uint8"), "RGBA")


# ---- 生成 ----
def make_all():
    made = {}

    def save(img, name):
        p = os.path.join(OUT, name)
        downscale(img).save(p)
        made[name] = p

    save(draw_magnifier(CREAM), "icon_clue_h_48.png")
    save(draw_key(GOLD), "icon_clue_r_48.png")
    save(draw_question(PURPLE_MAIN), "icon_clue_u_48.png")
    save(draw_question(PURPLE_ORIG), "icon_clue_u_48_orig.png")
    save(draw_question(PURPLE_B2), "icon_clue_u_48_b2.png")
    save(draw_magnifier("#FFFFFF"), "icon_clue_h_48_white.png")
    save(draw_key("#FFFFFF"), "icon_clue_r_48_white.png")
    save(draw_question("#FFFFFF"), "icon_clue_u_48_white.png")
    return made


# ---- 验收对比图 v2 ----
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"


def _font(size):
    return ImageFont.truetype(FONT_PATH, size)


def _label_strip(draw, x, y, text, size=22, color=(200, 190, 160)):
    draw.text((x, y), text, font=_font(size), fill=color)


def make_contact_sheet():
    import numpy as np

    W = 1720
    strip_h = 210
    title_h = 56
    H = title_h + strip_h * 5 + 20
    sheet = Image.new("RGBA", (W, H), (18, 15, 10, 255))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), "G7 线索图标 v2 优化轮 · U 主档提亮 #5A3A5A · 真实页签底合成 · 2026-09-18",
           font=_font(28), fill=(220, 200, 150))

    icons = {k: Image.open(os.path.join(OUT, f))
             for k, f in [("H", "icon_clue_h_48.png"), ("R", "icon_clue_r_48.png"),
                          ("U", "icon_clue_u_48.png"), ("UO", "icon_clue_u_48_orig.png"),
                          ("U2", "icon_clue_u_48_b2.png"), ("HW", "icon_clue_h_48_white.png"),
                          ("RW", "icon_clue_r_48_white.png"), ("UW", "icon_clue_u_48_white.png")]}
    names = {"H": "H 案件线索·米白", "R": "R 推理钥匙·暗金", "U": "U 未解之物·#5A3A5A ★主档",
             "UO": "U 钦定原档 #3A1A3A", "U2": "U 提亮二档 #7A5A7A",
             "HW": "H 白版", "RW": "R 白版", "UW": "U 白版"}

    def paste_row(y, keys, x0=30, gap=170, scale=1):
        x = x0
        for k in keys:
            ic = icons[k]
            if scale != 1:
                ic = ic.resize((48 * scale, 48 * scale), Image.NEAREST)
            sheet.alpha_composite(ic, (x, y))
            _label_strip(d, x - 6, y + 48 * scale + 6, names[k], 16)
            x += max(gap, 48 * scale + 24)

    y0 = title_h
    _label_strip(d, 20, y0 + 4, "① 48px 原尺寸 · 精修版（镜片高光弧 / 钩形齿 / 问号加重）＋ U 三档对照", 24, (235, 210, 150))
    paste_row(y0 + 44, ["H", "R", "U", "UO", "U2"], gap=180)

    y1 = y0 + strip_h
    _label_strip(d, 20, y1 + 4, "② 24px 实际显示（引擎 xysize=(24,24)）＋ 96px NEAREST 放大检视", 24, (235, 210, 150))
    x = 30
    for k in ["H", "R", "U"]:
        ic = icons[k].resize((24, 24), Image.LANCZOS)
        sheet.alpha_composite(ic, (x, y1 + 44))
        x += 80
    paste_row(y1 + 44, ["H", "R", "U"], x0=340, gap=140, scale=2)

    # 条带3：真实页签切图底合成（idle + selected 两态）
    y2 = y1 + strip_h
    _label_strip(d, 20, y2 + 4, "③ 真实页签切图落位（ui_notebook_tab_idle/sel.png 直接合成 · 图标 24px）", 24, (235, 210, 150))
    tab_idle = Image.open(os.path.join(UI_DIR, "ui_notebook_tab_idle.png")).convert("RGBA")
    tab_sel = Image.open(os.path.join(UI_DIR, "ui_notebook_tab_sel.png")).convert("RGBA")
    tx, ty = 30, y2 + 46
    for base, tag in [(tab_idle, "idle"), (tab_sel, "selected")]:
        d.text((tx, ty - 2), f"[{tag}]", font=_font(16), fill=(150, 140, 110))
        x = tx
        for k, label in [("H", "案件线索"), ("R", "推理钥匙"), ("U", "未解之物")]:
            tab = base.copy()
            ic = icons[k].resize((24, 24), Image.LANCZOS)
            tab.alpha_composite(ic, (16, 16))
            td = ImageDraw.Draw(tab)
            td.text((52, 14), label, font=_font(24), fill=(214, 200, 160))
            sheet.alpha_composite(tab, (x, ty + 22))
            x += 250
        tx = 30
        ty += 78

    # 条带4：四态模拟
    y3 = y2 + strip_h
    _label_strip(d, 20, y3 + 4, "④ 四态模拟预演（idle / hover+selected 提亮 / insensitive 压暗 55%）", 24, (235, 210, 150))
    ty = y3 + 46
    x = 30
    for mode, tag in [("idle", "idle"), ("hover", "hover/selected"), ("insensitive", "insensitive")]:
        d.text((x, ty - 2), f"[{tag}]", font=_font(16), fill=(150, 140, 110))
        xx = x
        for k in ["H", "R", "U"]:
            ic = tint_variant(icons[k].resize((24, 24), Image.LANCZOS), mode)
            card = Image.new("RGBA", (32, 32), TAB_BG_CARD)
            card.alpha_composite(ic, (4, 4))
            sheet.alpha_composite(card, (xx, ty + 22))
            xx += 40
        x += 190

    # 条带5：白色 tint 备选版
    y4 = y3 + strip_h
    _label_strip(d, 20, y4 + 4, "⑤ 白色 tint 接线备选版（引擎 TintMatrix 四状态方案用白版）", 24, (235, 210, 150))
    paste_row(y4 + 44, ["HW", "RW", "UW"], gap=180)

    p = os.path.join(BASE, "outputs", "icons_小样对比_20260918_v2.png")
    sheet.convert("RGB").save(p)
    return p


TAB_BG_CARD = (28, 24, 17, 255)

if __name__ == "__main__":
    made = make_all()
    for k, v in made.items():
        print("生成:", v)
    print("对比图:", make_contact_sheet())
