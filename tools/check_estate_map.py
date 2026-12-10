#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_estate_map.py —— 苍鸦城馆内地图数据表（`data/estate_map.rpy`）专属筛查器

⭐ 来历（2026-10-23 · 主人裁定）：主人问「鸦 DLC 的探索玩法能不能进《有翼之暗》主体」
   ⇒ 结论＝能（DLC 四件套已在 `docs/02_系统设计/鸦DLC_野户村篇_探索玩法设计方案_20261012.md`
   跑通：1,311 行／8 文件／门禁 58 项全绿、对照 7/7）。主人批 **B → A**：
   先在扩展区试点（鸦舍塔／温室／蔷薇园），验证后铺到 d1–d7 主窗。
   本批只落**数据层**（⛔ 未接线、⛔ 不投放），并复制鸦 DLC 门禁的 **②组（地点图）**
   作为本表的守护——判据 35ly：数据层先落、玩家面未接线时 status ＝「⛔不投放」。

🔴 本器的断言（六组）：
    ① 结构：`ESTATE_PLACES`／`ESTATE_EDGES`／`ESTATE_START` 在场 ＋ 规模下限
    ② 地点图（复制鸦 DLC ②组，判据同源）：键集 ↔ 边引用**双向相等**
       ＋ ⛔ 无孤岛 ＋ ⛔ 无自环 ＋ `ESTATE_START` BFS 可达**全部**地点
    ③ 与既有卡片窗对账（本表独有的漂移闸）：`INVESTIGATION_MAP` 的地点 id
       （`agency`＝京都回看·⛔ 不在馆内，豁免）**必须全部进了本表**；
       本表多出的键只作 NOTE 提示（扩展区允许先行，⛔ 不当 FAIL）
    ④ 坐标与层：x/y ∈ [0,1] ＋ 两两点距 ≥ 0.05（⛔ 不许挤成一坨）＋ floor 非空
    ⑤ 玩家面四不（C4／C3 零分母）：desc ⛔ 无事件定性词（尸／死／案发／现场…）
       ＋ ⛔ 无计数（x/N 形态）＋ ⛔ 无开发者术语（overlay／screen／flag…）
    ⑥ 接线状况（只报数、不影响 rc）：统计全库对本表三个常量的引用
    ⑦ 接线四件套（B 方案试点已接线后新增）：屏／移动核心／主循环 label／入口 menu
       ＋ 三处园囿 label 的回汇分流 ＋ **动态派发目标逐个枚举核 label 在场**
       ＋ 试点子图 BFS ＋ **相邻性反例**（⛔ 防「任意两点可走」退化成选单）

⚠️ 注释剥离是硬要求（判据 35ch／35dh）：本表头注里**逐字写着**禁用词（「死亡现场／
   案发地／可去／该查」就是要让人看见）⇒ 所有代码断言一律跑 `code_only()`。

🔴 射程自检（判据 35ny：rc=0 ≠ 射程里还有东西）：数据表可读／地点 ≥10／边 ≥8／
   START 可解析／`INVESTIGATION_MAP` 可读 —— 任一不满足 ⇒ **rc=2 判红**（⛔ 不静默绿）。

🔴 登记口径：本器当前登记为 **screen（筛查器）**。2026-10-23 第二批起本表**已接线**
   （B 方案试点：园囿一区 4 点＝可玩的最小闭环）⇒ ⑦ 组开始生效；
   仍**不升 gate** 的原因只剩一条：**缺 `tools/ctrl_estate_map.py` 对照件**
   （判据 35pe：约定 `check_x.py` → `ctrl_x.py`；元门禁 `check_gate_controls.py` 会查）。

