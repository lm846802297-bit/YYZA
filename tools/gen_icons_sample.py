#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/gen_icons_sample.py —— 《有翼之暗》快捷栏图标小样（2026-09-15）

背景：
  P1 轮 9 张快捷栏图标（tools/gen_ui_cuts_p1.py draw_icon）已被裁定"不好"回退。
  病灶：48px 画布直绘无抗锯齿 + 齿轮 4 孤立矩形齿 + 结构粗糙，缩到 24px 显示后糊边。
  本轮改进：4x 超采样（192px 画布绘制 → LANCZOS 缩回 48px）+ 圆头线帽 + 几何重构。

规格（美术圣经 v3 §4.5 / 色盲段）：
  48x48 主图标，2px 单色描边暗金 #B8924A，PNG-24 透明底；引擎显示 24x24（缩放）。
  状态位由引擎 TintMatrix 变色实现（screens.rpy quick_icon_btn），美术只需单文件。
  色盲安全：颜色仅辅助，区分靠形状；附去灰度自检。

小样清单（8 个，覆盖最简/圆类/物件/新增四档几何，验证风格泛化）：
  icon_back / icon_close / icon_history / icon_save / icon_load /
  icon_settings / icon_notebook / icon_colorblind

产物（全部落 outputs/，引擎目录 images/ui/icons/ 一字不动，待拍板后才实装）：
  outputs/icons_小样_20260915/icon_{name}.png       48x48 主图
  outputs/icons_小样_20260915/icon_{name}_24.png    24x24 引擎观感近似（BILINEAR）
  outputs/icons_小样对比_20260915.png                验收对比图（放大/原大/24px/悬停/灰度）
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---- 复用既有切图脚本调色板（风格零偏差，禁止另起配色） ----
from gen_ui_cuts import GOLD  # (184, 146, 74) = #B8924A

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE, "outputs", "icons_小样_20260915")
PREVIEW = os.path.join(BASE, "outputs", "icons_小样对比_20260915.png")

SIZE = 48          # 主图标规格
SS = 4             # 超采样倍率
CANVAS = SIZE * SS # 192
W = 2 * SS         # 2px 线（超采样画布上 8px）
HOVER = (243, 226, 188)   # 引擎 TintMatrix #f3e2bc 悬停色
DEEP_BG = (20, 20, 26)    # v3 圣经对比度基准深黑 #14141A

SMALL_SAMPLES = [
    ("back", "回退"), ("close", "隐藏"), ("history", "历史"),
    ("save", "存档"), ("load", "读档"), ("settings", "设置"),
    ("notebook", "手帐"), ("colorblind", "色盲模式"),
]

_font_cache = {}

def _font(size):
    """对比图标签用系统字体（仅对比图，不入引擎）"""
    if size not in _font_cache:
        _font_cache[size] = ImageFont.truetype(
            r"C:\Windows\Fonts\msyh.ttc", size)
    return _font_cache[size]


