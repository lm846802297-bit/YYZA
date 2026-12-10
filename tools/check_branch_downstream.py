#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branch_downstream.py —— 🔴 **分支必须有「下游回响」**

⭐ 来历（主人提出问题）：「你加分支点是不是也要考虑**分支之后的剧情**」
   ⇒ 取证发现我 6 个分支变量**全部零读取**（赋值有、读取无）＝「**选完就忘**」。
   ⚠️ 这与「真分支」差一层：**选择没有回响**（判据 35dc 的延伸）。

⭐ 判据：**每个分支状态变量，须在「分支所在文件之外」被读取 ≥1 次**——
   即：选择**留下状态** ⇒ **下游场景据此变化**（NPC 记得／场景不同／追记）。
   ⛔ 例外：**代价型分支**（已走独立结局 ⇒ 无下游，合理）须在本表登记豁免。

核：
  ① 分支变量清单（从 `*_branch_*.rpy` 的 `default` 收集）
  ② 每个变量在**其他文件**的读取次数 ≥1（或已登记豁免）
  ③ 回响文案自检（C3 无数字／C4 无机制词／35dk 无假线索／Q-I 无禁词）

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

# ⛔ 豁免登记（须写明理由）
EXEMPT = {
    "d7_cost_path": "代价型分支——选「skip」已走独立结局（full_restart），无下游",
    # 🔴 29ex（2026-10-25 · 存在性判据普查，已删一条**幽灵豁免**）：
    #   原有一条 `"n3_unwritten_done": "A1 专属结局标记……无下游"`。
    #   实测：① 变量本身是**终点标记** `$ n3_unwritten_done = True`，语义上确实无需下游；
    #        ② 但它**根本不在本器射程**——VARS 只收集 `default (\w*(?:path|choice|branch)\w*)`，
    #           而 `n3_unwritten_done` 不含 path/choice/branch ⇒ 从未被枚举、从未被判定。
    #   ⇒ 那条豁免永远用不上＝**幽灵登记**（凭旧记忆放着，看似"已知可解释"）。
    #   正解：删掉；将来若把它纳入射程，再按真判据登记（本条卫生检查会拦住新的幽灵条目）。
}

# 回响文案的禁用形态
BAD_PATTERNS = [
    (r"\d+\s*[／/]\s*\d+|共\s*\d+", "C3 数字"),
    (r"(层|flag|机制|解锁|路线)", "C4 机制词"),
    (r"(只有一扇|我没有数|过吗？|移到别处)", "🔴 假线索（35dk）"),
    (r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现我知道|我明白)", "Q-I 禁词"),
    (r"(凶手是|真凶|主谋是)", "剧透"),
]

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── 收集全部文件 ──
ALL = {}
for root, sub, fs in os.walk(G):
    sub[:] = [x for x in sub if x not in (".git", "__pycache__")]
    for f in fs:
        if f.endswith(".rpy") and not f.startswith("_"):
            p = os.path.join(root, f)
            ALL[os.path.relpath(p, G).replace("\\", "/")] = \
                io.open(p, encoding="utf-8", errors="replace").read()

# ── ① 收集分支变量 ──
VARS = {}
for rel, s in ALL.items():
    if "branch" not in os.path.basename(rel):
        continue
    for m in re.finditer(r"^default (\w*(?:path|choice|branch)\w*)\s*=", s, re.M):
        VARS[m.group(1)] = rel

print("=" * 88)
print("分支下游回响检查")
print("=" * 88)
print("  分支文件变量 %d 个" % len(VARS))

# ── ② 每个变量须有下游读取 ──
for var, own in sorted(VARS.items()):
    reads = []
    for f2, s2 in ALL.items():
        if f2 == own:
            continue
        for m in re.finditer(r"\b%s\b" % re.escape(var), s2):
            ln = s2[:m.start()].count("\n") + 1
            line = s2.split("\n")[ln - 1]
            if re.search(r"\b%s\s*=" % re.escape(var), line) and "==" not in line:
                continue
            reads.append((f2, ln))
    if var in EXEMPT:
        # ⭐ 29ex（2026-10-25 · 存在性判据普查）：原来这里是 `ck(..., True, ...)`
        #   ⇒ **恒真断言**，永远绿、什么都没验证。改为真判据两条：
        #   ① 豁免**仍成立**（下游读取仍为 0；一旦有下游读取，豁免就该删）
        #   ② 豁免条目**写了理由**（≥8 字，⛔ 空串占位）
        ck("②%s 豁免仍成立（下游读取 0，否则删豁免）" % var, not reads, "n=%d" % len(reads))
        ck("②%s 豁免理由非空（≥8 字）" % var, len(EXEMPT[var].strip()) >= 8, EXEMPT[var][:40])
        print("  ⏭️ %-16s 豁免（%s）" % (var, EXEMPT[var][:44]))
    else:
        ck("②%s 有下游读取（≥1）" % var, bool(reads), "n=%d" % len(reads))
        print("  %s %-16s 下游读取 %d 处" % ("✅" if reads else "🔴", var, len(reads)))

