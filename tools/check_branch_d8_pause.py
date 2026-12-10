#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d8_pause.py —— D8 真分支（L4 陈词后的「停顿」）

⭐ 第 9 个真分支点（D3／D4／D5×2／D6／D7×3／D8）。

🔴 **本器核心断言：⛔ 不碰 L5 钥匙 ＋ ⛔ 不改顺序**（判据 35dg／35de 红线①②）
   落点取证：`d8_l4_reveal.rpy:906-911` 既有旁白**直接点名**：
      "（我要继续追问动机——但在此之前，我需要一个停顿。）"
      "（一个能让我也喘口气、也让你喘口气的停顿。）"
      call ch10_l4_kinuyo_study
   ⇒ 🔴 **天然空档**（⛔ 非我造）
   ⚠️ **精读原作 L8640-8700**：原作此处**无停顿**（陈词连续到「——闭幕。」）
      ⇒ 本处「停顿」是**改编原创**（文件头已注「改编原创」）⇒ ✅ 可插，但须守：
      ① ⛔ 不改「陈词已说完」（既有旁白已断言）② ⛔ 不改顺序
      ③ 🔴 **⛔ 不碰 L5 钥匙**（R11「我没有回头」／R13「——闭幕。」在更后面的 `ch10_l4_leave`）
      ④ ⛔ 不提前泄露 L5（C13）

核：①结构 ②接线（`call ch10_l4_kinuyo_study` 仍在其后）③可达性（3 路）
   ④🔴 **⛔ 分支内不出现 L5 钥匙句** ＋ ⛔ 不改顺序
   ⑤下游回响（35do）＋显式边界（35dp）⑥宪法（含 C13）⑦链完整性 ⑧引号配对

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


br = rd(r"script\d8_branch_pause.rpy")
d8 = rd(r"script\d8_l4_reveal.rpy")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


def code_only(t):
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


_pl = code_only(br)

# ① 结构
for lab in ["d8_pause_point", "d8_pause_sit", "d8_pause_walk",
            "d8_pause_go", "d8_pause_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ② 接线
ck("②主线已 call 分支点", "call d8_pause_point" in d8)
ck("②`call ch10_l4_kinuyo_study` 仍在", "call ch10_l4_kinuyo_study" in d8)
ck("②分支点在 `ch10_l4_kinuyo_study` 之前（顺序不变）",
   0 < d8.find("call d8_pause_point") < d8.find("call ch10_l4_kinuyo_study"))
ck("②既有「我需要一个停顿」未动", "我需要一个停顿" in d8)

# ③ 可达性
PATHS = {
    "再坐一会儿": ["d8_pause_point", "d8_pause_sit", "d8_pause_rejoin"],
    # 2026-11-12：出去走走拆出态度选择——回城经 walk_back 汇回；不回城走独立结局 leave
    "出去走走": ["d8_pause_point", "d8_pause_walk", "d8_pause_walk_back", "d8_pause_rejoin"],
    "直接去二楼": ["d8_pause_point", "d8_pause_go", "d8_pause_rejoin"],
    "🆕独立结局·门外天亮": ["d8_pause_point", "d8_pause_walk", "d8_pause_ending_leave"],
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
    print("  %s %-10s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))

# ④ 🔴 ⛔ 不碰 L5 钥匙 ＋ ⛔ 不改顺序
L5KEYS = ["我没有回头", "——闭幕", "闭幕。", "天界的灿烂光芒"]
_leak = [k for k in L5KEYS if k in _pl]
ck("④⛔ 分支内不出现 L5 钥匙句", not _leak, str(_leak[:2]))
_ord = re.findall(r"(先去告辞|直接走|不回头|跳过起居室)", _pl)
ck("④⛔ 分支内不改顺序", not _ord, str(_ord[:2]))
# ⛔ 不给动机结论（那是下一段的事）
_mot = re.findall(r"(因为她|所以凶手|动机是|答案是)", _pl)
ck("④⛔ 分支内不给动机结论（C17）", not _mot, str(_mot[:2]))

# ⑤ 下游回响 + 边界
ck("⑤下游读取 d8_pause_path（≥1）",
   len(re.findall(r'getattr\(store, "d8_pause_path"', d8)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d8_pause_path"', d8)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   ("[回响BEG]" in d8 and "[回响END]" in d8))

# ⑥ 宪法
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("⑥C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("⑥C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("⑥Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))
LEAK5 = re.findall(r"(绢代是主谋|香月是主谋|第五层|\bL5\b|读者之位|主谋)", _pl)
ck("⑥C13 ⛔ 零未达层泄露", not LEAK5, str(LEAK5[:3]))

# ⑦ 链完整性
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑦label 无重复", not _dup, str(_dup))
_ALL = br + d8
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑦零断链（含跨文件）", not _dangling, str(_dangling))

# ⑧ 引号配对（判据 35dd）
bad_q = []
for rel in [r"script\d8_branch_pause.rpy", r"script\d8_l4_reveal.rpy"]:
    s = rd(rel)
    for i, l in enumerate(s.split("\n"), 1):
        st = l.strip()
        if not st or st.startswith("#"):
            continue
        # ⚠️ 2026-10-10 修：⛔ 排除 **Python docstring**（`"""…"""`）
        #   它是 `init python:` 块里的代码，⛔ 不是旁白/台词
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