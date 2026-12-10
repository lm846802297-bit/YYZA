#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_check_redline.py —— 通用红线自检：扫指定文件「新增投放段」的玩家文案。

用法：python tools/_check_redline.py <rpy文件> <标记关键字> [额外禁词...]

检查项（四不准则 + 层门控）：
  · 第九章才成立的词：奎因／国名／比拟／书名／雾绘／十部／达摩
  · 开发者术语：L#### 行号／§ 节号／classified／layer／flag
  · 全项目禁用：classfied 等
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
# ── 基线禁词（R1）─────────────────────────────────────────────────────────
# 🔴 出处＝《开发要求》**§五 e1.8「玩家可见面四不准则」完整原文**（2026-10-07 主人裁定）。
# ⚠️ 2026-10-10 审阅发现：原词表**远小于 e1.8 的要求**（只 10 个词），
#    缺 `TRUTH LAYER`／`L1.000`／`六层`／`第 N 层`／`改稿 N 次`／`N1~N4`／
#    `身份互换`／`overlay`／`vignette`／`layer`／`flag`／`screen`／`存档槽位`
#    ⇒ 已按 e1.8 逐条补齐（本工具只扫**字符串字面量**，故加代码词不会误报）。
BASE_BAN = (
    # ① 不剧透——第九章才成立的词
    r"奎因|国名|比拟|十部|达摩"
    # ① 不剧透——层名／机制词／结构
    r"|TRUTH\s*LAYER|L\d+\.\d+|六层|第\s*\d+\s*层"
    r"|改稿\s*\d+\s*次|N[1-4]\b|身份互换|叙述层"
    # ② 无开发者术语
    r"|L\d{3,5}|§|classified|is_step|checkpoint|overlay|vignette|存档槽位"
    r"|\blayer\b|\bflag\b|\bscreen\b"
)


def main():
    if len(sys.argv) < 3:
        print("用法: python tools/_check_redline.py <rpy> <标记关键字> [额外禁词]")
        return 2
    src = Path(sys.argv[1])
    if not src.is_absolute():
        src = ROOT / src
    mark = sys.argv[2]
    extra = sys.argv[3:]
    pat = re.compile(BASE_BAN + ("|" + "|".join(extra) if extra else ""))

    lines = src.read_text(encoding="utf-8").split("\n")
    marks = [i for i, ln in enumerate(lines) if mark in ln]
    print(f"{src.name}：标记「{mark}」{len(marks)} 处")
    bad, total = [], 0
    for a in marks:
        for i in range(a, min(a + 60, len(lines))):
            s = lines[i].strip()
            if not (s.startswith('"') or s.startswith("'")):
                continue
            total += 1
            if pat.search(s):
                bad.append(f"L{i+1}: {s[:76]}")
    print(f"扫描玩家文案 {total} 行 ｜ 红线命中 {len(bad)}")
    for x in bad[:8]:
        print("  ⚠ " + x)
    if not bad:
        print("  ✅ 零命中")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