# ②·补 豁免表自身卫生（⛔ 幽灵豁免：登记了已不存在的变量，等于凭旧记忆放着）
_G = sorted(set(EXEMPT) - set(VARS))
ck("②豁免表无幽灵条目（键 ⊆ 现存分支变量）", not _G, str(_G))


# ════════════════════════════════════════════════════════════════════════════
# ②·值 🔴 **值级下游检查**（2026-11-14 新增）
#
# ⭐ 来历（主人 2026-11-14 提问「Label Graph 的 menu 边抓法能否移植」）：
#    renpy-magic VSCode 扩展的 Label Graph 抓「label 节点 ＋ jump/menu/fall-through 边」；
#    移植其 menu 选项边思路 ⇒ 我们补一个现有检查器都缺的维度——
#    **变量级「有读取」≠ 值级「每个值都有判定」**。
#
# 🔴 判据：分支变量 var 的每个**赋值值** v（`$ var = "v"`），须在**其他文件**有对应的
#    **读取判定**（`if var == "v"` / `elif var == "v"` / `getattr(store,"var",None) == "v"`）。
#    ⛔ 否则＝**值级死路**：玩家选了 v，下游却无任何场景据此变化（选完就忘的值版本）。
#
# ⭐ 豁免1：赋值点**3 行内紧跟 `jump`** ⇒ 该值直接跳结局/收束，无需下游判定
#    （实证：`d0_prologue_path = "back"` 后紧跟 `jump d0_prologue_ending_back`，
#    d0_detective.rpy 不判 "back" 是合理的——它走独立结局）。
# ⭐ 豁免2：赋值点**3 行内紧跟 `return`** ⇒ 值级隐式回主线（2026-11-14 主人裁定 · 做法B）
#    （实证：`d7_cost_path` 由 `call` 进入（d7_church.rpy:82），attend 后 return ⇒ 回到
#    call 之后继续主线（集会讲义），主线本身就是 attend 的下游；skip 走 jump 坏结局，
#    二者构成 attend=主线/skip=代价的对偶。⛔ 不为满足检查器而制造剧情。）
# ════════════════════════════════════════════════════════════════════════════

# 1) 收集每个分支变量的 (赋值值 → [赋值文件:行号])
VAR_VALUES = {}   # var -> {value: [(file, lineno), ...]}
for var, own in VARS.items():
    val_map = {}
    for f2, s2 in ALL.items():
        if f2 != own:
            continue   # 值级只看**定义文件内**的赋值（与其他文件无关）
        lines2 = s2.split("\n")
        for m in re.finditer(r'\$\s*%s\s*=\s*"([^"]+)"' % re.escape(var), s2):
            ln = s2[:m.start()].count("\n") + 1
            v = m.group(1)
            val_map.setdefault(v, []).append((f2, ln, lines2[ln - 1] if ln <= len(lines2) else ""))
    if val_map:
        VAR_VALUES[var] = val_map

print("  值级：共 %d 个分支变量有字符串赋值" % len(VAR_VALUES))

# 2) 对每个 (var, value)，查「其他文件」的读取判定
def _value_reads_in_other(var, value, own):
    """在**除定义文件外**的文件里，查 var 被判定为 value 的读取点数。

    兼容形态：
      `if var == "value"` / `elif var == "value"`
      `if getattr(store, "var", None) == "value"`（本仓 2026-11 实证形态）
      `if var is "value"`（少用但合法）
    """
    pat_read_eq = re.compile(
        r'(?:\b%s\s*(?:==|is)\s*"([^"]+)"' % re.escape(var) +
        r'|getattr\s*\(\s*store\s*,\s*["\']%s["\']\s*,[^)]*\)\s*(?:==|is)\s*"([^"]+)"' % re.escape(var) +
        r')'
    )
    reads = []
    for f2, s2 in ALL.items():
        if f2 == own:
            continue
        for m in pat_read_eq.finditer(s2):
            v1 = m.group(1) or m.group(2)
            if v1 == value:
                ln = s2[:m.start()].count("\n") + 1
                reads.append((f2, ln))
    return reads


