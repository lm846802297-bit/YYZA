#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d6_morning.py —— D6 真分支（清晨・发现尸体后的空档）

⭐ 第 6 个真分支点（D4 雪夜／D5 半天／D5 日落／D7 集会前／D7 代价型／D6 清晨）。

🔴 **本器的特别之处：它断言「⛔ 不许插的地方」**
   取证后**主动放弃**了「整夜空白」这个看似最好的落点——
   `d6_kagamigi.rpy` L46-51 既有旁白已断言「（**我不记得自己是什么时候拿的。**）」，
   且那是 **U19「凌晨的宅邸」** 的设计（香月动线无第二位证人）
   ⇒ 插分支会否定既有旁白（违 **35dg**）＋ 破坏 U19 悬置。
   ⭐ 本器把「**⛔ 未触碰 L46-51**」写成断言，防后人手滑。

核：
  ①label 结构 ②接线（既有两行 ⛔ 未动；分支点在调查窗**之前**）
  ③可达性（3 条路逐条）④初㉖ **⛔ 未否定既有旁白**（35dg：L46-51/U19 附近零改动）
  ⑤宪法（只查玩家面·35ch）⑥链完整性（含跨文件）⑦引号配对（35dd）
  ⑧**先切分到最小语义单元**再配对（35dh）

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


