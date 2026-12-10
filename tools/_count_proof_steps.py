#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_count_proof_steps.py —— 统计 proof 条目数与含 steps 的数量。"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "YYZA/game/data/solution_proofs.rpy"


def main():
    t = SRC.read_text(encoding="utf-8")
    keys = re.findall(r'(?m)^    "([A-Za-z0-9_\-]+)": dict\(', t)
    steps = re.findall(r"(?m)^\s+steps=\[", t)
    print(f"proof 条目 {len(keys)} ｜ 含 steps {len(steps)}")
    # 缺 steps 的
    blocks = re.split(r'(?=^    "[A-Za-z0-9_\-]+": dict\()', t, flags=re.M)
    miss = []
    for b in blocks:
        m = re.match(r'^    "([A-Za-z0-9_\-]+)": dict\(', b)
        if m and "steps=[" not in b:
            miss.append(m.group(1))
    print(f"缺 steps：{miss if miss else '无'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
