# -*- coding: utf-8 -*-
"""生成「线索图」（复盘模式 clue_graph_screen）专用 UI 资产。

设计约束（与项目既有 UI 语言对齐）：
  · 色系取自 ui_notebook_tab_idle.png 实测值——面板 (28,24,17,220)、选中 (38,32,20,240)
  · 金色系 #d4b86a / #ffd778 / #cfa554（来自 hand账页签与详情文字）
  · 输出 PNG-24 RGBA（UI 需叠加，禁 JPEG）；文件名全 ASCII，命名 ui_graph_{元素}_{状态}.png
  · 造型走「超采样→降采样」以获得抗锯齿细线（ImageDraw 无 AA）

九宫格边界（Frame 用，见 systems/replay.rpy 注释）：
  · ui_graph_node_*.png      132×60  → Frame(..., 16, 16, 16, 16)
  · ui_graph_detail.png      480×420 → Frame(..., 20, 20, 20, 20)

重跑方式：python tools/gen_graph_ui_assets.py
（幂等：同名覆盖；改视觉先改本脚本再重跑，不手改 PNG）
"""


import math
import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "YYZA", "game", "images", "ui")

# ---- 调色板（实测对齐既有 UI）----
GOLD = (212, 184, 106)        # #d4b86a 主金
GOLD_BR = (255, 215, 120)     # #ffd778 亮金
GOLD_PALE = (255, 233, 182)   # #ffe9b6 高光
GOLD_DK = (140, 110, 56)      # 暗金
PANEL = (28, 24, 17)          # idle 面板底
PANEL_SEL = (38, 32, 20)      # selected 面板底
PANEL_REL = (32, 27, 19)      # related 面板底
INK_DEEP = (10, 8, 5)         # 画布最外圈
INK_MID = (20, 16, 11)        # 画布中圈

# 节点椭圆几何（与 systems/replay.rpy clue_graph_layout 保持一致）
GEO_CX, GEO_CY = 830, 470
GEO_A, GEO_B = 560, 300


