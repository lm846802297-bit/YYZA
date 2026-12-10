#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_nohu_map_icons.py —— 《鸦》DLC 地图屏节点图标 ↔ 地点表 对应门禁（6 断言）。

背景（2026-10-17 批 A）：`YYZA/game/screens/nohu_map_screen.rpy` 的节点标记从
`Solid` 小色块换成美术方交付的 12 张 `images/ui/icon_nohu_<pid>.png`。

⚠️ 本器存在的理由（现有门禁的量程缺口 · 判据 35kg 同类）：
    `tools/check_displayable_refs.py` 只认**字面** `add "…png"`；
    地图屏的图标路径是**计算式**（`"images/ui/icon_nohu_%s.png" % pid`）
    ⇒ 静态引用检查器看不见它 —— 漏交一张图标、或地点改名后图标失联，
    既不会 lint 报错（`add` 一个不存在的文件要真跑到那一步才炸），
    也没有任何门禁覆盖 ⇒ 靠人眼。本器补这一面。

断言（rc＝不通过数）：
    A 屏内抠黑手段在场：`blend="add"`（黑底=加 0）＋ 计算式路径模板
      （⛔ 不能用 `matrixcolor` 顶替——浅底实测留亮色方雾，见屏头注）
    B 地点表可解析且非空（`NOHU_PLACES` 解析退化 ⇒ ⛔ 红，**「没查到」不是「合规」**）
    C 每个地点 id 都有 `icon_nohu_<id>.png`（美术漏交／改名失联）
    D ⛔ 无孤儿图标（有图无地点＝改名残留，会静默占位）
    E 三档图标尺寸 ≥ 64px（实测：1536px 线稿缩到 40px 时线宽不足一像素 ⇒ 不可见）
    F 底部操作条 ypos ≥ 900（原 630 会压住最下方节点卡片；2026-10-18 版面重排后
      节点中心最低 y≈842、名字下沿 ≈y884 ⇒ 950 仍安全）

⛔ 不写死「地点数 == 12」：地点是会长的事实源（判据 35iu 易变度量——数字只由生成器给）。
    B 只判「解析成功且非空」，C/D 用**双向对应**兜住增删。

