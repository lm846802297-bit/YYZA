#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_check_b_overlap.py —— 检查 B 系条目 ID 与卡库 SOLUTION_CARDS 的重叠。

用途：判断探针报的「B 系条目已在卡库」是**编号撞名**还是**真泄漏**。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT / "YYZA/game/data/solution_cards.rpy"
BFAM = ROOT / "YYZA/game/data/b_family_cards.rpy"


def main():
    cards = set(re.findall(r'(?m)^    "([A-Za-z0-9_\-]+)": dict\(',
                           CARDS.read_text(encoding="utf-8")))
    t = BFAM.read_text(encoding="utf-8")
    bids = set(re.findall(r'"id": "([A-Za-z0-9_\-]+)"', t))
    inter = sorted(cards & bids)
    print(f"卡库 {len(cards)} 条 ｜ B 系 {len(bids)} 条 ｜ 重叠 {len(inter)} 条")
    print()
    if inter:
        print("重叠清单（前 40）：")
        for x in inter[:40]:
            print("  " + x)
    print()
    # 分析：卡库里的这些 ID 是什么？
    print("=== 卡库中这些 ID 的实际内容（前 5）===")
    txt = CARDS.read_text(encoding="utf-8")
    for x in inter[:5]:
        m = re.search(r'^\s+"' + re.escape(x) + r'": dict\((.*)$', txt, re.M)
        if m:
            seg = m.group(1)[:150]
            print(f"  {x}: {seg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
