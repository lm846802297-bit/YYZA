#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d3_deadlock.py —— D3 真分支 2（「陷入僵局」的总结段）

⭐ 第 12 个真分支点（D2／D3×2／D4／D5×2／D6／D7×3／D8／N3）。

🔴 **本器核心断言：⛔ 不抢在 R20 之前断言「夕颜有不在场证明」**（判据 35dg／C7）
   落点取证（`d3_amine.rpy:1069-1086`）：从「警部绷着脸…」（L1069）
   到 `add_clue("R20"…)`（L1077，**夕颜唯一不在场证明**）之间，
   是**大段总结旁白**（信息收集战僵局→不在场证明逐条），**无对话、无事件**
   ⇒ 🔴 **天然空档**
   🔴 **精读原作 L3837-3895** 核对：原作 L3845-3855 与剧本逐句对应，
      **L3857 才回到对话**（辻村「我觉得一切调查都变得毫无意义」）⇒ 中途无事件。

   ⚠️ **R20 是现象层既有旁白**（`add_clue("R20")`）——本分支**紧插在其前**
      ⇒ ⛔ **分支不得自己说出「夕颜有不在场证明」**（那是 R20 的内容，
        提前说＝抢既有旁白的台词／可能破坏 R20 的揭示节拍）

核：①结构 ②接线（既有「长话短说」与 `R20` ⛔ 未动；**分支在 R20 之前**）
   ③可达性（3 路）④🔴 **⛔ 不抢 R20 的内容** ＋ ⛔ 不否定 L1062-1069 ⑤回响／边界
   ⑥宪法（含 C13）⑦链完整性 ⑧引号配对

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


def code_only(t):
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


br = rd(r"script\d3_branch_deadlock.rpy")
d3 = rd(r"script\d3_amine.rpy")
_pl = code_only(br)

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ① 结构
for lab in ["d3_deadlock_point", "d3_deadlock_listen", "d3_deadlock_corridor",
            "d3_deadlock_note", "d3_deadlock_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ② 接线
ck("②主线已 call 分支点", "call d3_deadlock_point" in d3)
ck("②既有「长话短说…陷入僵局」未动", "信息收集战已彻底陷入僵局" in d3)
ck("②既有 R20 挂载未动", 'add_clue("R20"' in d3)
_i = d3.find("call d3_deadlock_point")
_j = d3.find('add_clue("R20"')
ck("②分支点在 R20 **之前**", 0 < _i < _j, "call=%d R20=%d" % (_i, _j))
ck("②D3-1 的分支点仍在", "call d3_branch_point" in d3)

# ③ 可达性
PATHS = {
    "旁听": ["d3_deadlock_point", "d3_deadlock_listen", "d3_deadlock_rejoin"],
    "走廊": ["d3_deadlock_point", "d3_deadlock_corridor", "d3_deadlock_rejoin"],
    "记录": ["d3_deadlock_point", "d3_deadlock_note", "d3_deadlock_rejoin"],
}
print("=" * 92)
print("③ 可达性")
print("=" * 92)
for name, chain in PATHS.items():
    ok = True
    for i in range(len(chain) - 1):
        a, b = chain[i], chain[i + 1]
        m = re.search(r"label %s:(.*?)(?=\nlabel |\Z)" % re.escape(a), br, re.S)
        if not m or ("jump %s" % b) not in m.group(1):
            ok = False
            break
    ck("③%s 可达" % name, ok)
    print("  %s %-6s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))

# ④ 🔴 ⛔ 不抢 R20 的内容
STEAL = re.findall(r"(夕颜.{0,12}(不在场|alibi|一直和我)|唯一.{0,6}不在场)", _pl)
ck("④⛔ 不抢 R20 内容（夕颜不在场证明）", not STEAL, str(STEAL[:2]))
DENY = re.findall(r"(木更津不是凶手|菅彦不是下一个|警部很高兴|案子破了)", _pl)
ck("④⛔ 不否定 L1062-1069 既有断言", not DENY, str(DENY[:2]))

# ⑤ 下游回响 + 边界
ck("⑤下游读取 d3_deadlock_path（≥1）",
   len(re.findall(r'getattr\(store, "d3_deadlock_path"', d3)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d3_deadlock_path"', d3)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   ("[回响BEG]" in d3 and "[回响END]" in d3))

# ⑥ 宪法
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("⑥C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("⑥C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("⑥Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))
LEAK = re.findall(r"(绢代是|椎月|第五层|\bL5\b|主谋|第一推动者)", _pl)
ck("⑥C13 ⛔ 零未达层泄露", not LEAK, str(LEAK[:3]))

# ⑦ 链完整性
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑦label 无重复", not _dup, str(_dup))
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs)]
ck("⑦零断链", not _dangling, str(_dangling))

# ⑧ 引号配对
bad_q = []
for rel in [r"script\d3_branch_deadlock.rpy", r"script\d3_amine.rpy"]:
    s = rd(rel)
    for i, l in enumerate(s.split("\n"), 1):
        st = l.strip()
        if not st or st.startswith("#"):
            continue
        if st.startswith('"""') or st.endswith('"""'):
            continue
        if not st.startswith('"'):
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