def _has_jump_within_3(own, lineno, src):
    """赋值点后 3 行内是否紧跟 `jump`（值级直跳结局豁免）。"""
    lines3 = src.split("\n")[lineno - 1: lineno + 2]
    return any(re.match(r'\s+jump\s+', l) for l in lines3)


def _has_return_within_3(own, lineno, src):
    """赋值点后 3 行内是否紧跟 `return`（值级隐式回主线豁免）。

    ⭐ 2026-11-14 主人裁定（做法B）：若 d7_cost_point 由 `call` 进入
    （实证 d7_church.rpy:82），赋值 attend 后 return ⇒ 回到 call 之后继续主线
    （集会讲义本身），这就是 attend 的下游——只是没写成显式 if 判定。
    ⛔ 不算死路，豁免。skip 后紧跟 jump 则由 _has_jump_within_3 豁免。
    """
    lines3 = src.split("\n")[lineno - 1: lineno + 2]
    return any(re.match(r'\s+return\b', l) for l in lines3)


value_dead = []
value_exempt_jump = []
value_exempt_return = []
for var, val_map in sorted(VAR_VALUES.items()):
    own = VARS[var]
    for v, sites in sorted(val_map.items()):
        reads = _value_reads_in_other(var, v, own)
        if reads:
            ck("②值%s=%r 有值级下游判定（≥1）" % (var, v), True, "n=%d" % len(reads))
        else:
            # 豁免：所有赋值点都「3行内 jump」⇒ 值级直跳结局
            src = ALL.get(own, "")
            all_jump = all(_has_jump_within_3(own, ln, src) for _, ln, _ in sites)
            all_return = all(_has_return_within_3(own, ln, src) for _, ln, _ in sites)
            if all_jump:
                value_exempt_jump.append((var, v))
                print("  ⏭️ %-18s = %-8r 值级直跳结局（赋值后紧跟 jump，无下游判定合法）"
                      % (var, v))
            elif all_return:
                value_exempt_return.append((var, v))
                print("  ⏭️ %-18s = %-8r 值级隐式回主线（赋值后紧跟 return，call 后主线即其下游）"
                      % (var, v))
            else:
                value_dead.append((var, v, sites[0]))
                print("  🔴 %-18s = %-8r 值级死路：赋值于 %s:%d，无其他文件判定、也无紧跟 jump/return"
                      % (var, v, sites[0][0], sites[0][1]))

ck("②值级无死路（每个赋值值都有下游判定或 jump/return 豁免）",
   not value_dead, str(value_dead[:3]))

# ── ③ 回响文案自检 ──
#    取「分支回响」块内的旁白/台词
bad_texts = []
for rel, s in ALL.items():
    for m in re.finditer(r"\[分支回响[^\]]*\](.*?)(?=\n    # ═|\n    if |\n    return|\Z)",
                         s, re.S):
        block = m.group(1)
        for mm in re.finditer(r'^\s*(?:"([^"]+)"|(\w+)\s+"([^"]+)")', block, re.M):
            t = mm.group(1) or mm.group(3) or ""
            if not t:
                continue
            for pat, why in BAD_PATTERNS:
                if re.search(pat, t):
                    bad_texts.append((rel, why, t[:44]))
ck("③回响文案自检（C3/C4/35dk/Q-I/剧透）", not bad_texts, str(bad_texts[:2]))
if bad_texts:
    for rel, why, t in bad_texts[:5]:
        print("  🔴 %s ← %s ｜ %s" % (rel, why, t))


# ── ④ 🔴 「原作文风」断言（2026-10-10 主人提醒）──
#    ⭐ 原作风骨：
#       【麦卡托】爱用语气词（啊／吧／嘛／啰／哪）＋挑衅俏皮＋短句口语
#                 ⛔ 不用破折号抒情、⛔ 不说哲思
#       【辻村】口语直率＋爱用（嘛／啦／啰／吧）＋带点牢骚
#    ⚠️ 我已踩过：24 条回响里 14 条**无语气词**（如「留在原地，也是一种判断。」
#       ——完全不像麦卡托，倒像旁白的哲思）
#    ✅ 断言：回响块里的 **NPC 台词必须带语气词**。
MOOD = "啊吧嘛啰哪呢啦呀哦嗯哟"
SPEAKERS = ("makkato", "tsujimura", "kisarazu", "yugao", "hori",
            "sugihiko", "yamabe", "hisae")