用法：python tools/check_estate_map.py
退出码：0=通过 / 1=有 FAIL / 2=射程自检失败
"""
import io
import math
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
DATA_REL = "data/estate_map.rpy"
MAP_REL = "data/investigation_map.rpy"

NOTES = []
C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


def note(t):
    NOTES.append(t)


def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


_DOC_RE = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'')


def code_only(t):
    """丢注释与 Python 文档串 —— 判据文字大量存在于两者里（35ch／35dh）。"""
    t = _DOC_RE.sub("", t)
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


_src = rd(DATA_REL)
_cp = code_only(_src)
_map_src = rd(MAP_REL)


def _slice_after(src, pat):
    """取 `pat` 之后到括号配平为止的 body（⛔ 不用正则贪婪，判据 35lq）。"""
    m = re.search(pat, src)
    if not m:
        return ""
    i = m.end() - 1
    open_ch = src[i]
    close_ch = "}" if open_ch == "{" else "]"
    depth, j = 0, i
    while j < len(src):
        if src[j] == open_ch:
            depth += 1
        elif src[j] == close_ch:
            depth -= 1
            if depth == 0:
                break
        j += 1
    return src[i:j]


# ── 判据 29ey（2026-10-26 · 存在性判据普查的收尾）：「X 定义在场」→「条目内容对不对」──
#   🔴 旧判据群（本器 23 处「…在场」）验的是**文本在场**：`"ESTATE_PLACES = {" in src`。
#      它拦不住四类真故障（本轮逐条写过对照）：
#        ① 条目缩进改一格 ⇒ 主解析器（`)` 写死 `^\s{8}"(\w+)":\s*\{`）**静默丢条**，
#           而其余 139 条断言对着「剩下的条目」照样全绿；
#        ② 条目键名写成 `[\w-]` 之外（带 `-`／中文）⇒ 同上静默丢；
#        ③ 边表写成非 2 元组 ⇒ 解析出 0 条边，但「定义在场」仍绿；
#        ④ `def X(` 在场但被改成空壳／**全库零调用点**（死代码）⇒ 仍绿
#           （35lk 零读者死状态同族）。
#   ⇒ 三个公共件：`_def_keys`／`_def_entry_count`（**与主解析器不同的取法**做交叉验证）、
#      `_fn_ok`（签名＋体非空＋有调用点）。⛔ 它们不替代任何既有断言，只补「内容」面。


def _def_keys(src, name, open_ch="{"):
    r"""枚举 `name = {` 的**定义块键**（缩进无关：以该表最深见的缩进为准）。

    🔴 与主解析器的差别（这正是判据的价值）：主解析器写死 `^\s{8}"(\w+)":\s*\{`；
    本函数只取**相对缩进**（`min(indent)` 那一层）＋ 允许 `[\w-]` 键。
    ⇒ 条目若被缩进搬家／键名换形态，主解析器丢条而这里不丢 ⇒ 两边一比对即露馅。
    """
    body = _slice_after(src, r"%s = \%s" % (re.escape(name), open_ch))
    if not body:
        return []
    hits = [(len(m.group(1)), m.group(2))
            for m in re.finditer(r'^(\s*)"([\w-]+)"\s*:\s*(?:\{|dict\()', body, re.M)]
    if not hits:
        return []
    base = min(h[0] for h in hits)
    return [k for ind, k in hits if ind == base]


def _def_entry_count(src, name, open_ch="["):
    r"""枚举 `name = [` 里的**条目块**数（相对缩进；`{`／`(` 起头都算一条）。

    ⚠️ 与主解析器的差别：主解析器只认 `("a", "b")` 这种 2 元组正则；
    3 元组／裸串条目会被它**跳过**（不报错）⇒ 这里数「起头符」即可发现。
    """
    body = _slice_after(src, r"%s = \%s" % (re.escape(name), open_ch))
    if not body:
        return 0
    hits = [(len(m.group(1)), m.group(2))
            for m in re.finditer(r'^(\s*)(\{|\()', body, re.M)]
    if not hits:
        return 0
    base = min(h[0] for h in hits)
    return sum(1 for ind, _ in hits if ind == base)


def _func_body(src, name):
    """取 `def name(...):` 到下一个 `    def ` 之间的体（缩进敏感，⛔ 不用贪婪）。

    ⚠️ 2026-10-23 修：原式要求**后面必须还有 `    def `**——若目标函数是文件里**最后一个**
    （如 `estate_cast_speaker`）⇒ 取不到体 ⇒ 依赖它的断言**假红**（`映射键=[]`）。
    ⇒ 加 `|\\Z` 容忍文件尾（对既有检查无影响：非末函数仍在下一个 `    def ` 处截断）。
    """
    m = re.search(r"    def %s\([^)]*\):(.*?)(?=\n    def |\Z)" % re.escape(name), src, re.S)
    return m.group(1) if m else ""


# 全库 .rpy 原文（**一次** walk，⑦/⑨ 组的 label 扫描与「调用点」判据共用；
# ⚠️ 判据 35mk：⛔ 为每条断言各 walk 一遍）
_ALL_RAW = {}
for _dp, _dn, _fs in os.walk(G):
    for _f in _fs:
        if not _f.endswith(".rpy"):
            continue
        _p = os.path.join(_dp, _f)
        try:
            _ALL_RAW[os.path.relpath(_p, G).replace(os.sep, "/")] = \
                io.open(_p, encoding="utf-8", errors="replace").read()
        except Exception:
            pass
_CODE_CACHE = {}


def _code_of(rel):
    if rel not in _CODE_CACHE:
        _CODE_CACHE[rel] = code_only(_ALL_RAW[rel])
    return _CODE_CACHE[rel]


def _call_sites(name):
    """数全库对该函数的调用点与 def 出现次数（只 `code_only` 提到过它的文件）。

    ⚠️ 判据 35mk：⛔ 为每条断言把全库 1000+ 文件都 `code_only` 一遍（实测那样做
    本器 0.27s → 1.26s，4.6×）。函数名只出现在少数几个文件里 ⇒ 先按原文子串预筛。

    🔴 2026-10-26 补**动态派发支路**（判据 29ey·补）：只数 `name(` 会把
    「函数名被存进变量再由 `jump/call expression <变量>` 调用」判成死代码 ⇒ **假红**。
    同族形态（本仓真实存在）：
        `$ _lbl = estate_scene_label(pid)` 后 `jump expression _lbl`；
        `$ _fn = "estate_x"` 后 `_fn(...)`；
        `call expression _alab`（鸦 DLC 热点派发）。
    ⇒ 函数名以**精确字符串字面量** `"name"` 出现在代码面也算一处「可达引用」。
    ⚠️ 为什么用「精确引号 + code_only」而不是宽松匹配：`"estate_move_to failed"`
      这类消息串不该算；注释/文档串里的提及也⛔ 不该算（35ch），两处都靠这条正则挡住。
    ⚠️ 假阴性代价：某个函数名恰好只作为日志串存在时会被误当成「有调用点」——
      属**放宽**不属放宽判据语义（本判据只防「死代码」，防不住「注释里写着但其实没人调」）。
    """
    n_call, n_def = 0, 0
    for _rel, _txt in _ALL_RAW.items():
        if name not in _txt:
            continue
        _c = _code_of(_rel)
        n_call += len(re.findall(r"\b%s\(" % re.escape(name), _c))
        n_def += len(re.findall(r"def\s+%s\(" % re.escape(name), _c))
        n_call += len(re.findall(r'"%s"' % re.escape(name), _c))
    return n_call - n_def


def _fn_ok(src, name):
    """「函数在场」升级版：`def name(` 在场 ＋ 函数体非空 ＋ 全库 ≥1 处调用点。

    🔴 判据 29ey：旧的 `("def %s(" % name) in src` 只验「这行字在」。三种失灵它看不见：
      ① 函数被改成空壳（`def x(): pass`）——签名在，功能没了；
      ② 定义在但**全库零调用点**（死代码）——玩家永远走不到（35lk 同族）；
      ③ 只留一句注释/文档串提到它——已被 `code_only` 挡（本器 35ch 纪律）。

    ⚠️ 「体非空」的口径：`pass` 之外**至少 1 行有效语句**。⛔ 别要求 ≥2 行——实测
    `estate_time_label`／`estate_time_out`／`estate_cast_talk_entry` 本就是一行
    `return …`（2026-10-26 首跑误报 3 条，已按实测收窄）。
    """
    if ("def %s(" % name) not in src:
        return False, "无 def 签名"
    _body = _func_body(code_only(src), name)
    _stmts = [_l.strip() for _l in _body.split("\n") if _l.strip()]
    if not _stmts or all(_s == "pass" for _s in _stmts):
        return False, "函数体为空壳（无有效语句或只有 pass）"
    if _call_sites(name) < 1:
        return False, "全库零调用点（死代码）"
    return True, ""


# 接线四件套的目标文件（⑦/⑧/⑨/⑩/⑫/⑬ 组共用；④ 组的「层键同源」也要用屏 ⇒ 提前在此定义）
SCREEN_REL = "screens/estate_map_screen.rpy"
SYS_REL = "systems/estate_explore.rpy"
HUB_REL = "script/estate_map_hub.rpy"
ENTRY_REL = "script/d1_arrival.rpy"
EXTRA = {rel: rd(rel) for rel in (SCREEN_REL, SYS_REL, HUB_REL, ENTRY_REL)}

# ── ⓪ 射程自检（判据 35ny）──
SCOPE_OK = True
if not _src:
    print("[FAIL] 射程自检：数据表不可读 —— %s" % DATA_REL)
    SCOPE_OK = False
if not _map_src:
    print("[FAIL] 射程自检：卡片窗数据表不可读 —— %s" % MAP_REL)
    SCOPE_OK = False

_places = {}
_order = []
if _src:
    _body = _slice_after(_cp, r"ESTATE_PLACES = \{")
    _marks = [(m.start(), m.group(1))
              for m in re.finditer(r'^\s{8}"(\w+)":\s*\{', _body, re.M)]
    for _i, (_pos, _key) in enumerate(_marks):
        _end = _marks[_i + 1][0] if _i + 1 < len(_marks) else len(_body)
        _seg = _body[_pos:_end]
        _d = {}
        for _f in ("name", "zone", "floor", "desc"):
            _m = re.search(r'"%s":\s*"([^"]*)"' % _f, _seg)
            _d[_f] = _m.group(1) if _m else ""
        for _f in ("x", "y"):
            _m = re.search(r'"%s":\s*([0-9.]+)' % _f, _seg)
            _d[_f] = float(_m.group(1)) if _m else None
        _places[_key] = _d
        _order.append(_key)

_edges_body = _slice_after(_cp, r"ESTATE_EDGES = \[")
_edges = re.findall(r'\(\s*"(\w+)"\s*,\s*"(\w+)"\s*\)', _edges_body)
# ⚠️ 允许 `define ` 前缀（本表用 `define` 声明，鸦 DLC 的 `NOHU_START` 是裸名赋值）
_m_start = re.search(r'^\s*(?:define\s+)?ESTATE_START = "(\w+)"', _cp, re.M)
_start = _m_start.group(1) if _m_start else ""

if _src:
    if len(_places) < 10:
        print("[FAIL] 射程自检：地点数 %d < 10（解析可能没吃全）" % len(_places))
        SCOPE_OK = False
    if len(_edges) < 8:
        print("[FAIL] 射程自检：边数 %d < 8（解析可能没吃全）" % len(_edges))
        SCOPE_OK = False
    if not _start:
        print("[FAIL] 射程自检：ESTATE_START 未解析到")
        SCOPE_OK = False

if not SCOPE_OK:
    print("汇总: 射程自检失败（rc=2，判据 35ny：⛔ 不静默放行）")
    sys.exit(2)

_pk = sorted(_places)
_e_refs = sorted({x for e in _edges for x in e})

# ── ① 结构（🔴 2026-10-26 判据 29ey：从「定义在场」升级为「条目内容对不对」）──
#   旧判据 `"ESTATE_PLACES = {" in _src` 只验「这行字在」，四类真故障全绿：
#     ① 某条目缩进改一格 ⇒ 主解析器（写死 `^\s{8}`）静默丢条；
#     ② 键名换成 `[\w-]` 之外形态 ⇒ 同上；
#     ③ 边表写成非 2 元组 ⇒ 解析 0 条边而「定义在场」仍绿；
#     ④ 同一对地点重复登记 ⇒ 看不出（两处改法会不一致）。
#   ⇒ 换成「定义块数 ↔ 解析条数」**双路交叉验证**（两路取法不同，见 `_def_keys` 注释）。
_pk_def = _def_keys(_cp, "ESTATE_PLACES")
# 🔴 独立取法①：数**表内 `"name":` 字段**（每种地点必有一个）——与缩进/键名完全无关，
#   所以「主解析器静默丢条」在这里必然露馅（丢了 1 条 ⇒ 解析 13 ≠ 字段 14）。
_n_def_name = len(re.findall(r'"name"\s*:', _slice_after(_cp, r"ESTATE_PLACES = \{")))
ck("①ESTATE_PLACES 解析条数 == 表内 name 字段数（⛔ 缩进变形被静默丢条）",
   len(_places) == _n_def_name and _n_def_name >= 10,
   "解析=%d 表内 name 字段=%d" % (len(_places), _n_def_name))
# 🔴 独立取法②：键**形态**也要一致（主解析器只认 `\w+`，带 `-`/中文的键它会整条丢掉且不报错）。
ck("①ESTATE_PLACES 定义块键集 == 解析键集（键名形态变形 ⛔ 静默丢条）",
   bool(_pk_def) and set(_pk_def) == set(_pk),
   "定义块=%d 解析=%d 差=%s" % (len(_pk_def), len(_pk),
                              sorted(set(_pk_def) ^ set(_pk))))
_n_edge_def = _def_entry_count(_cp, "ESTATE_EDGES")
_eb = _slice_after(_cp, r"ESTATE_EDGES = \[")
_odd_edge_line = [_l.strip() for _l in _eb.split("\n")
                  if '"' in _l
                  and not re.match(r'^\("[^"]*",\s*"[^"]*"\)$', _l.strip().rstrip(","))]
ck("①ESTATE_EDGES 每条数据行都是 2 元组（⛔ 非 2 元组形态会被主解析器静默跳过）",
   not _odd_edge_line, "非 2 元组行=%s" % (_odd_edge_line[:3]))
ck("①ESTATE_EDGES 定义条目 ↔ 解析条数一致（每条须是 2 元组）",
   _n_edge_def == len(_edges) and _n_edge_def >= 8,
   "定义条目=%d 解析=%d" % (_n_edge_def, len(_edges)))
_dup_edge = sorted(e for e in {tuple(sorted(x)) for x in _edges}
                   if [tuple(sorted(y)) for y in _edges].count(e) > 1)
ck("①⛔ 边表无重复登记（同一对地点登两回＝冗余数据，改一处走法就不一致）",
   not _dup_edge, str(_dup_edge))
ck("①ESTATE_START 定义在场", bool(_m_start), _start)
ck("①地点数 ≥ 10", len(_pk) >= 10, "n=%d" % len(_pk))
ck("①边数 ≥ 8", len(_edges) >= 8, "n=%d" % len(_edges))

# ── ② 地点图（复制鸦 DLC ②组 · 判据同源）──
_orphan = [k for k in _pk if k not in _e_refs]
ck("②⛔ 无孤岛地点（每个键至少出现在一条边里）", not _orphan, str(_orphan))
_bad_ref = [r for r in _e_refs if r not in _pk]
ck("②⛔ 边的引用都能在 ESTATE_PLACES 里找到", not _bad_ref, str(_bad_ref))
_self = [e for e in _edges if e[0] == e[1]]
ck("②⛔ 无自环边", not _self, str(_self))
_adj = {}
for _a, _b in _edges:
    _adj.setdefault(_a, set()).add(_b)
    _adj.setdefault(_b, set()).add(_a)
_seen, _stack = {_start}, [_start]
while _stack:
    _cur = _stack.pop()
    for _nx in _adj.get(_cur, ()):
        if _nx not in _seen:
            _seen.add(_nx)
            _stack.append(_nx)
_unreach = sorted(set(_pk) - _seen)
ck("②ESTATE_START（%s）BFS 可达全部地点" % _start, not _unreach,
   "不可达=%s 可达 %d/%d" % (_unreach, len(_seen), len(_pk)))
ck("②ESTATE_START 自身是合法地点", _start in _pk, _start)
_leaf = sorted(k for k in _pk if len(_adj.get(k, ())) == 1)
note("②单出口地点（叶子）%d 个：%s —— 走错就进不去，属设计意图则无需处理"
     % (len(_leaf), _leaf))

# ── ③ 与既有卡片窗对账（本表独有的漂移闸）──
# ⚠️ 射程＝只认 `INVESTIGATION_MAP = {` 段：同文件里还有 `INVESTIGATION_MAP_COMMON = [`
#    （通用选项「翻开手帐／结束搜查」，也带 `"id":` 字段）——全文件 findall 会把
#    notebook／leave 两个**非地点**读进来 ⇒ 假红（首次实跑真踩，判据 35ny 的射程面）。
_map_body = _slice_after(_map_src, r"INVESTIGATION_MAP = \{")
_map_ids = sorted(set(re.findall(r'"id":\s*"(\w+)"', _map_body)))
_need = [i for i in _map_ids if i != "agency"]
_missing = [i for i in _need if i not in _pk]
ck("③卡片窗地点全部进了地图（agency＝京都回看·⛔ 不在馆内，显式豁免）",
   not _missing, "漏=%s 卡片窗共 %d 个 id" % (_missing, len(_map_ids)))
_extra = [k for k in _pk if k not in _map_ids]
if _extra:
    note("③地图里有 %d 个卡片窗没有的地点（扩展区先行，⛔ 不当 FAIL）：%s"
         % (len(_extra), _extra))
ck("③agency ⛔ 不在馆内地图里（京都事务所·回看段，非可走地点）", "agency" not in _pk)

# ── ④ 坐标与层 ──
_bad_xy = [k for k, d in _places.items()
           if d["x"] is None or d["y"] is None
           or not (0.0 <= d["x"] <= 1.0 and 0.0 <= d["y"] <= 1.0)]
ck("④⛔ 每个地点都有合法 x/y（∈ [0,1]）", not _bad_xy, str(_bad_xy))
_close = []
for _i, _a in enumerate(_pk):
    for _b in _pk[_i + 1:]:
        _dx = _places[_a]["x"] - _places[_b]["x"]
        _dy = _places[_a]["y"] - _places[_b]["y"]
        if math.hypot(_dx, _dy) < 0.05:
            _close.append((_a, _b, round(math.hypot(_dx, _dy), 3)))
ck("④⛔ 无两个地点挤在一起（点距 ≥ 0.05）", not _close, str(_close))
_no_floor = [k for k, d in _places.items() if not d["floor"]]
ck("④⛔ 每个地点都有 floor", not _no_floor, str(_no_floor))
note("④层集合：%s" % sorted({d["floor"] for d in _places.values()}))
_no_name = [k for k, d in _places.items() if not d["name"] or not d["desc"]]
ck("④⛔ 每个地点都有 name 与 desc", not _no_name, str(_no_name))
# 🔴 2026-10-26（判据 29ey）：`zone` 一直**被解析、却从未被断言** —— 字段缺失/写错零信号。
#   zone 是玩家面以外唯一用来分区的字段（画图/归档/文档都按它），空值＝信息缺口。
#   ⭐ 判据 29ey·补（弱判据瘦身）：原判据只判「非空」（bool(x)），属**只判有无**；
#   升级为**zone ↔ floor 相容**——分区决定楼层，写反了（地下地点标 2F）图与屏会各错一处。
#   ⚠️ 这张相容表是**设计约束**（施工图：主馆两层、地下 B1、园囿与湖在室外），⛔ 不是数据抄录；
#     新增 zone 必须在这里显式登记（diff 可见），正是「⛔ 新增未知值不许静默通过」的本意。
_ZONE_FLOORS = {
    "主馆": {"1F", "2F"},
    "地下": {"B1"},
    "园囿": {"室外"},
    "湖": {"室外"},
}
_bad_zone = sorted("%s(zone=%s floor=%s)" % (k, d["zone"], d["floor"])
                   for k, d in _places.items()
                   if not d["zone"] or d["floor"] not in _ZONE_FLOORS.get(d["zone"], set()))
ck("④⛔ 每个地点的 zone 非空且与 floor 相容（分区决定楼层；未知 zone ⇒ 须显式登记）",
   bool(_places) and all(d["zone"] in _ZONE_FLOORS and d["floor"] in _ZONE_FLOORS[d["zone"]]
                         for d in _places.values()),
   "违规=%s（合法组合=%s）" % (_bad_zone, sorted(_ZONE_FLOORS)))
# 🔴 同批：`floor` 原只判「非空」。但 floor 是**跨文件同源键**——屏上
#   `$ _ly2 = int(_band.get("2F", 300)) - 12` 等四行按它取楼层带 y；写错（`1f`／`3F`）
#   ⇒ `_band.get()` 落到默认值 ⇒ 图标画在**错误楼层**，而 lint／旧门禁全绿。
#   ⇒ 判据＝每个 floor 必须是屏上**真取用**的层键（从屏代码里现取，⛔ 不在此手抄一份）。
_band_keys = sorted(set(re.findall(r'_band\.get\("([^"]+)"', code_only(EXTRA[SCREEN_REL]))))
_bad_floor = sorted(k for k, d in _places.items() if d["floor"] not in _band_keys)
ck("④⛔ 每个地点的 floor 都是屏上 estate_floor_bands() 真取用的层键（跨文件同源）",
   len(_band_keys) >= 4 and not _bad_floor,
   "屏上层键=%s 越界=%s" % (_band_keys, _bad_floor))
_dup_name = sorted({d["name"] for d in _places.values()
                    if [x["name"] for x in _places.values()].count(d["name"]) > 1})
ck("④⛔ 地点显示名不得重复（同名两点＝玩家分不清，多为复制粘贴残留）",
   not _dup_name, str(_dup_name))

# ── ⑤ 玩家面四不（C4 不出戏／C3 零分母／D1 事件定性）──
BAN = ["尸", "死", "案发", "行凶", "谋杀", "被害", "现场", "血迹", "该查", "可去",
       "未解锁", "已探索", "已调查", "剩余", "还剩", "线索", "调查点",
       "DLC", "扩展内容", "额外内容", "联动", "overlay", "screen", "flag", "热点"]
COUNT_RE = re.compile(r"\d+\s*/\s*\d+")
_ban_hit = []
for _k in _pk:
    _d = _places[_k]["desc"]
    for _w in BAN:
        if _w in _d:
            _ban_hit.append("%s.desc 含「%s」" % (_k, _w))
    if COUNT_RE.search(_d):
        _ban_hit.append("%s.desc 含计数形态（x/N）" % _k)
ck("⑤⛔ desc 无事件定性词／计数／开发者术语（已上屏的 4 点先守住）",
   not _ban_hit, "；".join(_ban_hit))

# ── ⑥ 接线状况（只报数，不影响 rc）──
_ref_hits = []
for _dirpath, _dirnames, _files in os.walk(G):
    for _f in _files:
        if not _f.endswith(".rpy"):
            continue
        _p = os.path.join(_dirpath, _f)
        _rel = os.path.relpath(_p, G).replace(os.sep, "/")
        if _rel == DATA_REL:
            continue
        try:
            _s = io.open(_p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        _n = sum(_s.count(c) for c in ("ESTATE_PLACES", "ESTATE_EDGES", "ESTATE_START"))
        if _n:
            _ref_hits.append((_rel, _n))
if _ref_hits:
    note("⑥已接线：%d 个文件引用本表 —— %s"
         % (len(_ref_hits), _ref_hits))
else:
    note("⑥⛔ 未接线：全库零引用（数据层草稿，对现有流程零影响）—— "
         "接线后本条应转为上条形态")

# ── ⑦ 接线（B 方案试点已接线：从「纯数据草稿」升为「可玩的最小闭环」）──
#   🔴 本组守的不是文案，而是**接线四件套齐全**（少一件就是半成品，判据 35na）：
#     屏 / 移动核心 / 主循环 label / 入口 menu ＋ 既有 label 的回汇分流。
#   ⚠️ 到点分派走 `jump expression`（动态跳转）⇒ 静态跳转扫描器看不穿
#      ⇒ 必须在这里**逐个枚举** `ESTATE_SCENE_LABELS` 的值、核目标 label 在全库存在
#      （同鸦 DLC 事件表动态派发的处置）。
# ⚠️ 2026-10-26：`SCREEN_REL`／`SYS_REL`／`HUB_REL`／`ENTRY_REL`／`EXTRA` 已上移到文件头
#    （判据 29ey）—— ④ 组的「floor ∈ 屏上层键」需要屏文本，而 ④ 组在本段之前。
ck("⑦地图屏定义在场（%s）" % SCREEN_REL,
   bool(re.search(r"^screen estate_map_screen\s*\(", EXTRA[SCREEN_REL], re.M)))
# 🔴 2026-10-23 对照件抓出的两个**本方缺陷**（⛔ 别只谢对照，要改门禁）：
#   ① 屏出口原写 `'Return("end")' in 全文` ⇒ 头注里那句「出口：Return("end")」把断言**喂饱**了
#      ⇒ 注入后仍假绿。正解＝先 `code_only()` 再判（判据 35ch／35dh 的反方向用法）。
#   ② 入口原写 `text.count("jump estate_map_hub") == 1` ⇒ 注入改名为
#      `jump estate_map_hub_x` 后，**子串仍被命中**（`_x` 含原前缀）⇒ 假绿。
#      正解＝行锚正则（判据 35gt① 同型：禁写键必须词边界／行锚）。
_scr_code = code_only(EXTRA[SCREEN_REL])
ck("⑦屏有出口 Return(\"end\")（check_modal_screen_return 只管出口存在性）",
   bool(re.search(r'Return\("end"\)', _scr_code)))
_entry_jumps = re.findall(r'^\s*jump estate_map_hub\s*$',
                          code_only(EXTRA[ENTRY_REL]), re.M)
for _fn in ("estate_enter_map", "estate_move_to", "estate_neighbors", "estate_scene_label"):
    _okf, _whyf = _fn_ok(EXTRA[SYS_REL], _fn)
    ck("⑦移动核心函数在场：%s()" % _fn, _okf,
       ("签名在但%s（判据 29ey：在场 ≠ 有内容／有人调）" % _whyf) if not _okf else "")
ck("⑦主循环 label 在场（estate_map_hub／estate_map_loop／estate_map_arrive）",
   all(("label %s:" % _l) in EXTRA[HUB_REL]
       for _l in ("estate_map_hub", "estate_map_loop", "estate_map_arrive")))
ck("⑦入口接线恰 1 次（`jump estate_map_hub`）",
   len(_entry_jumps) == 1,
   "n=%d" % len(_entry_jumps))
# （园囿三处分流的原「恰 3 处」计数断言已废：A 阶段分流扩到 6 个 label，
#   数总数太脆 ⇒ 改由 ⑨ 组**逐个 label 查体内分流**，比数总数强。）

# 动态派发目标：逐个枚举核「label 在全库存在」
_m_scene = re.search(r"ESTATE_SCENE_LABELS = \{(.*?)\n\}", EXTRA[SYS_REL], re.S)
_scene_targets = re.findall(r'"(\w+)":\s*"(\w+)"', _m_scene.group(1)) if _m_scene else []
_all_labels = set()
for _dp, _dn, _fs in os.walk(G):
    for _f in _fs:
        if _f.endswith(".rpy"):
            try:
                _s = io.open(os.path.join(_dp, _f), encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            _all_labels.update(re.findall(r"^label\s+([A-Za-z_]\w*)\s*:", _s, re.M))
_miss_lbl = ["%s→%s" % (_pid, _lbl) for _pid, _lbl in _scene_targets if _lbl not in _all_labels]
ck("⑦到点分派的目标 label 全库存在（动态派发·逐个枚举）",
   bool(_scene_targets) and not _miss_lbl,
   "目标=%d 缺=%s" % (len(_scene_targets), _miss_lbl))
_orphan_scene = [pid for pid, _ in _scene_targets if pid not in _places]
ck("⑨ESTATE_SCENE_LABELS 的键都是合法地点", not _orphan_scene, str(_orphan_scene))
# ⭐ 判据 29ey·补（弱判据瘦身）：原只判「目标 label 全库存在」（在场）。但**两个地点指向
#   同一个 label** 时也全绿——而玩家走进 B 点会演 A 点的段（现象层错位，且无任何报错）。
#   ⇒ 值唯一。
_dup_lbl = sorted({l for _, l in _scene_targets
                   if [x for _, x in _scene_targets].count(l) > 1})
ck("⑦⛔ ESTATE_SCENE_LABELS 的目标 label 不得两点共用（⛔ 走进 B 点演 A 点的段）",
   bool(_scene_targets) and len({_l for _, _l in _scene_targets}) == len(_scene_targets),
   "共用=%s" % (_dup_lbl,))

# 🔴 A 阶段（2026-10-23 主人「走 A 阶段把 d1–d7 全量铺开」）—— 试点已退役。
# ── ⑨ 同源可见性（35lz：A 写 B 读的双事实源必须有对账门禁）──
ck("⑨⛔ ESTATE_PILOT／estate_pilot 已退役（试点残留＝绕过 earliest_day 的暗门）",
   "ESTATE_PILOT" not in _cp and "estate_pilot" not in EXTRA[SYS_REL])
ck("⑨⛔ data/estate_map.rpy 不另存 earliest_day（唯一事实源＝卡片窗）",
   "earliest_day" not in _cp)
ck("⑨estate_card_days 读卡片窗 INVESTIGATION_MAP（同源取数口）",
   "def estate_card_days(" in EXTRA[SYS_REL]
   and "_tbl = INVESTIGATION_MAP" in EXTRA[SYS_REL])
_okf_vis, _whyf_vis = _fn_ok(EXTRA[SYS_REL], "estate_visible_places")
ck("⑨estate_visible_places 在场且函数体非空、全库有调用点", _okf_vis,
   ("签名在但%s（判据 29ey）" % _whyf_vis) if not _okf_vis else "")

_m_off = re.search(r"ESTATE_OFFCARD = \{(.*?)\n\}", _cp, re.S)
_off_raw = re.findall(r'"(\w+)":\s*\{([^}]*)\}', _m_off.group(1)) if _m_off else []
_off = {}
for _k, _bd in _off_raw:
    _g = re.search(r'"gate":\s*"(\w+)"', _bd)
    _dd = re.search(r'"day":\s*(\d+)', _bd)
    _w = re.search(r'"why":\s*"([^"]*)"', _bd)
    _off[_k] = {"gate": _g.group(1) if _g else "",
                "day": int(_dd.group(1)) if _dd else 0,
                "why": _w.group(1) if _w else ""}
ck("⑨ESTATE_OFFCARD 在场且非空（非卡片窗地点显式登记）", bool(_off), "n=%d" % len(_off))
ck("⑨OFFCARD 键都是合法地点（⛔ 幽灵键）",
   not [k for k in _off if k not in _places],
   str([k for k in _off if k not in _places]))
_bad_gate = [k for k, v in _off.items() if v["gate"] not in ("always", "week2", "day")]
ck("⑨OFFCARD gate 只许 always／week2／day（fail-closed：写错 ⇒ 永不出现）",
   not _bad_gate, str(_bad_gate))
_bad_why = [k for k, v in _off.items() if len(v["why"]) < 6]
ck("⑨OFFCARD 每条必须写 why（≥6 字，理由写在数据里 ⛔ 不靠记忆）",
   not _bad_why, str(_bad_why))
# ⭐ 判据 29ey·补（弱判据瘦身）：原条件只判「正数」（`day < 1`）＝只判有无；本体是 7 天
#   （`current_day` 1–7，由 dX label 硬切）⇒ `day: 9` 会让该地点**永不出现**（fail-closed 的
#   静默版：既不报错也不可达）。⇒ 值域收紧到 1..7，超界即红。
_bad_day_rng = [k for k, v in _off.items()
                if v["gate"] == "day" and not (1 <= v["day"] <= 7)]
ck("⑨OFFCARD gate=day 的 day ∈ 1–7（本体七天；超界＝永不出现且不报错）",
   bool(_off) and all(not (v["gate"] == "day") or 1 <= v["day"] <= 7 for v in _off.values()),
   "越界=%s" % ([(k, _off[k]["day"]) for k in _bad_day_rng],))
_nosrc = [k for k in _pk if k not in _map_ids and k not in _off]
ck("⑨⛔ 每个地点都有可见性来源（卡片窗 ∪ OFFCARD 全覆盖，fail-closed）",
   not _nosrc, "无来源=%s" % _nosrc)
# 🔴 2026-10-26（判据 29ey · 同源面）：上面的并集判据只保证「**有**来源」，
#   保证不了「**只有一个**来源」。同一地点既在卡片窗（`earliest_day`）又在 OFFCARD
#   （`gate`/`day`）＝两套可见性共存 ⇒ 谁生效取决于 `estate_visible_places()` 的合并
#   顺序，两处改一处就会静默分叉（判据 35lz 的双事实源）。
#   ⇒ 互斥：卡片窗地点 ⛔ 不得再登记 OFFCARD。
_off_in_card = sorted(k for k in _off if k in _map_ids)
ck("⑨⛔ 卡片窗与 OFFCARD 互斥（同一地点 ⛔ 两套可见性来源，35lz）",
   not _off_in_card,
   "两处都登记=%s（卡片窗 %d 个 id）" % (_off_in_card, len(_map_ids)))

# 全图连通自检（判据 35ny：试点期只查试点子图，A 阶段全图不许断）
_fseen, _fstack = {_start}, [_start]
while _fstack:
    _cur = _fstack.pop()
    for _nx in _adj.get(_cur, ()):
        if _nx not in _fseen:
            _fseen.add(_nx)
            _fstack.append(_nx)
_funreach = sorted(set(_pk) - _fseen)
ck("⑨全图 BFS 从起点可达全部地点（⛔ 全图不许断）", not _funreach,
   "不可达=%s 可达 %d/%d" % (_funreach, len(_fseen), len(_pk)))

# ⛔ 相邻性反例（防「任意两点可走」退化 —— 那就是选单不是探索）
#   ⚠️ 2026-10-23 记：本想用 Ren'Py `--warp` 探针实测行为，但新 label 的 warp 三次
#      都报 "Could not find a statement to warp to"（判据 14 的 warp 坑）
#      ⇒ 改为把**反例断言**固化在门禁里（比一次性探针更长寿）。
_edges_norm = {tuple(sorted(e)) for e in _edges}
ck("⑦⛔ `hall→greenhouse` 非相邻（须不可直接走）",
   tuple(sorted(("hall", "greenhouse"))) not in _edges_norm)
ck("⑦⛔ `hall→rose_pergola` 相邻（须可走）",
   tuple(sorted(("hall", "rose_pergola"))) in _edges_norm)
ck("⑦⛔ `estate_move_to` 对非相邻一律返回 False（代码形态：先判 can_move 再 return False）",
   "if not estate_can_move(pid):" in EXTRA[SYS_REL]
   and "return False" in EXTRA[SYS_REL])

# ── ⑧ 时段（日内容量 · 2026-10-23 主人「继续完成探索玩法」）──
#   语义：日＝叙事单位（外层，`current_day` 1–7 由 dX label 硬切）；时段＝日内容量（内层）。
#   ⇒ 主线事件 ⛔ 不占时段，7 天主线一字不改。
#   ⛔ 零分母（C3）：玩家面**只显示时段名**（早／昼／黄昏／夜），⛔ 无「还剩 N 格／已用 x/y」。
#   ⚠️ `ESTATE_TIME_ORDER` 定义在 **systems/estate_explore.rpy**（不是 data 表）——
#      首版拿 `_cp`（data 表的 code_only）去找 ⇒ 解析为空 ⇒ 假红（本轮真踩，判据 35ny 射程面）。
_sys_code = code_only(EXTRA[SYS_REL])
_tm = re.search(r"ESTATE_TIME_ORDER = \[(.*?)\]", _sys_code, re.S)
_tvals = re.findall(r'"([^"]*)"', _tm.group(1)) if _tm else []
ck("⑧ESTATE_TIME_ORDER 定义在场且 4 格（早/昼/黄昏/夜）",
   len(_tvals) == 4, str(_tvals))
for _fn in ("estate_advance_time", "estate_time_label", "estate_time_out"):
    _okf, _whyf = _fn_ok(EXTRA[SYS_REL], _fn)
    ck("⑧时段函数在场：%s()" % _fn, _okf,
       ("签名在但%s（判据 29ey）" % _whyf) if not _okf else "")


# ⚠️ 2026-10-26：`_func_body` 已上移到文件头（判据 29ey）——`_fn_ok` 与 ⑦ 组都要在
#    本行之前用它，原位置太靠后（⑦/⑧ 组先于它执行 ⇒ NameError）。
_move_body = _func_body(_sys_code, "estate_move_to")
ck("⑧⛔ 走一步消耗时段（`move_to` 体内调 `estate_advance_time`）",
   "estate_advance_time()" in _move_body)
ck("⑧⛔ 天黑后拒绝移动（`move_to` 体内判 `estate_time_out`）",
   "estate_time_out()" in _move_body)
ck("⑧进图重置时段（`enter_map` 体内 `estate_time = ESTATE_TIME_ORDER[0]`）",
   "estate_time = ESTATE_TIME_ORDER[0]" in _func_body(_sys_code, "estate_enter_map"))

_scr_code2 = code_only(EXTRA[SCREEN_REL])
ck("⑧屏显示时段名（用 `estate_time_label()`，⛔ 不用计数）",
   "estate_time_label()" in _scr_code2)
_TIME_BAN = ["还剩", "已用", "剩余", "第几段", "格", "段数"]
_t_hits = [w for w in _TIME_BAN if w in _scr_code2]
ck("⑧⛔ 屏内无时段计数／缺口表达（零分母 C3）", not _t_hits, str(_t_hits))

# ── ⑨ 接线白名单 ESTATE_WIRED（回汇分流 ⇒ 没收口的 label ⛔ 不得从地图进入）──
#   实测卡片窗 9 个 jump_label 收尾分三类：A 类 `jump search_hub`（可加分流直收）、
#   B 类 else 推进主线、C 类 fallthrough——后两类没收口就进图＝走完穿到别的段。
#   ⇒ 机械锁：只有 WIRED 里的地点能返回 scene label；且每个目标 label 体内
#     必须有 `if estate_from_map:` → `jump estate_map_loop` 分流（逐个查，⛔ 不数总数）。
_m_wired = re.search(r"ESTATE_WIRED = \[(.*?)\]", _cp, re.S)
_wired = re.findall(r'"(\w+)"', _m_wired.group(1)) if _m_wired else []
ck("⑨ESTATE_WIRED 非空且都是合法地点",
   bool(_wired) and not [w for w in _wired if w not in _places],
   str([w for w in _wired if w not in _places]))
# ⭐ 判据 29ey·补（弱判据瘦身）：WIRED 是**名单**，重复项＝名单与实况脱节的最短路径
#   （且会让 ⑨ 的逐项检查对同一点跑两遍，掩盖「少了一个」）。
_dup_wired = sorted({w for w in _wired if _wired.count(w) > 1})
ck("⑨⛔ ESTATE_WIRED 无重复项（名单重复＝逐项检查跑两遍，掩盖漏项）",
   bool(_wired) and len(set(_wired)) == len(_wired),
   "重复=%s" % (_dup_wired,))
_card_jl = dict(re.findall(r'\{[^{}]*"id":\s*"(\w+)"[^{}]*?"jump_label":\s*"(\w+)"',
                           _map_body))
_scene_map = dict(_scene_targets)
_wired_targets, _wt_miss = {}, []
for _w in _wired:
    _t = _card_jl.get(_w) or _scene_map.get(_w) or ""
    if _t:
        _wired_targets[_w] = _t
    else:
        _wt_miss.append(_w)
ck("⑨WIRED 每个地点都能解析出目标段（卡片 jump_label ∥ SCENE_LABELS）",
   not _wt_miss, str(_wt_miss))
_dup_src = [w for w in _wired if w in _card_jl and w in _scene_map]
ck("⑨⛔ WIRED 卡片地点不得同时登记在 ESTATE_SCENE_LABELS（同源 ⛔ 抄两份，35lz）",
   not _dup_src, str(_dup_src))
_label_bodies = {}
for _dp, _dn, _fs in os.walk(G):
    for _f in _fs:
        if not _f.endswith(".rpy"):
            continue
        try:
            _s = io.open(os.path.join(_dp, _f), encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        for _m in re.finditer(r"^label\s+([A-Za-z_]\w*)\s*:(.*?)(?=^label |\Z)",
                              _s, re.M | re.S):
            _label_bodies.setdefault(_m.group(1), _m.group(2))
_no_fan = []
for _w, _t in sorted(_wired_targets.items()):
    _bd = _label_bodies.get(_t, "")
    if "if estate_from_map:" not in _bd or "jump estate_map_loop" not in _bd:
        _no_fan.append(_t)
ck("⑨⛔ WIRED 目标段都带回汇分流（体内 if estate_from_map: → jump estate_map_loop）",
   not _no_fan, str(_no_fan))
# 分流必须前置：estate_from_map 判在 in_investigation_window() **之前**——
# 反序（或没插）＝从 search_hub（窗口 flag=True）进图时被窗口检查抢先
# `jump search_hub` ⇒ 丢地图上下文（B 类 2026-10-23 接法的关键不变量）。
_bad_order = []
for _w, _t in sorted(_wired_targets.items()):
    _bd = _label_bodies.get(_t, "")
    _i1 = _bd.find("if estate_from_map:")
    _i2 = _bd.find("in_investigation_window()")
    if _i2 != -1 and (_i1 == -1 or _i1 > _i2):
        _bad_order.append(_t)
ck("⑨⛔ 分流必须前置（estate_from_map 判在 in_investigation_window 之前）",
   not _bad_order, str(_bad_order))

_hisae_body = code_only(_label_bodies.get("search_hisae", ""))
_hisae_window_return = re.search(
    r"^    if in_investigation_window\(\):[ \t]*\n"
    r"        jump search_hub[ \t]*$",
    _hisae_body, re.M,
)
ck("⑨日纱自室的场景卡回到当天调查列表",
   bool(_hisae_window_return)
   and not re.search(r"^ +jump d6_investigation_departure[ \t]*$", _hisae_body, re.M))

# ── ⑩ 到点兜底与行为史（2026-10-23 补 · 判据 35lk／35lz）──
#   ① 兜底台词 ⛔ 写死地名：原为 `"（门厅。楼梯就在那边。）"`，走到走廊/礼拜堂也说「门厅」
#      （真机走一圈必现的地名错位）⇒ 必须读当前地点的 desc/name，且交集校验保证每个未接线
#      地点都能说出自己的名字。
_hub_code = code_only(EXTRA[HUB_REL])
## 🔴 2026-10-23 第 5 件套：到点分派从 `estate_map_arrive` 挪进 `estate_place_enter`
##   （arrive 现在只负责「进场景屏」，兜底／站点在玩家点「往里头走」之后才走）
##   ⇒ ⑩／⑪ 的作用域跟着挪到 `estate_place_enter` 的体内。
##   ⛔ 别再用「arrive 到文件尾」那种取法：尾部还含 estate_cast_play 等无关 label，
##      作用域一放大会喂出假绿（判据 35ch 同型）。
_enter_split = _hub_code.split("label estate_place_enter:", 1)
_enter_body = _enter_split[1].split("label estate_cast_play(", 1)[0] if len(_enter_split) > 1 else ""
_arrive_body = _enter_body
_hard_name = [k for k, d in _places.items()
              if ('"%s' % d["name"]) in _arrive_body or ("（%s。" % d["name"]) in _arrive_body]
ck("⑩⛔ 到点兜底台词不写死地名（必须读当前地点的所见／名字）",
   not _hard_name, str(_hard_name))
ck("⑩到点兜底读 estate_here_desc／estate_here_name（同源地名，⛔ 硬编码）",
   "estate_here_desc()" in _arrive_body and "estate_here_name()" in _arrive_body)
_unwired = [p for p in _pk if p not in _wired]
ck("⑩未接线地点（含通路点）都有 desc 或 name 兜底（⛔ 走到只说「四下看了看」）",
   not [p for p in _unwired
        if not (_places[p].get("desc") or _places[p].get("name"))], str(_unwired))
#   ② 死状态：`estate_visited`/`estate_mark_visited` 已注销（全仓零读者）⇒ ⛔ 回潮
#   ⚠️ 必须用 code_only：注释里写着「已注销 estate_visited」是**档案**，不是代码回潮
#      （本组首版用全文 ⇒ 被自己的注销注释喂红，35ch 反方向同型）。
_sys_code_10 = code_only(EXTRA[SYS_REL])
ck("⑩⛔ estate_visited／estate_mark_visited 不得回潮（零读者死状态，判据 35lk）",
   "estate_visited" not in _sys_code_10 and "estate_mark_visited" not in _sys_code_10)
#   ③ 行为史并入唯一事实源（判据 35lz：⛔ 另存第二份）
ck("⑩地图移动并入 record_window_visit 同一份行为史（⛔ 另存第二事实源）",
   "record_window_visit(" in _sys_code_10
   and "day_window_order" not in _sys_code_10)
ck("⑩移动成功才记行为史（move_to 体内调 estate_note_visit 且不早于 can_move 判定）",
   _func_body(_sys_code_10, "estate_move_to").find("estate_note_visit(")
   > _func_body(_sys_code_10, "estate_move_to").find("estate_can_move("))

# ── ⑪ 通路点氛围勘验站（2026-10-23 主人「给通路点加内容」）──
#   ⛔ 铁律：通路站的 hotspot 必须**全部 ambient 且无 clue_id**（零线索投放、零判定影响）。
#      `collect_investigation_clue` 只对 H/R 型生效，但「写了 H/R 就是能收集」是延迟引爆的坑。
SITES_REL = "data/investigation_sites.rpy"
_sites_src = rd(SITES_REL)
_sites_code = code_only(_sites_src)
# image 注册表：cg 必须真能在 images_bg.rpy 里查到（⛔ 只认「字段有值」）
_img_src_all = ""
for _irel in ("images_bg.rpy",):
    try:
        _img_src_all += rd(_irel)
    except Exception:
        pass
# 「有剧情段可演」的地点在 WIRED 或 SCENE_LABELS 里；两者皆无 ⇒ 必须配氛围站
_wired_or_scene = set(_wired) | {p for p, _ in _scene_targets}
_m_esites = re.search(r"ESTATE_SITES = \{(.*?)\n\}", _cp, re.S)
_esites = dict(re.findall(r'"(\w+)":\s*"(\w+)"', _m_esites.group(1))) if _m_esites else {}
ck("⑪ESTATE_SITES 非空且键都是合法地点", bool(_esites) and not [k for k in _esites if k not in _places],
   str([k for k in _esites if k not in _places]))
ck("⑪⛔ ESTATE_SITES 与 ESTATE_WIRED 不重叠（剧情段／氛围站分工，⛔ 一处两职）",
   not [k for k in _esites if k in _wired], str([k for k in _esites if k in _wired]))
ck("⑪通路点（未接线 label 的地点）都配了氛围站（⛔ 点了没反应）",
   not [p for p in _pk if p not in _wired_or_scene and p not in _esites],
   str([p for p in _pk if p not in _wired_or_scene and p not in _esites]))
_okf_site, _whyf_site = _fn_ok(_sys_code_10, "estate_site_id")
ck("⑪estate_site_id() 在场（干活口）且函数体非空、全库有调用点", _okf_site,
   ("签名在但%s（判据 29ey）" % _whyf_site) if not _okf_site else "")
ck("⑪hub 到点先判站点再走兜底（play_investigation 在兜底之前）",
   ("estate_site_id()" in _arrive_body
    and 0 <= _arrive_body.find("call play_investigation(") < _arrive_body.find("（四下看了看。）")
    if "（四下看了看。）" in _arrive_body else "estate_site_id()" in _arrive_body))
# 逐站校验（正则按 `"站点id": {` 切块，⛔ 不要跨站吞）
for _pid, _sid in sorted(_esites.items()):
    _m_site = re.search(r'"%s":\s*\{(.*?)\n    \},' % re.escape(_sid), _sites_code, re.S)
    if not _m_site:
        ck("⑪站点 %s（%s）定义在场" % (_sid, _pid), False, "未找到定义")
        continue
    _sb_body = _m_site.group(1)
    _hs_types = re.findall(r'"type":\s*"(\w+)"', _sb_body)
    _bad_type = [t for t in _hs_types if t != "ambient"]
    ck("⑪⛔ 站点 %s 的热点全为 ambient（零线索投放）" % _sid, not _bad_type, str(_bad_type))
    ck("⑪⛔ 站点 %s 无 clue_id（通路点 ⛔ 投线索）" % _sid,
       "clue_id" not in _sb_body and '"type": "H"' not in _sb_body)
    ck("⑪⛔ 站点 %s required 为空（无「待完成」压力）" % _sid,
       bool(re.search(r'"required":\s*\[\s*\]', _sb_body)))
    ck("⑪站点 %s 有 free_mode（纯观察站，无收束）" % _sid,
       '"free_mode": True' in _sb_body)
    _m_cg = re.search(r'"cg":\s*"(\w+)"', _sb_body)
    ck("⑪站点 %s 的 cg 是已注册 image" % _sid,
       bool(_m_cg) and bool(re.search(r"^image\s+%s\s*=" % re.escape(_m_cg.group(1)),
                                      _img_src_all, re.M)))
    _n_hs = len(_hs_types)
    ck("⑪站点 %s 热点 ≥3 处（⛔ 单点＝摆设）" % _sid, _n_hs >= 3, "n=%d" % _n_hs)
    _no_nar = _sb_body.count('"type": "ambient"') - _sb_body.count('"narration"')
    ck("⑪站点 %s 每个 ambient 热点都有 narration" % _sid, _no_nar <= 0, "缺 %d" % _no_nar)

# ── ⑫ NPC 日程遭遇（第 4 件套 · 2026-10-23 主人「继续完善探索玩法」）──
#   形态原型＝data/nohu_cast.rpy（鸦 DLC）；判定时机＝**点立绘**
#   （2026-10-23 第 5 件套改造后：不再「到达即自动播」，改由玩家点场景里的人触发；
#    判据不变＝日 ∩ 时段 ∩ 地点 ∩ 未播，本组仍机械复算可达性）
#   ⛔ 地图屏不读本表（无预知提示）；⛔ 现象层零投放；⛔ 零分母
CAST_REL = "data/estate_cast.rpy"
_cast_src = rd(CAST_REL)
_cast_cp = code_only(_cast_src)
_m_cast = re.search(r"ESTATE_CAST = \[(.*?)\n\]", _cast_cp, re.S)
_cast_entries = []
if _m_cast:
    # ⚠️ who 字段在第二行（id/day/time/place 在首行）⇒ 按条目切块、在 `"head":` 之前取 who，
    #    否则会把下一条的 who 串进来（2026-10-23 实测：不取 who 时去重键全退化成空串）
    for _ch in _m_cast.group(1).split('{"id":')[1:]:
        _mi = re.match(r'\s*"(\w+)",\s*"day":\s*(\d+),\s*"time":\s*"([^"]*)",\s*"place":\s*"(\w+)"',
                       _ch)
        if not _mi:
            continue
        _headcut = _ch.split('"head":', 1)[0]
        _mw = re.search(r'"who":\s*"([^"]*)"', _headcut)
        _cast_entries.append({"id": _mi.group(1), "day": int(_mi.group(2)),
                              "time": _mi.group(3), "place": _mi.group(4),
                              "who": _mw.group(1) if _mw else ""})
ck("⑫ESTATE_CAST 定义在场且非空",
   "ESTATE_CAST = [" in _cast_cp and bool(_cast_entries),
   "定义=%s 解析=%d" % ("ESTATE_CAST = [" in _cast_cp, len(_cast_entries)))
ck("⑫⛔ cast 的 place 都是合法地点（∈ ESTATE_PLACES）",
   not [e for e in _cast_entries if e["place"] not in _places],
   str([e["place"] for e in _cast_entries if e["place"] not in _places]))
_bad_tm = [e["id"] for e in _cast_entries if e["time"] not in _tvals]
ck("⑫⛔ cast 的 time 都是合法时段（早/昼/黄昏/夜）", not _bad_tm, str(_bad_tm))
_bad_dy = [e["id"] for e in _cast_entries if not (1 <= e["day"] <= 7)]
ck("⑫⛔ cast 的 day ∈ 1–7", not _bad_dy, str(_bad_dy))
_ck_key = {}
_dup = []
for _e in _cast_entries:
    _k = (_e["day"], _e["time"], _e["place"], _e.get("who", ""))
    if _k in _ck_key:
        _dup.append(_k)
    _ck_key[_k] = _e["id"]
# 🔴 2026-10-23 收窄（第 5 件套）：唯一键从 (day,time,place) 改为 (day,time,place,who)。
#   为什么：旧模型「到点自动播一条」⇒ 同刻同地两条必有一条永远轮不到（死数据）。
#   新模型（点击立绘说话）下，同刻同地可以站着**不同**的人，各点各的（例：d3 黄昏肖像廊
#   静马 ＋ 加奈绘）——这是扩容要的形态，⛔ 不是冲突；但**同一个人**同刻同地登两回仍是
#   重复数据（点谁都播同一条，第二段永不可达）⇒ 红。
ck("⑫⛔ cast 的 (day,time,place,who) 组合唯一（⛔ 同一人同刻同地登两回）", not _dup, str(_dup))
# ⭐ 判据 29ey·补（弱判据瘦身）：`id` 是**播发幂等键**（`estate_cast_seen` 存 id）。
#   两条 cast 共用 id ⇒ 播了一条后**另一条永远播不出来**（静默死数据），且旧判据看不见。
#   前缀 `cast_` 是跨器约定（文档/日志都按它 grep）。
_bad_cid = sorted({e["id"] for e in _cast_entries
                   if [x["id"] for x in _cast_entries].count(e["id"]) > 1}
                  | {e["id"] for e in _cast_entries if not e["id"].startswith("cast_")})
ck("⑫⛔ cast 的 id 唯一且带 cast_ 前缀（id＝播发幂等键，重用⇒另一条永不可达）",
   bool(_cast_entries)
   and len({e["id"] for e in _cast_entries}) == len(_cast_entries)
   and all(e["id"].startswith("cast_") for e in _cast_entries),
   "违规=%s" % (_bad_cid,))

# ── ⑫·分身检测（2026-10-23 加 · 扩 cast 时最容易踩且门禁原本不拦）──
#   `(day,time,place,who)` 唯一键只管「同刻同地同人登两回」，⛔ **拦不住**
#   「同一人同一时刻出现在两个不同地点」——那在玩家面就是**分身**（现象层硬矛盾）。
#   ⚠️ 为什么原来的键拦不住：键里含 place，place 不同 ⇒ 键不同 ⇒ 判为合法。
#   ⇒ 另立一条：`(day, time, who)` 必须唯一（who 为空＝纯旁白，不参与，多段旁白可以）。
_same = {}
_conf = []
for _e in _cast_entries:
    if not _e.get("who"):
        continue                      # 纯旁白不占人，⛔ 不参与分身判定
    _k = (_e["day"], _e["time"], _e["who"])
    if _k in _same:
        _conf.append("%s 与 %s 同为 %s" % (_same[_k], _e["id"], _k))
    else:
        _same[_k] = _e["id"]
ck("⑫⛔ 同一人同一(day,时段)不得出现在两个地点（分身）", not _conf, "；".join(_conf))

# ── ⑫·可达性机械复算（本组最要紧的一条 · 判据：报告前必须对账）──
#   一条 cast 玩家真能撞上 ⇔ 三重约束交集：① 日可见性 ② 时段时间（arrive 只到昼/黄昏/夜）
#   ③ 地图拓扑（存在相邻路径且沿途当天都可见）。任一不满足＝死数据 ⇒ 判红。
_card_day = {}
for _ch in _map_body.split('{"id":')[1:]:
    _mi = re.match(r'\s*"(\w+)"', _ch)
    _md = re.search(r'"earliest_day":\s*(\d+)', _ch)
    if _mi and _md:
        _pid, _dd = _mi.group(1), int(_md.group(1))
        if _pid not in _card_day or _dd < _card_day[_pid]:
            _card_day[_pid] = _dd


def _visible_on(day):
    """当天可见集（卡片窗 earliest_day ≤ day ∪ OFFCARD gate）。week2 按可见计（保守超集）。"""
    _v = set()
    for _pid, _e in _card_day.items():
        if _pid in _places and _e <= day:
            _v.add(_pid)
    for _pid, _spec in _off.items():
        if _pid not in _places:
            continue
        if _spec["gate"] == "always" or _spec["gate"] == "week2":
            _v.add(_pid)
        elif _spec["gate"] == "day" and day >= _spec["day"]:
            _v.add(_pid)
    return _v


_reach_cache = {}


def _enc_reach(day):
    """arrive 可达态集 {(place, time_index)}：从起点出发，每次移动 +1 格、沿途当天须可见。"""
    if day in _reach_cache:
        return _reach_cache[day]
    _vis = _visible_on(day)
    _r, _fr = set(), []
    if _start in _vis:
        for _n in _adj.get(_start, ()):
            if _n in _vis:
                _r.add((_n, 1))
                _fr.append((_n, 1))
    while _fr:
        _p, _ti = _fr.pop()
        if _ti + 1 >= len(_tvals):
            continue
        for _n in _adj.get(_p, ()):
            if _n not in _vis:
                continue
            _st = (_n, _ti + 1)
            if _st not in _r:
                _r.add(_st)
                _fr.append(_st)
    _reach_cache[day] = _r
    return _r


_bad_reach = []
for _e in _cast_entries:
    if _e["time"] not in _tvals:
        continue
    _ti = _tvals.index(_e["time"])
    if (_e["place"], _ti) not in _enc_reach(_e["day"]):
        _bad_reach.append("%s(%dd·%s·%s)" % (_e["id"], _e["day"], _e["time"], _e["place"]))
ck("⑫⛔ 每条 cast 的 (day,时段,地点) 在当时真正可达（可见性∩拓扑∩时段推进）",
   not _bad_reach, "不可达=%s" % _bad_reach)
_cast_who, _cast_texts = {}, {}
for _e in _cast_entries:
    _mbody = re.search(r'\{"id":\s*"%s"(.*?)(?=\n\s*\{"id":|\n\])' % re.escape(_e["id"]),
                       _m_cast.group(1) if _m_cast else "", re.S)
    if not _mbody:
        continue
    _b = _mbody.group(1)
    _mw = re.search(r'"who":\s*"(\w*)"', _b)
    _cast_who[_e["id"]] = _mw.group(1) if _mw else ""
    _cast_texts[_e["id"]] = _b
_who_keys = set(re.findall(r'"(\w+)":\s*\w+', _func_body(_sys_code, "estate_cast_speaker")))
_bad_who = [k for k, v in _cast_who.items() if v and v not in _who_keys]
ck("⑫⛔ cast 的 who 在 speaker 映射里（或空＝旁白）", not _bad_who,
   "非法=%s 映射键=%s" % (_bad_who, sorted(_who_keys)))
_BAN2 = ["尸", "死", "案发", "行凶", "谋杀", "被害", "现场", "血迹", "该查", "可去",
         "未解锁", "已探索", "已调查", "剩余", "还剩", "线索", "调查点",
         "DLC", "扩展内容", "额外内容", "联动", "overlay", "screen", "flag", "热点"]
_ban2_hit = []
for _eid, _b in _cast_texts.items():
    for _ln in re.findall(r'"(?:head|tail)":\s*"([^"]*)"', _b):
        for _w in _BAN2:
            if _w in _ln:
                _ban2_hit.append("%s 含「%s」" % (_eid, _w))
    for _ln in re.findall(r'"lines":\s*\[([^\]]*)\]', _b):
        for _w in _BAN2:
            if _w in _ln:
                _ban2_hit.append("%s 台词含「%s」" % (_eid, _w))
ck("⑫⛔ cast 台词无事件定性词（玩家面四不）", not _ban2_hit, "；".join(_ban2_hit))
for _fn in ("estate_cast_here", "estate_cast_seen_mark", "estate_cast_speaker"):
    _okf, _whyf = _fn_ok(EXTRA[SYS_REL], _fn)
    ck("⑫%s 在场且函数体非空、全库有调用点" % _fn, _okf,
       ("签名在但%s（判据 29ey）" % _whyf) if not _okf else "")
_hub_code12 = code_only(EXTRA[HUB_REL])
## 🔴 2026-10-23 第 5 件套：旧断言「arrive 里先判 cast」已失效（自动播退役）。
##   新不变量＝**先进场景屏、再按点击往里走**（看见底图/立绘在前，进去在后）。
_i_scr12 = _hub_code12.find("call screen estate_scene_screen()")
_i_enter12 = _hub_code12.find("label estate_place_enter:")
ck("⑫到点先进地点场景屏、再按点击往里走（call screen 在 estate_place_enter 之前）",
   _i_scr12 != -1 and (_i_enter12 == -1 or _i_scr12 < _i_enter12),
   "screen=%d enter=%d" % (_i_scr12, _i_enter12))
_cast_play = _hub_code12.split("label estate_cast_play(", 1)[1] if "label estate_cast_play(" in _hub_code12 else ""
ck("⑫estate_cast_play label 在场", bool(_cast_play))
ck("⑫⛔ estate_cast_play 体内不投放线索（⛔ add_clue）",
   "add_clue(" not in _cast_play and "collected" not in _cast_play)
ck("⑫estate_cast_seen_mark 在播发体内调用（幂等）", "estate_cast_seen_mark(" in _cast_play)
ck("⑫estate_cast_play 播完 return（⛔ 不 jump 出去丢分派）", "return" in _cast_play)
ck("⑫进图清空 estate_cast_seen（幂等重置）",
   "store.estate_cast_seen = []" in _func_body(_sys_code, "estate_enter_map"))
ck("⑫⛔ 地图屏不读 cast 表（无预知）", "ESTATE_CAST" not in EXTRA[SCREEN_REL])

# ── ⑬ 地点场景屏（第 5 件套 · 2026-10-23 主人 m00001：地图→点图标→bg＋在场立绘→点立绘对话）──
#   本组守的是**接线与单一事实源**，不是文案：
#     · 屏／规则层／数据层三件齐全（少一件＝半成品，判据 35na）
#     · 底图表覆盖全部地点（漏一个 ⇒ 走到那儿只有黑屏，fail-closed）
#     · 立绘映射键 ⊆ speaker 键、图名可解析、每人有 idle 旁白（点开没词＝死交互）
#     · 场景屏 ⛔ 自读 ESTATE_CAST（投影在 systems 一处做，35lz）
SCENE_SYS_REL = "systems/estate_scene.rpy"
SCENE_SCR_REL = "screens/estate_scene_screen.rpy"
SCENE_DATA_REL = "data/estate_scene.rpy"
_scene_sys = rd(SCENE_SYS_REL)
_scene_scr = rd(SCENE_SCR_REL)
_scene_data = rd(SCENE_DATA_REL)
_scene_scr_code = code_only(_scene_scr)
_scene_sys_code = code_only(_scene_sys)
_scene_data_code = code_only(_scene_data)

ck("⑬地点场景屏定义在场（%s）" % SCENE_SCR_REL,
   bool(re.search(r"^screen estate_scene_screen\s*\(", _scene_scr, re.M)))
ck("⑬hub 里 call screen estate_scene_screen()（接线在）",
   "call screen estate_scene_screen()" in _hub_code12)
ck("⑬场景屏出口：点立绘 Return(\"talk:<who>\")", 'Return("talk:' in _scene_scr_code)
ck("⑬场景屏出口：往里走 Return(\"in\")", 'Return("in")' in _scene_scr_code)
ck("⑬场景屏出口：回身 Return(\"leave\")", 'Return("leave")' in _scene_scr_code)
_scr_v = _hub_code12.split("label estate_scene_view:", 1)
_scr_body = _scr_v[1].split("label estate_cast_talk(", 1)[0] if len(_scr_v) > 1 else ""
ck("⑬hub 场景循环处理 talk: 并调 estate_cast_talk（点立绘→播遭遇）",
   'startswith("talk:")' in _scr_body and "call estate_cast_talk(" in _scr_body)
ck("⑬说完回场景屏（jump estate_scene_view，⛔ 说完被弹回地图）",
   "jump estate_scene_view" in _scr_body)
ck("⑬hub 处理 in / leave（往里走／回身）",
   '"in"' in _scr_body and "jump estate_place_enter" in _scr_body)
for _fn in ("estate_scene_bg", "estate_cast_present", "estate_cast_talk_entry",
            "estate_cast_idle_line", "estate_scene_forward"):
    _okf, _whyf = _fn_ok(_scene_sys_code, _fn)
    ck("⑬规则函数在场：%s()" % _fn, _okf,
       ("签名在但%s（判据 29ey）" % _whyf) if not _okf else "")
ck("⑬⛔ 场景屏不自读 ESTATE_CAST（投影在 systems 一处做，35lz）",
   "ESTATE_CAST" not in _scene_scr_code)
ck("⑬⛔ 场景屏立绘经 spr_fit_alpha 缩放（原图 1400px 直上屏会顶出 1080）",
   "spr_fit_alpha(" in _scene_scr_code)
_m_sbg = re.search(r"ESTATE_SCENE_BG = \{(.*?)\n\}", _scene_data_code, re.S)
_sbg = dict(re.findall(r'"(\w+)":\s*"(\w+)"', _m_sbg.group(1))) if _m_sbg else {}
ck("⑬⛔ 场景底图表覆盖全部地点（fail-closed：漏一个 ⇒ 场景里没有底图）",
   set(_sbg) == set(_places),
   "漏=%s 多=%s" % (sorted(set(_places) - set(_sbg)), sorted(set(_sbg) - set(_places))))
_spr_src = ""
try:
    _spr_src = rd("images_spr_png.rpy")
except Exception:
    pass
_img_decl = set(re.findall(r"^image\s+(\w+)\s*=", _img_src_all + "\n" + _spr_src, re.M))


def _img_known(name):
    if name in _img_decl:
        return True
    for _sub in ("bg", "spr", "ui", "cg"):
        for _ext in (".jpg", ".png", ".webp"):
            if os.path.exists(os.path.join(G, "images", _sub, name + _ext)):
                return True
    return False


_bad_bg = [k for k, v in _sbg.items() if not _img_known(v)]
ck("⑬场景底图都是已注册 image（⛔ 空图/错图）", not _bad_bg, str(_bad_bg))
_m_spr = re.search(r"ESTATE_CAST_SPR = \{(.*?)\n\}", _scene_data_code, re.S)
_sprmap = dict(re.findall(r'"(\w+)":\s*"(\w+)"', _m_spr.group(1))) if _m_spr else {}
ck("⑬立绘映射键都在 speaker 映射里（who 可解析，⛔ 幽灵键）",
   bool(_sprmap) and not [k for k in _sprmap if k not in _who_keys],
   str(sorted(set(_sprmap) - _who_keys)))
_bad_spr = [v for v in _sprmap.values() if not _img_known(v)]
ck("⑬立绘都是已注册 image", not _bad_spr, str(_bad_spr))
_m_idle = re.search(r"ESTATE_CAST_IDLE = \{(.*?)\n\}", _scene_data_code, re.S)
_idle = set(re.findall(r'"(\w+)":\s*\[', _m_idle.group(1))) if _m_idle else set()
ck("⑬每个有立绘的角色都有 idle 旁白（点开没词＝死交互）",
   not [k for k in _sprmap if k not in _idle], str(sorted(set(_sprmap) - _idle)))

# ── ⑭ 地图屏图标化（2026-10-23 主人 m00001：「有地图，有图标」）──
#   判据：每个地点都要有图标素材（fail-closed：缺一张＝屏上一块空白），
#        且上屏必须走 blend="add"（图标是纯黑底金线，不抠黑会盖出一块黑方块）。
_icon_missing = []
for _pid in _pk:
    _ip = os.path.join(G, "images", "ui", "icon_estate_%s.png" % _pid)
    if not os.path.exists(_ip):
        _icon_missing.append(_pid)
ck("⑭每个地点的图标素材都在（images/ui/icon_estate_<pid>.png）",
   not _icon_missing, "漏=" + str(sorted(_icon_missing)))
ck("⑭冒名多出的图标（⛔ 与地点表不同源）",
   not [f for f in os.listdir(os.path.join(G, "images", "ui"))
        if f.startswith("icon_estate_") and
        f[len("icon_estate_"):-len(".png")] not in _pk],
   str(sorted([f for f in os.listdir(os.path.join(G, "images", "ui"))
               if f.startswith("icon_estate_") and
               f[len("icon_estate_"):-len(".png")] not in _pk])))
ck("⑭地图屏图标走 blend=\"add\"（⛔ 不抠黑＝黑方块盖图）",
   'blend="add"' in _scr_code2 or "blend='add'" in _scr_code2)
ck("⑭地图屏图标路径按 pid 派生（⛔ 逐个 if 分支硬编码）",
   'icon_estate_%s' in EXTRA[SCREEN_REL] or "icon_estate_%s.png" in EXTRA[SCREEN_REL])

# ── ⑮ 剖面平面底图（2026-10-23 主人建议①「出 1 张馆内剖面平面图，把 14 图标按真实方位重排」）──
#   本组守「底图与屏真的接上了、且两者用同一套坐标」，⛔ 不管画面好不好看（那是人眼的事）。
#   判据来源：`tools/gen_estate_plan.py` 已自证「14 房间中心 == 图标坐标」与几何包含；
#   这里补的是**跨文件**的两条：
#     ① 底图必须已注册成 image（否则 `add "bg_estate_plan"` 运行期才炸，lint 不报）
#     ② 屏上层标签的 y 必须由 `estate_floor_bands()` 算出，⛔ 不许退回写死像素
#        （写死就会与底图的楼板线错开 ⇒ 两套事实源，判据 35lz）
PLAN_REL = "images/bg/bg_estate_plan.png"
_plan_path = os.path.join(G, "images", "bg", "bg_estate_plan.png")
## images_bg.rpy 在 game 根下（不在 data/ 或 screens/ 子目录）⇒ 单独读，⛔ 塞进 EXTRA 会拼错路径
_img_bg_src = ""
try:
    _img_bg_src = io.open(os.path.join(G, "images_bg.rpy"),
                          encoding="utf-8", errors="replace").read()
except Exception:
    _img_bg_src = ""
ck("⑮剖面底图素材在位（%s）" % PLAN_REL, os.path.exists(_plan_path),
   "缺文件（跑 tools/gen_estate_plan.py 出图）" if not os.path.exists(_plan_path) else "")
# 注册行必须在 images_bg.rpy 里**真的有一行 image 声明**（⛔ 只搜文件名：注释里提到也算命中＝假绿）
_plan_reg = bool(re.search(r"^image\s+bg_estate_plan\s*=", _img_bg_src, re.M))
ck("⑮底图已注册成 image（⛔ 未注册 ⇒ add 运行期才炸，lint 不报）", _plan_reg,
   "" if _plan_reg else "images_bg.rpy 缺 `image bg_estate_plan = ...` 行")
ck("⑮地图屏真的铺了这张底图（add \"bg_estate_plan\"）",
   ## ⚠️ 必须用 code_only 后的代码面判：屏文件**头注**里也写了 `bg_estate_plan`
   ##    （美术状态那段），直接搜全文会被注释喂饱 ⇒ 把底图从屏上摘掉仍假绿（判据 35my）。
   bool(re.search(r'^\s*add\s+"bg_estate_plan"', _scr_code2, re.M)),
   "" if re.search(r'^\s*add\s+"bg_estate_plan"', _scr_code2, re.M) else "屏里没有 add 底图的行")
ck("⑮层标签 y 由 estate_floor_bands() 算出（⛔ 写死像素＝与楼板线错开）",
   ## ⚠️ 判据必须**双向**（判据 35jg：漏报与误报一起管）：
   ##   ① 函数被调用（不是「定义了没用」）
   ##   ② 四层标签**每个**都真从 `_band.get(...)` 取数（旧版只查「没有 ypos 360」——
   ##      而现行实现是 `$ _ly2 = int(_band.get("2F", 300)) - 12` ＋ `ypos _ly2`，
   ##      把预算行改成 `$ _ly2 = 360` 后 ypos 侧根本不出现「ypos 360」⇒ 旧判据**抓不到**
   ##      （2026-10-23 ctrl 对照实测：锚点未命中、门禁仍绿））
   ##   ③ 不许出现写死的像素 ypos
   "estate_floor_bands(" in _scr_code2
   and len(re.findall(r'_band\.get\("(?:2F|1F|B1|室外)"', _scr_code2)) >= 4
   and not re.search(r"ypos\s+(?:360|630|840)\b", _scr_code2),
   "取数口=%d 写死命中=%s" % (
       len(re.findall(r'_band\.get\("(?:2F|1F|B1|室外)"', _scr_code2)),
       re.findall(r"ypos\s+(?:360|630|840)\b", _scr_code2)))
# 生成器必须**读**数据表而不是自抄坐标（35lz）：既要出现读取路径，也要出现解析目标
# ⚠️ `rd()` 只相对 `G`（YYZA/game），tools/ 在项目根下 ⇒ 必须用 ROOT 拼（⛔ 用 rd("../tools/…")）
_plan_gen = ""
try:
    _plan_gen = io.open(os.path.join(ROOT, "tools", "gen_estate_plan.py"),
                        encoding="utf-8").read()
except Exception:
    _plan_gen = ""
ck("⑮底图生成器在场且读 data/estate_map.rpy（⛔ 自抄坐标）",
   bool(_plan_gen) and "ESTATE_PLACES" in _plan_gen and "estate_map.rpy" in _plan_gen,
   "" if _plan_gen else "tools/gen_estate_plan.py 读不到")

# ── ⑯ 底图＝只画外壳，房间框由屏按可见集画（🔴 C1 不剧透 · 2026-10-23 真机反腐）──
#   事故形态：底图把 14 个房间框全画死，而屏上只画 `estate_visible_places()` 可见的点
#   （earliest_day：portrait_hall=2／storage_room=3／ossuary=4／lakeboat=5／hisae_room=6）
#   ⇒ **空房间框本身就在提前揭示「这儿有个房间」**。这是 C1 级问题，⛔ 不是美术偏好。
#   ⚠️ 静态门禁看不出「画出来什么样」，这条是**从真机截图反推**出来的口径：
#      底图生成器里不许出现「逐房间画矩形」的循环。
_p16a = ("for pid, (x0, y0, x1, y1) in boxes.items()" not in _plan_gen
         or "p.rect((x0, y0, x1, y1)" not in _plan_gen)
ck("⑯⛔ 底图不画房间框（房间框由屏按可见集画，否则 C1 提前揭示）", _p16a,
   "" if _p16a else "生成器里仍有逐房间画框的循环 ⇒ 未出房间的地点会被空框剧透")
ck("⑯屏上有按可见集画房间框的函数（estate_map_room／room_box）",
   "def estate_map_room(" in _scr_code2 and "def estate_map_room_box(" in _scr_code2,
   "")
ck("⑯房间框在 _shown 循环里画（⛔ 遍历全部 ESTATE_PLACES＝同一剧透）",
   bool(re.search(r"for _pid in _shown:[\s\S]{0,400}estate_map_room\(", _scr_code2)),
   "")

# ── ⑰ 屏代码三条真机才炸的坑（lint 全绿、门禁全绿，只有真机会崩）──
#   2026-10-23 实测三次崩溃，全部由真机截图探针抓出（静态检查一个都看不见）：
#     ① `Composite(size, (x, y, d), …)` 三元组 ⇒ ValueError: too many values to unpack
#     ② `Composite(size, ((x, y), d), …)` 二元组 ⇒ Exception: Not a displayable
#        正解：`Composite(size, (x, y), d, …)` **扁平交替**
#     ③ `xpos/ypos` 传 float ⇒ Ren'Py 当**屏幕比例**（364.0＝364 屏高）⇒ 控件飞出画面
#        正解：绝对像素一律 `int(...)`
_cm_body = ""
if "Composite(" in _scr_code2:
    _cm_body = _scr_code2[_scr_code2.find("Composite("):]
    _cm_body = _cm_body[:_cm_body.find(")\n") + 1] if ")\n" in _cm_body else _cm_body[:2000]
## 形态判据用**行级**正则（⛔ 别写跨括号的大正则：嵌套括号会让它静默失配，
##   2026-10-23 实测首版 `Composite\((?:[^()]|\([^()]*\))*?...` 在三元组注入后仍绿＝漏报）
_cm_tri = re.search(r"^\s*\(\s*[-\w.]+\s*,\s*[-\w.]+\s*,\s*Solid", _cm_body, re.M)
_cm_pair = re.search(r"^\s*\(\s*\(\s*[-\w.]+\s*,\s*[-\w.]+\s*\)\s*,\s*Solid", _cm_body, re.M)
## 动态拼参形态（2026-10-23 门洞腿 L 形改造：Composite(*_args) 循环 append）：
##   扁平交替的结构保证＝**位置与 drawable 分两次 append**，且对数相等、⛔ 无嵌套元组。
##   ⚠️ 只在 `Composite(*` 出现时启用（字面量形态仍走上两行的行级正则）。
##   反证（ctrl ⓼ 注入同批改锚）：把两次 append 合成三元组 ⇒ 对数失衡 ⇒ 判红。
_flat_ok = True
if re.search(r"Composite\(\*", _scr_code2):
    _rf = _func_body(_scr_code2, "estate_map_room")
    _n_pos = len(re.findall(r"\.append\(\(\s*int\(", _rf))
    _n_drw = len(re.findall(r"\.append\(Solid\(", _rf))
    _flat_ok = (_n_pos >= 1 and _n_pos == _n_drw
                and not re.search(r"\.append\(\(\s*\(", _rf))
    if not _flat_ok:
        _cm_dyn = "动态拼参 pos=%d drawable=%d 嵌套=%s" % (
            _n_pos, _n_drw,
            bool(re.search(r"\.append\(\(\s*\(", _rf)))
    else:
        _cm_dyn = ""
else:
    _cm_dyn = ""
ck("⑰⛔ Composite 不用三元组／不套二元组（必须扁平交替）",
   not _cm_tri and not _cm_pair and _flat_ok,
   "三元组=%r 二元组=%r %s" % (_cm_tri.group(0).strip()[:40] if _cm_tri else None,
                              _cm_pair.group(0).strip()[:40] if _cm_pair else None,
                              _cm_dyn))
_fp1 = re.search(r"^\s*(?:x|y)pos\s+\(?\s*config\.screen_(?:width|height)", _scr_code2, re.M)
_fp2 = re.search(r"^\s*(?:x|y)pos\s+_band\.get\(", _scr_code2, re.M)
## ③ add 框定位（2026-10-23 二次踩坑：`xpos _bb[0]` 裸 float 绝对像素 ⇒ 当屏幕比例
##    ⇒ 房间框整体飞出画面，真机截图上只剩背景底噪 8.5；lint/门禁全绿）。正解 `int(_bb[…])`。
##    ⚠️ 本条只锁 `_bb`（bounds 元组）形态——`xpos _px` 是 0–1 归一化 float，**必须保持 float**，
##    ⛔ 不许一并 int() 化（int(0.396)=0 ⇒ 图标全贴左缘）。
_fp3 = re.search(r"^\s*(?:x|y)pos\s+_bb\[", _scr_code2, re.M)
ck("⑰⛔ 层标签/房间框 xpos/ypos 走 int()（float 会被当屏幕比例，控件飞出画面）",
   not _fp1 and not _fp2 and not _fp3,
   "裸 float 命中=%r" % ([m.group(0).strip() for m in (_fp1, _fp2, _fp3) if m]))

# ── 输出 ──
_ok = sum(1 for _, o, _ in C if o)
print("=" * 96)
print("苍鸦城馆内地图数据表门禁（探索玩法 · 数据层）  —— %s" % DATA_REL)
print("=" * 96)
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
if NOTES:
    print()
    print("  ⚠️ 提示 %d 条（⛔ 非 FAIL，供人工复核）：" % len(NOTES))
    for _n in NOTES:
        print("     · %s" % _n)
print()
print("汇总: PASS=%d FAIL=%d（地点 %d／边 %d／起点 %s）"
      % (_ok, len(C) - _ok, len(_pk), len(_edges), _start))
sys.exit(0 if _ok == len(C) else 1)
