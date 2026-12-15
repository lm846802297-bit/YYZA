#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_branches_reread.py —— 🔴 分支点「回头精读」结构化核对（**数据驱动**）

⭐ 来历（主人要求）：「把之前的分支点也要**精读一下剧本**，看看有没有问题」。
   ⭐ 本器做**结构化**核对（⛔ 不靠读取窗口推断 · 判据 35dq），五类：
     ①每个 label 的**全部出口**（jump/call/return/full_restart，⛔ 排除注释）
     ②**独立结局**须 full_restart ＋ show_ending ＋ 结局记账
       （正常结局可由 `show_ending` 统一调用 `record_ending`；失败结局 ⛔ 不占 E 槽位 ⇒ 走 register_bad_end ＋ bad_end_screen · 判据 35ea）
     ③每个分支点在**定义文件之外**恰好被 call/jump 接线 1 次
     ④每个分支变量**有下游读取**（35do；代价型显式豁免）
     ⑤分支文案 ⛔ 不与主线既有旁白**重复**（35cs）

🔴🔴 2026-10-11 改造（主人批准「甲案」）—— 根因：**清单硬编码 ⇒ 覆盖面冻结**
   · 旧版把 INDEP／HOOKS(8)／VARS(8)／DUP_MAP(8) 四张表写死，打印语句直接取 `len()` ⇒
     「8 个分支点」是**表长**，⛔ 不是实装数。后果：第 9 个起（`d8_pause` → … → `n3_unwritten`，
     共 9 个）**从未被本器扫过**，而 `tools/check_doc_vs_impl.py` 报的是 17 ⇒ 两器口径不一致
     （8 vs 17）**不是有意分层**，就是登记表冻结。
   · 缺口实证（判据 35cs）：`script/n3_branch_unwritten.rpy:54` 与主线 `script/n3_vote.rpy:293`
     （`label n3_stuck` 的收束旁白）**逐字同句**，而该文件正落在未覆盖的 9 个里
     ⇒ 缺口不是纸面的，它**吞了一条真违规**。
   · ✅ 2026-10-11 已修（主人裁定「改这句文案」＋判据 35ei）：该句已改写为**不重复主线**的说法
     ⇒ 本器 ⑤ 的 n3 豁免**已撤**（豁免只剩「通用沉默符」1 条）；同时新建第 17 个专属门禁
     `tools/check_branch_n3_unwritten.py`（⛔ 不再靠本器一条豁免兜着）。
   · ✅ 现改为：universe **从文档 §6.2 表现场派生**（与 `tools/check_doc_vs_impl.py:102` 同源正则），
     再按 label **定义处**反查所属分支文件 ⇒ 新增分支点**自动纳入**，⛔ 不必手工回填清单。
   🔴 **35ur（2026-10-25）本器曾恒绿**：§6.2 表改成 label 名锚定（第 3 列 `L####`→`—`、第 4 列
     新增「所在 label」）后旧正则 0 命中 ⇒ 打印「分支点 0 个 ／ ✅ 0 个分支点未见问题」并 exit 0。
     ✅ 修：①双格式容错（新四列 ＋ 旧 `L####` 兜底）②**空集守卫**（0 行＝红）③**下限守卫**
     （< 10 个＝红）④第 4 列 anchor 必须真存在。
     （同族判据 35ef／35eh：⛔ 生成物／清单勿手搓。）

