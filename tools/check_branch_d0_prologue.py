#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d0_prologue.py —— D0 真分支（拿着信、还没拆）

⭐ 第 15 个真分支点（D0 的**第一个**——此前 D0／D1／D1b 完全没有分支点）。

🔴 **本器核心断言：⛔ 不插进小传独白里 ＋ ⛔ 不提前看信的内容**（判据 35dg／C13）
   落点取证（`d0_detective.rpy:88-100`）：
      "……只见他脸上露出**奇妙的笑容**——甚至还带着点儿媚态……"
      kisarazu "香月君，**你把信看了再说**。"
      "木更津似乎是要我先读手上的那封。"
      scene bg_office with dissolve        ← ⚠️ 小传独白从 L94 开始
      "（关于我和木更津相识的点点滴滴……）"   ← L94-99 小传
      "可以吗？"
      jump prologue_look                    ← 信的内容在此才揭示
   ⇒ **「你把信看了再说」到「可以吗？」之间**＝香月拿着信还没拆 ⇒ 🔴 **天然空档**

   ⚠️ **⛔ 不得插进 L52-88 的小传独白**（那是 `pause 0.8` 分段的连续叙事 ⇒ 破节奏）
   ⚠️ **⛔ 不得先看信的内容**（H24–H28 在 `prologue_look` 才揭示）

核：①结构 ②接线（既有四句 ⛔ 未动）③可达性（BFS·3 路）
   ④🔴 **⛔ 不插进小传 ＋ ⛔ 不提前看信** ⑤下游回响（35do）＋显式边界（35dp）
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


def _seg(text, lab):
    m = re.search(r"^label %s:" % lab, text, re.M)
    if not m:
        return ""
    nxt = re.search(r"^label \w+:", text[m.end():], re.M)
    return text[m.end():m.end() + (nxt.start() if nxt else 99999)]


br = rd(r"script\d0_branch_prologue.rpy")
d0 = rd(r"script\d0_detective.rpy")
_pl = code_only(br)

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ① 结构
for lab in ["d0_prologue_point", "d0_prologue_ask", "d0_prologue_turn",
            "d0_prologue_open", "d0_prologue_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ② 接线
ck("②主线已 call 分支点", "call d0_prologue_point" in d0)
ck("②既有「你把信看了再说」未动", "你把信看了再说" in d0)
ck("②既有「可以吗？」未动", "可以吗？" in d0)
ck("②既有 `jump prologue_look` 未动", "jump prologue_look" in d0)
ck("②既有 U51／U100 写入未动",
   ('add_clue("U51"' in d0) and ('add_clue("U100"' in d0))
# ⭐ 位置：分支须在「你把信看了再说」**之后**、「可以吗？」**之前**
_i_call = d0.find("call d0_prologue_point")
_i_ask = d0.find("可以吗？")
ck("②分支在「你把信看了再说」之后", _i_call > d0.find("你把信看了再说"))
# ⚠️ 修：`d0.find("可以吗？")` 会命中**文件里更早的一处**（同 D3-3 的教训）
#   ⇒ 改为「分支点**之后**下一个该句的位置」
_i_ask2 = d0.find("可以吗？", _i_call) if _i_call >= 0 else -1
ck("②分支在「可以吗？」之前", _i_call > 0 and _i_ask2 > _i_call,
   "call=%d next_ask=%d" % (_i_call, _i_ask2))
# ⭐ 位置：须在**小传之后**（⛔ 不插进小传）
_i_bio = d0.find("关于我和木更津相识的点点滴滴")
ck("②分支在小传**之前**（⛔ 未插进小传）", 0 < _i_call < _i_bio,
   "call=%d bio=%d" % (_i_call, _i_bio))

# ③ 可达性（BFS）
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


print("=" * 92)
print("③ 可达性（BFS）")
print("=" * 92)
for nm in ["d0_prologue_ask", "d0_prologue_turn", "d0_prologue_open"]:
    ok = _reachable(br, "d0_prologue_point", nm) and _reachable(br, nm, "d0_prologue_rejoin")
    ck("③%s 可选且汇回" % nm, ok)
    print("  %s %s" % ("✅" if ok else "🔴", nm))
# 🆕 2026-11-12 第 4 条：不拆信 ⇒ 截断式独立结局（不汇回，走到 ending_back）
_end_ok = _reachable(br, "d0_prologue_point", "d0_prologue_ending_back")
ck("③d0_prologue_ending_back 可选且走结局", _end_ok)
print("  %s d0_prologue_ending_back（→ 结局，不汇回）" % ("✅" if _end_ok else "🔴"))
# 结局必须真登记 register_bad_end ＋ 有收尾屏（判据 35dw）
_eb = _seg(br, "d0_prologue_ending_back")
_ebc = code_only(_eb) if _eb else ""
ck("③结局走 register_bad_end(d0_letter_back)",
   'register_bad_end("d0_letter_back")' in _ebc)
ck("③结局有当场收尾屏 + full_restart",
   'call_screen("bad_end_screen"' in _ebc and "renpy.full_restart()" in _ebc)

# ④ 🔴 ⛔ 不提前看信 ＋ ⛔ 不抢 H24–H28
STEAL = re.findall(r"(今镜伊都|十二月二日|百合花纹|征兵红纸|委托信|署名)", _pl)
ck("④⛔ 不提前看信的内容（H24 等）", not STEAL, str(STEAL[:3]))
H_STEAL = re.findall(r'add_clue\("(H2[4-8])"', br)
ck("④⛔ 分支内不挂 H24–H28", not H_STEAL, str(H_STEAL))
DENY = re.findall(r"(他看过了|他没有看过|信是情书|信不是委托)", _pl)
ck("④⛔ 不否定既有四条断言", not DENY, str(DENY[:2]))

# ⑤ 下游回响 + 边界
ck("⑤下游读取 d0_prologue_path（≥1）",
   len(re.findall(r'getattr\(store, "d0_prologue_path"', d0)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d0_prologue_path"', d0)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   ("[回响BEG]" in d0 and "[回响END]" in d0))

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
# ⚠️ 修：断链须**跨文件**查（`prologue_look` 在 d0_detective.rpy 里）
_ALL = br + d0
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑦零断链", not _dangling, str(_dangling))

# ⑧ 引号配对
bad_q = []
for rel in [r"script\d0_branch_prologue.rpy", r"script\d0_detective.rpy"]:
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