# -*- coding: utf-8 -*-
"""程序化墨水画（sumi-e / painterly ink）三态变体生成器。

分工（P0-3 §1.3 / P1-3 §1.3）：
  · 手账「平面图解」页 = 图解风（现有 *_tri.svg，几何化、冷色）
  · 推理剧场 D2 三态   = 墨水画风（本脚本 *_tri_ink.svg，暖墨、笔触）
  两者**共享底稿布局**（同 1600×480、同三格 500×480、同状态语义）。

约束：
  · Ren'Py 8.5.3 经 SDL2_image/nanosvg 解码 SVG —— **不支持 filter/渐变遮罩**，
    一律用「扁平填充 + opacity 叠层 + 双线笔触 + 点画」模拟水墨。
  · 画布深色底（#12100C）是刻意的：theater_tri_overlay 用**纯黑矩形遮罩**逐格
    揭示，深色底才能让遮罩自然融入；浅色纸底会出现刺眼黑块。
  · ⛔ 推理公平性：画面零可读文本提示答案，中段格仅一个方向箭头。
"""
from pathlib import Path

OUT = Path("YYZA/game/images/diagrams")
OUT.mkdir(parents=True, exist_ok=True)

# ---- 墨水画色板（深地·骨白墨·赭金·克制朱红）----
BG       = "#12100C"   # 深墨地（与剧场黑场同族）
PAPER    = "#1B1712"   # 格内微亮底
INK      = "#E8DCC2"   # 骨白主墨
INK_MID  = "#B7A98C"   # 中墨（次级结构）
INK_WASH = "#6E6350"   # 淡墨晕染
GOLD     = "#B8924A"   # 赭金（标题，与剧场条同色）
ACCENT   = "#9C3A28"   # 朱红（仅关键状态，克制）
MUTED    = "#8E8267"   # 说明文字

S = "Noto Sans SC, sans-serif"


def _frame(x, y, w, h):
    """手绘感双线框：主线 + 偏移淡墨回声线，模拟运笔不匀。"""
    return [
        f'<path d="M{x+3} {y+3} L{x+w-4} {y+1} L{x+w-1} {y+h-4} L{x+5} {y+h-2} Z" '
        f'fill="none" stroke="{INK}" stroke-width="3.5" stroke-linejoin="round"/>',
        f'<path d="M{x+7} {y+7} L{x+w-8} {y+5} L{x+w-6} {y+h-8} L{x+9} {y+h-6} Z" '
        f'fill="none" stroke="{INK_WASH}" stroke-width="1.6" opacity="0.55"/>',
    ]


def _grain(x, y, w, h, seed):
    """纸纹/噪点：稀疏短线与点，给水墨底一点呼吸感。"""
    out, s = [], seed
    for i in range(14):
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        px = x + 14 + (s % max(1, int(w - 28)))
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        py = y + 14 + (s % max(1, int(h - 28)))
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        ln = 4 + (s % 16)
        out.append(f'<line x1="{px}" y1="{py}" x2="{px+ln}" y2="{py+1}" '
                   f'stroke="{INK_WASH}" stroke-width="1" opacity="0.16"/>')
    return out


def _brush(x1, y1, x2, y2, wid, color=INK, op=1.0):
    """三层叠出笔锋：粗淡底 + 中主笔 + 细亮脊。"""
    return [
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{INK_WASH}" '
        f'stroke-width="{wid+3}" stroke-linecap="round" opacity="{op*0.45}"/>',
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
        f'stroke-width="{wid}" stroke-linecap="round" opacity="{op}"/>',
    ]


def _arrow(x1, y1, x2, y2):
    """中段动作方向箭头（初态/终态格禁用）。"""
    return [
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{ACCENT}" '
        f'stroke-width="5" stroke-linecap="round"/>',
        f'<path d="M{x2} {y2} l-16 -9 l3 9 l-3 9 z" fill="{ACCENT}"/>',
    ]


