#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_n3_unwritten.py —— N3 专属独立结局（「那一条，我没有记」／A1 代价型）

⭐ 第 17 个分支点（🔴 两个「唯一」：唯一靠 `jump` 接线、唯一**不做路线分支**的专属结局）
    主线 `script/n3_vote.rpy:68-69`（menu 第 1 条，判据 `sm_vote3() != "oppose"`）
        → `jump n3_unwritten_outro`（★ jump，⛔ 非 call；⭐ 全库仅此 1 处接线）
    分支 `script/n3_branch_unwritten.rpy:42` `label n3_unwritten_outro:`（文件内**仅此一个 label**）

🔴 本器来历（2026-10-11 · 判据 35ei）：P1 口径缺口查清后**新建** ——
   本点此前在全部专属门禁里**只以「被免检」存在**（`tools/check_branch_downstream.py:37-39`
   豁免「A1 专属结局标记——直接 full_restart，无下游」），而 `tools/check_branches_reread.py`
   旧版把清单硬编码冻结在第 1–8 个 ⇒ 它正落在**无人扫**的那 9 个里
   （同一缺口吞掉了判据 35cs 的真违规：原 `:54` 与主线 `:293` 逐字同句）。
   ⇒ ✅ 主人裁定「新建第 17 个专属门禁」，⛔ 不再靠别家一条豁免兜着。

🔴 **本器核心断言**（照主线 `script/n3_vote.rpy:65-66` 自述的三条红线 35dc／35de）：
    ① 本 label **自带 `full_restart`**（⛔ 不得停在半路、⛔ 不得无结局）
    ② ⛔ 不写 L4+ 内容（C13：⛔ 不泄露未达层）
    ③ ⛔ 不给结论（C6：丙型永不裁定）
    ＋ 🔴 判据 35cs：分支文案 ⛔ 不与主线既有旁白**逐字重复**
       （原 `:54`「（木更津不需要我作答。礼拜堂里，只有沉默。）」≡ 主线 `:293` 的 `n3_stuck`
        收束旁白 ⇒ 2026-10-11 已改写；**本器把这次改写锁死**，防回退）

核：①结构 ②接线（jump 唯一 ＋ 三态判据；⛔ 不散写 `has("R08")`）
   ③可达性（全库 BFS：`start` → 本 label）④核心断言（结局三件套 ＋ 三条红线 ＋ 35cs 改写锁）
   ⑤下游回响（`persistent.l3_variants`）＋显式登记豁免（⛔ 非静默）
   ⑥宪法（C3／C4／C6／C13／Q-I）⑦链完整性 ⑧引号配对（判据 35dd）

⚠️ 注释剥离是硬要求（判据 35ch／35dh）：本文件与主线的**注释里**都写着判据原文
   （如主线 `:63`「⛔ 不散写 `has("R08")`」）⇒ 全部玩家面／代码断言一律跑 `code_only()`，
   ⛔ 直接对原文 grep（否则必然假红）。

