#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d5_sunset.py —— D5 真分支（夕颜「等到太阳落山」）

⭐ 第 4 个真分支点（D4 雪夜／D5 半天／D7 集会前／D5 日落）。
   ⭐ 本分支点的**特别之处**：空档是**原作台词自己给的**（
      「请你再等一下。**等到太阳落山为止**」）⇒ 不是我硬加。

★ 分类（主人要求「有些进其他线，有些对主线无影响」）：
   · **B 类**（走廊等／房间等）⇒ 汇回 `d5_corridor_warning`
   · **A 类**（不等了，自己去湖那边）⇒ 独立支线（湖边下午）＋ 独立记录键

核：
  ①label 结构 ②接线（既有 jump d5_corridor_warning ⛔ 未动）
  ③可达性（含 A/B 两类）④宪法（只查玩家面·35ch）
  ⑤链完整性（含跨文件）⑥🔴 引号配对（lint 漏报的防线·判据 35dd）
  ⑦A/B 分类清晰（B 类须 return 回主线；A 类须有独立记录键）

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


br = rd(r"script\d5_branch_sunset.rpy")
d5 = rd(r"script\d5_makkato.rpy")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── ① label 结构 ──
for lab in ["d5_sunset_point", "d5_sunset_corridor", "d5_sunset_room",
            "d5_sunset_lake", "d5_sunset_lake_walk", "d5_sunset_lake_sit",
            "d5_sunset_lake_end", "d5_sunset_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ── ② 接线 ──
ck("②主线已 call 分支点", "call d5_sunset_point" in d5)
ck("②既有 jump d5_corridor_warning 未动", "jump d5_corridor_warning" in d5)
# ⭐ 分支点须在「走出房间」之后、「走廊遭遇」之前
_i_call = d5.find("call d5_sunset_point")
_i_after = d5.find("（直到走出房间，我仍不明白自己的冲动言行目的何在。）")
_i_jump = d5.find("jump d5_corridor_warning")
ck("②分支点在「走出房间」之后", _i_after >= 0 and _i_after < _i_call,
   "after=%d call=%d" % (_i_after, _i_call))
ck("②分支点在「走廊遭遇」之前", 0 < _i_call < _i_jump,
   "call=%d jump=%d" % (_i_call, _i_jump))

# ── ③ 可达性 ──
PATHS = {
    "B·走廊等": ["d5_sunset_point", "d5_sunset_corridor", "d5_sunset_rejoin"],
    "B·房间等": ["d5_sunset_point", "d5_sunset_room", "d5_sunset_rejoin"],
    "A·湖边": ["d5_sunset_point", "d5_sunset_lake"],
    "A·湖边走走": ["d5_sunset_point", "d5_sunset_lake", "d5_sunset_lake_walk",
               "d5_sunset_lake_end"],
    "A·湖边坐": ["d5_sunset_point", "d5_sunset_lake", "d5_sunset_lake_sit",
              "d5_sunset_lake_end"],
}
print("=" * 92)
print("③ 可达性")
print("=" * 92)
for name, chain in PATHS.items():
    ok = True
    for i in range(len(chain) - 1):
        a, b = chain[i], chain[i + 1]
        m = re.search(r"label %s:(.*?)(?=\nlabel |\Z)" % re.escape(a), br, re.S)
        if not m:
            ok = False
            break
        if ("jump %s" % b) not in m.group(1) and ("call %s" % b) not in m.group(1):
            ok = False
            break
    ck("③%s 可达" % name, ok)
    print("  %s %-12s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))

# ── ④ 宪法（只查玩家面）──
_pl = "\n".join(l for l in br.split("\n") if not l.lstrip().startswith("#"))
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("④C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("④C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
bad_c17 = re.findall(r"(凶手是|就是他|所以是|真相是)", _pl)
ck("④C17 不给归因结论", not bad_c17, str(bad_c17[:2]))
# ⭐ C7：⛔ 不得改动原作台词（分支是「从既有台词长出」，⛔ 不篡改原文）
ck("④C7 ⛔ 未篡改原作台词（「等到太阳落山」仍在主线原文）",
   "等到太阳落山为止" in d5)
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("④Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))

# ── ⑤ 链完整性（含跨文件）──
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑤label 无重复", not _dup, str(_dup))
_ALL = br + d5
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑤零断链（含跨文件）", not _dangling, str(_dangling))

# ── ⑥ 引号配对（判据 35dd）──
bad_q = []
for rel in [r"script\d5_branch_sunset.rpy", r"script\d5_makkato.rpy"]:
    s = rd(rel)
    for i, l in enumerate(s.split("\n"), 1):
        st = l.strip()
        if not st or st.startswith("#") or not st.startswith('"'):
            continue
        if st.count('"') % 2 != 0:
            bad_q.append((rel, i, st[:60]))
ck("⑥引号成对（判据 35dd）", not bad_q, str(bad_q[:2]))

# ── ⑦ A/B 分类清晰（主人要求）──
ck("⑦B 类两条都 return 回主线", br.count("jump d5_sunset_rejoin") >= 2,
   "n=%d" % br.count("jump d5_sunset_rejoin"))
ck("⑦A 类有独立记录键", "d5_sunset_alone" in br)
ck("⑦A 类汇回主线（lake_end 用 return）",
   bool(re.search(r"label d5_sunset_lake_end:(.*?)return", br, re.S)))

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)