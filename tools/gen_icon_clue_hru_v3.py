#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（gen_icon_clue_hru 族）——已被 `gen_icon_clue_hru_v5_refine.py` 取代，⛔ 勿改（仅存档/溯源用）。
tools/gen_icon_clue_hru_v3.py —— G7 线索图标小样 v3 质感升级轮（2026-09-18）

v2 → v3 优化点（主人「继续优化」）：
  1. 三枚统一加「1px 下沉投影」（黑 alpha 70）——页签底上轻微浮起感，
     呼应暗黑哥特厚涂立体调性；有无投影对比条带交主人裁夺。
  2. H 放大镜：直柄改「维多利亚弯柄」（45° 段→渐直下垂）＋尾端装饰小球，
     与 U 问号起笔球形成家族语言。
  3. R 钥匙出 A/B 双头对照：A＝圆环头＋环内偏心钥匙孔；B＝菱形哥特头。
     供主人挑一。
  4. U 问号衬线化：起笔端加大为装饰球（terminal ball），贴 §1.9 Serif 调性。
  5. 新增 24px 原生重绘版（96px 画布 4×24、1px 线）——v3 §4.5 双尺寸规格交付，
     与「48 源图缩 24」并排对比。
工艺不变：4× 超采样＋参数化点列 joint="curve"＋圆头端点。
输出：outputs/icons_小样_20260918_v3/（v1/v2 留档不动）
      outputs/icons_小样对比_20260918_v3.png
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "icons_小样_20260918_v3")
os.makedirs(OUT, exist_ok=True)
UI_DIR = os.path.join(BASE, "YYZA", "game", "images", "ui")

GOLD = "#B8924A"
CREAM = "#E8DFC8"
PURPLE_MAIN = "#5A3A5A"   # v2 定稿主档（待主人最终确认）
SHADOW_RGB = (0, 0, 0, 70)

FIN = 48
CAN = FIN * 4
LW = 8                    # 4× 坐标 2px 终稿


# ---- 工艺函数 ----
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


def _arc_pts(cx, cy, r, a0, a1, step=5):
    pts = []
    a = a0
    while a >= a1:
        rad = math.radians(a)
        pts.append((cx + r * math.cos(rad), cy - r * math.sin(rad)))
        a -= step
    return pts


def _hex(hexstr):
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _draw_shadow(img, offset=(0, 3)):
    """按 alpha 通道生成偏移黑影层，垫在图形下方。"""
    arr = np.array(img)
    sh = np.zeros_like(arr)
    sh[:, :, 3] = (arr[:, :, 3].astype(float) * 0.28).astype(np.uint8)
    sh[:, :, 0:3] = 0
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    mask = Image.fromarray(sh[:, :, 3], "L")
    black = Image.new("RGBA", img.size, SHADOW_RGB)
    shadow.paste(black, offset, mask)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(shadow)
    out.alpha_composite(img)
    return out


