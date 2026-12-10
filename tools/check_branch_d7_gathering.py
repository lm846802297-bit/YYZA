#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d7_gathering.py —— D7 真分支（集会演讲开始之前）

⭐ 第 3 个真分支点（D4 雪夜／D5 半天／D7 集会前）。
   设计判据见 MEMORY 35dc（明确选择／互斥／内容不同）。

🔴 **本器新增一条通用防线**：`!` **引号配对检查**
   病因（2026-10-10 实测）：`d7_church.rpy` 有**既有语法损坏**——
       `"（长椅上一排排都坐了人。他们大多没有说话。）`   ← 缺右引号
       `"（我在最后一排找了个位置。）""`                ← 多一个引号
   ⇒ **Ren'Py lint 完全没报**（我靠人工 read 才发现）。
   ⚠️ 2026-10-12 m06246 订正：上面两句是**2026-10-10 当时的实测原文**（病因留档）；
      现房内文本已随 m05631③ 改为「（屋里一排排都坐了人。…）」／
      「（我在靠后的位置坐下。）」，且集会底＝原作「一楼会客厅」（L6584）。
      本器只判**引号成对**，不依赖具体文案。
   ⇒ 本器对**所有分支文件**做「成对奇数引号行」扫描。

核：
  ①label 结构 ②接线 ③可达性 ④宪法（只查玩家面·35ch）
  ⑤周目 meta ⛔ 不点破 ⑥链完整性（含跨文件）⑦🔴 引号配对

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


br = rd(r"script\d7_branch_gathering.rpy")
d7 = rd(r"script\d7_church.rpy")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── ① label 结构 ──
for lab in ["d7_branch_point", "d7_branch_sit", "d7_branch_out",
            "d7_branch_out_hall", "d7_branch_out_hisae", "d7_branch_watch",
            "d7_branch_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ── ② 接线 ──
ck("②主线已 call 分支点", "call d7_branch_point" in d7)
ck("②既有 $ play_bg(ch2_makkato_lecture) 未动",
   '$ play_bg("ch2_makkato_lecture")' in d7)
# ⭐ 分支点须在 play_bg **之前**（演讲前给选择）
_i_call = d7.find("call d7_branch_point")
_i_bg = d7.find('$ play_bg("ch2_makkato_lecture")')
ck("②分支点在演讲开始之前", 0 < _i_call < _i_bg, "call=%d bg=%d" % (_i_call, _i_bg))

# ── ③ 可达性 ──
PATHS = {
    "坐着等": ["d7_branch_point", "d7_branch_sit"],
    "出去走走": ["d7_branch_point", "d7_branch_out"],
    "走廊站着": ["d7_branch_point", "d7_branch_out", "d7_branch_out_hall"],
    "看日纱房门": ["d7_branch_point", "d7_branch_out", "d7_branch_out_hisae"],
    "看周围的人": ["d7_branch_point", "d7_branch_watch"],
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
# ⚠️ 2026-10-10 修：实际 4 处（sit／out_hall／out_hisae／watch）⇒ 阈值 ≥4
ck("④C7 各路径都汇回 rejoin", br.count("jump d7_branch_rejoin") >= 4,
   "n=%d" % br.count("jump d7_branch_rejoin"))
bad_c17 = re.findall(r"(凶手是|就是他|所以是|真相是)", _pl)
ck("④C17 不给归因结论", not bad_c17, str(bad_c17[:2]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("④Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))

# ── ⑤ 周目 meta ──
ck("⑤二周目 meta 用 check_week2_unlocked", "check_week2_unlocked()" in br)
ck("⑤meta ⛔ 不点破", not re.search(r"(主谋|香月是凶|是我做的)", _pl))
# ⚠️ 2026-10-12 m10893（判据 35ga）：上面两条只验「门控在不在」＝**存在性**，
#   说不出「meta 段里到底写了什么」——门控留着、段内文案被删光，本器照样 PASS。
#   ⇒ 补**段内**三条：可定位（防正则失配静默空跑）／有玩家面文案（防门控空转）／⛔ 不含真相词。
#   （同款已加进 check_branch_d5_makkato.py；两处 meta 形态相同、断言同措辞。）
_meta_m = re.search(r"if check_week2_unlocked\(\):\n(.*?)(?=\n    \S)", _pl, re.S)
_meta_seg = _meta_m.group(1) if _meta_m else ""
ck("⑤meta 段可定位（防正则失配静默空跑）", bool(_meta_seg))
ck("⑤meta 段内有玩家面文案（防门控空转）", _meta_seg.count('"（') >= 2,
   "n=%d" % _meta_seg.count('"（'))
# ⚠️ 本断言**自带可定位前提**：段空（正则失配）时也须 FAIL。
#   ⛔ 若只写 `not re.search(...)`，段空 ⇒ 恒真 ⇒ 与「可定位」互相掩盖（判据 35fw①）。
ck("⑤meta 段内 ⛔ 不含真相词",
   bool(_meta_seg) and not re.search(r"(主谋|香月是凶|是我做的)", _meta_seg))

# ── ⑥ 链完整性（含跨文件）──
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑥label 无重复", not _dup, str(_dup))
_ALL = br + d7
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑥零断链（含跨文件）", not _dangling, str(_dangling))

# ── ⑦ 🔴 引号配对（本轮 lint 漏报的缺陷）──
# ⭐ 判据：script 语句里**行内 ASCII 双引号总数须为偶数**（成对）
#    排除：注释行、menu 选项行（`"…":` 多一个冒号不引号）、screen 定义
print()
print("=" * 92)
print("⑦ 引号配对（lint 漏报缺陷的防线）")
print("=" * 92)
bad_q = []
for rel in [r"script\d7_branch_gathering.rpy", r"script\d7_church.rpy"]:
    s = rd(rel)
    for i, l in enumerate(s.split("\n"), 1):
        st = l.strip()
        if not st or st.startswith("#"):
            continue
        # 旁白/台词行：以 " 开头
        # ⚠️ 2026-10-10 修：menu 选项行 `"…":` 也是**成对**的（2 个引号＋1 个冒号）
        #    ⇒ ⛔ 不能减 1（我原按 `endswith('":')` 减 1 ⇒ 把合法的判成错 ⇒ 误报 3 处）
        if st.startswith('"'):
            n = st.count('"')
            if n % 2 != 0:
                bad_q.append((rel, i, st[:64]))
ck("⑦旁白/台词行引号成对", not bad_q, str(bad_q[:3]))
if bad_q:
    for rel, i, t in bad_q[:6]:
        print("  🔴 %s:%d  %s" % (rel, i, t))
else:
    print("  ✅ 引号成对")

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)