def ss(img, factor):
    """超采样降采样。"""
    w, h = img.size
    return img.resize((w // factor, h // factor), Image.LANCZOS)


def rgba(color, alpha):
    return (color[0], color[1], color[2], int(alpha))


def mix(a, b, k):
    """线性混色 a→b（k=0 取 a，k=1 取 b）。"""
    return tuple(int(round(a[i] * (1 - k) + b[i] * k)) for i in range(3))


def brighten(c, k):
    """向白提亮（k=0 原色，k=1 纯白）。"""
    return mix(c, (255, 255, 255), k)


def darken(c, k):
    """向黑压暗。"""
    return mix(c, (0, 0, 0), k)


# ---------------------------------------------------------------- 画布底
def build_canvas(w=1700, h=900, S=2):
    W, H = w * S, h * S
    # ① 径向底：中心稍亮、外缘沉入墨色（radial_gradient 拉伸后天然是椭圆分布）
    rad = Image.radial_gradient("L").resize((W, H), Image.BICUBIC)
    inner = Image.new("RGB", (W, H), INK_MID)
    outer = Image.new("RGB", (W, H), INK_DEEP)
    base = Image.composite(inner, outer, rad.point(lambda v: 255 - min(255, int(v * 1.35))))
    img = base.convert("RGBA")

    d = ImageDraw.Draw(img, "RGBA")

    # ② 细网格（34px 次格 / 170px 主格）
    for x in range(0, W, 34 * S):
        major = (x % (170 * S) == 0)
        d.line([(x, 0), (x, H)], fill=rgba(GOLD, 26 if major else 10), width=S)
    for y in range(0, H, 34 * S):
        major = (y % (170 * S) == 0)
        d.line([(0, y), (W, y)], fill=rgba(GOLD, 26 if major else 10), width=S)

    # ③ 同心椭圆导轨与中心徽记**不再烘进画布**——拆成 ui_graph_ring.png /
    #    ui_graph_emblem.png 由屏幕按布局动态摆放（这样 >14 节点改双环、放大画布时
    #    导轨与徽记能跟着走；烘死在底图里就只能服务单一尺寸）

    # ④ 四边内侧金线（把画布「框」住，但不能太抢）
    inset = 10 * S
    d.rectangle([inset, inset, W - inset, H - inset], outline=rgba(GOLD_DK, 44), width=S)
    cor = 46 * S
    for (sx, sy, dx, dy) in ((inset, inset, 1, 1), (W - inset, inset, -1, 1),
                             (inset, H - inset, 1, -1), (W - inset, H - inset, -1, -1)):
        d.line([(sx, sy), (sx + dx * cor, sy)], fill=rgba(GOLD_BR, 120), width=2 * S)
        d.line([(sx, sy), (sx, sy + dy * cor)], fill=rgba(GOLD_BR, 120), width=2 * S)

    # ⑥ 颗粒（防色带）＋ 外缘压暗
    grain = Image.effect_noise((W, H), 6).convert("L")
    layer = Image.new("RGBA", (W, H), rgba(GOLD, 0))
    layer.putalpha(grain.point(lambda v: int(abs(v - 128) * 0.16)))
    img = Image.alpha_composite(img, layer)

    vig = rad.point(lambda v: int(min(150, max(0, (v - 150) * 1.5))))
    shade = Image.new("RGBA", (W, H), rgba((0, 0, 0), 0))
    shade.putalpha(vig)
    img = Image.alpha_composite(img, shade)

    return ss(img, S)


# ---------------------------------------------------------------- 环形导轨（可缩放）
def build_ring(size=1024, S=2):
    """圆形导轨（+8 向刻度）。inscribed 于正方形，屏幕端按 (2rx, 2ry) 缩放即成椭圆。

    刻度使它在旋转时可见——选中节点周围那圈缓慢自转的「罗盘环」复用本资产。
    """
    W = size * S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    c = W / 2.0
    R = c - 2 * S
    d.ellipse([c - R, c - R, c + R, c + R], outline=rgba(GOLD, 44), width=S)
    d.ellipse([c - R * 0.965, c - R * 0.965, c + R * 0.965, c + R * 0.965],
              outline=rgba(GOLD, 16), width=S)
    for i in range(8):
        ang = math.pi * i / 4.0
        long = (i % 2 == 0)
        r0, r1 = R * (0.86 if long else 0.92), R
        a = 96 if long else 54
        d.line([(c + math.cos(ang) * r0, c + math.sin(ang) * r0),
                (c + math.cos(ang) * r1, c + math.sin(ang) * r1)],
               fill=rgba(GOLD_BR, a), width=(2 if long else 1) * S)
    img = img.filter(ImageFilter.GaussianBlur(0.4 * S))
    return ss(img, S)


# ---------------------------------------------------------------- 中心徽记（可缩放）
def build_emblem(size=400, S=3):
    """中心徽记：细环 + 8 向刻度 + 菱形。位置由屏幕按布局中心摆放。"""
    W = size * S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    c = W / 2.0
    for r, a in ((132, 66), (150, 40), (96, 32)):
        d.ellipse([c - r * S, c - r * S, c + r * S, c + r * S],
                  outline=rgba(GOLD, a), width=S)
    for i in range(8):
        ang = math.pi * i / 4.0
        for r0, r1, a in ((150, 168, 48), (132, 140, 64)):
            d.line([(c + math.cos(ang) * r0 * S, c + math.sin(ang) * r0 * S),
                    (c + math.cos(ang) * r1 * S, c + math.sin(ang) * r1 * S)],
                   fill=rgba(GOLD, a), width=S)
    dm = 14 * S
    d.polygon([(c, c - dm), (c + dm, c), (c, c + dm), (c - dm, c)],
              outline=rgba(GOLD_BR, 104), width=S)
    img = img.filter(ImageFilter.GaussianBlur(0.35 * S))
    return ss(img, S)


# ---------------------------------------------------------------- 边（连线）
def build_edge(w=320, h=12, bright=False, S=4):
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    cy = H // 2
    core = 3 if bright else 2
    col_core = GOLD_PALE if bright else GOLD_BR
    col_glow = GOLD_BR if bright else GOLD
    # 主体：两端各留 26px 渐隐（避免接头处生硬）
    span = 26 * S
    for i in range(W):
        t = min(1.0, min(i, W - 1 - i) / span)
        t = t * t * (3 - 2 * t)          # smoothstep
        if t <= 0.01:
            continue
        # 🔴 PIL 的 ImageDraw 用 RGBA 墨色是**替换**语义（非混合）→ 后画的层会整列
        #    覆盖先画的层。故三层光晕必须「由宽到窄」绘制：外圈柔光 → 中层 → 亮芯，
        #    否则宽层会把亮芯抹成同一 alpha（曾实测 max alpha 从 224 掉到 30）。
        d.line([(i, cy - 7 * S), (i, cy + 7 * S)],
               fill=rgba(col_glow, int(26 * t)), width=1)
        d.line([(i, cy - 4 * S), (i, cy + 4 * S)],
               fill=rgba(col_glow, int(80 * t)), width=1)
        d.line([(i, cy - core * S), (i, cy + core * S)],
               fill=rgba(col_core, (250 if bright else 224) * t), width=1)
    img = img.filter(ImageFilter.GaussianBlur(0.6 * S))
    return ss(img, S)


# ---------------------------------------------------------------- 标题饰线
def build_rule(w=920, h=18, S=4):
    """标题下的对称细饰线：两端渐隐 + 中心菱形 + 两侧小点。"""
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    cy = H // 2
    span = W * 0.30
    for i in range(W):
        t = min(1.0, min(i, W - 1 - i) / span)
        t = t * t * (3 - 2 * t)
        if t <= 0.01:
            continue
        # 同样由宽到窄：先柔光后细线，否则细线被抹
        d.line([(i, cy - 2 * S), (i, cy + 2 * S)], fill=rgba(GOLD, int(26 * t)), width=1)
        d.line([(i, cy), (i, cy)], fill=rgba(GOLD, int(150 * t)), width=S)
    cx = W // 2
    dm = 5 * S
    d.polygon([(cx, cy - dm), (cx + dm, cy), (cx, cy + dm), (cx - dm, cy)],
              fill=rgba(GOLD_BR, 200))
    for off in (14 * S, 22 * S):
        for sgn in (-1, 1):
            x = cx + sgn * off
            d.ellipse([x - 2 * S, cy - 2 * S, x + 2 * S, cy + 2 * S],
                      fill=rgba(GOLD, 150))
    img = img.filter(ImageFilter.GaussianBlur(0.4 * S))
    return ss(img, S)


# ---------------------------------------------------------------- 节点面板
def build_node(w=132, h=60, state="idle", day_color=None, S=4):
    """节点面板。day_color 给定则**色相＝案件日**（配 data/clue_days.rpy 的 CLUE_DAY_COLORS），
    state 只调制明度/描边权重（idle 暗描边 / rel 亮描边 / sel 双描边＋外环）——
    两个维度分离，才不会「按天染色后看不出选中态」。
    """
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    r = 8 * S

    base = {"idle": PANEL, "rel": PANEL_REL, "sel": PANEL_SEL}[state]
    if day_color is None:
        # 中性（未登记天数的线索，如尚未挂点的 H52）：沿用原暗金
        fill_c, edge_c, tick_c, hi_c = base, GOLD, GOLD_BR, GOLD_PALE
    else:
        fill_c = darken(mix(base, day_color, 0.30), 0.10)
        # sel 提亮只给 0.18：0.30 会把日色相冲成近白（09-18 实测 d1/d5/d7 描边几乎难分）
        edge_c = brighten(day_color, 0.18 if state == "sel" else 0.06)
        tick_c = brighten(day_color, 0.45)
        hi_c = brighten(day_color, 0.68)

    fill = {"idle": 232, "rel": 240, "sel": 248}[state]
    edge_a = {"idle": 112, "rel": 196, "sel": 244}[state]
    ew = (2 if state == "sel" else 1) * S

    d.rounded_rectangle([ew // 2, ew // 2, W - 1 - ew // 2, H - 1 - ew // 2],
                        radius=r, fill=rgba(fill_c, fill),
                        outline=rgba(edge_c, edge_a), width=ew)

    # 顶部内高光（立体感）——alpha 需够高，否则 RGBA 替换语义会把它变成「半透明洞」
    d.line([(r, 3 * S), (W - r, 3 * S)],
           fill=rgba(hi_c, 130 if state != "sel" else 170), width=S)
    # 底部内暗影
    d.line([(r, H - 4 * S), (W - r, H - 4 * S)],
           fill=rgba((0, 0, 0), 120), width=S)

    # 四角刻线（精致感）
    tick = 13 * S
    ta = {"idle": 96, "rel": 156, "sel": 216}[state]
    for (sx, sy, dx, dy) in ((0, 0, 1, 1), (W - 1, 0, -1, 1),
                             (0, H - 1, 1, -1), (W - 1, H - 1, -1, -1)):
        o = ew // 2
        d.line([(sx + dx * o, sy + dy * o), (sx + dx * tick, sy + dy * o)],
               fill=rgba(tick_c, ta), width=ew)
        d.line([(sx + dx * o, sy + dy * o), (sx + dx * o, sy + dy * tick)],
               fill=rgba(tick_c, ta), width=ew)

    if state == "sel":
        # 选中：外侧再套一圈细光环
        d.rounded_rectangle([2 * S, 2 * S, W - 2 * S, H - 2 * S],
                            radius=r + 3 * S, outline=rgba(hi_c, 68), width=S)
    img = img.filter(ImageFilter.GaussianBlur(0.35 * S))
    return ss(img, S)


# ---------------------------------------------------------------- 选中光晕
def build_halo(size=300, S=2):
    W = size * S
    g = Image.radial_gradient("L").resize((W, W), Image.BICUBIC)
    img = Image.new("RGBA", (W, W), rgba(GOLD_BR, 0))
    img.putalpha(g.point(lambda v: int(max(0.0, 96.0 * (1.0 - v / 255.0) ** 2.2))))
    return ss(img, S)


# ---------------------------------------------------------------- 详情面板
def build_detail(w=480, h=420, S=3):
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    o = 2 * S
    d.rounded_rectangle([o, o, W - 1 - o, H - 1 - o], radius=10 * S,
                        fill=(PANEL_SEL[0], PANEL_SEL[1], PANEL_SEL[2], 244),
                        outline=rgba(GOLD, 150), width=S)
    d.rounded_rectangle([6 * S, 6 * S, W - 6 * S, H - 6 * S], radius=7 * S,
                        outline=rgba(GOLD, 44), width=S)
    # 标题栏底色 + 顶部金线
    bar = 46 * S
    d.line([(10 * S, bar), (W - 10 * S, bar)], fill=rgba(GOLD, 110), width=S)
    for i in range(W):
        t = 1.0 - abs(i - W / 2.0) / (W / 2.0)
        a = int(46 * max(0.0, t) ** 1.6)
        if a:
            d.line([(i, 7 * S), (i, 9 * S)], fill=rgba(GOLD_BR, a), width=1)
    # 右下角装饰小三角（预留装饰位）
    img = img.filter(ImageFilter.GaussianBlur(0.3 * S))
    return ss(img, S)


def save(img, name):
    path = os.path.join(OUT, name)
    img.save(path, "PNG", optimize=True)
    print("  {:<28} {} {}  {}B".format(name, "%dx%d" % img.size, img.mode,
                                       os.path.getsize(path)))


def main():
    if not os.path.isdir(OUT):
        print("找不到输出目录：{}".format(OUT))
        return 2
    print("生成线索图 UI 资产 → {}".format(OUT))
    save(build_canvas(), "ui_graph_canvas.png")
    save(build_edge(), "ui_graph_edge.png")
    save(build_edge(bright=True), "ui_graph_edge_sel.png")
    # 中性节点（未登记案件日的线索，如尚未挂点的 H52）
    for st in ("idle", "rel", "sel"):
        save(build_node(state=st), "ui_graph_node_{}.png".format(st))
    # 按案件日着色的节点（色相＝日，明度/描边＝状态；色源＝gen_clue_days.DAY_COLORS）
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from gen_clue_days import DAY_COLORS, DAY_LABEL
    except ImportError as e:
        print("无法导入 gen_clue_days 的按日配色：{}".format(e))
        return 2
    n_day = 0
    for day in sorted(DAY_COLORS):
        for st in ("idle", "rel", "sel"):
            save(build_node(state=st, day_color=DAY_COLORS[day]),
                 "ui_graph_node_d{}_{}.png".format(day, st))
            n_day += 1
    print("按日节点资产 {} 个（日标签：{}）".format(
        n_day, " ".join("{}=>{}".format(d, DAY_LABEL[d]) for d in sorted(DAY_LABEL))))
    save(build_halo(), "ui_graph_halo.png")
    save(build_detail(), "ui_graph_detail.png")
    save(build_rule(), "ui_graph_rule.png")
    save(build_ring(), "ui_graph_ring.png")
    save(build_emblem(), "ui_graph_emblem.png")
    print("完成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
