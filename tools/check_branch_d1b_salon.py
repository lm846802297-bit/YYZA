#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d1b_salon.py —— D1b 真分支（旁观者的那一小段）

⭐ 第 17 个真分支点（**D1b 的第一个**——此前 D1b 的 9 个 label 全部已否决）。

🔴 **本器核心断言：⛔ 不介入「交易谈判」的内容**（判据 35dg）
   落点取证（`d1b_ch3.rpy:346-351`）：
      "至于我，只要有东西吃有地方睡，外带有看好戏的机会，哪还有什么怨言。
       于是我摆出一副**旁观者的姿态**，**只当没听见他俩的交易谈判**。"   ← 🔴 **点名空档**
      pause 1.0
      menu:
          "（继续）":
              pass
      sugihiko "对了，伊都伯父的委托内容是什么？"     ← 菅彦换话题
   ⇒ ⚠️ 既有旁白**明写「只当没听见」** ⇒ ⛔ 分支**不得介入**交易谈判的内容
      （⛔ 不得写「他们谈的是多少钱／什么条件」——那会与既有旁白矛盾）

   既有七条断言（⛔ 分支不得否定）：
     ① 菅彦重新委托 ②「别叫我大师」 ③「我会叫人准备房间」 ④香月「我倒是没什么急事」
     ⑤「再要放手总会觉得不太舒服」 ⑥「我派人在三楼给你们安排卧室」 ⑦进入事务性话题

核：①结构 ②接线（既有七条 ⛔ 未动；分支在「继续」menu **之前**）
   ③可达性（BFS·3 路）④🔴 **⛔ 不介入谈判内容 ＋ ⛔ 不否定既有七条**
   ⑤下游回响（35do）＋显式边界（35dp）⑥宪法（含 C13）⑦链完整性（跨文件）⑧引号配对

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


br = rd(r"script\d1b_branch_salon.rpy")
d1b = rd(r"script\d1b_ch3.rpy")
_pl = code_only(br)

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ① 结构
for lab in ["d1b_salon_point", "d1b_salon_look", "d1b_salon_listen",
            "d1b_salon_wait", "d1b_salon_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ② 接线
ck("②主线已 call 分支点", "call d1b_salon_point" in d1b)
for kw, name in [("重新委托木更津先生", "①重新委托"), ("别叫我大师", "②别叫我大师"),
                 ("我会叫人准备房间", "③准备房间"), ("我倒是没什么急事", "④没什么急事"),
                 ("再要放手总会让人觉得不太舒服", "⑤再放手不舒服"),
                 ("我派人在三楼给你们安排卧室", "⑥三楼卧室"),
                 ("事务性的话题", "⑦事务性话题")]:
    ck("②既有「%s」未动" % name, kw in d1b)
_i_call = d1b.find("call d1b_salon_point")
_i_menu = d1b.find("menu:", _i_call)
ck("②分支在「（继续）」menu **之前**", _i_call > 0 and _i_menu > _i_call,
   "call=%d menu=%d" % (_i_call, _i_menu))
ck("②既有 H55（三楼的房间）未动", 'add_clue("H55"' in d1b)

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
for nm in ["d1b_salon_look", "d1b_salon_listen", "d1b_salon_wait"]:
    ok = _reachable(br, "d1b_salon_point", nm) and _reachable(br, nm, "d1b_salon_rejoin")
    ck("③%s 可选且汇回" % nm, ok)
    print("  %s %s" % ("✅" if ok else "🔴", nm))

# ④ 🔴 ⛔ 不介入谈判内容 ＋ ⛔ 不否定既有
DEAL = re.findall(r"(多少钱|费用|酬金|报酬|要价|报价|谈到|委托费|提成)", _pl)
ck("④⛔ 不介入「交易谈判」的内容", not DEAL, str(DEAL[:2]))
DENY = re.findall(r"(他没有重新委托|木更津拒绝了|菅彦没说要准备房间)", _pl)
ck("④⛔ 不否定既有七条", not DENY, str(DENY[:2]))
U = re.findall(r"(U\d+|未解之物|铁靴|额发|白粉|时钟|四点)", _pl)
ck("④C13 ⛔ 不碰未解之物", not U, str(U[:3]))
L5 = re.findall(r"(绢代是|椎月|第五层|\bL5\b|主谋|第一推动者)", _pl)
ck("④C13 ⛔ 零未达层泄露", not L5, str(L5[:3]))

# ⑤ 下游回响 + 边界
ck("⑤下游读取 d1b_salon_path（≥1）",
   len(re.findall(r'getattr\(store, "d1b_salon_path"', d1b)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d1b_salon_path"', d1b)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   ("[回响BEG]" in d1b and "[回响END]" in d1b))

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
_ALL = br + d1b
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑦零断链（跨文件）", not _dangling, str(_dangling))

# ⑧ 引号配对
bad_q = []
for rel in [r"script\d1b_branch_salon.rpy", r"script\d1b_ch3.rpy"]:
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