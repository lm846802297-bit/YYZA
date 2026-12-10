#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（gen_icon_clue_hru 族）——已被 `gen_icon_clue_hru_v5_refine.py` 取代，⛔ 勿改（仅存档/溯源用）。
tools/gen_icon_clue_hru.py —— G7 线索图标 icon_clue_h / _r / _u 小样生成（2026-09-18）

规格锚点（全部有出处，禁止凭空）：
  · 语义与配色：v3 美术圣经 L125「手帐三栏 H/R/U → 米白/暗金/深紫，配 🔍/🔑/? 图标」
  · 尺寸与线宽：v3 §4.5 + 快捷栏单文件四状态惯例 —— 源图 48×48、2px 线（显示 24 缩约 1px）
  · 画布：PNG-24 透明底、单色描边、1:1
  · 落位命名（验收后）：YYZA/game/images/ui/icons/icon_clue_{h,r,u}.png（v3.6 §3.1.3）
  · 深紫：美术圣经深紫族 #2A1A2A(夕颜阴影)/#3A1A3A(皇族紫)——暗底可见度存疑，三档候选交主人拍板

工艺（P1 回退教训 → P2 正解）：
  4× 超采样（192px 画布绘制 → LANCZOS 缩回 48×48）＋ 参数化点列 line(joint="curve")
  ＋ 圆头端点补圆；不用 grain（细线噪点会糊）。

输出（验收前不落 game/images/，只出小样）：
  outputs/icons_小样_20260918/icon_clue_{h,r,u}_48.png（主色版）
  outputs/icons_小样_20260918/icon_clue_{h,r}_48_white.png（tint 接线备选白版）
  outputs/icons_小样_20260918/icon_clue_u_48_b{1,2}.png（深紫提亮候选）
  outputs/icons_小样对比_20260918.png（五条带验收对比图）
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import math
import os

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "icons_小样_20260918")
os.makedirs(OUT, exist_ok=True)

# ---- 调色板（美术圣经五色基底 §2.1 + 深紫族）----
GOLD = "#B8924A"          # 暗金（§2.1）
CREAM = "#E8DFC8"         # 石灰白/米白（§2.1）
PURPLE_0 = "#3A1A3A"      # 皇族紫（§2.3 久保日纱·里）——钦定深紫原档
PURPLE_1 = "#5A3A5A"      # 提亮一档候选
PURPLE_2 = "#7A5A7A"      # 提亮二档候选
TAB_BG = (28, 24, 17)     # 手帐页签切图实测底色 #1C1811

S = 4                     # 超采样倍率
FIN = 48                  # 终稿尺寸
CAN = FIN * S             # 画布 192
LW = 2 * S                # 线宽 8px（终稿 2px）


# ---- 工艺函数 ----
def _round_cap(d, xy, r, color):
    """圆头端点：在线段端点补一个实心圆。"""
    d.ellipse((xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r), fill=color)


def _polyline(d, pts, color, width=LW):
    """参数化点列折线：joint='curve' 平滑拐点，两端补圆头。"""
    d.line(pts, fill=color, width=width, joint="curve")
    _round_cap(d, pts[0], width / 2, color)
    _round_cap(d, pts[-1], width / 2, color)


def _ring(d, cx, cy, r, color, width=LW):
    """圆环（放大镜镜片 / 钥匙头）。"""
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=width)


def _bezier(p0, p1, p2, n=24):
    """二次贝塞尔采样点列。"""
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


# ---- 三个图形（4× 坐标系，画布 192）----
def draw_magnifier(color):
    """🔍 放大镜：圆环镜片 + 右下斜柄（H 案件线索）。"""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    _ring(d, 84, 84, 46, color)                       # 镜片圆环
    _polyline(d, [(117, 117), (152, 152)], color)     # 柄（起于环缘 45° 方向）
    return img


