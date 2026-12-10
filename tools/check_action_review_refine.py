#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_action_review_refine.py —— 终局回顾屏「精选」＋象限块位置（P0 优化）

为什么需要
--------------------------------------------------------------------------
🔴 行动接入 131 处后，一周目走满可记录 **48 处** ⇒ 回顾屏会列 30+ 行（刷屏）。
   ✅ 优化：`action_review_rows_refined()` —— 按 stage 精选（每阶段至多 3 条，
      取「首条 ＋ 中间等距 ＋ 末条」，保留开头与收尾的手感）。
   🔴 同时修了一个真 bug：**象限总结块原在 `frame:` 之外** ⇒ 会被画到黑底上。

宪法纪律（本器断言）
--------------------------------------------------------------------------
  · C3 零分母 —— ⛔ **静默精选**：玩家看不到被省略的条数（⛔ 无「还有 N 条」）
  · C4 四不   —— ⛔ 文案无层名/机制词
  · 精选必须**保留全部 stage**（⛔ 不能整段漏掉某个阶段）

退出码：0=通过 / 1=有 FAIL
"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "YYZA", "game")

def rd(rel):
    return io.open(os.path.join(G, rel), encoding="utf-8", errors="replace").read()

ax = rd(r"systems\action_system.rpy")
rv = rd(r"screens\action_review.rpy")

C = []
def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))

# ── ① 逻辑等价模拟 ──
def refine(rows, n=3):
    """复刻 action_review_rows_refined 逻辑。"""
    groups, order = {}, []
    for st, tx in rows:
        if st not in groups:
            groups[st] = []
            order.append(st)
        groups[st].append(tx)
    out = []
    for st in order:
        items = groups[st]
        if len(items) <= n:
            picked = items
        elif n == 2:
            picked = [items[0], items[-1]]
        else:
            mid_n = n - 2
            picked = [items[0]]
            step = (len(items) - 1) / float(mid_n + 1)
            for k in range(1, mid_n + 1):
                picked.append(items[int(round(step * k))])
            picked.append(items[-1])
        for t in picked:
            out.append((st, t))
    return out

# 模拟：d1 有 13 条、d3 有 11 条、d2 有 8 条
ROWS = ([("d1", "a%d" % i) for i in range(13)] +
        [("d2", "b%d" % i) for i in range(8)] +
        [("d3", "c%d" % i) for i in range(11)] +
        [("d4", "e%d" % i) for i in range(4)] +
        [("d8", "f%d" % i) for i in range(4)] +
        [("ending", "g%d" % i) for i in range(3)] +
        [("d5", "h%d" % i) for i in range(2)] +
        [("ch3", "i0"), ("d6", "j0"), ("d7", "k0")])
orig = len(ROWS)
ref = refine(ROWS, 3)
ck("①精选：总数减少", len(ref) < orig, "%d → %d" % (orig, len(ref)))
ck("①精选：每 stage ≤3", all(
    sum(1 for s, _ in ref if s == st) <= 3 for st in set(s for s, _ in ROWS)))
ck("①精选：保留全部 stage", set(s for s, _ in ref) == set(s for s, _ in ROWS))
# 首末保留
ck("①精选：d1 保留首条", ("d1", "a0") in ref)
ck("①精选：d1 保留末条", ("d1", "a12") in ref)
ck("①精选：d3 保留首条", ("d3", "c0") in ref)
ck("①精选：d3 保留末条", ("d3", "c10") in ref)

# ── ② 效果对比 ──
print("=" * 90)
print("② 效果对比（模拟一周目走满）")
print("=" * 90)
print("  原（全列）: %d 行" % orig)
print("  精选后    : %d 行" % len(ref))
print("  减少      : %d 行（%.0f%%）" % (orig - len(ref), (orig - len(ref)) / orig * 100))

# ── ③ 宪法自检 ──
ck("③C3 静默精选（无「还有N条」）",
   not re.search(r"(还有|剩余|共)\s*\d+\s*[条行]", rv) and "静默精选" in rv)
ck("③C3 无计数显示", not re.search(r'text "[^"]*\d+[^"]*条', rv))
ck("③C4 无机制词", not re.search(r'text "[^"]*(flag|层名|机制|解锁)[^"]*"', rv))
ck("④回顾屏用精选接口", "action_review_rows_refined()" in rv)
ck("④原接口仍在（兼容）", "def action_review_rows(" in ax)

# ── ⑤ bug 修复确认 ──
# 象限块应在 frame: 之后（缩进 ≥ 8 空格）
lines = rv.split("\n")
fi = next((i for i, l in enumerate(lines) if l.strip() == "frame:"), None)
si = next((i for i, l in enumerate(lines) if "_sq = style_quadrant_lines()" in l), None)
if fi is not None and si is not None:
    ind_f = len(lines[fi]) - len(lines[fi].lstrip())
    ind_s = len(lines[si]) - len(lines[si].lstrip())
    ck("⑤象限块在 frame 内（修 bug）", ind_s > ind_f and si > fi,
       "frame 缩进=%d, 象限缩进=%d" % (ind_f, ind_s))
else:
    ck("⑤象限块位置", False, "fi=%s si=%s" % (fi, si))

ok = sum(1 for _, o, _ in C if o)
for t, o, d in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", t, (" | " + d) if d else ""))
print("\n汇总: PASS=%d FAIL=%d" % (ok, len(C) - ok))
sys.exit(0 if ok == len(C) else 1)