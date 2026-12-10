#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/gen_p0_ui_assets.py —— 《有翼之暗》v3.4 P0 UI 切图（程序化生成，2026-09-19）

补齐 design/art-bible/v3.4_phase4_UI切图清单刷新.md §2 三项 P0：
  P0-1 色盲符号备选切图 ×6（ADR-006 兜底资产；首选仍是 Unicode 字符 ●◆▲○□△）
        ui_cb_symbol_primary.png    ●  实心圆   #b8924a 暗金
        ui_cb_symbol_secondary.png  ◆  实心菱形 #ece7dd 米白
        ui_cb_symbol_tertiary.png   ▲  实心三角 #e8cf9a 亮金
        ui_cb_symbol_neutral.png    ○  圆环     #ece7dd 米白
        ui_cb_symbol_warning.png    △  三角线框 #e8cf9a 亮金
        ui_cb_symbol_square.png     □  方框     #b8924a 暗金
  P0-2 F.7 极轻记号 hover 态
        ui_f7_marker_hover.png      中心 ● 亮金 #e8cf9a + 细暗金描边 #b8924a + 柔光晕
  P0-3 追记浮层背景（九宫格 Frame 8,8；systems/tracing_overlay.rpy 已预留 loadable 挂点）
        ui_tracing_overlay.png      900×120 米白羊皮纸 #e8dcc0 + 暗金 #b8924a 细描边

色值权威（逐字取用，不引入新色相）：
  · 符号三色 v3.3 §2.1：#b8924a / #ece7dd / #e8cf9a
  · F.7 hover v3.3 §2.4 + v3.4 §2 P0-2：亮金 #e8cf9a + 细暗金描边
  · 浮层底色＝systems/tracing_overlay.rpy 代码兜底 Solid("#e8dcc0")（v3 §4.4 米白底暗金描边）；
    浮层文字（#8a7a50 标题 / #3a3226 正文）由代码绘制，故底必须为米白系，深底 #121009e8 不适用。

规格硬约束：
  · 全部 48×48（符号/F.7）或 900×120（浮层），PNG-24 RGBA 带 alpha，全 ASCII 命名
  · 落位 YYZA/game/images/ui/
  · 造型走「超采样 S=4 → LANCZOS 降采样」获得抗锯齿（ImageDraw 无 AA），同 gen_graph_ui_assets.py
  · 幂等：同名覆盖；改视觉先改本脚本再重跑，不手改 PNG

重跑：.venv_img\\Scripts\\python.exe tools/gen_p0_ui_assets.py
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "YYZA", "game", "images", "ui")

S = 4  # 超采样倍数

# ---- 权威色板（hex 见文件头；RGB 逐字换算）----
GOLD = (184, 146, 74)        # #b8924a 暗金（gui.rpy accent_color）
GOLD_LIGHT = (217, 184, 106)  # #d9b86a 次亮金（仅浮层四角微光）
CREAM = (236, 231, 221)       # #ece7dd 米白
BRIGHT_GOLD = (232, 207, 154)  # #e8cf9a 亮金（hover / tertiary / warning）
PARCH = (232, 220, 192)       # #e8dcc0 浮层羊皮纸米白（代码兜底同色）
PARCH_DK = (214, 198, 164)    # 羊皮纸做旧暗斑（同系加深，不引入新色相）
PARCH_LT = (246, 239, 218)    # 羊皮纸做旧亮斑

SYM_SIZE = 48
SYM_GLYPH = 24  # 48px 档字形公称尺寸（v3.3 §2.4：● 直径 24px）


def rgba(c, a):
    return (c[0], c[1], c[2], int(max(0, min(255, a))))


