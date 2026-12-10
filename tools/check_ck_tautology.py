#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_ck_tautology.py —— 🔴 **恒真断言**（`ck("…", True, …)`）静态普查

⭐ 来历（2026-10-25 · 主人授权「存在性判据普查」· 判据 29ex）：
  普查 `tools/check_*.py` 时发现一类最弱的判据——**条件字面量恒真**：
      `ck("允许清单可解析", True, "已登记 %d 条" % len(keys))`
  它永远 PASS、什么都没验证，却让「绿灯数」虚增一票；更糟的是**看着像已验证**。
  ⇒ 把「在场」换成「内容对」的第一步：先把**根本不可能红**的断言清出来。

判据：`ck(` 的**第 2 个实参**不得是字面量 `True`／`1`（含被无谓括号包住的形态）。
  · ✅ 允许形态＝有真条件的表达式（`bool(x)`／`x in y`／`len(x) >= 6`…）。
  · ⛔ 例外（`READING_OK`，逐条点名＋写理由）：**负债表读数**类断言
    （判据 35mm「只许减不许增」的实测值靠 detail 报出，条件恒真属有意为之）。
  · 例外表本身也有卫生判据：**每条例外仍必须在源码里真实存在**（⛔ 幽灵例外）。
    ⚠️ 只对本轮**实际扫到**的文件判幽灵（沙箱对照里只镜像少数文件，
       未扫到的文件无从判定 ⇒ 不算幽灵，否则对照会假红）。

⭐ 2026-10-26（判据 29ey）追加一条**「弱判据占比」读数**（screen 报表，⛔ 不是新 FAIL）：
  见 `print_weak_ratio()`。它把 `ck(` 的「标签＋条件」按条件形态分五类（强／弱），
  报出「弱 X 条 / 共 Y 条 ＝ ZZ.Z%」＋分类明细＋弱判据最多的器 Top 7
  ⇒ 让「冒烟判据膨胀到覆盖不了内容」变成**看得见的数**，而不是靠人肉读 900 条断言。
  ⚠️ 占比高**不判红**（弱判据在外层产物上常有正当用途）。
  ⛔ 唯一会判红的新通道是**射程自检**：`未分类/总 > 5%` 或分母为 0
  —— 那检的不是「弱判据多」，而是「**分类器自己瞎了**」。

退出码：0 = 无恒真断言 ／ 1 = 有（列文件＋行号＋标签）；另有两条附加判红通道：
  · 幽灵例外（`READING_OK` 里挂着源码已不存在的条目）
  · 射程自检不过（未分类占比 > 5% ／ 一条 ck 都没扫到）

⚠️ 本器**只报事实**：是否「该有真条件」由人判；例外须写理由并尽量收敛。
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
TOOLS = os.path.join(ROOT, "tools")

# ⛔ 例外：条件恒真但**有意为之**的「读数」断言（须写理由；判据 35mm 负债表）
# ⚠️ 2026-10-26（29ey）：原有 3 条已全部失效并删除（⛔ 幽灵例外，本器自检抓出来的）：
#    · check_gate_controls.py「⑦白名单长度读数」／「⑨基线豁免白名单长度」
#      —— 并行会话已把该两行改成真判据（`⑦两张白名单清零`：条件 `not WHITELIST and …`）
#    · check_branch_rejoin_logic.py「③b 扫描有实际执行（防静默空跑）」
#      —— 已改成真条件（`obs_lines >= 1`）＋打印提示，不再进断言计数
#    ⇒ 例外表当前为**空表**：这是正确的「零负债」状态；要新增必须逐条写清理由。
READING_OK = {}

CALL = re.compile(r"\b(ck|ok|add_check)\(")
# 🔴 2026-10-26（29ey）：`def ck(label, cond, detail="")` **定义行**不是断言点 ——
#    旧版会把 `tools/check_*.py` 里 36 处定义行也算成一次 `ck(`${cond}`)` 调用
#    （条件＝形参名 `cond` ⇒ 被读数的「裸变量真值」规则算成一条弱判据）⇒ 弱判据虚增 36 条。
#    ⇒ 定义行一律跳过。⚠️ 对**主判据（恒真）零影响**：形参名永远不是字面量 True/1。
_DEF_BEFORE = re.compile(r"\bdef\s+$")


def _calls(masked):
    """遍历真正的 `ck(…)` 调用点（⛔ 跳过 `def ck(…)` 定义行；两者共用同一份抹白文本）。"""
    for m in CALL.finditer(masked):
        if _DEF_BEFORE.search(masked[max(0, m.start() - 8):m.start()]):
            continue
        yield m


