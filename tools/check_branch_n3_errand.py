#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_n3_errand.py —— N3 真分支（决意之后、起步之前）

⭐ 第 10 个真分支点（D3／D4／D5×2／D6／D7×3／D8／N3）。

🔴 **本器核心断言：⛔ 不说出「那件事」是什么 ＋ ⛔ 不碰 L5**（判据 35dg／C13）
   落点取证（`n3_vote.rpy:137-139`）：
      "（我还有一件必须去做的事。）"        ← 🔴 **决意点**
      "（我步入中央大厅，登上楼梯。深红的地毯略有些发黑。）"
   🔴 **精读原作 L8236-8262** 核对：原作 L8254「我还有一件必须去做的事。」
      → L8256「我步入中央大厅，随后登上楼梯。」⇒ ⚠️ **紧接**（无中间过程）
      ⇒ ✅ 留白，可插。

⛔ **已否决的候选**（精读救了我两次）：
   ① `n3_oppose_continue:121`「……我去看看夕颜。」—— **精读原作 L8238** 证实
      **它是告别语**（紧接着 L8240「向木更津等人告别后，我沿漆黑的通道返回大厅」）
      ⇒ ⛔ 插分支会**改变语义**
   ② `n3_agree`／`n3_stuck`／`n3_nobody`——都**已是结局收束** ⇒ ⛔ 不宜插

核：①结构 ②接线（既有两句 ⛔ 未动）③可达性（3 路）
   ④🔴 **⛔ 不说出那件事**（不出现「夕颜」以外的具体行动承诺/结论）＋ ⛔ 不碰 L5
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


def code_only(t):
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


br = rd(r"script\n3_branch_errand.rpy")
n3 = rd(r"script\n3_vote.rpy")
_pl = code_only(br)

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ① 结构
for lab in ["n3_errand_point", "n3_errand_look", "n3_errand_police",
            "n3_errand_go", "n3_errand_rejoin"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ② 接线
ck("②主线已 call 分支点", "call n3_errand_point" in n3)
ck("②既有「我还有一件必须去做的事」未动", "我还有一件必须去做的事" in n3)
ck("②既有「我步入中央大厅」未动", "我步入中央大厅" in n3)
# ⚠️ 2026-10-10 修：`n3.find("我步入中央大厅")` 会命中**文件里更早的一处**
#   ⇒ ✅ 改为「分支点之后**下一个**该句的位置」须紧邻
_i_call = n3.find("call n3_errand_point")
_i_step = n3.find("我步入中央大厅", _i_call) if _i_call >= 0 else -1
ck("②分支点在「决意」之后、「起步」之前",
   _i_call > 0 and _i_step > _i_call, "call=%d step=%d" % (_i_call, _i_step))

# ③ 可达性
PATHS = {
    "看一眼": ["n3_errand_point", "n3_errand_look", "n3_errand_rejoin"],
    "去警部那": ["n3_errand_point", "n3_errand_police", "n3_errand_rejoin"],
    "直接走": ["n3_errand_point", "n3_errand_go", "n3_errand_rejoin"],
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

# ④ 🔴 ⛔ 不说出那件事 ＋ ⛔ 不碰 L5
#    那件事＝「去看夕颜」（原作 L8238 是告别语）⇒ ⛔ 分支内不得承诺「去看夕颜」
_commit = re.findall(r"(去看夕颜|去看她|去见夕颜|我要去告诉|我要去揭发)", _pl)
ck("④⛔ 分支内不承诺「那件事」的具体内容", not _commit, str(_commit[:2]))
L5KEYS = ["我没有回头", "闭幕", "天界的灿烂光芒", "主谋", "读者之位"]
_leak = [k for k in L5KEYS if k in _pl]
ck("④⛔ 分支内不碰 L5 钥匙／未达层", not _leak, str(_leak[:2]))
_order = re.findall(r"(先上楼|不走暗道|往别处去)", _pl)
ck("④⛔ 分支内不改顺序", not _order, str(_order[:2]))

# ⑤ 下游回响 + 边界
ck("⑤下游读取 n3_errand_path（≥1）",
   len(re.findall(r'getattr\(store, "n3_errand_path"', n3)) >= 1,
   "n=%d" % len(re.findall(r'getattr\(store, "n3_errand_path"', n3)))
ck("⑤回响有显式边界 [回响BEG]/[回响END]",
   ("[回响BEG]" in n3 and "[回响END]" in n3))

# ⑥ 宪法
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("⑥C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _pl)
ck("⑥C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _pl, re.M) if QI.search(t)]
ck("⑥Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))
LEAK13 = re.findall(r"(绢代是|椎月|第五层|\bL5\b|神是|第一推动者)", _pl)
ck("⑥C13 ⛔ 零未达层泄露", not LEAK13, str(LEAK13[:3]))

# ⑦ 链完整性
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑦label 无重复", not _dup, str(_dup))
_ALL = br + n3
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in set(_labs) and ("label %s:" % j) not in _ALL]
ck("⑦零断链（含跨文件）", not _dangling, str(_dangling))

# ⑧ 引号配对（判据 35dd · ⛔ 排除 Python docstring）
bad_q = []
for rel in [r"script\n3_branch_errand.rpy", r"script\n3_vote.rpy"]:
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