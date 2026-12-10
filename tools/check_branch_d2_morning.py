#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_d2_morning.py —— D2 真分支（敲门之前·独自在房间）

⭐ 第 11 个真分支点（D3／D4／D5×2／D6／D7×3／D8／N3／D2）。

🔴 **本器核心断言：⛔ 不否定既有七条断言 ＋ ⛔ 不碰 U12**（判据 35dg／C13）
   落点取证（`d2_encounter.rpy:36-52`）：从「第二天早上……」（起床）到
   `$ play_sfx("door_knock")`（敲门）之间，**香月独自一人、无任何事件**。
   🔴 **精读原作 L2209-2243** 核对：原作 L2213-2233 与剧本逐句对应，
      L2235「正自胡思乱想之际，我听到有人敲门」⇒ ⚠️ **中间无事件** ⇒ ✅ 留白可插。

   既有七条断言（⛔ 分支不得否定）：
     ① 十一点过 ② 木更津一早走了 ③ 早饭冷了 ④ 隔音好·安静
     ⑤ 听了舒伯特 ⑥ 脑子不畅 ⑦「他算我的代理监护人？」

   ⚠️ **此刻玩家仅 L1** ⇒ ⛔ **不涉及 U12（醒着的夜）**等未解之物（C13）

核：①结构 ②接线（既有七条 ⛔ 未动）③可达性（3 路）
   ④🔴 **⛔ 不否定既有七条 ＋ ⛔ 不碰 U12／未达层** ⑤下游回响（35do）＋显式边界（35dp）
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


br = rd(r"script\d2_branch_morning.rpy")
d2 = rd(r"script\d2_encounter.rpy")
_pl = code_only(br)

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ① 结构
for lab in ["d2_morning_point", "d2_morning_eat", "d2_morning_window",
            "d2_morning_wait", "d2_morning_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ② 接线
ck("②主线已 call 分支点", "call d2_morning_point" in d2)
for kw, name in [("十一点", "①十一点过"), ("木更津", "②木更津一早走了"),
                 ("冰红茶", "③早饭冷了"), ("静音室", "④隔音好"),
                 ("舒伯特", "⑤听了舒伯特"), ("代理监护人", "⑦代理监护人")]:
    ck("②既有「%s」未动" % name, kw in d2)
ck("②`door_knock` 仍在其后",
   0 < d2.find("call d2_morning_point") < d2.find('play_sfx("door_knock")'))

# ③ 可达性
PATHS = {
    "吃早饭": ["d2_morning_point", "d2_morning_eat", "d2_morning_rejoin"],
    "开窗": ["d2_morning_point", "d2_morning_window", "d2_morning_rejoin"],
    "等着": ["d2_morning_point", "d2_morning_wait", "d2_morning_rejoin"],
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
    print("  %s %-8s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))

# ④ 🔴 ⛔ 不否定既有 + ⛔ 不碰 U12／未达层
DENY = re.findall(r"(木更津没走|他没有走|早饭是热的|门是开着的|已经中午)", _pl)
ck("④⛔ 不否定既有断言", not DENY, str(DENY[:2]))
U12 = re.findall(r"(醒着的夜|四点|一夜没睡|U12|未解之物)", _pl)
ck("④C13 ⛔ 不涉及 U12 等未解之物", not U12, str(U12[:2]))
L5 = re.findall(r"(绢代是|椎月|第五层|\bL5\b|主谋|第一推动者)", _pl)
ck("④C13 ⛔ 零未达层泄露", not L5, str(L5[:3]))

# ⑤ 下游回响 + 边界
ck("⑤下游读取 d2_morning_path（≥1）",
   len(re.findall(r'getattr\(store, "d2_morning_path"', d2)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "d2_morning_path"', d2)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   ("[回响BEG]" in d2 and "[回响END]" in d2))

# ⑥ 宪法
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("⑥C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("⑥C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("⑥Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))

# ⑦ 链完整性
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑦label 无重复", not _dup, str(_dup))
_ALL = br + d2
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑦零断链（含跨文件）", not _dangling, str(_dangling))

# ⑧ 引号配对（⛔ 排除 Python docstring）
bad_q = []
for rel in [r"script\d2_branch_morning.rpy", r"script\d2_encounter.rpy"]:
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