用法：python tools/check_branch_n3_unwritten.py
退出码：0=通过 / 1=有 FAIL
"""
import glob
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

BR_REL = r"script\n3_branch_unwritten.rpy"
MAIN_REL = r"script\n3_vote.rpy"
TARGET = "n3_unwritten_outro"


def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


def code_only(t):
    """丢空行与注释行 —— ⛔ 判据文字大量存在于注释里（35ch／35dh）。"""
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


def seg(text, label):
    """取 `label <label>:` 段（到下一个顶层 label 为止）。"""
    m = re.search(r"^label %s:(.*?)(?=\nlabel |\Z)" % re.escape(label), text, re.M | re.S)
    return m.group(1) if m else ""


br = rd(BR_REL)
n3 = rd(MAIN_REL)
_br = code_only(br)
_n3 = code_only(n3)

C = []
EXEMPTS = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


def exempt(t):
    EXEMPTS.append(t)


# ── ⓪ 前置：两文件必须存在（⛔ 读不到就报红，别静默通过）──
ck("⓪分支文件可读（%s）" % BR_REL, bool(br), "%d B" % len(br))
ck("⓪主线文件可读（%s）" % MAIN_REL, bool(n3), "%d B" % len(n3))

# ① 结构
_labs = re.findall(r"^label (\w+):", br, re.M)
ck("①label %s 存在" % TARGET, ("label %s:" % TARGET) in br)
ck("①文件内**仅此一个** label（专属结局无路线 label）", _labs == [TARGET], str(_labs))
ck("①default n3_unwritten_done = False 存在", "default n3_unwritten_done = False" in _br)

# ② 接线（jump 唯一 ＋ 三态判据）
ck("②主线 `jump %s` 恰 1 次" % TARGET, _n3.count("jump %s" % TARGET) == 1,
   "n=%d" % _n3.count("jump %s" % TARGET))
ck("②⛔ 不得用 `call` 接线（本点语义＝直达专属结局）", ("call %s" % TARGET) not in _n3)
ck("②menu 选项判据＝三态 `sm_vote3()`",
   'if sm_vote3() != "oppose":' in _n3)
ck("②⛔ 代码里不散写 `has(\"R08\")` 作判据（注释除外）", 'has("R08")' not in _n3,
   "命中行数=%d" % _n3.count('has("R08")'))
ck("②选项文案仍在（「（还有一条，我始终没能握在手里。）」）",
   "（还有一条，我始终没能握在手里。）" in n3)
ck("②既有两条出口未动（n3_nobody／n3_stuck）",
   ("jump n3_nobody" in _n3) and ("jump n3_stuck" in _n3))

# ③ 可达性：①接线紧邻选项 ②定义唯一 ③全库 BFS：start → 本 label
_i = n3.find("（还有一条，我始终没能握在手里。）")
_j = n3.find("jump %s" % TARGET)
ck("③接线紧跟该 menu 选项（间距 ≤120 字符）", 0 <= _i < _j and (_j - _i) <= 120,
   "opt=%d jump=%d Δ=%d" % (_i, _j, _j - _i))
ck("③menu 选项落在 `label node_n3` 段内",
   ("jump %s" % TARGET) in seg(n3, "node_n3"))

ALL = {}
for p in glob.glob(os.path.join(G, "**", "*.rpy"), recursive=True):
    rel = os.path.relpath(p, G)
    try:
        ALL[rel.replace(os.sep, "/")] = io.open(p, encoding="utf-8", errors="replace").read()
    except Exception:
        pass
_deflab = {}
for rel, txt in ALL.items():
    for lab in re.findall(r"^label (\w+):", code_only(txt), re.M):
        _deflab.setdefault(lab, []).append(rel)
ck("③label 定义唯一（全库）", len(_deflab.get(TARGET, [])) == 1,
   str(_deflab.get(TARGET, [])[:3]))

_graph = {}
for rel, txt in ALL.items():
    t = code_only(txt)
    _labs = [(m.start(), m.group(1)) for m in re.finditer(r"^label (\w+):", t, re.M)]
    for _li, (_lpos, lab) in enumerate(_labs):
        _lend = _labs[_li + 1][0] if _li + 1 < len(_labs) else len(t)
        edges = set(re.findall(r"^\s*(?:jump|call)\s+(\w+)", t[_lpos:_lend], re.M))
        # Ren'Py 语义：label 块末尾不是 return/jump/call 时，执行会**落空续行**
        # 进同文件下一个 label（2026-12-10 实证：d3 章改用落空续行后，
        # 旧图只认显式 jump/call ⇒ 可达 431→110、后半部全被判死代码）。
        _lines = [x.rstrip() for x in t[_lpos:_lend].split("\n") if x.strip()]
        _last = _lines[-1].strip() if _lines else ""
        if (_li + 1 < len(_labs) and _last
                and not _last.startswith(("return", "jump ", "call "))
                and "renpy.jump" not in _last and "full_restart" not in _last):
            edges.add(_labs[_li + 1][1])
        _graph.setdefault(lab, set()).update(edges)
_seen, _stack = {"start"}, ["start"]
while _stack:
    cur = _stack.pop()
    for nxt in _graph.get(cur, ()):
        if nxt not in _seen:
            _seen.add(nxt)
            _stack.append(nxt)
ck("③从 `start` BFS 可达 %s" % TARGET, TARGET in _seen,
   "可达 label 数=%d" % len(_seen))

# ④ 核心断言：结局三件套 ＋ 三条红线 ＋ 35cs 改写锁
_epi = seg(br, TARGET)
_stage = code_only(rd("systems/stage.rpy"))
_show_ending_records = bool(re.search(
    r"label show_ending\([^)]*\):.*?\$ record_ending\(layer",
    _stage, re.S))
_record_ok = ("record_ending(3)" in _epi) or (
    "call show_ending(layer=3)" in _epi and _show_ending_records)
ck("④结局记账：`record_ending(3)` 或经 `show_ending(layer=3)` 统一记账", _record_ok)
ck("④结局三件套：`call show_ending(layer=3)`", "call show_ending(layer=3)" in _epi)
ck("④结局三件套：`$ renpy.full_restart()`（⛔ 不停在半路）",
   "renpy.full_restart()" in _epi)
ck("④`renpy.full_restart()` 之后有 `return`（⛔ 不留悬空出口）", "return" in _epi)
_commit = re.findall(r"(凶手是|真凶|主谋|是他杀|自杀|第[一二三]推动者)", _br)
ck("④⛔ 不给结论（C6 丙型不裁定）", not _commit, str(_commit[:2]))
_leak = re.findall(r"(绢代是|椎月|第五层|\bL5\b|神是|第一推动者|生死之门|隐藏结局)", _br)
ck("④⛔ 零 L4+ 泄露（C13）", not _leak, str(_leak[:3]))
ck("④35cs 改写锁：原逐字同句**已不在**分支文件",
   "木更津不需要我作答" not in _br)
ck("④35cs 改写锁：新句已在且**主线没有**它",
   ("他没有追问我少的那一条。礼拜堂里，谁都没有再开口。" in _br)
   and ("他没有追问我少的那一条" not in n3))

# ⑤ 下游回响（persistent.l3_variants）＋**消费闭环**
# 🔴 2026-10-11 主人裁定后**撤销旧的「显式登记豁免」**：读取侧已补齐 ⇒ 35do 已满足。
#   豁免原文（历史）：`persistent.l3_variants` 全库零消费者 ⇒ 回响链断、待裁定；
#   裁定＝断链（写入侧注释与设计文档都写明显示意图）⇒ **补读取侧**：
#     消费函数 `systems/ending_profile.rpy: def ending_branch_marks(`（只读）
#     消费落点 `screens/ending_gallery.rpy` screen ending_review（「你交出的，是这一版：」）
#             ＋ `systems/memory_chamber.rpy` 陈列馆【死结局】条目 detail
#   ⇒ 本组改为**真断言**（⛔ 不再用 exempt 放过）；闭环判据另行固化为专属门禁。
ck("⑤分支写入 persistent.l3_variants", 'persistent.l3_variants' in _br and '"unwritten"' in _br)
ck("⑤回响有显式边界 [回响BEG]/[回响END]（35dp）",
   ("[回响BEG]" in n3 and "[回响END]" in n3))
_ep = ALL.get("systems/ending_profile.rpy", "")
_gal = ALL.get("screens/ending_gallery.rpy", "")
_mem = ALL.get("systems/memory_chamber.rpy", "")
ck("⑤消费函数在场（ending_branch_marks）", "def ending_branch_marks(" in _ep)
_tbl = re.search(r"ENDING_BRANCH_MARK_TEXT = \{(.*?)^    \}", _ep, re.S | re.M)
ck("⑤写点键已登记（登记表含 unwritten）", bool(_tbl) and '"unwritten"' in _tbl.group(1))
_cons = [x for x, t in (("screens/ending_gallery.rpy", _gal),
                        ("systems/memory_chamber.rpy", _mem))
         if "ending_branch_marks(" in t]
ck("⑤消费落点 ≥2（回看中心＋陈列馆）", len(_cons) >= 2, str(_cons))
ck("⑤闭环判据已固化为专属门禁并登记",
   os.path.exists(os.path.join(ROOT, "tools", "check_ending_variant_marks.py")))

# ⑥ 宪法
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _br)
ck("⑥C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route|flag)", _br)
ck("⑥C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
bad_qi = [t for t in re.findall(r'^\s*"（[^"]*）"', _br, re.M) if QI.search(t)]
ck("⑥Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))
ck("⑥C13 主线亦未提前泄露（本点判据同源）",
   not re.findall(r"(绢代是|椎月|第五层|\bL5\b|第一推动者)", seg(n3, "node_n3")))

# ⑦ 链完整性
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑦label 无重复", not _dup, str(_dup))
_all_labs = set()
for _t in ALL.values():
    _all_labs |= set(re.findall(r"^label (\w+):", code_only(_t), re.M))
_dangling = [j for j in set(re.findall(r"^\s*jump (\w+)", _n3, re.M))
             if j not in _all_labs]
ck("⑦零断链（跨文件校验）", not _dangling, str(_dangling[:3]))

# ⑧ 引号配对（判据 35dd · ⛔ 排除 Python docstring）
bad_q = []
for rel in [BR_REL, MAIN_REL]:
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

# ── 输出 ──
_ok = sum(1 for _, o, _ in C if o)
print("=" * 96)
print("N3 专属独立结局核对（%s ↔ %s）—— 第 17 个分支点" % (BR_REL, MAIN_REL))
print("=" * 96)
if EXEMPTS:
    print("  ⚠️ 显式登记豁免 %d 条（⛔ 非静默）：" % len(EXEMPTS))
    for e in EXEMPTS:
        print("     · %s" % e)
    print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)
