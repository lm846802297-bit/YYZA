#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_check_flow.py —— B. 流程与跳转检查（jump/call 目标存在性 + 重复 label）。

检查项：
  1. 所有 `jump <label>` / `call <label>` 的目标 label 是否存在（排除 Ren'Py 内置与动态）
  2. label 是否重复定义（同名两次）
  3. 是否存在**孤儿 label**（无人 jump/call，且非 start/入口）——仅报 INFO
"""
import re
import sys
from collections import defaultdict
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "YYZA/game"

# Ren'Py 内置 label（非本项目定义）
BUILTIN = {
    "start", "quit", "after_load", "before_main_menu", "main_menu", "splashscreen",
    "after_warp", "hide_windows", "say", "python", "init", "end", "confirm_quit",
}
# 动态跳转前缀（无法静态解析）
DYN_PREFIX = ("_", "search_", "probe_")


def main():
    files = [p for p in GAME.rglob("*.rpy") if ".bak" not in p.name]
    label_defs = defaultdict(list)     # label -> [file:line]
    jumps = []                          # (target, file, line)
    calls = []

    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        rel = str(p.relative_to(GAME)).replace("\\", "/")
        for i, ln in enumerate(text.split("\n"), 1):
            # ⚠ label 定义**可能带缩进**（实测 ch2_l2_note／retro_falsify_loop）
            #   ⇒ 正则必须允许前导空白，⛔ 不能用 `^label`
            # ⚠ 且必须排除 `label _("译文")` —— 那是**翻译函数**，不是 label 定义
            m = re.match(r"^\s*label\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(|:)", ln)
            if m and m.group(1) == "_" and "_(" in ln:
                m = None   # `label _("...")` 是翻译调用，⛔ 不算定义
            if m:
                label_defs[m.group(1)].append(f"{rel}:{i}")
            m2 = re.match(r"^\s+jump\s+([A-Za-z_][A-Za-z0-9_]*)", ln)
            if m2 and m2.group(1) != "expression":   # `jump expression <动态>` 跳过
                jumps.append((m2.group(1), rel, i))
            m3 = re.match(r"^\s+call\s+(?:screen\s+)?([A-Za-z_][A-Za-z0-9_]*)", ln)
            if m3 and "screen" not in ln:
                calls.append((m3.group(1), rel, i))

    # 1. 重复 label
    dup = {k: v for k, v in label_defs.items() if len(v) > 1}
    print(f"label 定义 {len(label_defs)} 个 ｜ 重复定义 {len(dup)} 个")
    for k, v in dup.items():
        print(f"  ⚠ 重复 label「{k}」：{', '.join(v)}")

    # 2. 未定义目标
    missing = []
    for tgt, rel, i in jumps + calls:
        if tgt in label_defs or tgt in BUILTIN:
            continue
        if any(tgt.startswith(p) for p in DYN_PREFIX):
            continue
        missing.append((tgt, rel, i))
    print(f"jump/call 共 {len(jumps) + len(calls)} 处 ｜ 未定义目标 {len(missing)} 处")
    for tgt, rel, i in missing[:20]:
        print(f"  ⚠ {rel}:{i} → 「{tgt}」未找到定义")

    # 3. 孤儿 label（无人跳转）
    referenced = {t for t, _, _ in jumps} | {t for t, _, _ in calls}
    orphans = [k for k in label_defs
               if k not in referenced and k not in BUILTIN
               and not any(k.startswith(p) for p in DYN_PREFIX)]
    print(f"未被 jump/call 引用的 label = {len(orphans)}（INFO，可能是入口或动态跳转）")
    for k in sorted(orphans)[:15]:
        print(f"  · {k}  ({label_defs[k][0]})")

    bad = len(dup) + len(missing)
    print("=" * 60)
    print(f"FLOW_CHECK {'FAIL' if bad else 'PASS'}（重复 {len(dup)}／未定义 {len(missing)}）")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