def down(img, s=S):
    w, h = img.size
    return img.resize((w // s, h // s), Image.LANCZOS)


def new_canvas(size, s=S):
    W = size[0] * s
    H = size[1] * s
    return Image.new("RGBA", (W, H), (0, 0, 0, 0)), W, H


# ===========================================================================
# P0-1 色盲符号（几何形状须与 Unicode ●◆▲○□△ 同形，扁平、无渐变、无投影）
# ===========================================================================
def sym_filled_circle(color):
    img, W, H = new_canvas((SYM_SIZE, SYM_SIZE))
    d = ImageDraw.Draw(img)
    c = W / 2.0
    r = SYM_GLYPH / 2.0 * S  # 半径 48（直径 24px 档）
    d.ellipse([c - r, c - r, c + r, c + r], fill=rgba(color, 255))
    return down(img)


def sym_filled_diamond(color):
    img, W, H = new_canvas((SYM_SIZE, SYM_SIZE))
    d = ImageDraw.Draw(img)
    c = W / 2.0
    k = SYM_GLYPH / 2.0 * S  # 半对角线 48（对角 24px 档）
    d.polygon([(c, c - k), (c + k, c), (c, c + k), (c - k, c)], fill=rgba(color, 255))
    return down(img)


def sym_filled_triangle(color):
    img, W, H = new_canvas((SYM_SIZE, SYM_SIZE))
    d = ImageDraw.Draw(img)
    c = W / 2.0
    # Unicode ▲ 字怀略宽于等边：宽 26px，高 ≈23px，整体光学居中（略上移 1px）
    half_w = 13.0 * S
    hgt = 23.0 * S
    top = c - hgt / 2.0 - 1 * S
    d.polygon([(c, top), (c + half_w, top + hgt), (c - half_w, top + hgt)],
              fill=rgba(color, 255))
    return down(img)


def sym_ring(color):
    img, W, H = new_canvas((SYM_SIZE, SYM_SIZE))
    d = ImageDraw.Draw(img)
    c = W / 2.0
    r = SYM_GLYPH / 2.0 * S
    w = 9  # ≈2.2px（○ 笔画约 0.09em）
    d.ellipse([c - r, c - r, c + r, c + r], outline=rgba(color, 255), width=w)
    return down(img)


def sym_triangle_outline(color):
    img, W, H = new_canvas((SYM_SIZE, SYM_SIZE))
    d = ImageDraw.Draw(img)
    c = W / 2.0
    half_w = 13.0 * S
    hgt = 23.0 * S
    top = c - hgt / 2.0 - 1 * S
    w = 9
    d.polygon([(c, top), (c + half_w, top + hgt), (c - half_w, top + hgt)],
              outline=rgba(color, 255), width=w)
    return down(img)


def sym_square_outline(color):
    img, W, H = new_canvas((SYM_SIZE, SYM_SIZE))
    d = ImageDraw.Draw(img)
    c = W / 2.0
    k = 23.0 / 2.0 * S  # □ 字怀 23px
    w = 9
    d.rectangle([c - k, c - k, c + k, c + k], outline=rgba(color, 255), width=w)
    return down(img)


# ===========================================================================
# P0-2 F.7 极轻记号 hover：亮金 ● + 细暗金描边 + 外柔光晕
# ===========================================================================
def sym_f7_hover():
    img, W, H = new_canvas((SYM_SIZE, SYM_SIZE))
    c = W / 2.0

    # ① 外柔光晕（径向，hover  affordance；由宽到窄绘制，规避 RGBA 替换语义）
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r_f, a in ((23.0, 14), (20.0, 22), (17.0, 30), (14.5, 40)):
        r = r_f * S
        gd.ellipse([c - r, c - r, c + r, c + r], fill=rgba(BRIGHT_GOLD, a))
    glow = glow.filter(ImageFilter.GaussianBlur(2.0 * S))
    img = Image.alpha_composite(img, glow)

    d = ImageDraw.Draw(img)
    r = SYM_GLYPH / 2.0 * S
    # ② 亮金实心 ●
    d.ellipse([c - r, c - r, c + r, c + r], fill=rgba(BRIGHT_GOLD, 255))
    # ③ 细暗金描边（1.5px，骑在圆缘上；全不透明，AA 交降采样）
    w = 6
    d.ellipse([c - r, c - r, c + r, c + r], outline=rgba(GOLD, 255), width=w)
    # 注：不加方向性高光——hover「亮度抬升」由外光晕承担，圆盘保持 #e8cf9a 平涂，
    #     与色盲符号扁平字形同族（v3.3 §2.4）。
    return down(img)


# ===========================================================================
# P0-3 追记浮层背景：900×120 米白羊皮纸 + 暗金细描边（九宫格 Frame 8,8）
# ===========================================================================
def build_tracing_overlay(w=900, h=120):
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), rgba(PARCH, 255))
    arr = np.array(img)

    # ① 细颗粒（羊皮纸做旧，固定种子可复现；±4，中心文字区保持干净）
    rng = np.random.default_rng(20260919)
    noise = (rng.integers(0, 256, (H, W), dtype=np.int32) - 127.5) * (4.0 / 127.5)
    for ch in range(3):
        arr[:, :, ch] = np.clip(arr[:, :, ch].astype(np.float32) + noise, 0, 255)
    img = Image.fromarray(arr.astype(np.uint8), "RGBA")

    # ② 云状纸斑（低频随机场，无圆形边界；暗斑/亮斑同系，极弱叠加）
    brng = np.random.default_rng(9192026)
    cw, ch = max(1, W // 16), max(1, H // 16)
    field = brng.normal(0, 1, (ch, cw))
    fL = (Image.fromarray(np.clip(field * 42 + 128, 0, 255).astype(np.uint8), "L")
          .filter(ImageFilter.GaussianBlur(2.6)).resize((W, H), Image.BICUBIC))
    fav = np.array(fL).astype(np.float32) - 128.0
    tint = np.zeros((H, W, 4), dtype=np.uint8)
    neg = fav < 0
    tint[neg, 0:3] = PARCH_DK
    tint[~neg, 0:3] = PARCH_LT
    tint[:, :, 3] = np.clip(np.abs(fav) * 0.32, 0, 13).astype(np.uint8)
    img = Image.alpha_composite(img, Image.fromarray(tint, "RGBA"))

    # ②b 横向纸纤维（短细线，沿纸纹方向，超采样后降采样得柔丝）
    fib = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fib)
    for _ in range(240):
        fy = brng.uniform(0, H)
        fx = brng.uniform(-40 * S, W)
        flen = brng.uniform(20, 130) * S
        col = PARCH_DK if brng.random() < 0.72 else PARCH_LT
        fa2 = brng.uniform(12, 26)  # 降采样 4× 后约 3~7
        fd.line([(fx, fy), (fx + flen, fy + brng.uniform(-0.6, 0.6) * S)],
                fill=rgba(col, fa2), width=2)
    img = Image.alpha_composite(img, fib)

    # ③ 边缘内暗影（羊皮纸四边旧化，给浮层厚度；上下边略重于左右）
    edge = 10 * S
    yy, xx = np.mgrid[0:H, 0:W]
    edge_f = edge
    top = np.clip(1.0 - yy / edge_f, 0, 1)
    bot = np.clip(1.0 - (H - 1 - yy) / edge_f, 0, 1)
    lef = np.clip(1.0 - xx / (edge_f * 1.6), 0, 1)
    rig = np.clip(1.0 - (W - 1 - xx) / (edge_f * 1.6), 0, 1)
    m = np.maximum(np.maximum(top, bot) * 0.85, np.maximum(lef, rig) * 0.5)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sha = np.array(sh)
    sha[:, :, 3] = (m * 26).astype(np.uint8)
    sha[:, :, 0] = PARCH_DK[0]
    sha[:, :, 1] = PARCH_DK[1]
    sha[:, :, 2] = PARCH_DK[2]
    img = Image.alpha_composite(img, Image.fromarray(sha, "RGBA"))

    # ④ 内发丝线（inset 4px，alpha 70）——独立层 alpha_composite 混合
    #    （ImageDraw RGBA 是替换语义，直接画在实底上会把该列 alpha 改成 70）
    hair = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hair)
    wi = max(2, S - 2)  # 降采样后约 0.75px 发丝
    ins = 4 * S
    hd.rectangle([ins, ins, W - 1 - ins, H - 1 - ins],
                 outline=rgba(GOLD, 70), width=wi)
    img = Image.alpha_composite(img, hair)

    # 羊皮纸实底：基底全程 alpha=255，复合后仍全域不透明（等同代码兜底 Solid）
    out = down(img)

    # ⑤ 外 1px 暗金实线（最终分辨率，外缘像素逐字 #b8924a）
    fw, fh = out.size
    fd = ImageDraw.Draw(out)
    fd.rectangle([0, 0, fw - 1, fh - 1], outline=rgba(GOLD, 255), width=1)

    # ⑥ 四角微光刻线（落在 8px 九宫格角区内，Frame 拉伸不形变）——半透明，独立层混合
    deco = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    tick, o = 6, 2
    for (sx, sy, dx, dy) in ((0, 0, 1, 1), (fw - 1, 0, -1, 1),
                             (0, fh - 1, 1, -1), (fw - 1, fh - 1, -1, -1)):
        dd.line([(sx + dx * o, sy + dy * o), (sx + dx * tick, sy + dy * o)],
                fill=rgba(GOLD_LIGHT, 150), width=1)
        dd.line([(sx + dx * o, sy + dy * o), (sx + dx * o, sy + dy * tick)],
                fill=rgba(GOLD_LIGHT, 150), width=1)
    return Image.alpha_composite(out, deco)