def compose(shadow=True, fin=FIN):
    """装饰器工厂：绘制函数返回 4× 图 → 可选投影 → LANCZOS 缩终稿。"""
    def deco(draw_fn):
        def wrapper(color):
            img = draw_fn(color)
            if shadow:
                img = _draw_shadow(img, (0, max(1, fin * 4 // 48)))
            return img.resize((fin, fin), Image.LANCZOS)
        return wrapper
    return deco


# ---- 图形定义（4×192 坐标系；fin 参数用于 24 原生版等比重绘）----
def make_drawers(fin=48):
    """按终稿尺寸生成绘制函数组：fin=48 → 192 画布 2px 线；fin=24 → 96 画布 1px 线。"""
    s = fin / 48.0            # 相对 48 基准的比例
    can = fin * 4
    lw = max(2, int(round(2 * s * 4)))      # 48→8px；24→4px（终稿 1px）

    def R(v):                 # 坐标缩放
        return v * s

    def magnifier(color):
        img = Image.new("RGBA", (can, can), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        _ring(d, R(84), R(84), R(46), color, lw)
        hi = _hex(color) if isinstance(color, str) else color[:3]
        hi = hi + (170,)
        d.line(_arc_pts(R(84), R(84), R(31), 243, 202, step=4),
               fill=hi, width=max(2, lw * 3 // 4), joint="curve")
        # 维多利亚弯柄：45° 出环 → 渐直下垂 → 尾球
        pts = [(R(114), R(114)), (R(130), R(130)), (R(138), R(139)),
               (R(143), R(146)), (R(146), R(154))]
        _polyline(d, pts, color, lw)
        _round_cap(d, (R(146), R(157)), R(6), color)   # 尾端装饰小球
        return img

    def key_a(color):
        """A 版：圆环头 + 环内偏心钥匙孔。"""
        img = Image.new("RGBA", (can, can), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        _ring(d, R(96), R(52), R(30), color, lw)
        _ring(d, R(96), R(42), R(9), color, lw)        # 偏心钥匙孔
        _polyline(d, [(R(96), R(82)), (R(96), R(158))], color, lw)
        _polyline(d, [(R(96), R(124)), (R(134), R(124)), (R(134), R(112))], color, lw)
        _polyline(d, [(R(96), R(146)), (R(122), R(146))], color, lw)
        return img

    def key_b(color):
        """B 版：菱形哥特头。"""
        img = Image.new("RGBA", (can, can), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        r = R(19)
        cx, cy = R(96), R(50)
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy), (cx, cy - r)]
        _polyline(d, pts, color, lw)                   # 菱形框（折线闭合）
        _polyline(d, [(cx, cy + r), (cx, R(158))], color, lw)  # 柄自菱形底顶点
        _polyline(d, [(R(96), R(124)), (R(134), R(124)), (R(134), R(112))], color, lw)
        _polyline(d, [(R(96), R(146)), (R(122), R(146))], color, lw)
        return img

    def question(color):
        img = Image.new("RGBA", (can, can), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        cx, cy, r = R(96), R(72), R(45)
        pts = _arc_pts(cx, cy, r, 195, -25, step=5)
        pts += _bezier((cx + R(43), cy + R(19)), (cx + R(28), cy + R(48)),
                       (cx, cy + R(46)))
        pts.append((cx, cy + R(66)))
        # 起笔端装饰球（衬线 terminal）：先画球，再画线覆盖其余部分
        _round_cap(d, pts[0], R(8), color)
        _polyline(d, pts, color, lw)
        dr = R(9)
        d.ellipse((cx - dr, cy + R(80) - dr, cx + dr, cy + R(80) + dr), fill=color)
        return img

    return {"H": magnifier, "RA": key_a, "RB": key_b, "U": question}


def render_all(shadow=True):
    """渲染 48 主版；24 原生版单独渲染（无投影——投影在 24px 占比过大）。"""
    out = {}
    d48 = make_drawers(48)
    out["48"] = {k: compose(shadow=shadow)(fn)(_hex(c))
                 for k, fn, c in [("H", d48["H"], CREAM), ("RA", d48["RA"], GOLD),
                                  ("RB", d48["RB"], GOLD), ("U", d48["U"], PURPLE_MAIN)]}
    d24 = make_drawers(24)
    out["24"] = {k: fn(_hex(c)).resize((24, 24), Image.LANCZOS)
                 for k, fn, c in [("H", d24["H"], CREAM), ("RA", d24["RA"], GOLD),
                                  ("RB", d24["RB"], GOLD), ("U", d24["U"], PURPLE_MAIN)]}
    return out


def tint_variant(img, mode):
    arr = np.array(img).astype(float)
    rgb, a = arr[:, :, :3], arr[:, :, 3:]
    if mode in ("hover", "selected"):
        rgb = rgb * 1.3 + (18, 12, 2)
    elif mode == "insensitive":
        rgb = rgb * 0.55
    rgb = np.clip(rgb, 0, 255)
    return Image.fromarray(np.concatenate([rgb, a], axis=2).astype("uint8"), "RGBA")


def make_all():
    made = {}
    ren = render_all(shadow=True)

    def save(img, name):
        p = os.path.join(OUT, name)
        img.save(p)
        made[name] = p

    for k, tag in [("H", "h"), ("RA", "r"), ("U", "u")]:
        save(ren["48"][k], f"icon_clue_{tag}_48.png")
        save(ren["24"][k], f"icon_clue_{tag}_24.png")
    save(ren["48"]["RB"], "icon_clue_r_48_headB.png")
    # 无投影对照版（三条）
    ren_ns = render_all(shadow=False)
    for k, tag in [("H", "h"), ("RA", "r"), ("U", "u")]:
        save(ren_ns["48"][k], f"icon_clue_{tag}_48_noshadow.png")
    # 白版（tint 备选）
    d48w = make_drawers(48)
    for k, tag in [("H", "h"), ("RA", "r"), ("U", "u")]:
        save(compose(shadow=True)(d48w[k])((255, 255, 255)), f"icon_clue_{tag}_48_white.png")
    return made, ren


# ---- 对比图 ----
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"


def _font(size):
    return ImageFont.truetype(FONT_PATH, size)


def make_contact_sheet(ren):
    W = 1760
    strip_h = 216
    title_h = 56
    sheet = Image.new("RGBA", (W, title_h + strip_h * 5 + 20), (18, 15, 10, 255))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), "G7 线索图标 v3 质感轮 · 投影浮起 + 弯柄尾球 + 钥匙 A/B + 衬线问号 + 24 原生版",
           font=_font(27), fill=(220, 200, 150))

    ic = {"H": ren["48"]["H"], "RA": ren["48"]["RA"], "RB": ren["48"]["RB"], "U": ren["48"]["U"]}
    ic24 = {"H": ren["24"]["H"], "RA": ren["24"]["RA"], "RB": ren["24"]["RB"], "U": ren["24"]["U"]}
    icns = {k: Image.open(os.path.join(OUT, f"icon_clue_{t}_48_noshadow.png"))
            for k, t in [("H", "h"), ("RA", "r"), ("U", "u")]}
    icw = {k: Image.open(os.path.join(OUT, f"icon_clue_{t}_48_white.png"))
           for k, t in [("H", "h"), ("RA", "r"), ("U", "u")]}
    names = {"H": "H 弯柄+尾球", "RA": "R-A 圆环孔头", "RB": "R-B 菱形哥特头", "U": "U 衬线起笔球"}

    def paste_row(y, keys, src, x0=30, gap=170, label_size=16):
        x = x0
        for k in keys:
            sheet.alpha_composite(src[k], (x, y))
            d.text((x - 4, y + src[k].size[1] + 5), names.get(k, ""), font=_font(label_size),
                   fill=(200, 190, 160))
            x += max(gap, src[k].size[0] + 24)

    y0 = title_h
    d.text((20, y0 + 4), "① 48px · v3 新造型（含 1px 投影）＋ R 钥匙 A/B 双头对照（挑一）",
           font=_font(24), fill=(235, 210, 150))
    paste_row(y0 + 44, ["H", "RA", "RB", "U"], ic, gap=190)

    y1 = y0 + strip_h
    d.text((20, y1 + 4), "② 投影有无对比（页签底色卡 · 上排无影 / 下排有影 · 浮起感裁夺）",
           font=_font(24), fill=(235, 210, 150))
    for row, (src, tag) in enumerate([(icns, "无影"), (ic, "有影")]):
        x = 30
        y = y1 + 44 + row * 62
        d.text((x, y + 6), f"[{tag}]", font=_font(15), fill=(150, 140, 110))
        x += 74
        for k in ["H", "RA", "U"]:
            card = Image.new("RGBA", (56, 56), (28, 24, 17, 255))
            card.alpha_composite(src[k], (4, 4))
            sheet.alpha_composite(card, (x, y))
            x += 66

    y2 = y1 + strip_h
    d.text((20, y2 + 4), "③ 24px 双方案（左：48 源图 LANCZOS 缩 24 ／ 右：24 原生重绘 1px 线）＋ 放大检视",
           font=_font(24), fill=(235, 210, 150))
    x = 30
    for k in ["H", "RA", "U"]:
        sheet.alpha_composite(ic[k].resize((24, 24), Image.LANCZOS), (x, y2 + 48))
        x += 40
    x += 16
    for k in ["H", "RA", "U"]:
        sheet.alpha_composite(ic24[k], (x, y2 + 48))
        x += 40
    d.text((30, y2 + 84), "← 48缩24", font=_font(14), fill=(150, 140, 110))
    d.text((166, y2 + 84), "← 24原生", font=_font(14), fill=(150, 140, 110))
    x = 320
    for k, src in [("H", ic["H"]), ("RA", ic["RA"]), ("U", ic["U"])]:
        big = src.resize((96, 96), Image.NEAREST)
        sheet.alpha_composite(big, (x, y2 + 30))
        x += 116

    y3 = y2 + strip_h
    d.text((20, y3 + 4), "④ 真实页签切图合成（ui_notebook_tab_idle/sel.png · 48缩24 版本）",
           font=_font(24), fill=(235, 210, 150))
    tab_idle = Image.open(os.path.join(UI_DIR, "ui_notebook_tab_idle.png")).convert("RGBA")
    tab_sel = Image.open(os.path.join(UI_DIR, "ui_notebook_tab_sel.png")).convert("RGBA")
    tx, ty = 30, y3 + 42
    for base, tag in [(tab_idle, "idle"), (tab_sel, "selected")]:
        d.text((tx, ty), f"[{tag}]", font=_font(15), fill=(150, 140, 110))
        x = tx
        for k, label in [("H", "案件线索"), ("RA", "推理钥匙"), ("U", "未解之物")]:
            tab = base.copy()
            mini = ic[k].resize((24, 24), Image.LANCZOS)
            tab.alpha_composite(mini, (16, 16))
            ImageDraw.Draw(tab).text((52, 14), label, font=_font(24), fill=(214, 200, 160))
            sheet.alpha_composite(tab, (x, ty + 20))
            x += 250
        ty += 80

    y4 = y3 + strip_h
    d.text((20, y4 + 4), "⑤ 四态模拟（新造型）＋ 白版 tint 备选", font=_font(24), fill=(235, 210, 150))
    x = 30
    for mode, tag in [("idle", "idle"), ("hover", "hover/sel"), ("insensitive", "insens.")]:
        d.text((x, y4 + 42), f"[{tag}]", font=_font(15), fill=(150, 140, 110))
        xx = x
        for k in ["H", "RA", "U"]:
            mini = tint_variant(ic[k].resize((24, 24), Image.LANCZOS), mode)
            card = Image.new("RGBA", (32, 32), (28, 24, 17, 255))
            card.alpha_composite(mini, (4, 4))
            sheet.alpha_composite(card, (xx, y4 + 64))
            xx += 40
        x += 190
    x += 20
    for k in ["H", "RA", "U"]:
        sheet.alpha_composite(icw[k], (x, y4 + 44))
        x += 64
    d.text((x, y4 + 50), "← 白版", font=_font(15), fill=(150, 140, 110))

    p = os.path.join(BASE, "outputs", "icons_小样对比_20260918_v3.png")
    sheet.convert("RGB").save(p)
    return p


if __name__ == "__main__":
    made, ren = make_all()
    for k, v in made.items():
        print("生成:", v)
    print("对比图:", make_contact_sheet(ren))
