#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_ending_variant_marks.py —— 「分支结案版本」**写入侧 ↔ 读取侧**一致性（判据 35dw）

为什么需要
--------------------------------------------------------------------------
🔴 2026-10-11 主人提问：「`persistent.l3_variants` 全库零消费者——是断链要补读点，
   还是设计上的留档？」⇒ 取证定性＝**断链**（写入侧注释与设计文档都写明显示意图），
   同族还有 3 处「写了没人读」：
     · `persistent.l3_variants`（`nobody` / `unwritten`）——读取点 0
     · `persistent.l4_variants["maid_watched"]`——0（另三键仅读档屏单字标记）
     · `persistent.e_rejoin_traces`（4 处写入）——读取点 0
   主人裁定「按你建议」＝ 补**读取侧**（回看中心 ＋ 陈列馆），⛔ 不动写入侧。

本器把 35dw「写了 ≠ 读得到 ⇒ 两侧同改」变成**机器可验**（12 组）：
  ① 读取侧四件套在场（`ENDING_BRANCH_KEYS` / `ENDING_BRANCH_MARK_TEXT` /
     `ending_branch_mark_name` / `ending_branch_marks`），且 `ENDING_BRANCH_KEYS`
     的键名与**源码实际写点**用的键名一致
  ② ⭐**双向相等**：源码 grep 出的 `l3_variants`/`l4_variants` **实际写入键集**
     ↔ 登记表 `ENDING_BRANCH_MARK_TEXT` 键集（少登记＝红；多登记＝红）
  ③ ⛔ 读取侧纯只读：`ending_profile.rpy` 内⛔ 不出现 `persistent.<两键> =`
     ＋ `ending_branch_marks` 函数体⛔ 无 `persistent.` 赋值 / ⛔ 无 `renpy.` 调用
  ④ 未登记键静默回退空串（零吸引）＋ 返回**声明序**（⛔ 不受 `list(set())` 乱序影响）
  ⑤ 玩家面文案守宪法（**剥注释后**只查文案值本身，判据 35ch）：⛔ 层号 / 机制词 / 计数
  ⑥ 🔴**消费侧可达**（⛔ 不是「字符串在场」的假绿）：
     `screens/ending_gallery.rpy` 的 `screen ending_review` **屏体内**调
     `ending_branch_marks(` 且结果**被渲染**（`text _brow`）；
     `systems/memory_chamber.rpy` 的 `_mem_collect` 内调它且落进
     `MemoryItem(... detail=_marks ...)`
  ⑦ 【绕远的路】区：陈列馆读 `persistent.e_rejoin_traces`（只读）＋ 有 `"rejoin"` 区
     ＋ 有页签；**双向相等**：`register_rejoin_trace("…")` 实际 id 集 ↔ `_rejoin_names` 键集
  ⑧ 立场史 speaker 映射无缺口（本批**顺带修**的活体违规）：全库
     `pb_record_stance(` 第 2 实参字面量 ⊆ `systems/player_behavior.rpy` 两张 `_who`
     映射的键集（原先 `"nobody"` 未映射 ⇒ 玩家面直接打出英文 id，违反四不）
  ⑨ 既有 L4 读档屏标记未被破坏（`screens.rpy`：`_l4v` 读取 ＋ 三枚标记）
  ⑩ 兜底初始化在场（`data/variables.rpy`）
  ⑪ 本器自证（防「空 == 空」恒真）：写点键数 / 表键数 / 足迹 id 数 / speaker 字面量数
     均须 ≥ 阈值；⛔ 不得拿硬编码事实表当被比对象
  ⑫ 两个已有的 persistent 键各分支按约定文件写入一次，含主动停下的 unspoken。

用法：  python tools/check_ending_variant_marks.py
退出码：0=全绿 / 1=有 FAIL
阳性对照： `python tools/ctrl_ending_variant_marks.py`（五注入，逐条证明断言真能命中）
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
C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), d if not ok else ""))


def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    if not os.path.exists(p):
        return ""
    return io.open(p, encoding="utf-8", errors="replace").read()


def code_only(t):
    """剥掉空行与注释行（判据 35ch：注释会把自己「举证」成违规）。"""
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


def all_rpy():
    """全库 .rpy：{相对路径: 文本}（⛔ 排除 .bak / _tmp）"""
    out = {}
    for dp, dns, fns in os.walk(G):
        dns[:] = [d for d in dns if not d.startswith("_") and not d.startswith(".")]
        for fn in fns:
            if not fn.endswith(".rpy") or ".bak" in fn or fn.startswith("_tmp"):
                continue
            fp = os.path.join(dp, fn)
            rel = os.path.relpath(fp, G).replace(os.sep, "/")
            out[rel] = io.open(fp, encoding="utf-8", errors="replace").read()
    return out


