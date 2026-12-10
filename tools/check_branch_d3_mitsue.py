#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d3_mitsue.py —— D3 真分支 3（只剩香月与雾绘的一瞬）

⭐ 第 13 个真分支点（D2／D3×3／D4／D5×2／D6／D7×3／D8／N3）。

🔴 **本器核心断言：⛔ 不追问「十一月二十八日」**（判据 35dg／35dk）
   落点取证（`d3_amine.rpy:1668-1673`）：
      "我先走一步。"（菅彦告辞）
      "菅彦也觉出气氛尴尬，丢下这么一句后，**把我一个人晾在了这里**。"  ← 🔴 **点名空档**
      "再见，爸爸。"
      mitsue "谢谢你昨天的外袍。"                          ← 雾绘重新开口
   ⇒ **既有旁白直接点名的空档**（⛔ 非我造）

   既有四条断言（⛔ 分支不得否定）：
     ① 雾绘被关心（menu 二态）② 木更津问了「十一月二十八日」
     ③ 雾绘答「哪儿都没去」④ 木更津说「没什么」后离开
   ⚠️ **⛔ 分支不得追问「十一月二十八日」**——那是**木更津的伏笔**，
      玩家在此挖出会破坏后文（同 35dk「新造纯钩子」）

核：①结构 ②接线（既有四句 ⛔ 未动）③可达性（3 路）
   ④🔴 **⛔ 不追问十一月二十八日** ＋ ⛔ 不否定既有四条 ⑤回响／边界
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


br = rd(r"script\d3_branch_mitsue.rpy")
d3 = rd(r"script\d3_amine.rpy")
_pl = code_only(br)

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ① 结构
for lab in ["d3_mitsue_point", "d3_mitsue_wait_she", "d3_mitsue_ask",
            "d3_mitsue_silent", "d3_mitsue_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ② 接线
ck("②主线已 call 分支点", "call d3_mitsue_point" in d3)
ck("②既有「把我一个人晾在了这里」未动", "把我一个人晾在了这里" in d3)
ck("②既有「谢谢你昨天的外袍」未动", "谢谢你昨天的外袍" in d3)
ck("②既有「十一月二十八日」未动", "十一月二十八日" in d3)
ck("②D3-1／D3-2 分支仍在",
   ("call d3_branch_point" in d3) and ("call d3_deadlock_point" in d3))
_i = d3.find("call d3_mitsue_point")
_j = d3.find("谢谢你昨天的外袍", _i)
ck("②分支点在雾绘开口之前", _i > 0 and _j > _i, "call=%d mitsue=%d" % (_i, _j))

# ③ 可达性
PATHS = {
    "等她开口": ["d3_mitsue_point", "d3_mitsue_wait_she", "d3_mitsue_rejoin"],
    "问祖父": ["d3_mitsue_point", "d3_mitsue_ask", "d3_mitsue_rejoin"],
    "沉默": ["d3_mitsue_point", "d3_mitsue_silent", "d3_mitsue_rejoin"],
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
    print("  %s %-8s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))

# ④ 🔴 ⛔ 不追问「十一月二十八日」
FOLLOW = re.findall(r"(十一月二十八日|十一月28|二十八日|那天你外出|你外出过吗)", _pl)
ck("④⛔ 不追问「十一月二十八日」（木更津的伏笔）", not FOLLOW, str(FOLLOW[:2]))
DENY = re.findall(r"(木更津没问|雾绘说谎|她那天出去过)", _pl)
ck("④⛔ 不否定既有四条断言", not DENY, str(DENY[:2]))
# ⛔ 不得给雾绘下结论
CONC = re.findall(r"(她就是凶手|所以她|真相是)", _pl)
ck("④C17 ⛔ 不给归因结论", not CONC, str(CONC[:2]))

# ⑤ 下游回响 + 边界
ck("⑤下游读取 d3_mitsue_path（≥1）",
   len(re.findall(r'getattr\(store, "d3_mitsue_path"', d3)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d3_mitsue_path"', d3)))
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
_dangling = [j for j in set(re.findall(r"jump (\w+)", br)) if j not in set(_labs)]
ck("⑦零断链", not _dangling, str(_dangling))

# ⑧ 引号配对
bad_q = []
for rel in [r"script\d3_branch_mitsue.rpy", r"script\d3_amine.rpy"]:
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