class Pen:
    """超采样画布画笔：圆头线帽 + 折线圆滑连接，统一单色描边"""

    def __init__(self):
        self.img = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self.col = GOLD + (255,)

    def line(self, pts, w=W):
        """折线（圆头端点 + curve 连接）；pts 为 48 网格坐标，内部乘 SS"""
        seq = [(x * SS, y * SS) for (x, y) in pts]
        self.d.line(seq, fill=self.col, width=w, joint="curve")
        r = w / 2.0
        for p in (seq[0], seq[-1]):
            self.d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=self.col)

    def circle(self, cx, cy, r, w=W, fill=False):
        box = ((cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS)
        if fill:
            self.d.ellipse(box, fill=self.col)
        else:
            self.d.ellipse(box, outline=self.col, width=w)

    def rect(self, x0, y0, x1, y1, w=W, fill=False):
        box = (x0 * SS, y0 * SS, x1 * SS, y1 * SS)
        if fill:
            self.d.rectangle(box, fill=self.col)
        else:
            self.d.rectangle(box, outline=self.col, width=w)

    def rrect(self, x0, y0, x1, y1, radius, w=W):
        box = (x0 * SS, y0 * SS, x1 * SS, y1 * SS)
        self.d.rounded_rectangle(box, radius=radius * SS,
                                 outline=self.col, width=w)

    def poly(self, pts, fill=True):
        seq = [(x * SS, y * SS) for (x, y) in pts]
        if fill:
            self.d.polygon(seq, fill=self.col)
        else:
            self.d.polygon(seq, outline=self.col)

    def done(self):
        """LANCZOS 缩回 48x48：亚像素平滑，边缘干净"""
        return self.img.resize((SIZE, SIZE), Image.LANCZOS)


# ---------------------------------------------------------------- 8 个小样
# 48 网格坐标，内容安全区约 6..42，中心 (24,24)

def icon_back(p):
    """左向箭头：杆 + 折线头，纯描边"""
    p.line([(38, 24), (14, 24)])
    p.line([(23, 13), (13, 24), (23, 35)])


def icon_close(p):
    """×：两条对角线（绘制的线，非文字字形）"""
    p.line([(15, 15), (33, 33)])
    p.line([(33, 15), (15, 33)])


def icon_history(p):
    """时钟：外圆 + 分针(竖) + 时针(斜) + 中心点"""
    p.circle(24, 24, 16)
    p.line([(24, 24), (24, 14)])
    p.line([(24, 24), (31, 28)])
    p.circle(24, 24, 2, fill=True)


def icon_save(p):
    """软盘：切角外壳 + 金属滑块（含写保护小窗）+ 标签（底边共享外壳）"""
    p.line([(10, 9), (31, 9), (39, 17), (39, 39), (9, 39), (10, 9)])
    p.rect(16, 9, 32, 21)
    p.rect(20, 12, 28, 18, fill=True)
    p.line([(14, 26), (14, 39)])
    p.line([(34, 26), (34, 39)])
    p.line([(14, 26), (34, 26)])


def icon_load(p):
    """读档：托盘 U 形 + 上行箭头（取出）"""
    p.line([(11, 29), (11, 39), (37, 39), (37, 29)])
    p.line([(24, 31), (24, 11)])
    p.line([(17, 18), (24, 11), (31, 18)])


def icon_settings(p):
    """齿轮：8 实心梯形齿 + 描边体环 + 中心孔"""
    cx, cy = 24, 24
    for i in range(8):
        th = math.radians(-90 + i * 45)
        half_in, half_out = math.radians(13), math.radians(9)
        r_in, r_out = 11, 18
        pts = []
        for (r, dth) in ((r_in, -half_in), (r_out, -half_out),
                         (r_out, half_out), (r_in, half_in)):
            a = th + dth
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        p.poly(pts)
    p.circle(cx, cy, 12)
    p.circle(cx, cy, 5)


def icon_notebook(p):
    """手帐本：圆角外壳 + 左装订线 + 页内三横线"""
    p.rrect(11, 8, 37, 40, 4)
    p.line([(17, 8), (17, 40)])
    p.line([(22, 18), (31, 18)])
    p.line([(22, 24), (31, 24)])
    p.line([(22, 30), (31, 30)])


def icon_colorblind(p):
    """眼睛：菱形圆角眼形 + 瞳孔环 + 瞳点"""
    p.line([(8, 24), (24, 13), (40, 24), (24, 35), (8, 24)])
    p.circle(24, 24, 6)
    p.circle(24, 24, 2, fill=True)


ICONS = {
    "back": icon_back, "close": icon_close, "history": icon_history,
    "save": icon_save, "load": icon_load, "settings": icon_settings,
    "notebook": icon_notebook, "colorblind": icon_colorblind,
}


# ---------------------------------------------------------------- 状态模拟

def tint_hover(img):
    """模拟引擎 TintMatrix(#f3e2bc)：有像素处 RGB 拉向悬停亮金，保留 alpha。
    超采样+LANCZOS 出的图标 alpha 在 0..255 之间（边缘有抗锯齿过渡带），
    把 alpha 当"形状权重"：a=1 → target 亮金；a=0 → 全透明；边缘平滑过渡。
    旧公式 `rgb*a + target*(1-a)` 在不透明像素处返回 rgb 原色（不变），
    半透明边缘才混 target——导致整张图与正常态几乎无差异（bug）。"""
    arr = np.array(img).astype(np.float32)
    a = arr[:, :, 3:4] / 255.0
    target = np.array(HOVER, dtype=np.float32)
    # 新逻辑：用 target 替代原 RGB，alpha 作权重让边缘平滑
    arr[:, :, :3] = np.clip(target * a, 0, 255)
    return Image.fromarray(arr.astype(np.uint8))


def grayscale(img):
    """去灰度自检：BT.709 亮度替换 RGB（去色保形状），保留 alpha。
    旧实现 `img.convert("L").convert("RGBA")` 丢失 alpha（L 模式无 alpha），
    转 RGBA 后全图 alpha=255 → 深底上贴成全灰方块，无法验证"去色后形状仍可辨"（bug）。"""
    arr = np.array(img).astype(np.float32)
    a = arr[:, :, 3:4]  # 保留原 alpha
    lum = (0.2126 * arr[:, :, 0] +
           0.7152 * arr[:, :, 1] +
           0.0722 * arr[:, :, 2])
    out = np.dstack([lum, lum, lum, a])
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- 生成

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    icons48 = {}
    for name, fn in ICONS.items():
        pen = Pen()
        fn(pen)
        img48 = pen.done()
        img48.save(os.path.join(OUT_DIR, f"icon_{name}.png"))
        # 引擎观感近似：Transform xysize(24,24) 的双线性缩放
        img48.resize((24, 24), Image.BILINEAR).save(
            os.path.join(OUT_DIR, f"icon_{name}_24.png"))
        icons48[name] = img48
        print(f"  icon_{name}.png  48x48  (+_24)")
    print(f"\n8 张小样 → {OUT_DIR}")

    build_preview(icons48)


def build_preview(icons48):
    """验收对比图：深底（游戏实际观感）· 放大/原大/24px/悬停/灰度 五条带"""
    PAD, COL_W, NAME_H = 24, 116, 26
    ROW2X, ROW48, ROW24 = 96, 48, 24
    cols = len(icons48)
    W_img = PAD * 2 + COL_W * cols
    # 布局高度逐段累加（此前公式偏小导致灰度行/注脚被裁出画布——识图校验逮到后修正）
    grid_h = ROW2X + 18 + 48 + 14 + 24 + 6 + 26 + 26        # 主网格四行＋名称
    band_h = 26 + 26 + 48                                    # 悬停带 / 灰度带
    H_img = 100 + grid_h + 30 + band_h + 30 + band_h + 12 + 22 + 24 + 20
    img = Image.new("RGBA", (W_img, H_img), DEEP_BG + (255,))
    d = ImageDraw.Draw(img)

    f_title = _font(24)
    f_sec = _font(18)
    f_name = _font(14)
    f_note = _font(15)
    gold = (184, 146, 74)
    gold_light = (243, 226, 188)
    dim = (120, 108, 84)

    d.text((PAD, 18), "有翼之暗 · 快捷栏图标小样（待拍板）", font=f_title, fill=gold_light)
    d.text((PAD, 52), "48×48 · 2px 单色描边 #B8924A · 4× 超采样 · PNG-24 透明底 · 引擎显示 24×24",
           font=f_sec, fill=dim)
    d.line((PAD, 84, W_img - PAD, 84), fill=(80, 66, 40), width=2)

    x0 = PAD
    y = 100
    labels = dict(SMALL_SAMPLES)
    for i, (name, img48) in enumerate(icons48.items()):
        cx = x0 + COL_W * i + COL_W // 2
        # 行1：2× 放大（细节检查）
        big = img48.resize((ROW2X, ROW2X), Image.NEAREST)
        img.alpha_composite(big, (cx - ROW2X // 2, y))
        # 行2：48 原大
        img.alpha_composite(img48, (cx - 24, y + ROW2X + 18))
        # 行3：24 引擎观感
        s24 = img48.resize((ROW24, ROW24), Image.BILINEAR)
        img.alpha_composite(s24, (cx - 12, y + ROW2X + 18 + 48 + 14))
        # 行4：名称
        d.text((cx, y + ROW2X + 18 + 48 + 14 + 24 + 6), f"icon_{name}",
               font=f_name, fill=gold, anchor="ma")
        d.text((cx, y + ROW2X + 18 + 48 + 14 + 24 + 26), labels[name],
               font=f_name, fill=dim, anchor="ma")

    row_hover_y = y + ROW2X + 18 + 48 + 14 + 24 + NAME_H + 30
    d.line((PAD, row_hover_y - 14, W_img - PAD, row_hover_y - 14),
           fill=(80, 66, 40), width=1)
    d.text((PAD, row_hover_y - 6), "悬停态（引擎 TintMatrix #f3e2bc 模拟）",
           font=f_sec, fill=gold_light)
    for i, (name, img48) in enumerate(icons48.items()):
        cx = x0 + COL_W * i + COL_W // 2
        img.alpha_composite(tint_hover(img48), (cx - 24, row_hover_y + 26))

    row_gray_y = row_hover_y + 26 + 48 + 30
    d.text((PAD, row_gray_y - 6), "去灰度自检（色盲安全：区分靠形状，不靠颜色）",
           font=f_sec, fill=gold_light)
    for i, (name, img48) in enumerate(icons48.items()):
        cx = x0 + COL_W * i + COL_W // 2
        img.alpha_composite(grayscale(img48), (cx - 24, row_gray_y + 26))

    note_y = row_gray_y + 26 + 48 + 12
    d.text((PAD, note_y),
           "色盲安全口径：颜色永远是辅助；文字/形状/纹理/位置/明度是主。"
           "本批图标单色描边，去色后仅存形状差异即可辨识。",
           font=f_note, fill=dim)
    d.text((PAD, note_y + 22),
           "状态位说明：正常/悬停/选中由引擎变色实现，美术只需单文件；"
           "验收通过后落 images/ui/icons/ 即自动启用（quick_icon_btn 零代码接入）。",
           font=f_note, fill=dim)

    img.convert("RGB").save(PREVIEW)
    print(f"对比图 → {PREVIEW}")


if __name__ == "__main__":
    main()