_style_bad = []
_style_seen = {}
# ⚠️ 2026-10-10 修两处自身缺陷：
#   ① **块正则被截断**：原终止标记含 `\n    if ` ⇒ 在**第二个 if 处**就停
#      ⇒ 后面的分支全漏检（阳性对照因此假绿！）
#      ✅ 改为只认「下一个 [分支回响」或段末
#   ② **判据过刚**：原要求「每条 NPC 台词都带语气词」——但麦卡托原作里
#      也有不带语气词的短句（「不，不是。」「我是麦卡托鲇。」）
#      ✅ 改为「**该 NPC 在本次回响里的整段台词，至少一条带语气词**」
#      （全段书面 ⇒ 不像这个人说话）
# ⚠️ 2026-10-10 修**真根因**：原用 lookahead `(?=\n    # ═|…)` 划块边界，
#    但回响块的**第 5 行就是** `    # ══════…`（分隔线）⇒ 立刻终止
#    （实测只抓到 161 字符、**0 条台词** ⇒ 阳性对照假绿！）
# ✅ 正解：**按缩进块扫描**（从 `[分支回响` 行起，取连续 ≥8 空格缩进的行）
def _blocks_by_marker(text, marker):
    """从含 marker 的行起，扫到「下一个 marker」或文件末（⛔ 不看缩进）。

    ⚠️ 为什么不看缩进：回响块的**标记行、注释、`if` 全都缩进 4**，
       而台词缩进 8 ⇒ 按缩进切块会在注释处立刻停（我踩过，导致假绿 2 次）。
    ⭐ 且调用方须**自证**「扫到台词数 > 0」，否则断言是摆设。
    """
    lines = text.split("\n")
    out = []
    i = 0
    while i < len(lines):
        if marker in lines[i]:
            body = []
            j = i + 1
            _seen_code = False
            while j < len(lines):
                if marker in lines[j]:
                    break
                _l = lines[j]
                # ⭐ 边界＝**块内的收尾分隔线**：`    # ═…`，且**前面已收集到代码**
                #    ⇒ 精确圈住本回响块；⛔ 不越界到后面的既有台词
                #    （⚠️ 我前面试过 4 版边界，这是唯一同时满足
                #      「扫得到台词」＋「不误伤既有原文」的）
                if re.match(r"^    # ═{6,}\s*$", _l) and _seen_code:
                    break
                if _l.strip() and not _l.strip().startswith("#"):
                    _seen_code = True
                body.append(_l)
                j += 1
            out.append("\n".join(body))
            i = j
        else:
            i += 1
    return out


# ✅ **最终判据**（第 6 版）：以 `getattr(store, "…_path"…)` 的行为锚，
#    往下取 **12 行**内的 NPC 台词 ⇒ 只覆盖「分支回响」，
#    ⛔ 不越界到后面的既有原讲义（我前 5 版都栽在边界上）。
# ✅ **最终判据**（第 7 版）：⛔ 停止「靠扫描推断回响范围」——
#    前 5 版失败的共同根因是「回响与既有文本**物理相邻**」（同函数、紧挨着），
#    任何窗口/边界推断都会越界或漏检。
#    ✅ **正解：显式标记** `# [回响BEG] … # [回响END]`，只判标记之间。
#    ⭐ 通用做法（同 kanban/gen 的 AUTO-INDEX 块）：机器判据须有**显式边界**。
for rel, s in ALL.items():
    for _m in re.finditer(r"# \[回响BEG\](.*?)# \[回响END\]", s, re.S):
        _seg = _m.group(1)
        for mm in re.finditer(r'^\s*(\w+)\s+"([^"]+)"', _seg, re.M):
            sp, line = mm.group(1), mm.group(2)
            if sp not in SPEAKERS:
                continue
            _style_seen[sp] = _style_seen.get(sp, []) + [line]
            if len(line) < 15:
                continue
            if not any(ch in line for ch in MOOD):
                _style_bad.append("%s: %s" % (sp, line[:38]))

_style_n = sum(len(v) for v in _style_seen.values())
ck("④断言自证（扫到台词数 > 0）", _style_n > 0, "n=%d" % _style_n)
ck("④原作文风（长句须带语气词·逐行判）", not _style_bad, str(_style_bad[:3]))
if _style_bad:
    for _x in _style_bad[:6]:
        print("  🔴 %s" % _x)

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)