def _dust(cx, cy, r, disturbed=False, seed=7):
    """灰层：淡墨晕 + 点画颗粒；扰动时画出扇形拨痕。"""
    out = [f'<ellipse cx="{cx}" cy="{cy}" rx="{r}" ry="{r*0.55:.0f}" '
           f'fill="{INK_WASH}" opacity="0.42"/>']
    s = seed
    for i in range(22):
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        ang = (s % 628) / 100.0
        rad = (s >> 8) % int(r)
        px = cx + int(rad * __import__('math').cos(ang))
        py = cy + int(rad * 0.55 * __import__('math').sin(ang))
        out.append(f'<circle cx="{px}" cy="{py}" r="{1+(s%3)}" fill="{INK}" opacity="0.5"/>')
    if disturbed:
        out += [
            f'<path d="M{cx-r*0.7:.0f} {cy+14} Q{cx} {cy-40} {cx+r*0.7:.0f} {cy+14}" '
            f'fill="none" stroke="{PAPER}" stroke-width="22" stroke-linecap="round" opacity="0.85"/>',
            f'<path d="M{cx-r*0.7:.0f} {cy+14} Q{cx} {cy-40} {cx+r*0.7:.0f} {cy+14}" '
            f'fill="none" stroke="{INK_WASH}" stroke-width="6" opacity="0.75"/>',
        ]
    return out


def _bundle(cx, cy, w, h, tie=True):
    """覆布包裹 —— 画法统一放在 `tri_shapes.bundle`（三套生成器共用）。"""
    from tri_shapes import bundle
    return [bundle(cx, cy, w, h, INK, PAPER, INK_MID, tie=tie)]


def _guillotine(cx, cy, stage):
    """断头台：0就位 / 1落刃 / 2分离。"""
    o = []
    # 立柱与顶梁
    o += _brush(cx-135, cy-150, cx-135, cy+115, 9)
    o += _brush(cx+135, cy-150, cx+135, cy+115, 9)
    o += _brush(cx-150, cy-150, cx+150, cy-150, 10)
    o += _brush(cx-150, cy+115, cx+150, cy+115, 7, INK_MID, 0.8)
    # 刀片位置
    blade_y = cy - 95 if stage != 1 else cy - 5
    if stage == 1:
        o += [f'<path d="M{cx-115} {cy-70} L{cx+115} {cy-70} L{cx+95} {cy-30} L{cx-95} {cy-30} Z" '
              f'fill="{INK}" opacity="0.92"/>',
              f'<line x1="{cx-130}" y1="{cy-105}" x2="{cx+130}" y2="{cy+60}" '
              f'stroke="{ACCENT}" stroke-width="6" opacity="0.85"/>']
    else:
        o += [f'<path d="M{cx-115} {blade_y} L{cx+115} {blade_y} L{cx+95} {blade_y+42} L{cx-95} {blade_y+42} Z" '
              f'fill="{INK}" opacity="0.92"/>']
    o += _brush(cx, cy-150, cx, cy-105, 4, INK_MID, 0.8)  # 吊索
    # 台面与人形
    o += _brush(cx-110, cy+115, cx+110, cy+115, 8, INK)
    if stage == 0:
        o += [f'<circle cx="{cx}" cy="{cy+5}" r="30" fill="{INK}"/>',
              f'<path d="M{cx-34} {cy+38} L{cx+34} {cy+38} L{cx+40} {cy+115} L{cx-40} {cy+115} Z" fill="{INK}"/>',
              f'<path d="M{cx-38} {cy-8} Q{cx} {cy-30} {cx+38} {cy-8}" fill="none" '
              f'stroke="{INK_MID}" stroke-width="7"/>']
    elif stage == 1:
        o += [f'<circle cx="{cx}" cy="{cy+8}" r="28" fill="{INK}"/>',
              f'<path d="M{cx-32} {cy+40} L{cx+32} {cy+40} L{cx+38} {cy+115} L{cx-38} {cy+115} Z" fill="{INK}"/>',
              f'<path d="M{cx-34} {cy+4} L{cx+34} {cy+4}" stroke="{ACCENT}" stroke-width="5"/>']
    else:
        # 分离：两件**覆布形体**（台上横卧一件、台侧较小一件）。
        # ⚠️ 原来画的是裸圆 + 梯形（头+躯体），img2img 会读成「头 + 身体」
        #    并把终态格画成玩偶/无头人 → 改用 _bundle 覆布形体规避。
        o += _bundle(cx + 4, cy + 78, 136, 62, tie=False)
        o += _bundle(cx + 86, cy + 96, 74, 52, tie=True)
        # 分离标记（朱红虚线，位于原颈位）
        o += [f'<line x1="{cx-40}" y1="{cy+30}" x2="{cx+40}" y2="{cy+30}" stroke="{ACCENT}" '
              f'stroke-width="4" stroke-dasharray="7 6" opacity="0.8"/>']
    return o