def _strip_str_comments(src):
    """把字符串与注释内容抹成空格（保留换行与偏移），便于按结构找实参。"""
    out = list(src)
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "#":
            while i < n and src[i] != "\n":
                out[i] = " "
                i += 1
        elif c in "\"'":
            q = src[i:i + 3] if src[i:i + 3] in ('"""', "'''") else c
            i += len(q)
            while i < n:
                if src[i:i + len(q)] == q:
                    i += len(q)
                    break
                if src[i] != "\n":
                    out[i] = " "
                i += 1
        else:
            i += 1
    return "".join(out)


def _split_args_spans(masked, open_idx):
    """从 open_idx 处的 `(` 起切出**顶层实参**的区间；返回 ([(start, end), …], close_idx)。

    ⭐ 为什么单独留一个带偏移的版本：主判据（恒真）与读数（弱判据占比）必须看到
    **同一批实参**——两者共用这一套「抹白后按括号层级切顶层实参」的逻辑
    （`_split_args` 就是本函数的薄封装）⇒ ⛔ 不会出现「恒真扫到 7 处、分类器看到 5 处」
    这种双事实源漂移。
    """
    depth = 0
    spans, start, i = [], open_idx + 1, open_idx
    while i < len(masked):
        c = masked[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                spans.append((start, i))
                return spans, i
        elif c == "," and depth == 1:
            spans.append((start, i))
            start = i + 1
        i += 1
    spans.append((start, len(masked)))
    return spans, -1


def _split_args(masked, open_idx):
    """从 open_idx 处的 `(` 起，切出顶层实参列表；返回 (args, close_idx)。"""
    spans, close = _split_args_spans(masked, open_idx)
    return [masked[a:b] for a, b in spans], close


def _label_of(masked, span_start, span_end):
    """取原始源码里第 1 个实参的字符串内容（用于点名与例外匹配）。"""
    return span_start, span_end


def scan_file(path):
    src = io.open(path, encoding="utf-8", errors="replace").read()
    masked = _strip_str_comments(src)
    hits = []
    for m in _calls(masked):
        args, close = _split_args(masked, m.end() - 1)
        if len(args) < 2:
            continue
        cond = args[1].strip()
        cond_n = re.sub(r"\s+", "", cond)
        if cond_n in ("True", "1") or cond_n in ("(True)", "(1)"):
            # 原样取第一个实参的文本（被抹白的字符串在原文里的位置）
            raw = src[m.end():close]
            lab = raw.split(",", 1)[0].strip().strip('"\'')
            line = masked.count("\n", 0, m.start()) + 1
            hits.append((line, lab, cond_n))
    return hits


# ══════════════════════════════════════════════════════════════════════════════
# 「弱判据占比」读数（screen reading · 判据 29ey）
#
# 目的：把「冒烟判据膨胀到覆盖不了内容」变成**可见读数** ⇒ 强／弱分布一眼可见。
# 五类口径（与 docs/03_质检与审计/存在性判据普查_20261025.md §三 同源）：
#
#   类         条件形态                                             强度
#   签名在场  条件含 `in`，左侧字符串字面量是声明/定义形态           弱
#             （`"def X("`／`"X = {"`／`"X = ["`／`label X`）
#   文件在场  `os.path.exists(`／`isfile(`／`isdir(`／`.exists()`       弱
#   非空·计数  `bool(x)`／`len(x) >= N`／单独的 `not x`／裸变量真值    弱～中
#   内容·文案  条件含 `in`，左侧字符串字面量 ≥4 个汉字（钉住整句文案） 强
#   内容·结构  其余结构形态（集合相等／键集差／行号对账／正则命中数…） 强
#
# 判不出来 ⇒ **未分类**（⛔ 不硬塞进某一类）。
# 组合条件：`A and B` 取**最强**项（有强项就是真验了内容）、`A or B` 取**最弱**项
# （存在一条弱路径 ⇒ 该断言可能靠弱路径变绿）。
# ⚠️ 占比高 ⛔ 不判红 —— 弱判据在「外部产物在场」这类场景有正当用途。
# ⛔ 唯一判红的是**射程自检**（`print_weak_ratio` 末尾），它检的是分类器自己有没有瞎。
# ══════════════════════════════════════════════════════════════════════════════
_LIT = re.compile(r'("""|\'\'\'|"|\')(.*?)\1', re.S)
_CJK = re.compile(r"[\u4e00-\u9fff]")
_AND = re.compile(r"\s+and\s+")
_OR = re.compile(r"\s+or\s+")

CLS_SIGN = "签名在场"
CLS_FILE = "文件在场"
CLS_CNT = "非空·计数"
CLS_TEXT = "内容·文案"
CLS_STRUCT = "内容·结构"
CLS_UNK = "未分类"
# 分类明细的报表顺序（照普查文档 §三 的表格顺序，⛔ 别按字母序）
CLS_ORDER = (CLS_SIGN, CLS_FILE, CLS_CNT, CLS_TEXT, CLS_STRUCT)
WEAK_CLS = (CLS_SIGN, CLS_FILE, CLS_CNT)
# 强度排序（数越大越强）：`and` 取 max、`or` 取 min
_RANK = {CLS_UNK: 0, CLS_SIGN: 1, CLS_FILE: 2, CLS_CNT: 3, CLS_TEXT: 4, CLS_STRUCT: 5}
# 「声明/定义形态」字面量（弱）：条件只问「这段声明在不在」，⛔ 不验声明内容对不对
_SIG_RES = (
    r"^\s*def\s+\w",
    r"^\s*class\s+\w",
    r"^\s*label\s+\w",
    r"^\s*import\s+\w",
    r"^\s*from\s+\w+\s+import",
    r"^[\w.\[\]'\"]+\s*=\s*[\{\[\(]",
)
# 「内容·结构」的结构特征（强）：比较／集合运算／正则／聚合／推导式／函数调用
_STRUCT_RES = (
    r"==", r"!=", r"<", r">", r"\bis\b", r"\bissubset\b", r"\bset\(",
    r"\.keys\(", r"\bre\.", r"\.count\(", r"\bsorted\(", r"\ball\(", r"\bany\(",
    r"\bsum\(", r"\bfor\b", r"\bif\b", r"[+\*%\-/]",
    r"\.(startswith|endswith|index|find|split|strip|get|replace|read|search|match|fullmatch)\(",
)


def _squeeze(s):
    """压掉空白（报表里的样本片段用；⛔ 不改字面量内容）。"""
    return re.sub(r"\s+", " ", s).strip()


def _strip_outer_parens(s):
    """剥掉整体包裹的无谓括号（只在「字面量已投影成 S」的结构层做，⛔ 不碰真字符串）。"""
    def _balanced(x):
        d = 0
        for ch in x:
            if ch in "([{":
                d += 1
            elif ch in ")]}":
                d -= 1
                if d < 0:
                    return False
        return d == 0

    s = s.strip()
    while s.startswith("(") and s.endswith(")") and _balanced(s[1:-1]):
        s = s[1:-1].strip()
    return s


def _split_top_spans(text, sep_re):
    """在括号层级 0 处按分隔符切段；返回 [(start, end), …]（末段含尾随空白）。"""
    spans, depth, start, i = [], 0, 0, 0
    while i < len(text):
        c = text[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if depth == 0:
            mo = sep_re.match(text, i)
            if mo:
                spans.append((start, i))
                start = i = mo.end()
                continue
        i += 1
    spans.append((start, len(text)))
    return spans


def _classify_atom(masked_atom, raw_atom):
    """给单个条件（已不含顶层 and/or）定类 ⇒ 见上方五类口径。"""
    lits = [raw_atom[mo.start(2):mo.end(2)] for mo in _LIT.finditer(masked_atom)]
    # 结构层：把每个字符串字面量投影成单字符 `S`（保留括号/运算符/关键字，⛔ 保留内容）
    code = _strip_outer_parens(_LIT.sub("S", masked_atom))
    if not code.strip():
        return CLS_UNK
    # ① 文件在场
    if re.search(r"(os\.path\.(exists|isfile|isdir|islink)|\.exists\(|\.is_file\(|"
                 r"\.is_dir\(|\bisfile\(|\bisdir\()", code):
        return CLS_FILE
    # ② 非空·计数（最简形态：bool(...)／len(...)／`not [列表推导]`）
    #    🔴 2026-10-26 收窄（判据 29ey·补）：原式 `(bool|len)\(.*\)` 太贪——任何
    #    「以 `bool(` 或 `len(` 开头、以 `)` 结尾」的条件都被吞成弱档，包括
    #    `len(set(a)) == len(b)`（**唯一性断言**）与 `bool(x) and all(...)`（结构断言）。
    #    ⇒ 只认**单层无嵌套实参**的形态（`bool(_x)`／`len(_x)`），带内层括号的一律往下走真分类。
    if (re.fullmatch(r"\s*(bool|len)\([^()]*\)\s*", code)
            or re.fullmatch(r"\s*not\s*\[.*\]\s*", code)):
        return CLS_CNT
    #    计数比较（至少一侧是 len(...) 或整数字面量 ⇒ 只验条数）
    cmp_m = re.fullmatch(r"\s*(len\(.*?\)|[A-Za-z_][\w.\[\]]*|\d+)\s*(>=|>|<=|<|==|!=)\s*"
                         r"(len\(.*?\)|[A-Za-z_][\w.\[\]]*|\d+)\s*", code)
    if cmp_m:
        lhs, op, rhs = cmp_m.group(1), cmp_m.group(2), cmp_m.group(3)
        # 🔴 2026-10-26 修（判据 29ey·补）：`len(A) == len(B)`（两侧都是派生集合）验的是
        #   **一一对应／无重复**（如「id 集合条数 == 条目条数」＝id 唯一）⇒ 属**结构**判据，
        #   ⛔ 不是「条数够不够」的冒烟地板。旧规则只因出现 `len(` 就归弱档 ⇒ 把
        #   `len(set(_wired)) == len(_wired)` 这类**唯一性断言**误记为弱（实测踩到，故修）。
        #   ⚠️ 只对 `==`／`!=` 且**两侧都有** `len(` 生效；`len(x) >= N` 仍算弱（那确是冒烟地板）。
        if op in ("==", "!=") and "len(" in lhs and "len(" in rhs:
            return CLS_STRUCT
        if "len(" in lhs or "len(" in rhs or lhs.isdigit() or rhs.isdigit():
            return CLS_CNT
    #    裸真值（变量／属性／下标）与 `not 变量`、字面量常量（True/False/1/0 —— 最弱档；
    #    恒真形态另由本器主判据判红，这里只负责把它算进「弱」）
    if re.fullmatch(r"\s*not\s+[A-Za-z_][\w.\[\]]*\s*", code):
        return CLS_CNT
    if re.fullmatch(r"\s*[A-Za-z_][\w.\[\]]*\s*", code):
        return CLS_CNT
    if re.fullmatch(r"\s*(True|False|None|1|0)\s*", code):
        return CLS_CNT
    # ③ in / not in 成员判定：左侧是字符串字面量时按**字面量内容**分强／弱
    in_m = re.search(r"\b(not\s+)?in\b", code)
    if in_m:
        left = code[:in_m.start()].strip()
        content = None
        if left == "S":
            # 左侧就是单个字面量；`S` 的序号 ＝ 前面出现过几个字面量
            k = code[:in_m.start()].count("S") - 1
            if 0 <= k < len(lits):
                content = lits[k]
        elif lits and re.fullmatch(r"\(\s*S\s*%.*\)|S\s*%.*", left, re.S):
            # `"def %s(" % fn in src` 这类**模板签名**同样只验「声明在不在」
            content = lits[0]
        if content is not None:
            if any(re.match(p, content) for p in _SIG_RES):
                return CLS_SIGN
            if len(_CJK.findall(content)) >= 4:
                return CLS_TEXT
        # 左侧不是字面量（`key in SET`）或字面量既非签名也非整句文案 ⇒ 其余结构
        return CLS_STRUCT
    # ④ 其余结构特征；纯函数调用＝把判断委托给某个谓词（算内容判据）
    for p in _STRUCT_RES:
        if re.search(p, code):
            return CLS_STRUCT
    if re.fullmatch(r"\s*[\w.\[\]S]+\(.*\)\s*", code, re.S):
        return CLS_STRUCT
    return CLS_UNK


def classify_cond(masked_cond, raw_cond):
    """按 `and`（取最强）／`or`（取最弱）递归定类。

    直觉：`A and B` 只要有一条真验内容，这条断言就不是纯冒烟；`A or B` 只要有一条
    是弱路径，它就可能靠弱路径变绿 ⇒ 取最弱。
    """
    parts = _split_top_spans(masked_cond, _AND)
    if len(parts) > 1:
        return max((classify_cond(masked_cond[a:b], raw_cond[a:b]) for a, b in parts),
                   key=lambda c: _RANK[c])
    parts = _split_top_spans(masked_cond, _OR)
    if len(parts) > 1:
        return min((classify_cond(masked_cond[a:b], raw_cond[a:b]) for a, b in parts),
                   key=lambda c: _RANK[c])
    return _classify_atom(masked_cond, raw_cond)


def scan_conds(path):
    """扫出该文件里全部「标签＋条件」对（弱判据读数的输入）。

    返回 [(行号, 条件文本(抹白版), 条件原文), …]；与主判据**共用**同一套实参解析器。
    """
    src = io.open(path, encoding="utf-8", errors="replace").read()
    masked = _strip_str_comments(src)
    out = []
    for m in _calls(masked):
        spans, close = _split_args_spans(masked, m.end() - 1)
        if len(spans) < 2:
            continue
        a, b = spans[1]
        out.append((masked.count("\n", 0, m.start()) + 1, masked[a:b], src[a:b]))
    return out


def print_weak_ratio(files):
    """打印「弱判据占比」读数；返回**射程自检**是否通过（本读数唯一的判红通道）。"""
    total, n_unk = 0, 0
    per_cls = dict((c, 0) for c in CLS_ORDER)
    per_file = {}
    unknown = []
    for fn in files:
        n_weak = 0
        for line, mc, rc in scan_conds(os.path.join(TOOLS, fn)):
            cls = classify_cond(mc, rc)
            total += 1
            if cls == CLS_UNK:
                n_unk += 1
                snip = _squeeze(rc)[:80]
                unknown.append((fn, line, snip if snip else "（条件为空）"))
            else:
                per_cls[cls] += 1
            if cls in WEAK_CLS:
                n_weak += 1
        if n_weak:
            per_file[fn] = n_weak
    weak = sum(per_cls[c] for c in WEAK_CLS)
    strong = sum(per_cls[c] for c in (CLS_TEXT, CLS_STRUCT))
    pct = (100.0 * weak / total) if total else 0.0
    print()
    print("弱判据占比：弱 %d 条 / 共 %d 条 = %.1f%%   （强 %d 条 ｜ 未分类 %d 条）"
          % (weak, total, pct, strong, n_unk))
    print("  分类明细：" + " ｜ ".join("%s %d" % (c, per_cls[c]) for c in CLS_ORDER))
    top = sorted(per_file.items(), key=lambda kv: (-kv[1], kv[0]))[:7]
    print("  弱判据最多的器（Top %d）：%s"
          % (len(top), (" ｜ ".join("%s %d" % (f, n) for f, n in top)) if top else "（无）"))
    # ── 射程自检（唯一判红通道）：检的是「分类器自己有没有瞎」，不是「弱判据多不多」──
    if total == 0:
        print("FAIL 射程自检｜一条 ck 都没扫到（分母 0）⇒ 该读数无意义，⛔ 不许静默绿")
        return False
    if n_unk * 20 > total:                      # 严格 > 5%（整数比较，避开浮点边界）
        print("FAIL 射程自检｜未分类 %d / 共 %d = %.1f%% > 5%% ⇒ 分类器需要扩"
              "（前 %d 条样本如下，均未归入五类）"
              % (n_unk, total, 100.0 * n_unk / total, min(8, len(unknown))))
        for fn, line, snip in unknown[:8]:
            print("     · tools/%s:%d  %s" % (fn, line, snip))
    return n_unk * 20 <= total


def main():
    files = sorted(f for f in os.listdir(TOOLS)
                   if f.startswith("check_") and f.endswith(".py"))
    print("=" * 92)
    print("恒真断言普查（ck(…, True, …) · 判据 29ex）")
    print("=" * 92)
    print("  射程：tools/check_*.py %d 个 ｜ 例外表 %d 条" % (len(files), len(READING_OK)))
    bad, exc_used = [], set()
    for fn in files:
        for line, lab, cond in scan_file(os.path.join(TOOLS, fn)):
            key = next((k for k in READING_OK if k[0] == fn and lab.startswith(k[1])), None)
            if key:
                exc_used.add(key)
                print("  ⏭️ %s:%d 例外（%s）" % (fn, line, READING_OK[key][:40]))
            else:
                bad.append((fn, line, lab))
                print("  🔴 %s:%d ck(\"%s\", %s, …) ⇒ 恒真、永远绿" % (fn, line, lab[:52], cond))
    ghost = [k for k in READING_OK if k not in exc_used and k[0] in set(files)]
    print()
    print("汇总: 恒真 %d ｜ 例外命中 %d ｜ 幽灵例外 %d" % (len(bad), len(exc_used), len(ghost)))
    if ghost:
        for k in ghost:
            print("  ⚠️ 幽灵例外：%s ／「%s」已不存在 ⇒ 应删掉该例外登记" % k)
    # ⭐ 新读数（判据 29ey）：追加在既有行之后，⛔ 不打乱上面任何一行
    scope_ok = print_weak_ratio(files)
    if bad:
        print("\n⇒ 判据：`ck` 的第二个实参不得是字面量 True/1；请改成真条件，"
              "或登记进 READING_OK 并写清理由（负债表读数类）。")
    return 0 if not bad and not ghost and scope_ok else 1


if __name__ == "__main__":
    sys.exit(main())