阳性对照 tools/ctrl_nohu_map_icons.py（差分式：6 注入逐一 Δ=+1）。
退出码：0＝全绿；N＝不通过断言数（门禁口径）；2＝目标文件缺失。
"""
import io
import os
import re
import sys

# 🔴 35hk：非 GBK 字符（⇒ ⛔）在 GBK 管道下会 UnicodeEncodeError ⇒ 假红
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCREEN_REL = os.path.join("YYZA", "game", "screens", "nohu_map_screen.rpy")
PLACES_REL = os.path.join("YYZA", "game", "data", "nohu_places.rpy")
ICON_DIR_REL = os.path.join("YYZA", "game", "images", "ui")
ICON_PREFIX = "icon_nohu_"
MIN_SIZE = 64
MIN_BAR_Y = 900


def _read(rel):
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return None
    return io.open(p, encoding="utf-8").read()


def parse_places(text):
    """取 NOHU_PLACES 块里的地点 id（有序）。解析不出块 ⇒ None。"""
    if text is None:
        return None
    m = re.search(r"NOHU_PLACES\s*=\s*\{(.*?)\n    \}", text, re.S)
    if not m:
        return None
    return re.findall(r'"([a-z][a-z0-9_]*)"\s*:\s*\{', m.group(1))


def parse_icon_sizes(text):
    """屏内 nohu_map_icon(pid, N …) 的 N 列表。"""
    if text is None:
        return []
    return [int(n) for n in re.findall(r"nohu_map_icon\(\s*[^,]+,\s*(\d+)", text)]


def parse_bar_ypos(text):
    """底部操作条 hbox 的 ypos。找不到 ⇒ None。"""
    if text is None:
        return None
    m = re.search(r"hbox:\n\s+xalign 0\.5 ypos (\d+)", text)
    return int(m.group(1)) if m else None


def strip_comments(text):
    """去掉**整行注释**——⛔ 注释不得满足代码断言（本器头注里就写着 blend="add"，
    不剥离的话把代码删了照样绿 ⇒ 恒绿摆设，阳性对照会当场打不红）。"""
    if text is None:
        return None
    return "\n".join(l for l in text.splitlines() if not l.strip().startswith("#"))


def run_checks(screen_t, places_t, icon_names):
    """返回失败断言行列表（空＝全绿）。icon_names＝images/ui 下的图标文件名集合。"""
    fails = []
    code = strip_comments(screen_t)

    # A 抠黑手段 ＋ 计算式路径
    if screen_t is None:
        fails.append("A 屏文件缺失：%s" % SCREEN_REL)
    else:
        if 'blend="add"' not in code:
            fails.append('A 屏内无 blend="add"（黑底线稿会盖出黑方块；'
                         "⛔ matrixcolor 顶替会留亮色方雾，见屏头注）")
        if "images/ui/icon_nohu_%s.png" not in code:
            fails.append("A 屏内未用计算式图标路径 images/ui/icon_nohu_%s.png"
                         "（⛔ 静态引用检查器看不见计算式，路径模板是本器唯一锚点）")

    # B 地点表解析
    ids = parse_places(places_t)
    if places_t is None:
        fails.append("B 地点表缺失：%s" % PLACES_REL)
    elif not ids:
        fails.append("B NOHU_PLACES 未解析出任何地点 —— ⛔ 这不是合规，是没查到（解析退化）")

    # C/D 双向对应
    if ids:
        have = set(icon_names)
        missing = [i for i in ids if (ICON_PREFIX + i + ".png") not in have]
        if missing:
            fails.append("C 地点缺图标（%d 处）：%s" % (len(missing), "、".join(missing)))
        orphan = [n for n in sorted(have)
                  if n[len(ICON_PREFIX):-4] not in set(ids)]
        if orphan:
            fails.append("D 孤儿图标（有图无地点·改名残留 %d 处）：%s"
                         % (len(orphan), "、".join(orphan)))

    # E 尺寸下限
    sizes = parse_icon_sizes(code)
    if not sizes:
        fails.append("E 屏内未解析到 nohu_map_icon(…, N) 尺寸 —— 解析退化（⛔ 不是合规）")
    else:
        small = sorted(set(s for s in sizes if s < MIN_SIZE))
        if small:
            fails.append("E 图标尺寸过小 %s（下限 %dpx；实测 40px 线宽不足一像素不可见）"
                         % (small, MIN_SIZE))

    # F 底部操作条位置
    y = parse_bar_ypos(code)
    if y is None:
        fails.append("F 未解析到底部操作条 ypos —— 解析退化（⛔ 不是合规）")
    elif y < MIN_BAR_Y:
        fails.append("F 底部操作条 ypos=%d（下限 %d：节点名字下沿最高 ≈y884，会压住）"
                     % (y, MIN_BAR_Y))

    return fails


def main():
    screen_t = _read(SCREEN_REL)
    places_t = _read(PLACES_REL)
    icon_dir = os.path.join(ROOT, ICON_DIR_REL)
    if not os.path.isdir(icon_dir):
        print("❌ 图标目录缺失：%s" % ICON_DIR_REL)
        return 2
    icon_names = [n for n in os.listdir(icon_dir)
                  if n.startswith(ICON_PREFIX) and n.endswith(".png")]

    fails = run_checks(screen_t, places_t, icon_names)
    print("=" * 70)
    print("《鸦》地图屏节点图标 ↔ 地点表 对应（check_nohu_map_icons）")
    print("=" * 70)
    ids = parse_places(places_t) or []
    print("地点 %d 个｜图标 %d 张｜图标尺寸档 %s｜底部条 ypos %s"
          % (len(ids), len(icon_names), sorted(set(parse_icon_sizes(strip_comments(screen_t)))),
             parse_bar_ypos(strip_comments(screen_t))))
    if fails:
        for f in fails:
            print("❌ " + f)
        print("-" * 70)
        print("❌ 不通过 %d 条 —— 阳性对照 ctrl_nohu_map_icons.py 应能逐条打红" % len(fails))
        return len(fails)
    print("✅ 6 断言全绿：抠黑手段/双向对应/尺寸/布局 一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