# ===========================================================================
def save(img, name):
    path = os.path.join(OUT, name)
    img.save(path, "PNG", optimize=True)
    print("  {:<32} {} {}  {}B".format(
        name, "%dx%d" % img.size, img.mode, os.path.getsize(path)))


def main():
    if not os.path.isdir(OUT):
        print("找不到输出目录：{}".format(OUT))
        return 2
    print("生成 v3.4 P0 UI 切图 → {}".format(OUT))

    # ---- P0-1 色盲符号备选切图（6）----
    save(sym_filled_circle(GOLD), "ui_cb_symbol_primary.png")
    save(sym_filled_diamond(CREAM), "ui_cb_symbol_secondary.png")
    save(sym_filled_triangle(BRIGHT_GOLD), "ui_cb_symbol_tertiary.png")
    save(sym_ring(CREAM), "ui_cb_symbol_neutral.png")
    save(sym_triangle_outline(BRIGHT_GOLD), "ui_cb_symbol_warning.png")
    save(sym_square_outline(GOLD), "ui_cb_symbol_square.png")

    # ---- P0-2 F.7 hover ----
    save(sym_f7_hover(), "ui_f7_marker_hover.png")

    # ---- P0-3 追记浮层背景 ----
    save(build_tracing_overlay(), "ui_tracing_overlay.png")

    print("完成：8 张（6 色盲符号备选 + 1 F.7 hover + 1 追记浮层背景）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
