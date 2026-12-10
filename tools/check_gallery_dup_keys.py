#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_gallery_dup_keys.py —— 画廊表「键重复登记」检查器（只读）

为什么要有这个器
----------------------------------------------------------------------------
图形的「键」在 `systems/gallery.rpy` 的 `CG_CATALOG` / `MUSIC_CATALOG` 里，
它们本质是 **Python dict 字面量** —— 一旦同一个键写两次，**后者静默覆盖前者**，
不报错、不告警、lint 也查不出（两个键都是合法的字符串）。

后果不是「多一行冗余」，而是**玩家看到的描述可能是错的那一条**：
2026-10-29 实测 `cg_nohu_faceless` 登记了两次 ——
· 245 行「帘幕后无脸、右手四指的人偶被弃置角落」
· 281 行「本殿·帘幕与后面的人影」
生效的是 **281 行**，而那张图真正的画面是「被弃置角落的无脸人偶」，
⇒ 玩家在图鉴里读到的说明与画面无关。同期发现 `cg_nohu_body`（2 次）、
`cg_nohu_doll_daylight`（3 次，三条描述互不相同）同类。

为什么 lint 查不出
----------------------------------------------------------------------------
`renpy lint` 只查未定义 image / 语法 / 重复 `label`，**不分析 dict 字面量的重复键**。
⇒ 这是纯静态、零运行时的盲区，必须由本器补。

判据（两档，都只看「同一字典内」）
----------------------------------------------------------------------------
A. **完全重复**：同一个键出现多次，且整行内容（描述＋章节＋文件名）**完全一致**
   ⇒ 纯冗余，删掉多余的不会改变任何玩家可见内容。判 **REVIEW**（低危：无行为改变）。
B. **内容冲突**：同一个键出现多次，但**描述不同**
   ⇒ 玩家看到哪条取决于书写顺序，属「描述可能静默错误」。判 **REVIEW**，
   并在输出里**逐条列出全部候选描述**，方便人判断该留哪条。

⛔ 本器不自动删：留哪一条要按「画面实际内容 + 该图所有挂点的原文」判断
（判据见 MEMORY_DETAIL「图注的射程：一张图只能承担一件事」），这是内容决策。

扫描面
----------------------------------------------------------------------------
`YYZA/game/systems/gallery.rpy` 里的所有 `"<键>": (...)` 形字面量。
⛔ 不扫 `data/` 下的表（那些是 list，重复是合法语义）。

退出码
----------------------------------------------------------------------------
0 = 无重复；1 = 有重复（REVIEW，不阻断）；2 = 文件不存在或扫不到字典项；3 = 环境不满足。
"""
import os
import re
import sys
from collections import OrderedDict

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.environ.get(
    "GALLERY_DUP_ROOT",
    os.path.join(HERE, "YYZA", "game", "systems", "gallery.rpy"),
)

# `"cg_xxx":   ("描述", "章节", "文件.jpg"),`  —— 也兼容音符/music 键（非 cg_ 前缀）
KEY_RE = re.compile(r'^\s*"([a-z0-9_]+)"\s*:\s*\((.*)\)\s*,?\s*$')


def main():
    if not os.path.exists(TARGET):
        print("目标文件不存在：%s" % TARGET)
        return 2

    with open(TARGET, "r", encoding="utf-8") as f:
        lines = f.read().split("\n")

    # key -> [(行号, 内容, 原始行)]
    seen = OrderedDict()
    for i, line in enumerate(lines, 1):
        m = KEY_RE.match(line)
        if not m:
            continue
        key, body = m.group(1), m.group(2).strip()
        seen.setdefault(key, []).append((i, body, line.strip()))

    if not seen:
        print("未扫到任何 `\"键\": (...)` 形式的条目（检查文件结构是否变了）")
        return 2

    dupes = OrderedDict((k, v) for k, v in seen.items() if len(v) > 1)

    print("=" * 78)
    print("画廊表键重复检查（check_gallery_dup_keys）")
    print("=" * 78)
    print("扫描：%s" % os.path.relpath(TARGET, HERE))
    print("条目键 %d 个 ｜ 唯一 %d 个 ｜ 重复 %d 组"
          % (len(seen), len(set(seen)), len(dupes)))

    if not dupes:
        print("\n✅ 无重复：字典字面量里每个键只出现一次")
        return 0

    print("\n🟡 重复 %d 组（REVIEW · ⛔ 不阻断）\n" % len(dupes))
    conflict = 0
    for key, items in dupes.items():
        bodies = {it[1] for it in items}
        kind = "A 完全重复（纯冗余）" if len(bodies) == 1 else "B 内容冲突（描述不同）"
        if len(bodies) > 1:
            conflict += 1
        print("  [%s] %s  ×%d" % (kind[0], key, len(items)))
        print("     %s" % kind)
        for ln, body, raw in items:
            mark = "  ← 生效（后者覆盖前者）" if ln == items[-1][0] and len(bodies) > 1 else ""
            print("       行%-5d %s%s" % (ln, body, mark))
        if len(bodies) > 1:
            print("       ⚠️ dict 语义＝**最后一条生效**，玩家看到的是上面标记「生效」的那条。")
            print("          留哪条要看「画面实际内容 + 该图所有挂点的原文」，本器不替你决定。")
        print()

    print("⇒ 处置：")
    print("   · A 类（完全重复）可直接删多余行，玩家可见内容不变。")
    print("   · B 类（描述冲突）⛔ 不要凭「哪条更好听」选 —— 先读画面与该图全部挂点原文，"
          "按「一张图只承担一件事」定夺。")

    return 1


if __name__ == "__main__":
    sys.exit(main())
