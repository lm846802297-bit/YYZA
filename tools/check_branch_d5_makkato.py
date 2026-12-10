#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d5_makkato.py —— D5 真分支（麦卡托登场后的半天）

⭐ 这是**第 2 个真分支点**（第 1 个＝D4 雪夜「追出去」）。
   ⭐ 设计判据见 MEMORY 35dc：①玩家明确选择 ②选项互斥 ③内容不同（非 1 句旁白）
   ★ 措辞贴既有框架＝「香月自己做什么」（⛔ 非「跟谁走」）

核：
  ①label 结构（分支点 ＋ 3 条路 ＋ 汇回）
  ②接线（主线 call 分支点；既有 jump ch2_makkato_talk ⛔ 未动）
  ③🔴 **可达性**（3 条路逐条验路径）
  ④宪法（**只查玩家面文案**·判据 35ch）：C3 无计数／C4 无机制词／C7 主线不动
  ⑤周目差异（二周目 meta：⛔ 不点破）
  ⑥🔴 链完整性（label 无重复 ＋ **零断链**）—— 本轮抓到过真缺陷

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

G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "YYZA", "game")


def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


br = rd(r"script\d5_branch_makkato.rpy")
d5 = rd(r"script\d5_makkato.rpy")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── ① label 结构 ──
for lab in ["d5_branch_point", "d5_branch_tail", "d5_branch_tail_enter",
            "d5_branch_tail_back", "d5_branch_lake", "d5_branch_lake_boat",
            "d5_branch_lake_shore", "d5_branch_wait", "d5_branch_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ── ② 接线 ──
ck("②主线已 call 分支点", "call d5_branch_point" in d5)
ck("②既有 jump ch2_makkato_talk 未动", "jump ch2_makkato_talk" in d5)

# ── ③ 可达性 ──
PATHS = {
    "跟上楼": ["d5_branch_point", "d5_branch_tail"],
    "跟上楼·推门": ["d5_branch_point", "d5_branch_tail", "d5_branch_tail_enter",
                "d5_branch_rejoin"],
    "跟上楼·算了": ["d5_branch_point", "d5_branch_tail", "d5_branch_tail_back",
                "d5_branch_rejoin"],
    "去湖边": ["d5_branch_point", "d5_branch_lake"],
    "湖边·看船": ["d5_branch_point", "d5_branch_lake", "d5_branch_lake_boat",
               "d5_branch_rejoin"],
    "湖边·站着": ["d5_branch_point", "d5_branch_lake", "d5_branch_lake_shore",
               "d5_branch_rejoin"],
    "留在原地": ["d5_branch_point", "d5_branch_wait", "d5_branch_rejoin"],
}
print("=" * 92)
print("③ 可达性：从分支点到各路径")
print("=" * 92)
for name, chain in PATHS.items():
    ok = True
    for i in range(len(chain) - 1):
        a, b = chain[i], chain[i + 1]
        m = re.search(r"label %s:(.*?)(?=\nlabel |\Z)" % re.escape(a), br, re.S)
        if not m:
            ok = False
            break
        seg = m.group(1)
        if ("jump %s" % b) not in seg and ("call %s" % b) not in seg:
            ok = False
            break
    ck("③%s 可达" % name, ok)
    print("  %s %-14s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))

# ── ④ 宪法（只查玩家面）──
_pl = "\n".join(l for l in br.split("\n") if not l.lstrip().startswith("#"))
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("④C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("④C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
# C7：三条路都汇回（⛔ 不改主线事实）
ck("④C7 三条路都汇回 rejoin", br.count("jump d5_branch_rejoin") >= 6,
   "n=%d" % br.count("jump d5_branch_rejoin"))
# C17：⛔ 不给归因结论
bad_c17 = re.findall(r"(凶手是|就是他|所以是|真相是)", _pl)
ck("④C17 不给归因结论", not bad_c17, str(bad_c17[:2]))
# Q-I 白名单
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("④Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))

# ── ⑤ 周目 meta ──
ck("⑤二周目 meta 用 check_week2_unlocked", "check_week2_unlocked()" in br)
ck("⑤meta ⛔ 不点破（玩家面无主谋/香月是）",
   not re.search(r"(主谋|香月是凶|是我做的)", _pl))
# ⚠️ 2026-10-12 m10893（判据 35ga）：上面两条只验「门控在不在」＝**存在性**，
#   说不出「meta 段里到底写了什么」——门控留着、段内文案被删光，本器照样 PASS。
#   ⇒ 补**段内**三条：可定位（防正则失配静默空跑）／有玩家面文案（防门控空转）／⛔ 不含真相词。
#   （同款已加进 check_branch_d7_gathering.py；两处 meta 形态相同、断言同措辞。）
_meta_m = re.search(r"if check_week2_unlocked\(\):\n(.*?)(?=\n    \S)", _pl, re.S)
_meta_seg = _meta_m.group(1) if _meta_m else ""
ck("⑤meta 段可定位（防正则失配静默空跑）", bool(_meta_seg))
ck("⑤meta 段内有玩家面文案（防门控空转）", _meta_seg.count('"（') >= 2,
   "n=%d" % _meta_seg.count('"（'))
# ⚠️ 本断言**自带可定位前提**：段空（正则失配）时也须 FAIL。
#   ⛔ 若只写 `not re.search(...)`，段空 ⇒ 恒真 ⇒ 与「可定位」互相掩盖（判据 35fw①）。
ck("⑤meta 段内 ⛔ 不含真相词",
   bool(_meta_seg) and not re.search(r"(主谋|香月是凶|是我做的)", _meta_seg))

# ── ⑥ 链完整性（🔴 35db：块操作边界失控的防线）──
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑥label 无重复", not _dup, str(_dup))
_labset = set(_labs)
# ⚠️ 2026-10-10 修：断链判定须排除**外部 label**
#    （`ch2_makkato_talk` 在 d5_makkato.rpy；本文件只 return 不 jump 它）
_ALL = br + d5
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in _labset and ("label %s:" % j) not in _ALL]
ck("⑥零断链（jump 目标都存在·含跨文件）", not _dangling, str(_dangling))
ck("⑥label 数 ≥ 9", len(_labs) >= 9, "n=%d" % len(_labs))

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)