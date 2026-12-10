#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d7_night.py —— D7 真分支（夜归·回屋之后）

⭐ 第 8 个真分支点（D3 上午／D4 雪夜／D5 半天／D5 日落／D6 清晨／D7 集会前／D7 代价型／D7 夜归）。

🔴 **本器核心断言：⛔ 不改「回屋→去夕颜房」的顺序**（判据 35dg）
   落点既有旁白（`d7_church.rpy:855-865`）：
      "回到苍鸦城是在九点过后。眺望夜晚的苍鸦城，这还是第一次。"
      "我先回到自己的屋子，随后又造访了夕颜的房间。"
   ⇒ ⚠️ 既有已断言 ①**九点过后**（夜）②**顺序**（先回屋→随后去夕颜房）
   ⇒ ⭐ 分支只能插在「回屋」处，⛔ 不得改顺序／⛔ 不得写成白天

🔴 **精读原作核对**（⛔ 不靠 grep 抽查）：
   原作第八章 §1（L7081-7273）对应段落只一句带过「先回到自己的屋子」⇒ ✅ 留白可插。

核：
  ①label 结构 ②接线（既有两句 ⛔ 未动；**顺序不变**）③可达性（3 条路）
  ④🔴 **⛔ 不否定时段/顺序**（分支内⛔ 不出现白天词/改序词）
  ⑤**下游回响**（35do）＋**显式边界**（35dp）
  ⑥宪法（只查玩家面·35ch）⑦链完整性 ⑧引号配对（35dd）

退出码：0=通过 / 1=有 FAIL
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")


def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


br = rd(r"script\d7_branch_night.rpy")
d7 = rd(r"script\d7_church.rpy")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── ① 结构 ──
for lab in ["d7_night_point", "d7_night_think", "d7_night_window",
            "d7_night_sit", "d7_night_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ── ② 接线 + 顺序不变 ──
ck("②主线已 call 分支点", "call d7_night_point" in d7)
ck("②既有「九点过后」未动", "九点过后" in d7)
ck("②既有「我先回到自己的屋子，随后又造访了夕颜的房间。」未动",
   "我先回到自己的屋子，随后又造访了夕颜的房间。" in d7)
# ⭐ 顺序：call 必须在「先回屋…」**之前**（＝插在回屋处，不改顺序）
_i_call = d7.find("call d7_night_point")
_i_ord = d7.find("我先回到自己的屋子，随后又造访了夕颜的房间。")
ck("②分支点在「回屋→夕颜房」之前（顺序不变）", 0 < _i_call < _i_ord,
   "call=%d ord=%d" % (_i_call, _i_ord))

# ── ③ 可达性 ──
# ⚠️ 2026-10-10 升级（A2）：原断言要求「每段内须直接 jump 下一段」，
#   但 A2 给「窗边」加了**第 2 层 menu** ⇒ 直接跳转断言失效 ⇒ 误报。
# ✅ 改为 **BFS 可达性**（⛔ 不管中间几层）。
def _reachable(text, start, target):
    labs = {}
    for _m in re.finditer(r"^label (\w+):", text, re.M):
        _nxt = re.search(r"^label \w+:", text[_m.end():], re.M)
        labs[_m.group(1)] = text[_m.end():_m.end() + (_nxt.start() if _nxt else 99999)]
    seen, q = set(), [start]
    while q:
        n = q.pop(0)
        if n == target:
            return True
        if n in seen or n not in labs:
            continue
        seen.add(n)
        for j in re.findall(r"jump (\w+)", labs[n]):
            q.append(j)
    return False


PATHS = {
    "想事": ["d7_night_think", "d7_night_rejoin"],
    "窗边": ["d7_night_window", "d7_night_rejoin"],
    "坐着": ["d7_night_sit", "d7_night_rejoin"],
}
print("=" * 92)
print("③ 可达性（⛔ BFS：不管中间几层 menu）")
print("=" * 92)
for name, chain in PATHS.items():
    ok = _reachable(br, chain[0], chain[1])
    ck("③%s 可达" % name, ok)
    print("  %s %-8s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))
# ⭐ A2 第 2 层两条都可达 rejoin
for nm in ["d7_night_window_again", "d7_night_window_close"]:
    ck("③A2 第2层 %s 可达 rejoin" % nm, _reachable(br, nm, "d7_night_rejoin"))

# ── ④ 🔴 ⛔ 不否定时段/顺序 ──
_pl = "\n".join(l for l in br.split("\n") if not l.lstrip().startswith("#"))
DAY = re.findall(r"(早上|上午|中午|下午|傍晚|白天|天亮)", _pl)
ck("④⛔ 分支内不出现白天词（时段＝九点过后·夜）", not DAY, str(DAY[:3]))
ORDER = re.findall(r"(先去看夕颜|直接去夕颜|不去夕颜|先去找夕颜)", _pl)
ck("④⛔ 分支内不改「回屋→夕颜房」顺序", not ORDER, str(ORDER[:2]))

# ── ⑤ 下游回响 + 边界 ──
ck("⑤下游读取 d7_night_path（≥1）",
   len(re.findall(r'getattr\(store, "d7_night_path"', d7)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d7_night_path"', d7)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   "[回响BEG]" in d7 and "[回响END]" in d7)

# ── ⑥ 宪法（只查玩家面）──
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("⑥C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("⑥C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
bad_c17 = re.findall(r"(凶手是|就是他|所以是|真相是)", _pl)
ck("⑥C17 不给归因结论", not bad_c17, str(bad_c17[:2]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("⑥Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))
# ⭐ C13：⛔ 不提前泄露未达层（此刻玩家最多到 L3）
LEAK = re.findall(r"(绢代|椎月|第五层|\bL5\b|读者之位|主谋)", _pl)
ck("⑥C13 ⛔ 零未达层泄露", not LEAK, str(LEAK[:3]))

# ── ⑦ 链完整性 ──
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑦label 无重复", not _dup, str(_dup))
_ALL = br + d7
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑦零断链（含跨文件）", not _dangling, str(_dangling))

# ── ⑧ 引号配对（判据 35dd）──
bad_q = []
for rel in [r"script\d7_branch_night.rpy", r"script\d7_church.rpy"]:
    s = rd(rel)
    for i, l in enumerate(s.split("\n"), 1):
        st = l.strip()
        if not st or st.startswith("#") or not st.startswith('"'):
            continue
        if st.count('"') % 2 != 0:
            bad_q.append((rel, i, st[:60]))
ck("⑧引号成对（判据 35dd）", not bad_q, str(bad_q[:2]))

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)