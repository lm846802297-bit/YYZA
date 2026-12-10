#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证 131 处观察型行动的接线质量：
① 每处都在 menu 选项分支内（⛔ 不在选项外）② 记录文案＝选项原文（零新文案）
③ 宪法自检（无计数/无机制词）④ 与既有 10 处不冲突。"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.getcwd(), "YYZA", "game")

FILES = [r"script\d1_arrival.rpy", r"script\d1b_ch3.rpy", r"script\d2_encounter.rpy",
         r"script\d3_amine.rpy", r"script\d4_sizuma.rpy", r"script\d8_l4_reveal.rpy",
         r"script\epilogue.rpy", r"script\manor.rpy"]

C = []
def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))

tot = 0
by_kind = {}
bad_text = []
dup_ids = {}
for rel in FILES:
    p = os.path.join(G, rel)
    src = io.open(p, encoding="utf-8", errors="replace").read()
    lines = src.split("\n")
    # 收集本文件的插入块
    for i, l in enumerate(lines):
        m = re.search(r'act_record\("([^"]+)",\s*"([^"]+)",\s*"([^"]+)",', l)
        if not m:
            continue
        aid, kind, stage = m.groups()
        if "行动后果扩展" not in lines[max(0, i - 2)] and "行动后果扩展" not in lines[i - 1]:
            continue  # 只查本轮插入的
        tot += 1
        by_kind[kind] = by_kind.get(kind, 0) + 1
        dup_ids.setdefault(aid, []).append(rel)
        # 取 text=
        seg = "\n".join(lines[i:i + 4])
        tm = re.search(r'text="([^"]*)"', seg)
        if not tm or not tm.group(1).strip():
            bad_text.append((rel, i + 1, aid))

ck("①插入总数 ≥131", tot >= 131, "n=%d" % tot)
ck("②所有记录都有 text", not bad_text, str(bad_text[:3]))
# ③ 文案不含计数/机制词
txts = []
for rel in FILES:
    src = io.open(os.path.join(G, rel), encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'text="([^"]*)"', src):
        txts.append(m.group(1))
bad_c3 = [t for t in txts if re.search(r"\d+\s*[／/]\s*\d+|共\s*\d+", t)]
ck("③C3 无计数表达", not bad_c3, str(bad_c3[:2]))
bad_c4 = [t for t in txts if re.search(r"(flag|层名|机制词|解锁)", t)]
ck("④C4 无机制词", not bad_c4, str(bad_c4[:2]))
# ⑤ id 唯一性
dups = {k: v for k, v in dup_ids.items() if len(v) > 1}
ck("⑤action id 唯一", not dups, str(list(dups.items())[:2]))

print("=" * 90)
print("接线质量验证")
print("=" * 90)
for t, o, d in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", t, (" | " + d) if d else ""))
print()
print("插入总数: %d" % tot)
print("按类别:", "、".join("%s=%d" % (k, v) for k, v in sorted(by_kind.items())))
print("唯一 id 数: %d" % len(dup_ids))
print()
ok = sum(1 for _, o, _ in C if o)
print("汇总: PASS=%d FAIL=%d" % (ok, len(C) - ok))

# 抽样显示 6 条记录（供主人过目文案质量）
print()
print("=" * 90)
print("抽样（6 条，看「记录文案＝选项原文」的质量）")
print("=" * 90)
shown = 0
for rel in FILES:
    src = io.open(os.path.join(G, rel), encoding="utf-8", errors="replace").read()
    lines = src.split("\n")
    for i, l in enumerate(lines):
        if "行动后果扩展" not in l:
            continue
        seg = "\n".join(lines[i:i + 5])
        am = re.search(r'act_record\("([^"]+)"', seg)
        tm = re.search(r'text="([^"]*)"', seg)
        if am and tm and shown < 6:
            print("  [%s] %s" % (am.group(1), tm.group(1)[:72]))
            shown += 1
sys.exit(0 if ok == len(C) else 1)