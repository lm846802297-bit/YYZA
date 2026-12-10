#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""可达性复审（修复后）：所有消费点分支都必须可达。
⭐ 同时把审计固化为可重跑的检查器（防将来再引入死分支）。"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "YYZA", "game")

ORDER = [
    ("script/d1_arrival.rpy", "D1"),
    ("script/d1b_ch3.rpy", "D1b"),
    ("script/d2_encounter.rpy", "D2"),
    ("script/d3_amine.rpy", "D3"),
    ("script/d4_sizuma.rpy", "D4"),
    ("script/d5_makkato.rpy", "D5"),
    ("script/d6_kagamigi.rpy", "D6"),
    ("script/d7_church.rpy", "D7"),
    ("script/d8_l4_reveal.rpy", "D8"),
    ("script/epilogue.rpy", "终局"),
]

def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""

cum = {"ap": 0, "an": 0, "wp": 0, "wn": 0}
bad = []
n_cons = 0

for rel, name in ORDER:
    src = rd(rel)
    ev = []
    for m in re.finditer(r"style_note\(([^)]*)\)", src):
        ln = src[:m.start()].count("\n") + 1
        args = m.group(1)
        a = int(re.search(r"active=(-?\d+)", args).group(1)) if "active=" in args else 0
        w = int(re.search(r"warm=(-?\d+)", args).group(1)) if "warm=" in args else 0
        ev.append((ln, "n", a, w))
    for m in re.finditer(r"style_(\w+)\(\)\s*==\s*(-?\d+)", src):
        ln = src[:m.start()].count("\n") + 1
        ev.append((ln, "c", m.group(1), int(m.group(2))))
    ev.sort(key=lambda x: x[0])
    for e in ev:
        if e[1] == "n":
            _, _, a, w = e
            if a > 0: cum["ap"] += a
            elif a < 0: cum["an"] += a
            if w > 0: cum["wp"] += w
            elif w < 0: cum["wn"] += w
        else:
            ln, _, fn, val = e
            n_cons += 1
            # 判定该分支此前是否可达
            if fn == "active_level":
                reach = cum["ap"] if val > 0 else cum["an"]
                ok = (reach >= 3) if val > 0 else (reach <= -3)
            elif fn == "warm_level":
                reach = cum["wp"] if val > 0 else cum["wn"]
                ok = (reach >= 3) if val > 0 else (reach <= -3)
            elif fn == "active_sign":
                reach = cum["ap"] if val > 0 else cum["an"]
                ok = (reach > 0) if val > 0 else (reach < 0)
            elif fn == "warm_sign":
                reach = cum["wp"] if val > 0 else cum["wn"]
                ok = (reach > 0) if val > 0 else (reach < 0)
            elif fn == "quadrant":
                ok = cum["ap"] >= 3 and cum["wp"] >= 3
                reach = min(cum["ap"], cum["wp"])
            else:
                ok, reach = True, 0
            if not ok:
                bad.append((name, rel, ln, fn, val, reach))

print("=" * 96)
print("可达性复审（修复后）")
print("=" * 96)
print("  消费点总数: %d" % n_cons)
if bad:
    print("  🔴 不可达分支 %d 个：" % len(bad))
    for name, rel, ln, fn, val, reach in bad:
        print("     %-6s %s:%d  %s()==%d  此前=%+d" % (name, rel, ln, fn, val, reach))
else:
    print("  ✅ **所有消费点分支均可达**")

print()
print("  修复后关键值：")
print("    D1 结束: 主动 %+d/%+d ｜ 共情 %+d/%+d" % (
    cum["ap"], cum["an"], cum["wp"], cum["wn"]))
sys.exit(0 if not bad else 1)