def draw_key(color):
    """🔑 钥匙：圆环头 + 竖柄 + 双横齿（R 推理钥匙）。齿连柄伸出，杜绝 P1 孤立矩形齿。"""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    _ring(d, 96, 56, 26, color)                       # 头部圆环
    _polyline(d, [(96, 82), (96, 156)], color)        # 竖柄（起于环底）
    _polyline(d, [(96, 126), (130, 126)], color)      # 上齿（横杠连柄）
    _polyline(d, [(96, 148), (118, 148)], color)      # 下齿（短一截）
    return img


def _question_pts():
    """? 问号中心线点列：大弧（195°→-25°）+ 贝塞尔反弯收进 + 短竖柄。"""
    pts = []
    cx, cy, r = 96, 74, 42
    for a in range(195, -25, -5):                     # 自左下越顶到右下
        rad = math.radians(a)
        pts.append((cx + r * math.cos(rad), cy - r * math.sin(rad)))
    pts += _bezier((cx + 40, cy + 18), (cx + 26, cy + 46), (cx, cy + 44))  # 反弯收进中心
    pts.append((cx, cy + 66))                         # 短竖柄
    return pts


def draw_question(color):
    """? 问号 + 独立圆点（U 未解之物）。"""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    _polyline(d, _question_pts(), color)
    cx, cy = 96, 154
    r = 8
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    return img


# ---- 生成 ----
def make_all():
    made = {}

    def save(img, name):
        p = os.path.join(OUT, name)
        downscale(img).save(p)
        made[name] = p

    save(draw_magnifier(CREAM), "icon_clue_h_48.png")
    save(draw_key(GOLD), "icon_clue_r_48.png")
    save(draw_question(PURPLE_0), "icon_clue_u_48.png")
    save(draw_question(PURPLE_1), "icon_clue_u_48_b1.png")
    save(draw_question(PURPLE_2), "icon_clue_u_48_b2.png")
    save(draw_magnifier("#FFFFFF"), "icon_clue_h_48_white.png")
    save(draw_key("#FFFFFF"), "icon_clue_r_48_white.png")
    save(draw_question("#FFFFFF"), "icon_clue_u_48_white.png")
    return made


# ---- 五条带验收对比图 ----
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"


def _font(size):
    return ImageFont.truetype(FONT_PATH, size)


def _label_strip(draw, x, y, text, size=22, color=(200, 190, 160)):
    draw.text((x, y), text, font=_font(size), fill=color)


