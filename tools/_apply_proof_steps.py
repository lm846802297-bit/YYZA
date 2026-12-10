#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_apply_proof_steps.py —— 把 `_proof_steps_data.py` 的 steps 并入 solution_proofs.rpy。

## 为什么
主人 2026-10-09：「这个证明过程不要只有逻辑学的证明，自然语言的推理过程也要有，
不然玩家看不懂」——67 条 proof 只有 symbols/axioms/derivation（逻辑符号），
补 `steps` 字段（自然语言，来源＝总集 §17）。

## 做法
在每个 `"<sid>": dict(` 块内、`truth_table=` 之前插入：
    steps=["...", "..."],
⛔ 不动任何既有字段。

## 纪律
  · 中文 .rpy：纯 LF（newline=""）；
  · 幂等：已有 steps 的条目跳过；
  · 先备份 → 临时文件 → os.replace。
"""
import os
import re
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "YYZA/game/data/solution_proofs.rpy"
DATA = ROOT / "tools/_proof_steps_data.py"

# 键映射：proof 键 ↔ §17 编号
#   proof 用 L1..L4 / H1..H20 / A-P-A1..A-P-G3 / A-X1..A-X6
#   §17 用 L1..L4 / H1..H20 / P-A1..P-G3 / X1..X6
def key_map(sid):
    if sid.startswith("A-P-"):
        return "P-" + sid[4:]
    if sid.startswith("A-X"):
        return "X" + sid[3:]
    return sid


def main():
    # 载入 steps 数据
    ns = {}
    exec(DATA.read_text(encoding="utf-8"), ns)
    steps_map = ns["PROOF_STEPS"]
    print(f"steps 数据 {len(steps_map)} 条")

    src = TARGET.read_text(encoding="utf-8")
    lines = src.split("\n")
    out = []
    i = 0
    inserted = 0
    skipped = 0
    n = len(lines)

    while i < n:
        ln = lines[i]
        out.append(ln)
        # 匹配 `    "<sid>": dict(`
        m = re.match(r'^    "([A-Za-z0-9_\-]+)":\s*dict\($', ln)
        if m:
            sid = m.group(1)
            # 找该块的结束（下一个同级键 或 顶层 `}`）
            j = i + 1
            has_steps = False
            tt_idx = None
            while j < n:
                s = lines[j]
                if re.match(r'^    "[A-Za-z0-9_\-]+":\s*dict\($', s) or s == "}":
                    break
                if re.match(r"^\s+steps=\[", s):
                    has_steps = True
                if re.match(r"^\s+truth_table=", s) and tt_idx is None:
                    tt_idx = j
                j += 1
            sk = key_map(sid)
            if has_steps:
                skipped += 1
            elif sk in steps_map and tt_idx is not None:
                # 把中间行原样复制到 tt_idx 之前
                for k in range(i + 1, tt_idx):
                    out.append(lines[k])
                # 插入 steps
                out.append("        steps=[")
                for s in steps_map[sk]:
                    esc = s.replace("\\", "\\\\").replace('"', '\\"')
                    out.append('            "%s",' % esc)
                out.append("        ],")
                inserted += 1
                i = tt_idx
                continue
            else:
                skipped += 1
        i += 1

    if inserted == 0:
        print("⛔ 无改动（可能已全部插入）")
        return 0

    bak = TARGET.with_suffix(TARGET.suffix + ".bak_20261009_steps")
    shutil.copy2(TARGET, bak)
    tmp = TARGET.with_suffix(TARGET.suffix + ".tmp_steps")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(out))
    os.replace(tmp, TARGET)
    print(f"✅ 插入 steps {inserted} 条；跳过 {skipped} 条")
    print(f"   备份：{bak.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