def block(t, start_pat, end_pat=r"^(screen |label |init |default |define )", flags=re.M):
    """取 start_pat 起、到下一条同缩进级定义前的片段（找不到⇒空串）。"""
    m = re.search(start_pat, t, flags)
    if not m:
        return ""
    rest = t[m.end():]
    m2 = re.search(end_pat, rest, flags)
    return rest[:m2.start()] if m2 else rest


ALL = all_rpy()
EP = ALL.get("systems/ending_profile.rpy", "")
GAL = ALL.get("screens/ending_gallery.rpy", "")
MEM = ALL.get("systems/memory_chamber.rpy", "")
PB = ALL.get("systems/player_behavior.rpy", "")
VAR = ALL.get("data/variables.rpy", "")

# ── ① 读取侧四件套 ──
_epc = code_only(EP)
ck("①ENDING_BRANCH_KEYS 在场", "ENDING_BRANCH_KEYS = {" in _epc)
ck("①ENDING_BRANCH_MARK_TEXT 在场", "ENDING_BRANCH_MARK_TEXT = {" in _epc)
ck("①ending_branch_mark_name 在场", "def ending_branch_mark_name(" in _epc)
ck("①ending_branch_marks 在场", "def ending_branch_marks(" in _epc)

m = re.search(r"ENDING_BRANCH_KEYS = \{(.*?)\}", _epc, re.S)
_keys_map = dict(re.findall(r"(\d+):\s*\"([a-z0-9_]+)\"", m.group(1))) if m else {}
ck("①ENDING_BRANCH_KEYS 声明了两层", len(_keys_map) == 2, str(_keys_map))

# ── ② 双向相等：源码实际写入键集 ↔ 登记表键集 ──
# 写点形态（本项目既定，见 35dw / 35ea 一族）：
#   `persistent.l3_variants = list(set(getattr(persistent, "l3_variants", []) + ["nobody"]))`
_w = {}          # {variants 键名: {写入的版本 key}}
_sites = []      # [(rel, 行号, 键名, 版本key)]
# ⚠️ 写点可能**跨行**（`n3_branch_unwritten.rpy:78-79` 就是），⛔ 逐行匹配会漏
for rel, t in sorted(ALL.items()):
    for mm in re.finditer(
            r'persistent\.(l\d+_variants)\s*=\s*list\(set\(\s*'
            r'(?:getattr\(persistent,\s*"\1",\s*\[\]\)|\(persistent\.\1\s+or\s+\[\]\))'
            r'\s*\+\s*\[([^\]]*)\]',
            t, re.S):
        kk = re.findall(r'"([a-z0-9_]+)"', mm.group(2))
        if not kk:
            continue
        _ln = t[:mm.start()].count("\n") + 1
        _w.setdefault(mm.group(1), set()).update(kk)
        for k in kk:
            _sites.append((rel, _ln, mm.group(1), k))

_tbl_m = re.search(r"ENDING_BRANCH_MARK_TEXT = \{(.*?)^    \}", EP, re.S | re.M)
_tbl = dict(re.findall(r'"([a-z0-9_]+)":\s*"([^"]*)"', _tbl_m.group(1))) if _tbl_m else {}
_w3 = _w.get("l3_variants", set())
_w4 = _w.get("l4_variants", set())
ck("②源码写点齐（l3＋l4 各自有写点）", bool(_w3) and bool(_w4),
   "l3=%s l4=%s" % (sorted(_w3), sorted(_w4)))
ck("②登记表有键", bool(_tbl), str(sorted(_tbl)))
ck("②⭐双向相等：写侧键集 ↔ 登记表键集",
   sorted(_tbl) == sorted(_w3 | _w4),
   "表 %s / 写侧 %s" % (sorted(_tbl), sorted(_w3 | _w4)))
ck("②每个登记键都真有写点（⛔ 无幽灵登记）", sorted(_tbl) == sorted(set(_tbl) & (_w3 | _w4)),
   str(sorted(set(_tbl) - (_w3 | _w4))))
ck("①键名与写点一致（ENDING_BRANCH_KEYS ≙ 源码变量名）",
   sorted(_keys_map.values()) == sorted(_w),
   "声明 %s / 源码 %s" % (sorted(_keys_map.values()), sorted(_w)))

# ── ③ 读取侧纯只读 ──
ck("③ending_profile ⛔ 不写两键",
   not re.search(r"persistent\.(l3_variants|l4_variants)\s*=", _epc))
_bm = block(_epc, r"def ending_branch_marks\(") or ""
_bmc = code_only(_bm)
ck("③ending_branch_marks ⛔ 无 persistent 赋值",
   not re.search(r"persistent\.[A-Za-z_]+\s*=(?!=)", _bmc))
