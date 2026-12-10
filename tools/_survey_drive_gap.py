#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_survey_drive_gap.py —— 区分「drive 空」的两种性质（设计 vs 缺口）。

判据（来自总方案 P0-2 验收口径「**非丙型卡** drive 非空」）：
  · 丙型（不可证伪）→ drive=[] 是**设计**（A-6 永不裁定，hs_submit 返回 thought）
  · 非丙型 → drive 空＝**缺口**（卡被 hs_visible 永久隐藏，玩家看不到）
"""
import collections
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "YYZA/game/data/solution_cards.rpy"

# 丙型标记（nature 字段里的措辞）
C_TYPE = ("不可检验", "无从检验", "边界条款", "丙型")


def main():
    t = SRC.read_text(encoding="utf-8")
    blocks = re.split(r'(?=^    "[A-Za-z0-9_\-]+": dict\()', t, flags=re.M)
    stat = collections.defaultdict(lambda: collections.Counter())
    gaps = []
    for b in blocks:
        m = re.match(r'^    "([A-Za-z0-9_\-]+)": dict\(', b)
        if not m:
            continue
        cid = m.group(1)
        pre = cid.split("-")[0]
        nat = (re.search(r'nature="([^"]*)"', b) or [None, ""])[1]
        dm = re.search(r'drive=\[(.*?)\]', b, re.S)
        empty = (dm is None) or (dm.group(1).strip() == "")
        is_c = any(k in nat for k in C_TYPE)
        if empty and is_c:
            stat[pre]["丙型(设计)"] += 1
        elif empty:
            stat[pre]["缺口"] += 1
            gaps.append((cid, nat[:24]))
        else:
            stat[pre]["已有drive"] += 1

    print("前缀   已有drive  丙型(设计空)  缺口(非丙型空)")
    tot_gap = 0
    for k in sorted(stat, key=lambda x: -(stat[x]["缺口"])):
        s = stat[k]
        tot_gap += s["缺口"]
        print(f"{k:6s} {s['已有drive']:9d} {s['丙型(设计)']:12d} {s['缺口']:13d}")
    print(f"\n合计缺口（非丙型但 drive 空）= {tot_gap} 张")
    if gaps:
        print("\n缺口样例（前 20）：")
        for cid, nat in gaps[:20]:
            print(f"   {cid:12s} nature={nat}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
