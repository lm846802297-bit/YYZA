#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d7_cost.py —— D7「代价型分支」（⭐ 新分支类型）

⭐ **类型定义**（主人裁定）：选 A ⇒ **拿不到层门钥匙** ⇒ **走独立结局**
   —— 真正的「选择有代价」，⛔ 不是「三条路都汇回」。

🔴 **本类型的三条红线**（`分支点可插性_逐条重审_20261010.md` §三）：
   红线 1：⛔ **不得「拿不到钥匙又无结局」**（停在半路 ⇒ 玩家以为游戏坏了）
   红线 2：⛔ 不提前泄露未达层内容（C13）
   红线 3：⛔ 系统不自动推理（C17）

核：
  ①label 结构 ②接线（既有两行 ⛔ 未动；分支点在调查窗**之前**）
  ③可达性（去听 ⇒ 回主线；再查 ⇒ 独立结局）
  ④🔴 **红线 1**：代价线**必须有明确结局**（判据 35ea · 2026-10-11 主人裁定 A/B）：
    `register_bad_end("d7_cost_skip")` ＋ `bad_end_screen` ＋ `full_restart`
    ⛔ **不调 record_ending / show_ending**（参数是层号 ⇒ 会让玩家面误报「〔E2〕状况构筑」）
  ⑤🔴 **红线 2**：代价线⛔ 不写任何未达层内容（⛔ 无「绢代/椎月/第五层」等）
  ⑥🔴 **红线 3**：⛔ 不自动推理（⛔ 无「凶手是/答案是」）
  ⑦宪法：C3 无计数／C4 无机制词／Q-I 白名单 ⑧链完整性 ⑨引号配对（判据 35dd）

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


br = rd(r"script\d7_branch_cost.rpy")
d7 = rd(r"script\d7_church.rpy")

# ⚠️ 2026-10-11 修：**代码视图**（⛔ 排除注释行）——判据 35ch。
#   本文件注释里会**引用**被废弃的写法（例：「原此处 `record_ending(2)` 已删」）
#   ⇒ 若直接查全文，注释会把自己「举证」成违规 ＝ 假红。
def code_only(t):
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))

brc = code_only(br)

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── ① 结构 ──
for lab in ["d7_cost_point", "d7_cost_skip"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ── ② 接线 ──
ck("②主线已 call 分支点", "call d7_cost_point" in d7)
ck("②既有 start_investigation_phase 未动", 'start_investigation_phase("d7")' in d7)
ck("②既有 jump ch2_makkato_lecture 未动", "jump ch2_makkato_lecture" in d7)
_i_call = d7.find("call d7_cost_point")
_i_win = d7.find('start_investigation_phase("d7")')
ck("②分支点在调查窗之前", 0 < _i_call < _i_win, "call=%d win=%d" % (_i_call, _i_win))

# ── ③ 可达性 ──
ck("③去听 ⇒ return 回主线（不跳走）",
   bool(re.search(r"label d7_cost_point:.*?return", br, re.S)))
ck("③再查 ⇒ jump 代价线", 'jump d7_cost_skip' in br)

# ── ④ 🔴 红线 1：必须有明确结局 ──
# 🔴 2026-10-11 主人裁定 A：⛔ 原判据「代价线有 record_ending」**已反转**——
#   `record_ending(N)` 的参数是**层号**（week.rpy:43 权威），而代价型不是
#   「第 N 层的解答」⇒ 写进去会让玩家面误报「〔E2〕状况构筑」并点亮成就。
#   现改走独立键 `register_bad_end`（进 e_bad_ends），由【走岔的路】区陈列。
ck("④🔴红线1 代价线⛔ 不调 record_ending（裁定 A）", "record_ending(" not in brc)
ck("④🔴红线1 代价线⛔ 不调 show_ending（裁定 A）", "show_ending(" not in brc)
ck("④🔴红线1 登记 register_bad_end[d7_cost_skip]",
   'register_bad_end("d7_cost_skip")' in brc)
ck("④🔴红线1 有当场收尾屏（裁定 B）", 'call_screen("bad_end_screen"' in brc)
ck("④🔴红线1 代价线走 full_restart", "renpy.full_restart()" in brc)
ck("④🔴红线1 有「就断了」收尾句", "到这里，就断了" in brc)
ck("④🔴红线1 ⛔ 无旧写法 list(set(...))", "list(set(" not in brc)

# ── 玩家面文案（⛔ 排注释 · 供多处复用 · 判据 35ch）──
_pl = "\n".join(l for l in br.split("\n") if not l.lstrip().startswith("#"))

# ── ⑤ 🔴 红线 2：不泄露未达层 ──
#    D7 时玩家最多到 L2/L3 ⇒ ⛔ 不得出现 L4/L5 关键词
# ⚠️ 2026-10-10 修：原查整个文件 ⇒ 注释里的**行号引用**（「（L52 之前）」）
#    被正则 `L5` 误匹配 ⇒ 误报（同 35ch：宪法自检须**只查玩家面**）
_leak = re.findall(r"(绢代|椎月|第五层|\bL5\b|读者之位|主谋是|香月是凶)", _pl)
ck("⑤🔴红线2 零未达层泄露（仅玩家面）", not _leak, str(_leak[:3]))

# ── ⑥ 🔴 红线 3：不自动推理 ──
_auto = re.findall(r"(凶手是|答案是|所以真相|原来凶手)", br)
ck("⑥🔴红线3 零自动推理", not _auto, str(_auto[:2]))

# ── ⑦ 宪法 ──
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("⑦C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag|钥匙)", _pl)
ck("⑦C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("⑦Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))

# ── ⑧ 链完整性 ──
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑧label 无重复", not _dup, str(_dup))
_ALL = br + d7
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑧零断链（含跨文件）", not _dangling, str(_dangling))

# ── ⑨ 引号配对（判据 35dd）──
bad_q = []
for rel in [r"script\d7_branch_cost.rpy", r"script\d7_church.rpy"]:
    s = rd(rel)
    for i, l in enumerate(s.split("\n"), 1):
        st = l.strip()
        if not st or st.startswith("#") or not st.startswith('"'):
            continue
        if st.count('"') % 2 != 0:
            bad_q.append((rel, i, st[:60]))
ck("⑨引号成对（判据 35dd）", not bad_q, str(bad_q[:2]))

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)