br = rd(r"script\d6_branch_morning.rpy")
d6 = rd(r"script\d6_kagamigi.rpy")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── ① 结构 ──
for lab in ["d6_branch_point", "d6_branch_hall", "d6_branch_yard",
            "d6_branch_stay", "d6_branch_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ── ② 接线 ──
ck("②主线已 call 分支点", "call d6_branch_point" in d6)
ck("②既有 start_investigation_phase 未动", 'start_investigation_phase("d6")' in d6)
ck("②既有 jump ch2_record_b 未动", "jump ch2_record_b" in d6)
# ⚠️ 2026-10-10 修：原用 `d6.find(...)` ⇒ 找到的是**注释 L31** 里的提及
#    （`#   d6 窗口（ch2_hisae_room 内 start_investigation_phase("d6")）…`）
#    ⇒ 比较错位（call=7112 > win=1221 ⇒ 误报）。
#    ✅ 正解：只在**非注释行**里找第一个真代码位置。
def _code_pos(text, needle):
    for _m in re.finditer(re.escape(needle), text):
        _ln = text[:_m.start()].count("\n")
        _line = text.split("\n")[_ln]
        if not _line.lstrip().startswith("#"):
            return _m.start()
    return -1


_i_call = _code_pos(d6, "call d6_branch_point")
_i_win = _code_pos(d6, 'start_investigation_phase("d6")')
ck("②分支点在调查窗之前", 0 <= _i_call < _i_win, "call=%d win=%d" % (_i_call, _i_win))

# ── ③ 可达性 ──
# ⚠️ 2026-10-10 升级（A2）：原断言要求「每段内须直接 jump 下一段」，
#   但 A2 给「留在房间」加了**第 2 层 menu** ⇒ 直接跳转断言失效 ⇒ 误报。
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
    "走廊": ["d6_branch_hall", "d6_branch_rejoin"],
    "院子": ["d6_branch_yard", "d6_branch_rejoin"],
    "留在房间": ["d6_branch_stay", "d6_branch_rejoin"],
}
print("=" * 92)
print("③ 可达性（⛔ BFS：不管中间几层 menu）")
print("=" * 92)
for name, chain in PATHS.items():
    ok = _reachable(br, chain[0], chain[1])
    ck("③%s 可达" % name, ok)
    print("  %s %-10s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))
# ⭐ A2 第 2 层两条都可达 rejoin
for nm in ["d6_branch_stay_wall", "d6_branch_stay_spot"]:
    ck("③A2 第2层 %s 可达 rejoin" % nm, _reachable(br, nm, "d6_branch_rejoin"))

# ── ④ 🔴 ⛔ 未否定既有旁白（判据 35dg）──
#    断言：既有「不记得」＋「手里攥着一只杯子」＋ U19 写入**仍在且未被改**
ck("④既有旁白「我不记得自己是什么时候拿的」仍在",
   "我不记得自己是什么时候拿的" in d6)
ck("④既有旁白「手里攥着一只杯子」仍在", "手里攥着一只杯子" in d6)
ck("④既有 U19 写入仍在", 'add_clue("U19"' in d6)
# ⭐ 本分支⛔ 不得改 U19 的语义（香月动线无第二位证人）
# ⚠️ 2026-10-10 修：改查**玩家面文案**（判据 35ch）——原查整个文件
#    ⇒ 命中我**文件头注释**里的说明文字（「⭐ 且这正是 U19…」「⛔ 放弃」）⇒ 误报。
_br_pl = "\n".join(l for l in br.split("\n") if not l.lstrip().startswith("#"))
ck("④本分支⛔ 未触碰 U19（仅玩家面）", "U19" not in _br_pl)
# ⭐ 本分支⛔ 不得「解释这一夜」（否则与「不记得」冲突）
_leak_night = re.findall(r"(那一夜|整夜|昨晚我去|我记得那晚|凌晨我)", _br_pl)
ck("④本分支⛔ 不解释「那一夜」（仅玩家面）", not _leak_night, str(_leak_night[:2]))

# ── ⑤ 宪法（只查玩家面）──
_pl = "\n".join(l for l in br.split("\n") if not l.lstrip().startswith("#"))
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("⑤C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("⑤C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
bad_c17 = re.findall(r"(凶手是|就是他|所以是|真相是)", _pl)
ck("⑤C17 不给归因结论", not bad_c17, str(bad_c17[:2]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("⑤Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))

# ── ⑥ 链完整性（含跨文件）──
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑥label 无重复", not _dup, str(_dup))
_ALL = br + d6
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑥零断链（含跨文件）", not _dangling, str(_dangling))

# ── ⑦ 引号配对（判据 35dd）──
bad_q = []
for rel in [r"script\d6_branch_morning.rpy", r"script\d6_kagamigi.rpy"]:
    s = rd(rel)
    for i, l in enumerate(s.split("\n"), 1):
        st = l.strip()
        if not st or st.startswith("#") or not st.startswith('"'):
            continue
        if st.count('"') % 2 != 0:
            bad_q.append((rel, i, st[:60]))
ck("⑦引号成对（判据 35dd）", not bad_q, str(bad_q[:2]))


# ── ⑧ 🔴 「假线索」断言（2026-10-10 主人质疑「会不会有剧透感」后取证新增）──
#    ⭐ 判据：⛔ 玩家面**不得**出现「暗示这里有东西、但没有东西」的写法。
#    病灶（我已犯并修正）：
#      · 走廊「（那个杯子。我还攥着它吗？）」⇒ **重复既有母题**（35cs）
#        ⚠️ 且「杯子」**不是线索**（全库取证）
#      · 院子「（只有一扇是暗的。）＋（我没有数那是几楼。）」⇒ **提了又否认**
#      · 房间「（有人把它移到别处过吗？）→（没有。）」⇒ **提问＋自答**（C17 精神）
_FAKE = [
    (r"只有一扇是暗的", "新造纯钩子（既有无此说法）"),
    (r"我没有数", "提了又否认"),
    (r"过吗？", "提问＋自答"),
    (r"我还攥着它吗", "重复既有母题（35cs）＋ 加重非线索物的权重"),
    (r"移到别处", "提问＋自答"),
]
_fake_hits = []
for _pat, _why in _FAKE:
    if re.search(_pat, _pl):
        _fake_hits.append("%s（%s）" % (_pat, _why))
ck("⑧⛔ 无「假线索」写法（提了又否认／纯钩子／提问自答）",
   not _fake_hits, str(_fake_hits[:3]))

# ⭐ 另证：既有真伏笔⛔ 不动（「不记得」是 U19 母题，不是剧透）
_d6_pl2 = "\n".join(l for l in d6.split("\n") if not l.lstrip().startswith("#"))
ck("⑧既有真伏笔「我不记得…」仍在（U19 母题·⛔ 不动）",
   "我不记得自己是什么时候拿的" in _d6_pl2)
ck("⑧本分支⛔ 不重复既有母题「杯子」", "杯子" not in _pl)

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)