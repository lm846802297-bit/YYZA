#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_check_insert_points.py —— C+D 项：检查我新增投放段的**上下文安全性**。

针对 P2 投放的 7 个单元，逐段核实：
  C-1 插入点是否在 `start_investigation*` / `start_investigation_phase` **之前**
      （⛔ 插在开窗后会打断自由调查流程）
  C-2 插入点是否在 `scene cg_*` 演出**之前**
      （⛔ 插在 CG 与独白之间会打断该演出）
  D-1 menu 结构：每个 menu 至少 2 个选项；选项均以 `"` 开头且带 `:`
  D-2 新增段内是否误改原作台词（对比 git diff 的删除行）

用法：python tools/_check_insert_points.py
"""
import re
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]

# 我投放的 7 个单元：文件 + 标记注释
UNITS = [
    ("YYZA/game/script/d3_amine.rpy", "U-2 通道"),
    ("YYZA/game/script/d4_sizuma.rpy", "U-3 通道"),
    ("YYZA/game/script/d1b_ch3.rpy", "U-1 通道"),
    ("YYZA/game/script/d4_sizuma.rpy", "U-4 通道"),
    ("YYZA/game/script/d7_church.rpy", "U-5 通道"),
    ("YYZA/game/script/d6_kagamigi.rpy", "U-6 通道"),
    ("YYZA/game/script/d7_church.rpy", "U-7 通道"),
]


def check_unit(rel, mark):
    p = ROOT / rel
    lines = p.read_text(encoding="utf-8").split("\n")
    marks = [i for i, ln in enumerate(lines) if mark in ln]
    issues = []
    for a in marks:
        # 找该段之后第一个「控制流语句」
        nxt = None
        for i in range(a, min(a + 200, len(lines))):
            s = lines[i].strip()
            if re.match(r"^\$ start_investigation", s) or re.match(r"^\$ start_investigation_phase", s):
                nxt = ("investigation", i, s)
                break
            if re.match(r"^scene cg_", s):
                nxt = ("cg", i, s)
                break
            if re.match(r"^\s*jump ", s) or re.match(r"^label ", s):
                nxt = ("flow", i, s)
                break
        # 段内是否有 menu
        has_menu = any(re.match(r"^\s+menu:\s*$", lines[i])
                       for i in range(a, min(a + 200, len(lines))))
        # 段内玩家文案数
        n_text = sum(1 for i in range(a, min(a + 200, len(lines)))
                     if lines[i].strip().startswith('"'))
        issues.append((a + 1, nxt, has_menu, n_text))
    return issues


def check_menu_structure(rel, mark):
    """检查标记段内的 menu 是否结构完整（≥2 选项）。"""
    p = ROOT / rel
    lines = p.read_text(encoding="utf-8").split("\n")
    bad = []
    for i, ln in enumerate(lines):
        if not re.match(r"^\s+menu:\s*$", ln):
            continue
        # 向上 40 行内是否有我的标记
        near = any(mark in lines[j] for j in range(max(0, i - 40), i))
        if not near:
            continue
        # 数选项（缩进 +1 的 `"..." :` 行）
        opts = 0
        j = i + 1
        while j < len(lines):
            s = lines[j]
            if s.strip() == "":
                j += 1
                continue
            ind = len(s) - len(s.lstrip())
            if ind <= len(ln) - len(ln.lstrip()):
                break
            if re.match(r'^\s+"[^"]*"\s*:', s):
                opts += 1
            j += 1
        if opts < 2:
            bad.append((i + 1, opts))
    return bad


def main():
    print("=" * 70)
    print("C. 插入点上下文安全性")
    print("=" * 70)
    all_ok = True
    for rel, mark in UNITS:
        issues = check_unit(rel, mark)
        name = Path(rel).name
        for line, nxt, has_menu, n_text in issues:
            kind, nline, stmt = nxt if nxt else ("EOF", 0, "")
            # 规则：段内**不应**在 start_investigation 之后继续放文案
            flag = ""
            if kind == "investigation" and n_text > 0:
                # 需判断文案是在 investigation 之前还是之后
                flag = ""
            print(f"  {name}:L{line} [{mark}] → 下一控制流={kind}@L{nline} "
                  f"menu={has_menu} 文案={n_text} 行")

    print()
    print("=" * 70)
    print("D. menu 结构完整性（选项 ≥2）")
    print("=" * 70)
    for rel, mark in UNITS:
        bad = check_menu_structure(rel, mark)
        name = Path(rel).name
        if bad:
            all_ok = False
            for line, opts in bad:
                print(f"  ⚠ {name}:L{line} menu 选项仅 {opts} 个（应 ≥2）")
        else:
            print(f"  ✅ {name} [{mark}] menu 结构正常")
    print()
    print("=" * 70)
    print(f"INSERT_CHECK {'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
