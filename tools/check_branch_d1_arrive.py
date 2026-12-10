#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d1_arrive.py —— D1 真分支（走向门廊的那几秒）

⭐ 第 16 个真分支点（**D1 的第一个**——此前 D1／D1b 完全没有分支点）。

🔴 **本器核心断言：⛔ 不否定既有七条 ＋ ⛔ 不碰未解之物**（判据 35dg／C13）
   落点取证（`d1_arrival.rpy:149-153`）：
      "（…**我心情复杂地向宅邸走去**。）"        ← 🔴 **天然空档**
      pause 1.0
      tsujimura "咦，这不是木更津君吗？连香月君也来啦！"   ← 辻村叫住
   ⇒ **「向宅邸走去」到「辻村叫住」之间**＝走向门廊的那几秒

   既有七条断言（⛔ 分支不得否定）：
     ① 喷水池（美第奇庄园风格）② 停着警车／鉴识课车 ③「我们可能来晚了一步」
     ④「总之先和伊都先生见一面」⑤「有不好的预感」
     ⑥「因果倒转本就是世间常事」⑦「我心情复杂地向宅邸走去」

核：①结构 ②接线（既有七条 ⛔ 未动）③可达性（BFS·3 路）
   ④🔴 **⛔ 不否定既有七条 ＋ ⛔ 不碰未解之物** ⑤下游回响（35do）＋显式边界（35dp）
   ⑥宪法（含 C13）⑦链完整性（跨文件）⑧引号配对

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


br = rd(r"script\d1_branch_arrive.rpy")
d1 = rd(r"script\d1_arrival.rpy")
_pl = code_only(br)

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ① 结构
for lab in ["d1_arrive_point", "d1_arrive_follow", "d1_arrive_look",
            "d1_arrive_cars", "d1_arrive_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ② 接线
ck("②主线已 call 分支点", "call d1_arrive_point" in d1)
for kw, name in [("美第奇庄园", "①喷水池"), ("京都府警", "②警车"),
                 ("来晚了一步", "③来晚一步"), ("先和伊都先生见一面", "④先见伊都"),
                 ("不好的预感", "⑤不好的预感"), ("因果倒转", "⑥因果倒转"),
                 ("我心情复杂地向宅邸走去", "⑦向宅邸走去")]:
    ck("②既有「%s」未动" % name, kw in d1)
_i_call = d1.find("call d1_arrive_point")
_i_tsuji = d1.find("连香月君也来啦", _i_call)
ck("②分支在「辻村叫住」之前", _i_call > 0 and _i_tsuji > _i_call,
   "call=%d tsuji=%d" % (_i_call, _i_tsuji))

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
for nm in ["d1_arrive_follow", "d1_arrive_look", "d1_arrive_cars"]:
    ok = _reachable(br, "d1_arrive_point", nm) and _reachable(br, nm, "d1_arrive_rejoin")
    ck("③%s 可选且汇回" % nm, ok)
    print("  %s %s" % ("✅" if ok else "🔴", nm))

# ④ 🔴 ⛔ 不否定既有 + ⛔ 不碰未解之物
DENY = re.findall(r"(没有人来|没看到警车|没来晚|伊都不是委托人|他没有预感)", _pl)
ck("④⛔ 不否定既有七条", not DENY, str(DENY[:2]))
U = re.findall(r"(U\d+|未解之物|铁靴|额发|白粉|时钟|四点)", _pl)
ck("④C13 ⛔ 不碰未解之物（此刻玩家到 L0）", not U, str(U[:3]))
L5 = re.findall(r"(绢代是|椎月|第五层|\bL5\b|主谋|第一推动者)", _pl)
ck("④C13 ⛔ 零未达层泄露", not L5, str(L5[:3]))

# ⑤ 下游回响 + 边界
ck("⑤下游读取 d1_arrive_path（≥1）",
   len(re.findall(r'getattr\(store, "d1_arrive_path"', d1)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d1_arrive_path"', d1)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   ("[回响BEG]" in d1 and "[回响END]" in d1))

# ⑥ 宪法
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("⑥C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("⑥C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("⑥Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))

# ⑦ 链完整性（跨文件）
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑦label 无重复", not _dup, str(_dup))
_ALL = br + d1
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑦零断链（跨文件）", not _dangling, str(_dangling))

# ⑧ 引号配对
bad_q = []
for rel in [r"script\d1_branch_arrive.rpy", r"script\d1_arrival.rpy"]:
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