def make_contact_sheet():
    W = 1560
    strip_h = 190
    title_h = 56
    H = title_h + strip_h * 5 + 20
    sheet = Image.new("RGBA", (W, H), (18, 15, 10, 255))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), "G7 线索图标 icon_clue_h/r/u 小样 · 2026-09-18 · 拍板前不接引擎",
           font=_font(30), fill=(220, 200, 150))

    icons = {
        "H": Image.open(os.path.join(OUT, "icon_clue_h_48.png")),
        "R": Image.open(os.path.join(OUT, "icon_clue_r_48.png")),
        "U0": Image.open(os.path.join(OUT, "icon_clue_u_48.png")),
        "U1": Image.open(os.path.join(OUT, "icon_clue_u_48_b1.png")),
        "U2": Image.open(os.path.join(OUT, "icon_clue_u_48_b2.png")),
        "HW": Image.open(os.path.join(OUT, "icon_clue_h_48_white.png")),
        "RW": Image.open(os.path.join(OUT, "icon_clue_r_48_white.png")),
        "UW": Image.open(os.path.join(OUT, "icon_clue_u_48_white.png")),
    }
    names = {"H": "H 案件线索(米白)", "R": "R 推理钥匙(暗金)", "U0": "U 未解之物(皇族紫#3A1A3A)",
             "U1": "U 提亮一档(#5A3A5A)", "U2": "U 提亮二档(#7A5A7A)",
             "HW": "H 白版", "RW": "R 白版", "UW": "U 白版"}

    def paste_row(y, keys, x0=30, gap=150, scale=1):
        x = x0
        for k in keys:
            ic = icons[k]
            if scale != 1:
                ic = ic.resize((48 * scale, 48 * scale), Image.NEAREST)
            sheet.alpha_composite(ic, (x, y))
            _label_strip(d, x - 6, y + 48 * scale + 6, names[k], 17)
            x += max(gap, 48 * scale + 24)

    # 条带1：48px 原尺寸（主色版 + U 三档）
    y0 = title_h
    _label_strip(d, 20, y0 + 4, "① 48px 原尺寸 · 主色版 + U 深紫三档候选", 24, (235, 210, 150))
    paste_row(y0 + 44, ["H", "R", "U0", "U1", "U2"], gap=170)

    # 条带2：24px 实际显示 + 4× 放大检视
    y1 = y0 + strip_h
    _label_strip(d, 20, y1 + 4, "② 24px 实际显示尺寸（引擎 xysize=(24,24)）＋ 96px NEAREST 放大检视", 24, (235, 210, 150))
    x = 30
    for k in ["H", "R", "U1"]:
        ic = icons[k].resize((24, 24), Image.LANCZOS)
        sheet.alpha_composite(ic, (x, y1 + 44))
        x += 80
    paste_row(y1 + 44, ["H", "R", "U1"], x0=340, gap=140, scale=2)

    # 条带3：手帐页签落位模拟（真实底色 + 图标 + 文字）
    y2 = y1 + strip_h
    _label_strip(d, 20, y2 + 4, "③ 手帐页签落位模拟（实测页签底色 #1C1811 · 图标 24px + 页签文字）", 24, (235, 210, 150))
    tab_y = y2 + 46
    tx = 30
    for k, label in [("H", "案件线索"), ("R", "推理钥匙"), ("U1", "未解之物")]:
        d.rounded_rectangle((tx, tab_y, tx + 228, tab_y + 56), radius=10,
                            fill=TAB_BG + (235,), outline=(90, 78, 48), width=2)
        ic = icons[k].resize((24, 24), Image.LANCZOS)
        sheet.alpha_composite(ic, (tx + 18, tab_y + 16))
        d.text((tx + 54, tab_y + 14), label, font=_font(24), fill=(214, 200, 160))
        tx += 248

    # 条带4：U 深紫三档在页签底色上（可见度专项对比）
    y3 = y2 + strip_h
    _label_strip(d, 20, y3 + 4, "④ U 栏深紫可见度专项（三档在页签底色上，挑一档即定稿）", 24, (235, 210, 150))
    ty = y3 + 46
    tx = 30
    for k, tag in [("U0", "钦定原档 #3A1A3A"), ("U1", "提亮一档 #5A3A5A"), ("U2", "提亮二档 #7A5A7A")]:
        d.rounded_rectangle((tx, ty, tx + 300, ty + 56), radius=10,
                            fill=TAB_BG + (235,), outline=(90, 78, 48), width=2)
        ic = icons[k].resize((24, 24), Image.LANCZOS)
        sheet.alpha_composite(ic, (tx + 18, ty + 16))
        d.text((tx + 56, ty + 14), tag, font=_font(20), fill=(214, 200, 160))
        tx += 320

    # 条带5：白色 tint 备选版
    y4 = y3 + strip_h
    _label_strip(d, 20, y4 + 4, "⑤ 白色 tint 接线备选版（若走引擎 TintMatrix 四状态变色方案则用白版）", 24, (235, 210, 150))
    paste_row(y4 + 44, ["HW", "RW", "UW"], gap=170)

    p = os.path.join(BASE, "outputs", "icons_小样对比_20260918.png")
    sheet.convert("RGB").save(p)
    return p


if __name__ == "__main__":
    made = make_all()
    for k, v in made.items():
        print("生成:", v)
    print("对比图:", make_contact_sheet())