def _key_cell(cx, cy, stage):
    """备用钥匙覆灰柜：0覆灰 / 1取钥 / 2复原。"""
    o = [f'<rect x="{cx-150}" y="{cy-125}" width="300" height="250" rx="14" '
         f'fill="{PAPER}" stroke="{INK}" stroke-width="5"/>',
         f'<rect x="{cx-150}" y="{cy-125}" width="300" height="250" rx="14" '
         f'fill="none" stroke="{INK_WASH}" stroke-width="10" opacity="0.35"/>',
         f'<text x="{cx}" y="{cy-88}" text-anchor="middle" fill="{MUTED}" '
         f'font-family="{S}" font-size="24">保险柜</text>']
    disturbed = (stage == 1)
    o += _dust(cx, cy + 22, 118, disturbed=disturbed, seed=11 + stage)
    if stage == 0:
        # 钥匙全没于灰下
        o += [f'<path d="M{cx-42} {cy+30} L{cx+46} {cy+30}" stroke="{INK}" stroke-width="7" '
              f'stroke-linecap="round" opacity="0.35"/>',
              f'<circle cx="{cx-52}" cy="{cy+30}" r="16" fill="none" stroke="{INK}" '
              f'stroke-width="6" opacity="0.35"/>']
    elif stage == 1:
        # 灰被拨开，钥匙半露 + 一只手（仅手与腕，无脸无全身）
        o += [f'<path d="M{cx-40} {cy+18} L{cx+52} {cy+18}" stroke="{INK}" stroke-width="8" '
              f'stroke-linecap="round"/>',
              f'<circle cx="{cx-52}" cy="{cy+18}" r="17" fill="none" stroke="{INK}" stroke-width="7"/>',
              f'<path d="M{cx+150} {cy-10} L{cx+62} {cy+18}" stroke="{INK_MID}" stroke-width="26" '
              f'stroke-linecap="round"/>',
              f'<path d="M{cx+150} {cy-10} L{cx+62} {cy+18}" stroke="{INK}" stroke-width="16" '
              f'stroke-linecap="round"/>']
        o += _arrow(cx + 132, cy + 78, cx + 78, cy + 44)
    else:
        # 复原：灰面重新均匀，肉眼与初态不可辨
        o += [f'<path d="M{cx-42} {cy+30} L{cx+46} {cy+30}" stroke="{INK}" stroke-width="7" '
              f'stroke-linecap="round" opacity="0.35"/>',
              f'<circle cx="{cx-52}" cy="{cy+30}" r="16" fill="none" stroke="{INK}" '
              f'stroke-width="6" opacity="0.35"/>']
    return o