ck("③ending_branch_marks ⛔ 无 renpy. 副作用调用", "renpy." not in _bmc)
ck("③ending_branch_marks ⛔ 不新增键（只 getattr）", "getattr(persistent, _key, None)" in _bmc,
   _bmc[:120])
ck("③两键读取走 getattr（⛔ 不硬索引 ⇒ 老存档零崩溃）",
   'getattr(persistent, _key, None)' in _bmc)

# ── ④ 未登记键静默回退 ＋ 声明序 ──
ck("④未登记键回退空串（零吸引）", 'ENDING_BRANCH_MARK_TEXT.get(key, "")' in _epc)
_bm_nodoc = re.sub(r'"""[\s\S]*?"""', "", _bmc)   # ⛔ 剥 docstring（其上写明「⛔ 不受 list(set) 乱序影响」）
ck("④声明序遍历（⛔ 不用 list(set()) 渲染）",
   "for _k in ENDING_BRANCH_MARK_TEXT:" in _epc and "list(set(" not in _bm_nodoc)

# ── ⑤ 文案守宪法（只查文案值）──
_line = "\n".join(_tbl.values())
_mech = re.findall(r"(层|结局|存档|回档|未解锁|分支|路线|flag|解锁|真相|凶手)", _line)
ck("⑤文案⛔ 无层号", not re.search(r"[Ee]\d|第\s*\d+\s*层", _line), _line)
ck("⑤文案⛔ 无机制词", not _mech, str(_mech[:4]))
ck("⑤文案⛔ 无计数（零分母）",
   not re.search(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种|x\s*/\s*N", _line), _line)
ck("⑤⛔ 无「未解锁」类占位（未走过⇒不出现）", "未解锁" not in _line and "????" not in _line)

# ── ⑥ 消费侧可达（⛔ 不是字符串在场）──
_rev = block(GAL, r"screen ending_review\(") or ""
ck("⑥回看中心屏体内调 ending_branch_marks", "ending_branch_marks(_lv)" in _rev)
ck("⑥回看中心结果**被渲染**（text _brow）",
   "text _brow" in _rev and '"·　{}".format(' in _rev)
ck("⑥回看中心屏体内 ⛔ 不写 persistent",
   not re.search(r"persistent\.[A-Za-z_]+\s*=(?!=)", code_only(_rev)))
_memfn = block(MEM, r"def _mem_collect\(") or ""
ck("⑥陈列馆 _mem_collect 内调 ending_branch_marks", "ending_branch_marks(_l)" in _memfn)
ck("⑥陈列馆结果落进条目（detail=_marks）", "detail=_marks" in _memfn)
ck("⑥消费点数 ≥2（回看中心＋陈列馆）",
   sum(1 for t in (GAL, MEM) if "ending_branch_marks(" in t) >= 2)

# ── ⑦【绕远的路】区 ──
ck("⑦陈列馆读 e_rejoin_traces（只读）",
   re.search(r'getattr\(persistent,\s*"e_rejoin_traces"', _memfn))
ck("⑦陈列馆 ⛔ 不写 e_rejoin_traces",
   not re.search(r"persistent\.e_rejoin_traces\s*=", MEM))
ck("⑦陈列馆有 rejoin 区", '"rejoin"' in MEM)
ck("⑦陈列馆有【绕远的路】页签",
   re.search(r'textbutton\s*"绕远的路"', MEM) and 'SetScreenVariable("mem_section", "rejoin")' in MEM)
_wn_m = re.search(r"_rejoin_names = \{(.*?)\n        \}", MEM, re.S)
_wn = set(re.findall(r'"([a-z0-9_]+)":\s*\(', _wn_m.group(1))) if _wn_m else set()
_wr = set()
for _rel, _t in ALL.items():
    _wr |= set(re.findall(r'register_rejoin_trace\(\s*"([a-z0-9_]+)"', code_only(_t)))
ck("⑦足迹 id 有写点", bool(_wr), str(sorted(_wr)))
ck("⑦⭐双向相等：足迹写点 id 集 ↔ 陈列馆登记名键集",
   sorted(_wn) == sorted(_wr), "屏 %s / 写点 %s" % (sorted(_wn), sorted(_wr)))
ck("⑦足迹文案⛔ 无计数/层号",
   not re.search(r"[Ee]\d|\d+\s*[／/]\s*\d+", "".join(re.findall(r'"([^"]*)"', _wn_m.group(1))) if _wn_m else "x"))

# ── ⑧ 立场史 speaker 映射无缺口（本批顺带修的活体违规）──
_whos = [set(re.findall(r'"([a-z0-9_]+)":', b))
         for b in re.findall(r"_who = \{(.*?)\}", PB, re.S)]
_whos = [w for w in _whos if w]
_speakers = set()
for _rel, _t in ALL.items():
    _speakers |= set(re.findall(r'pb_record_stance\([^,]+,\s*"([a-z0-9_]+)"', code_only(_t)))
_quiz = re.search(r"_quiz_speaker = \{(.*?)\}", PB, re.S)
_quiz_v = set(re.findall(r'"(?:L\d)":\s*"([a-z0-9_]+)"', _quiz.group(1))) if _quiz else set()
ck("⑧两张 _who 映射都在场", len(_whos) >= 2, str(len(_whos)))
ck("⑧两张 _who 映射键集一致", len({tuple(sorted(w)) for w in _whos}) == 1,
   str([sorted(w) for w in _whos]))
ck("⑧⭐speaker 字面量 ⊆ _who 键集（⛔ 不泄漏英文 id）",
   _speakers <= set().union(*_whos) if _whos else False,
   "缺 %s" % sorted(_speakers - (set().union(*_whos) if _whos else set())))
ck("⑧_quiz_speaker 取值 ⊆ _who 键集",
   _quiz_v <= set().union(*_whos) if _whos else False, str(sorted(_quiz_v)))

# ── ⑨ 既有 L4 读档屏标记未被破坏 ──
_scr = ALL.get("screens.rpy", "")
ck("⑨读档屏仍读 l4_variants",
   'getattr(persistent, "l4_variants", [])' in _scr
   or "persistent.l4_variants or []" in _scr)
ck("⑨读档屏三枚标记仍在", all(x in _scr for x in ('"truth"', '"unresolved"', '"killed"')))

# ── ⑩ 兜底初始化 ──
# `e_rejoin_traces` 直接 `getattr(...)` 之外还有显式兜底；`l3_variants`/`l4_variants`
# 走 getattr 默认值（③ 已断言）⇒ ⛔ 不要求它们有显式兜底。
ck("⑩variables.rpy 有 e_rejoin_traces 兜底",
   re.search(r"persistent\.e_rejoin_traces is None[^\n]*persistent\.e_rejoin_traces = \[\]", VAR),
   "见 data/variables.rpy")
ck("⑩兜底注释登记了两函数入口", "register_rejoin_trace()" in VAR)

# ── ⑪ 本器自证（⛔ 防「空 == 空」恒真）──
ck("⑪自证：l3 写点键数 ≥2", len(_w3) >= 2, str(sorted(_w3)))
ck("⑪自证：l4 写点键数 ≥3", len(_w4) >= 3, str(sorted(_w4)))
ck("⑪自证：登记表键数 ≥6", len(_tbl) >= 6, str(len(_tbl)))
ck("⑪自证：足迹写点 id 数 ≥3", len(_wr) >= 3, str(sorted(_wr)))
ck("⑪自证：speaker 字面量数 ≥4", len(_speakers) >= 4, str(sorted(_speakers)))

# ── ⑫ 两个已有的 persistent 键。主动停下单列，不能误作指认。──
_expected_sites = [
    ("script/n3_branch_unwritten.rpy", "l3_variants", "unwritten"),
    ("script/n3_vote.rpy", "l3_variants", "nobody"),
    ("systems/maid_watch.rpy", "l4_variants", "maid_watched"),
] + [("script/d8_l4_reveal.rpy", "l4_variants", key)
     for key in ("truth", "unspoken", "unresolved", "killed")]
ck("⑫每个结案版本均在对应文件中写入一次",
   sorted((rel, field, key) for rel, _, field, key in _sites) == sorted(_expected_sites),
   "实际 %d：%s" % (len(_sites), _sites))
ck("⑫写入点全在既定 4 文件",
   sorted({s[0] for s in _sites}) == sorted([
       "script/d8_l4_reveal.rpy", "script/n3_branch_unwritten.rpy",
       "script/n3_vote.rpy", "systems/maid_watch.rpy"]),
   str(sorted({s[0] for s in _sites})))

_ok = sum(1 for _, o, _ in C if o)   # ⚠️ 2026-10-11：首版漏写 `if o` ⇒ 计数恒等于总项数 ⇒ **恒绿**
                                     #   （被 `ctrl_ending_variant_marks.py` 阳性对照当场抓出）
print("=" * 88)
print("分支结案版本 · 写入侧 ↔ 读取侧一致性（判据 35dw）")
print("=" * 88)
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("写点: %s" % ["%s:%d %s+%s" % s for s in _sites])
print("登记: %s" % sorted(_tbl))
print("汇总: PASS=%d FAIL=%d（核 %d 项）" % (_ok, len(C) - _ok, len(C)))
sys.exit(0 if _ok == len(C) else 1)