用法：python tools/check_branches_reread.py
退出码：0=通过 / 1=有问题
"""
import io
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ── 2026-10-26：`--json` 机读输出（模式照抄 `tools/_verify_progress_doc.py` L91-102＋L850-865）──
#   ⛔ 只登记、不改判：退出码语义仍是「0=通过 / 1=有问题」；
#   `--json` 只是把同一批事实再吐一遍成
#   `{"problems": N, "exempts": [...], "findings": [{kind,file,detail}], "log": "…"}`。
#   契约：① stdout 只有一个 JSON 对象（人工可读行**全部**收进 `log`）
#        ② `(problems == 0) == (rc == 0)`（可机器断言）
#        ③ 不带 `--json` 时行为**逐字节不变**（`log` 就是同一段输出）。
_JSON_MODE = "--json" in sys.argv
_REAL_STDOUT = sys.stdout
_JSON_LOG = io.StringIO()
_FINDINGS = []


def _add(kind, file, detail):
    """登记一条问题（结构化）。`detail` 与人类可读行**同一串**（⛔ 不另写一套文案）。"""
    _FINDINGS.append({"kind": kind, "file": file, "detail": (detail or "")[:200]})


def _problem(kind, file, msg):
    """问题的**唯一出口**：人类可读行进 `problems`，同时登记一条结构化 finding。"""
    problems.append(msg)
    _add(kind, file, msg)


def _finish(rc):
    """退出的**唯一出口**：`--json` 时把 JSON 吐到真 stdout（人工行已在 `log` 里）。"""
    if _JSON_MODE:
        sys.stdout = _REAL_STDOUT
        print(json.dumps({"checker": "check_branches_reread.py",
                          "problems": len(problems),
                          "exempts": exempts,
                          "findings": _FINDINGS,
                          "log": _JSON_LOG.getvalue()}, ensure_ascii=False))
    sys.exit(rc)


if _JSON_MODE:
    sys.stdout = _JSON_LOG

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
DOC = os.path.join(ROOT, "docs", "02_系统设计", "分支点可插性_逐条重审_20261010.md")

ALL = {}
for root, sub, fs in os.walk(G):
    sub[:] = [x for x in sub if x not in (".git", "__pycache__")]
    for f in fs:
        if f.endswith(".rpy") and not f.startswith("_"):
            p = os.path.join(root, f)
            ALL[os.path.relpath(p, G).replace("\\", "/")] = \
                io.open(p, encoding="utf-8", errors="replace").read().lstrip("\ufeff")


def code_only(t):
    """⛔ 排除注释行：注释里的 `renpy.full_restart()`／`call dX_point` ⛔ 不算代码事实。"""
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


def labels_of(s):
    """[(label 首行号, label 名)]"""
    return [(s[:m.start()].count("\n") + 1, m.group(1))
            for m in re.finditer(r"^label (\w+):", s, re.M)]


def seg_of(s, labs, k):
    """第 k 个 label 的 body（⛔ 到下一个 label 前为止），已去注释。"""
    ls = s.split("\n")
    end = labs[k + 1][0] - 1 if k + 1 < len(labs) else len(ls)
    return code_only("\n".join(ls[labs[k][0]:end]))


_STAGE_CODE = code_only(ALL.get("systems/stage.rpy", ""))
_SHOW_ENDING_RECORDS = bool(re.search(
    r"label show_ending\([^)]*\):.*?\$ record_ending\(layer",
    _STAGE_CODE, re.S))

problems = []
exempts = []

# ══ 派生 universe：文档 §6.2 调用点表 → (分支点 label, 主线文件, 锚) ══
if not os.path.exists(DOC):
    print("🔴 文档不存在：%s" % DOC)
    # ⚠️ 该分支不会走到下方「问题打印」段 ⇒ 此处登记只为让 `--json` 的
    #    `(problems == 0) == (rc == 0)` 契约在此路径也成立（人类可读输出零变化）。
    _problem("doc_missing", os.path.basename(DOC), "🔴 文档不存在：%s" % DOC)
    _finish(1)
doc = io.open(DOC, encoding="utf-8", errors="replace").read()
# 🔴 35ur（2026-10-25）：本器曾**恒绿**——§6.2 表在 2026-10-25 改成「label 名锚定」（第 3 列
#   由 `L####` 变 `—`，第 4 列新增「所在 label」），而本器只认旧格式 `| L(\d+) |` ⇒ ROWS=0
#   ⇒ POINTS=0 ⇒ 打印「分支点 0 个 / ✅ 0 个分支点未见问题」并 exit 0（阳性对照 rc=0 抓不到）。
# ✅ 双格式容错 ＋ **空集/骤降守卫**（派生不出行 ＝ 红，⛔ 不是 ✅）：
#   · 新格式（现行）：`| \`label\` | \`file.rpy\` | 锚 | \`所在label\` |`
#   · 旧格式（历史）：`| \`label\` | \`file.rpy\` | L#### |`
#   正则与 `tools/check_doc_vs_impl.py:102` 同源（本文件 docstring 一直这么声称，现才真同源）。
_ROWS_NEW = re.findall(
    r"\|\s*`(\w+)`\s*\|\s*`(\w+\.rpy)`\s*\|\s*([^|]*?)\s*\|\s*`(\w+)`\s*\|", doc)
_ROWS_OLD = re.findall(r"\|\s*`(\w+)`\s*\|\s*`(\w+\.rpy)`\s*\|\s*L(\d+)\s*\|", doc)
ROWS = [(t, f, "label `%s`" % w, w) for t, f, _pos, w in _ROWS_NEW]
if not ROWS:
    ROWS = [(t, f, "L%d" % ln, None) for t, f, ln in _ROWS_OLD]

# 🔴 下限守卫（35ur）：17 个分支点是实装现状（本文 §6.1）。派生数骤降＝表结构又变了，⛔ 不许静默绿。
MIN_POINTS = 10

DEF = {}
for rel, s in ALL.items():
    for _ln, name in labels_of(s):
        DEF.setdefault(name, []).append(rel)

BYNAME = {}
for rel in ALL:
    BYNAME.setdefault(os.path.basename(rel), rel)

if not ROWS:
    _problem("universe_empty", os.path.basename(DOC),
             "🔴 universe 派生 **0 行** —— `%s` §6.2 表格式与正则不符"
             "（旧式 `| L#### |` / 新式 label 锚定四列都不匹配）⇒ ⛔ 本器无从核对，"
             "⛔ 不许当通过（35ur：曾因此恒绿）" % os.path.basename(DOC))

POINTS = []          # [(target, 分支文件, 主线文件, 文档锚)]
for target, mainbase, tag, anchor in ROWS:
    own = DEF.get(target, [])
    if len(own) != 1:
        _problem("label_def_count", ", ".join(own) or None,
                 "分支点 `%s`：label 定义 %d 处（应恰好 1）%s"
                 % (target, len(own), own))
        continue
    main_rel = BYNAME.get(mainbase)
    if main_rel is None:
        _problem("main_file_missing", mainbase,
                 "分支点 `%s`：文档 §6.2 的主线文件 `%s` 在工作区不存在"
                 % (target, mainbase))
        continue
    if target in [p[0] for p in POINTS]:
        continue
    # 🔴 35ur：新格式第 4 列「所在 label」必须真在该主文件里存在（表腐坏/改名即红）
    if anchor is not None and not re.search(r"^label %s:" % re.escape(anchor),
                                            ALL.get(main_rel, ""), re.M):
        _problem("anchor_missing", main_rel,
                 "分支点 `%s`：文档 §6.2 第 4 列 `%s` 在 %s 里**不存在**"
                 "（表或剧本已改名）" % (target, anchor, main_rel))
    POINTS.append((target, own[0], main_rel, tag))

# 🔴 35ur 下限守卫：派生数骤降 ＝ 表又被改坏，⛔ 不许静默绿
if 0 < len(POINTS) < MIN_POINTS:
    _problem("too_few_points", os.path.basename(DOC),
             "🔴 分支点只派生 %d 个（下限 %d）—— §6.2 表可能又被改格式，"
             "请核对（35ur）" % (len(POINTS), MIN_POINTS))

BR_FILES = sorted({p[1] for p in POINTS})

# ── ① 每个 label 的全部出口 ──
# ⚠️ 保留的历史修复：出口正则原为 `^return\s*$` ⇒ ⛔ 匹配不到缩进 4 的 `    return`
#    （label body 一律缩进 4）⇒ 17 个正常 `return` 全被判「无出口」＝**假红**。✅ 用 `^\s*return\s*$`。
for rel in BR_FILES:
    s = ALL.get(rel)
    if s is None:
        _problem("file_missing", rel, "%s: 文件不存在" % rel)
        continue
    labs = labels_of(s)
    for k, (_ln, name) in enumerate(labs):
        seg = seg_of(s, labs, k)
        if not (re.search(r"(jump \w+|call \w+|^\s*return\s*$)", seg, re.M)
                or "renpy.full_restart()" in seg):
            _problem("no_exit", rel, "%s: label `%s` **无出口**" % (rel, name))

# ── ② 独立结局收尾（⛔ 不硬编码：凡代码里 full_restart 的 label 即独立结局）──
# 🔴 主人裁定 A/B 后分两类收尾（判据 35ea）：
#   ① 正常独立结局：record_ending(层号) ＋ show_ending(layer=层号)
#   ② 失败结局：⛔ 不调 record_ending（不占 E 槽位）⇒ 走 register_bad_end ＋ bad_end_screen
INDEP = []
for rel in BR_FILES:
    s = ALL.get(rel, "")
    labs = labels_of(s)
    for k, (_ln, name) in enumerate(labs):
        seg = seg_of(s, labs, k)
        if "renpy.full_restart()" not in seg:
            continue
        INDEP.append((rel, name))
        if "register_bad_end(" in seg:
            need = ["renpy.full_restart()", "register_bad_end(", "bad_end_screen"]
            miss = [x for x in need if x not in seg]
        else:
            need = ["renpy.full_restart()", "show_ending("]
            miss = [x for x in need if x not in seg]
            # show_ending 是 E1–E4 的统一记账入口；若中央 label 确实调用
            # record_ending(layer)，分支内不重复调用，避免一次结局写多次自动存档。
            if "record_ending(" not in seg and not (
                    "show_ending(" in seg and _SHOW_ENDING_RECORDS):
                miss.append("record_ending(或经 show_ending 统一记账)")
        if miss:
            _problem("ending_incomplete", rel,
                     "%s: 独立结局 `%s` 缺 %s" % (rel, name, "、".join(miss)))

# ── ③ 接线唯一（在**定义文件之外** call/jump 恰好 1 次）──
# ⚠️ 「定义文件之外」是必需的：`d7_branch_cost.rpy:137` 那处 `jump d7_cost_point`
#    是 bad_end_screen 返回 "retry" 后的**重试环**（⛔ 不是第二个接线点）。
for target, own, _main, _ln in POINTS:
    n, where = 0, []
    for rel, s in ALL.items():
        if rel == own:
            continue
        c = len(re.findall(r"^\s*(?:call|jump)\s+%s\b" % re.escape(target),
                           code_only(s), re.M))
        if c:
            n += c
            where.append("%s×%d" % (rel, c))
    if n != 1:
        _problem("wiring_count", own,
                 "分支点 `%s`：定义文件之外接线 %d 次（应 1）%s"
                 % (target, n, where))

# ── ④ 下游读取（变量从分支文件自己的 `default` 声明派生）──
VARS = {}
for rel in BR_FILES:
    for v in re.findall(r"^\s*default\s+(\w+_path)\b", ALL.get(rel, ""), re.M):
        VARS.setdefault(v, rel)
for var, own in sorted(VARS.items()):
    reads = 0
    for f2, s2 in ALL.items():
        if f2 == own:
            continue
        for m in re.finditer(r"\b%s\b" % re.escape(var), s2):
            ln = s2[:m.start()].count("\n") + 1
            line = s2.split("\n")[ln - 1]
            if re.search(r"\b%s\s*=" % re.escape(var), line) and "==" not in line:
                continue
            reads += 1
    if reads == 0:
        # 🔴 豁免**显式登记**（⛔ 不静默）：代价型分支＝「离开主线」，本就⛔ 无下游
        #    （判据 35do 明文豁免 · 见 docs/02_系统设计/分支点可插性_逐条重审_20261010.md §四）。
        if "cost" in var:
            exempts.append("分支变量 `%s`（%s）：代价型（离开主线）⇒ 无下游读取，35do 明文豁免"
                           % (var, own))
            continue
        _problem("no_downstream_read", own,
                 "%s: 变量 `%s` **无下游读取**（35do）" % (own, var))

# ── ⑤ 文案重复（分支文件 ↔ 文档 §6.2 指定的主线文件）──
# ⚠️ 2026-10-11 修：**通用沉默符**不算「重复旁白」——
#   `"（……）"` 是项目里高频使用的**无信息停顿标记**（d7_church.rpy 自身即 2 处）
#   ⇒ 分支里出现一次不构成「照抄主线」。豁免**显式登记**（⛔ 不静默）。
DUP_EXEMPT = {
    # ⚠️ 2026-10-11（35ei）：原第 2 条 `（木更津不需要我作答。礼拜堂里，只有沉默。）` **已撤**——
    #   主人裁定改文案，`script/n3_branch_unwritten.rpy` 那句已改写为不重复主线的说法
    #   ⇒ 它不再是「重复旁白」，⛔ 不留任何豁免（豁免本就该只剩通用沉默符这一条）。
    "（……）": "通用沉默符（无信息停顿标记）；主线 d7_church.rpy 自身即 2 处",
}
for target, own, main_rel, _ln in POINTS:
    nb = re.findall(r'^\s*"([^"]+)"', ALL.get(own, ""), re.M)
    nm = set(re.findall(r'^\s*"([^"]+)"', ALL.get(main_rel, ""), re.M))
    dup = [t for t in nb if t in nm and t not in DUP_EXEMPT]
    if dup:
        _problem("dup_narration", own,
                 "%s: 与 %s **重复 %d 条旁白** %s"
                 % (own, main_rel, len(dup), dup[:3]))
    for t in nb:
        if t in nm and t in DUP_EXEMPT:
            e = ("重复旁白 `%s`（分支文件 %s ↔ 主线 %s）：%s"
                 % (t, own, main_rel, DUP_EXEMPT[t]))
            if e not in exempts:
                exempts.append(e)

print("=" * 96)
print("分支点回头精读核对（🔴 数据驱动：universe 由 `%s` §6.2 表现场派生）"
      % os.path.basename(DOC))
print("=" * 96)
print("  分支点 %d 个 ｜ 分支文件 %d 个 ｜ 分支变量 %d 个 ｜ 独立结局 %d 个"
      % (len(POINTS), len(BR_FILES), len(VARS), len(INDEP)))
for t, own, main_rel, tag in POINTS:
    print("     · %-22s %-26s 主线 %-24s（文档 %s）" % (t, own, main_rel, tag))
if exempts:
    print("  ⚠️ 显式登记豁免 %d 条（⛔ 非静默）：" % len(exempts))
    for e in exempts:
        print("     %s" % e)
if problems:
    print("  ⛔ 问题 %d 条：" % len(problems))
    for x in problems[:20]:
        print("     %s" % x)
else:
    print("  ✅ **%d 个分支点未见问题**" % len(POINTS))
    print("     （出口齐全／独立结局收尾正确／接线唯一／下游回响齐备／零重复）")
# 🔴 退出：`--json` ⇒ 同一份事实机读吐一遍（`problems` 与 rc 语义严格一致）
_finish(0 if not problems else 1)
