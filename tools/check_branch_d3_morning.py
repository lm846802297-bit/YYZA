#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d3_morning.py —— D3 真分支（木更津不在的上午）

⭐ 第 7 个真分支点（D4 雪夜／D5 半天／D5 日落／D6 清晨／D7 集会前／D7 代价型／D3 上午）。

🔴 **本器核心断言：⛔ 不涉及木更津的行踪**（判据 35dg）
   落点取证：`d3_amine.rpy:44-47` 既有旁白：
      "十点左右醒来时，木更津已经不见人影。"
      "（心想他是不是又抛下我一个人跑了——不过他事先没做过任何通报，
        也许只是散步去了。）"
   ⇒ ⚠️ 既有**刻意留白**（「也许只是散步去了」）
   ⇒ ⭐ 本分支**只写香月自己做什么**，⛔ 不得断言木更津去哪了/为什么走
   ⛔ 也不能写「他回来了」（那是 `d3_amine_case` 才有的事）

核：
  ①label 结构 ②接线（既有「我换好衣服…」⛔ 未动）③可达性（3 条路）
  ④🔴 **⛔ 不涉及木更津行踪**（本分支⛔ 不出现「木更津」的判断句）
  ⑤🔴 **下游回响**（35do：变量须被下游读取 ≥1）＋**回响有显式边界**（35dp）
  ⑥宪法（只查玩家面·35ch）⑦链完整性（含跨文件）⑧引号配对（35dd）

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


br = rd(r"script\d3_branch_morning.rpy")
d3 = rd(r"script\d3_amine.rpy")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── ① 结构 ──
for lab in ["d3_branch_point", "d3_branch_down", "d3_branch_room",
            "d3_branch_yard", "d3_branch_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ── ② 接线 ──
ck("②主线已 call 分支点", "call d3_branch_point" in d3)
ck("②既有「我换好衣服，拉开窗帘。」未动", "我换好衣服，拉开窗帘。" in d3)
ck("②既有「木更津已经不见人影」未动", "木更津已经不见人影" in d3)

# ── ③ 可达性 ──
# ⚠️ 2026-10-10 升级（A2）：原断言要求「每段内须直接 jump 下一段」——
#   但 A2 给「楼下」加了**第 2 层 menu**（down → down_in/down_door → rejoin）
#   ⇒ 直接跳转断言**失效** ⇒ 误报。
# ✅ 改为 **BFS 可达性**：从 _point 出发，沿 jump 能到 rejoin 即可（⛔ 不管几层）。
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
    "楼下": ["d3_branch_down", "d3_branch_rejoin"],
    "屋里": ["d3_branch_room", "d3_branch_rejoin"],
    "院子": ["d3_branch_yard", "d3_branch_rejoin"],
}
print("=" * 92)
print("③ 可达性（⛔ BFS：不管中间几层 menu）")
print("=" * 92)
for name, chain in PATHS.items():
    ok = _reachable(br, chain[0], chain[1])
    ck("③%s 可达" % name, ok)
    print("  %s %-8s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))
# ⭐ 另核：_point 能到三条路
for nm in ["d3_branch_down", "d3_branch_room", "d3_branch_yard"]:
    ck("③_point 可到 %s" % nm, _reachable(br, "d3_branch_point", nm))
# ⭐ 另核：A2 第 2 层的两条都可达 rejoin
for nm in ["d3_branch_down_in", "d3_branch_down_door"]:
    ck("③A2 第2层 %s 可达 rejoin" % nm, _reachable(br, nm, "d3_branch_rejoin"))

# ── ④ 🔴 ⛔ 不涉及木更津行踪（判据 35dg）──
_pl = "\n".join(l for l in br.split("\n") if not l.lstrip().startswith("#"))
_leak = re.findall(r"(木更津[^。！？]{0,20}(走|去|回|进|离开|散步|不在|还没有))", _pl)
ck("④⛔ 分支内不涉及木更津行踪（仅玩家面）", not _leak, str(_leak[:2]))
ck("④分支内⛔ 不出现「他回来了」类断言",
   not re.search(r"(他回来了|他进门|他回来了)", _pl))

# ── ⑤ 下游回响 + 显式边界 ──
ck("⑤下游读取 d3_branch_path（≥1）", len(re.findall(r"getattr\(store, \"d3_branch_path\"", d3)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d3_branch_path"', d3)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   "[回响BEG]" in d3 and "[回响END]" in d3)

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

# ── ⑦ 链完整性（含跨文件）──
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑦label 无重复", not _dup, str(_dup))
_ALL = br + d3
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑦零断链（含跨文件）", not _dangling, str(_dangling))

# ── ⑧ 引号配对（判据 35dd）──
bad_q = []
for rel in [r"script\d3_branch_morning.rpy", r"script\d3_amine.rpy"]:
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