def _swap_cell(cx, cy, stage):
    """假发换头：0分离 / 1换置 / 2复位。"""
    o = [f'<rect x="{cx-145}" y="{cy-125}" width="290" height="250" rx="10" '
         f'fill="{PAPER}" stroke="{INK}" stroke-width="5"/>',
         f'<text x="{cx}" y="{cy-88}" text-anchor="middle" fill="{MUTED}" '
         f'font-family="{S}" font-size="24">柜／台</text>']
    if stage == 0:
        # 初态：圆包裹（左）+ 长包裹（右），清楚分开
        # ⚠️ 两者都必须 **w > h**（横躺），否则竖长坨形会读成坐姿小人
        o += _bundle(cx - 72, cy + 34, 96, 74, tie=True)
        o += _bundle(cx + 62, cy + 50, 138, 62, tie=False)
    elif stage == 1:
        # 中段：两件正在互换位置（对角交叉）+ 单个箭头
        o += _bundle(cx - 66, cy + 58, 98, 72, tie=True)
        o += _bundle(cx + 66, cy - 24, 98, 72, tie=True)
        o += _arrow(cx - 46, cy + 6, cx + 46, cy - 30)
    else:
        # 终态：只剩一件长包裹横卧
        o += _bundle(cx, cy + 52, 158, 72, tie=False)
    return o


def _ash_cell(cx, cy, stage):
    """覆灰撒放：0均匀 / 1扰动 / 2复原。"""
    o = [f'<rect x="{cx-150}" y="{cy-125}" width="300" height="250" rx="12" '
         f'fill="{PAPER}" stroke="{INK}" stroke-width="5"/>',
         f'<text x="{cx}" y="{cy-88}" text-anchor="middle" fill="{MUTED}" '
         f'font-family="{S}" font-size="24">柜面</text>']
    o += _dust(cx, cy + 20, 122, disturbed=(stage == 1), seed=23 + stage)
    if stage == 1:
        o += _brush(cx - 66, cy + 66, cx + 66, cy + 66, 5, INK_MID, 0.9)
        o += _arrow(cx + 96, cy + 84, cx + 44, cy + 60)
    return o


PANELS = {
    "b1_guillotine_tri_ink.svg": ("B-1 断头台活体斩首", _guillotine,
                                  [("初态 · 就位", "人仍在台上"),
                                   ("中段 · 落刃", "刃落下，动作进行"),
                                   ("终态 · 分离", "头身分离")]),
    "b2_spare_key_tri_ink.svg":  ("B-2 备用钥匙使用", _key_cell,
                                  [("初态 · 覆灰", "钥匙藏在灰下"),
                                   ("中段 · 取钥", "灰被拨开，钥匙显形"),
                                   ("终态 · 复原", "灰面恢复原样")]),
    "b3_wig_head_swap_tri_ink.svg": ("B-3 假发换头", _swap_cell,
                                  [("初态 · 分离", "头与身体分开"),
                                   ("中段 · 换置", "位置发生交换"),
                                   ("终态 · 复位", "外观恢复原状")]),
    "b4_ash_restore_tri_ink.svg": ("B-4 覆灰撒放", _ash_cell,
                                  [("初态 · 均匀", "灰面均匀"),
                                   ("中段 · 扰动", "灰面被拨动"),
                                   ("终态 · 复原", "灰面重新覆盖")]),
}


def build(name, title, drawer, captions):
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="480" viewBox="0 0 1600 480">',
        f'<defs><style>.t{{font:bold 28px {S};fill:{GOLD};}}'
        f'.c{{font:20px {S};fill:{MUTED};}}</style></defs>',
        f'<rect width="1600" height="480" fill="{BG}"/>',
        f'<text x="800" y="34" text-anchor="middle" class="t">{title}</text>',
    ]
    for i, ((head, desc), _) in enumerate(zip(captions, range(3))):
        x, cx = 25 + i * 525, 275 + i * 525
        parts += _frame(x, 52, 500, 366)
        parts += _grain(x, 52, 500, 366, 1000 + i * 977)
        parts += drawer(cx, 250, i)
        parts += [f'<text x="{cx}" y="76" text-anchor="middle" class="t" '
                  f'font-size="23">{head}</text>',
                  f'<text x="{cx}" y="404" text-anchor="middle" class="c">{desc}</text>']
    # 中段方向箭头（连接两格）
    for gx in (532, 1057):
        parts += _arrow(gx - 26, 244, gx + 26, 244)
    parts += ["</svg>"]
    (OUT / name).write_text("".join(parts), encoding="utf-8")
    print("ink:", name)


for _n, (_t, _d, _c) in PANELS.items():
    build(_n, _t, _d, _c)

print("done")
