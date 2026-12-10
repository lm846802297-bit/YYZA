# -*- coding: utf-8 -*-
"""三态图共用形状 —— 三套生成器（图解风 p13 / 图解风 p2 / 墨水画风 ink）共用
========================================================================
存在的理由：同一语义（如「覆布包裹」）原本在三个脚本里各画一遍，
改一处就造成三套风格漂移（2026-10-01 实测踩坑：只改了 ink 版，
导致手账图解风与剧场墨水画风布局不一致）。

⚠️ bundle() 的关键约束（实测教训，勿改）：
    **必须宽 > 高（横躺），且不能是「上圆下方」的直立轮廓**。
    竖长的上圆下方形状 == 「坐着的小人（头+身体）」剪影，
    即使 prompt 明写"禁止人物"，img2img 仍会把它画成小人。
    故：横向枕头状 + 顶部布角尖刺（打散对称人形轮廓）+ 多道横向布褶。
"""


def bundle(cx, cy, w, h, ink, fold, mid, tie=True):
    """横向覆布包裹（布包）——返回 SVG 字符串。

    Args:
        cx, cy: 中心；w, h: 宽高（**必须 w > h**）
        ink: 主体填充色
        fold: 布褶描边色（通常取底色，做出"凹痕"效果）
        mid: 顶部绳结色
        tie: 是否画顶部绳结
    """
    x0, x1 = cx - w // 2, cx + w // 2
    y0, y1 = cy - h // 2, cy + h // 2
    o = [f'<path d="M{x0} {y1} '
         f'L{x0 + 8} {y0 + h // 5} '
         f'Q{x0 + w // 3} {y0 - 6} {cx} {y0 + 4} '
         f'Q{x1 - w // 3} {y0 - 6} {x1 - 8} {y0 + h // 5} '
         f'L{x1} {y1} Z" fill="{ink}"/>']
    # 布角（收口尖角，打散对称人形轮廓）
    o += [f'<path d="M{x0 + w // 6} {y0 + 8} L{x0 + w // 5} {y0 - 15} '
          f'L{x0 + w // 4} {y0 + 6} Z" fill="{ink}"/>',
          f'<path d="M{x1 - w // 5} {y0 + 6} L{x1 - w // 6} {y0 - 13} '
          f'L{x1 - w // 4} {y0 + 10} Z" fill="{ink}"/>']
    # 横向布褶（多道 → 强调「布」而非皮肤）
    for dy, op in ((0.38, 0.50), (0.60, 0.42), (0.82, 0.30)):
        yy = y0 + int(h * dy)
        o.append(f'<path d="M{x0 + 10} {yy} Q{cx} {yy - 6} {x1 - 10} {yy}" '
                 f'fill="none" stroke="{fold}" stroke-width="4" opacity="{op}"/>')
    if tie:
        o.append(f'<path d="M{cx - 10} {y0 + 2} L{cx + 10} {y0 + 2}" '
                 f'stroke="{mid}" stroke-width="7" stroke-linecap="round"/>')
    return "".join(o)
