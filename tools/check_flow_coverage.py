#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_flow_coverage.py —— 全库静态流程/覆盖率分析（2026-10-14 新增 · 主人 m00682「第 2 条」）

【为什么需要它】
现有的器管的是**点的存在性**，不管**流的连通性**：
  · `check_jump_label_define.py`  ：jump/call 的目标**是否存在**、label 有无重名
  · `check_branch_logic.py`       ：layer 门 与 vote 分支的**条件互斥**（BL-1/2/3，只覆盖状态机那一支）
  · `check_branch_*.py`（15 个）  ：**已登记**的那些分支逐条断言
⛔ 但「某段剧情／某个 label／某个选项，从 `start` 出发到底走不走得到」没人管 —— 这正是
主人要的「死路检测」：分支写了没接线、选项指向的内容永远进不去、内容只在 fallthrough 里被"顺带"执行。

【Ren'Py 语义（本器成立的前提，取证于 SDK 8.5.3 源码）】
1. 脚本是**一条线性语句流**，`label` 只是标记（`renpy/ast.py` Label 节点）；一段 label 体
   结束若没有 `jump`/`return`，控制流**继续往下一条语句**（可能已进入下一个 label）。
2. `menu` 语句编译为 `choices.append((label, condition, i))` 再调
   `renpy.exports.menu(...)`，返回值是该选项在 `self.items` 里的**下标**，
   随后 `next_node(self.items[choice][2][0])`（`renpy/ast.py:1788-1830`）⇒ 选项 = 一条出边。
3. `config.label_callback` 在**每次进入 label** 时被调用（`renpy/ast.py:1151`）⇒ 可供动态取证。

4. `menu` 选项体执行完，控制流**回到 menu 语句之后**（`renpy/ast.py:1827-1830`）
   ⇒ 「选项体里没有 jump/return」**是正常形态**（VN 里绝大多数选项就是改个 flag 再汇回），
   ⛔ 不可当缺陷判（本器第一版立此判据＝假红 307 处，已废）。

【判据（机器可判）】
  FC-1a `真候选·不可达 label`：非探针文件、未被任何字符串字面量提及、从入口/屏幕接线 BFS 不到。
  FC-1b `warp 专用入口`：`_` 前缀或文件名含 probe 的 label 进不来（按设计用 `--warp`）⇒ 信息级。
  FC-1c `pending_ 待接线`：按项目 `pending_` 约定预留、尚无接线 ⇒ 信息级（是待办不是 bug）。
  FC-2a `仅隐式流可达`：无任何显式指向，只因落在脚本顺序里被"顺带"执行 ⇒ 接线可疑候选。
  FC-2b `字符串接线候选`：label 名以字面量出现在数据表/字典里（如 `"jump_label": "x"`）
        ⇒ 大概率由 `renpy.jump(表项)` 动态跳转，⛔ 不算不可达（只列上让人确认接线真的跑通）。
  FC-2c `expression 拼接候选`：`call expression "nohu_ev_" + _nev` 这种前缀保留字面量
        （实测 `nohu_ending_main.rpy:93`）⇒ 同名前缀的 label 不算不可达。
  FC-4 `跨文件隐式流`：把「文件末尾无终止语句」当作顺序流进入下一文件时新增的可达 label
       ⇒ 依赖脚本加载顺序的脆弱接线，单独标出（⛔ 不混进 FC-1）。
  ⛔ 已废弃判据（自证记一笔）：第一版有 FC-3「menu 选项体无出边 ⇒ 死路」，实测假红 **307 处**
     —— 因为 Ren'Py 的 menu 选完会顺序流回 menu 之后，"没有 jump/return" 是 VN 的**正常形态**
     （选项多半只改个 flag 再汇回）。⇒ 判据删除，⛔ 不再以"选项体无出边"判缺陷。

【用法】
    python tools/check_flow_coverage.py              # 全量（默认只列前 40 条/类）
    python tools/check_flow_coverage.py --all        # 列全
    python tools/check_flow_coverage.py --root X     # 换根（阳性对照/自检用）
    python tools/check_flow_coverage.py --allowlist F # 换豁免表（阳性对照用）
    python tools/check_flow_coverage.py --selftest   # %TEMP% 迷你树自证（⛔ 不碰项目、不跑游戏）
退出码：0 = 无未登记新候选且豁免表自证通过；1 = 有新候选或豁免失效（须人工复核）；2 = 射程为空

【登记制豁免（判据自证）】`tools/flow_coverage_allowlist.json`＝{label: {why, ref, date}}。
    ⛔ 登记后**每次都会复查**：若登记项本次**已可达**或**全库已无此 label** ⇒ 报「豁免失效」并 rc=1
    （⛔ 不允许「登记后永不复查」——那是把门禁变成橡皮图章）。
"""
import io
import json
import os
import re
import shutil
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ALLOWLIST = os.path.join(HERE, "flow_coverage_allowlist.json")
sys.path.insert(0, HERE)
import wb_io  # noqa: E402  （自检/对照写 fixture 一律走它 ⇒ 写后强制校验）
from safe_rmtree import cleanup_safe, remove_safe, rmdir_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree


def _write_fixture(path, obj):
    """写对照/自检用的 JSON fixture（⛔ 只写 %TEMP%，⛔ 不写工作区）。

    走 `wb_io.write_checked`：原子写（.tmp_wb + os.replace）＋ 写后校验（行尾纯净／非空），
    失败自动回滚并 raise ⇒ 满足 `check_write_guard.py` 对「会写盘的新脚本」的硬要求。
    """
    wb_io.write_checked(path, json.dumps(obj, ensure_ascii=False, indent=2), "\n")

ENTRIES = ("start", "splashscreen", "main_menu", "after_load",
           "before_main_menu", "quit", "game_over")

RE_LABEL = re.compile(r"^label\s+([A-Za-z_][\w.]*)\s*(?:\([^)]*\))?\s*:", re.M)
RE_MENU = re.compile(r"^(\s*)menu\b([^:]*):\s*$")
RE_JUMP = re.compile(r"\bjump\s+(expression\s+)?([A-Za-z_][\w.]*)?")
RE_CALL = re.compile(r"\bcall\s+(?:screen\s+)?(expression\s+)?([A-Za-z_][\w.]*)?")
RE_ACTION = re.compile(r"\b(Jump|Call|ShowMenu|Return)\s*\(\s*([^)]*)\)")
RE_RENPY_JUMP = re.compile(r"\brenpy\.(jump|call|call_in_new_context|invoke_in_new_context)\s*\(\s*([^)]*)\)")
# 逐行口径的**调用起点**匹配：`renpy.call_in_new_context("X",\n  pair_id=…)` 跨行 ⇒ 上面那条单行正则
# 整条漏掉（2026-10-15 实证：after_contradiction_complete / after_puzzle_complete 假红）。
# ✅ 起点 ＋ 本行剩余（无引号时再看下一行）取第一个字面量。
RE_RENPY_JUMP_OPEN = re.compile(
    r"\brenpy\.(jump|call|call_in_new_context|invoke_in_new_context)\s*\(([^\n]*)")
# 开发/自测/演示**文件**判据：必须是独立词（⛔ 别用裸子串 `"test" in b`——`testimony` 会中）
DEV_FILE_RE = re.compile(r"(?:^|[_\-.·])(?:tests?|probe|bench|demo)(?:[_\-.]|$)")


def strip_comment(line):
    """去掉行尾注释（⛔ 不碰引号内的 #）。"""
    out = []
    q = None
    i = 0
    while i < len(line):
        c = line[i]
        if q:
            out.append(c)
            if c == "\\" and i + 1 < len(line):
                out.append(line[i + 1])
                i += 2
                continue
            if c == q:
                q = None
        else:
            if c in "\"'":
                q = c
                out.append(c)
            elif c == "#":
                break
            else:
                out.append(c)
        i += 1
    return "".join(out)


def read_lines(path):
    with io.open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
        raw = f.read()
    eol = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"), eol


def _first_literal(arg):
    """取实参表里**第一个**字符串字面量名（`renpy.call("X", a=1)` 也认）。
    ⛔ 旧写法要求「整个实参表恰好是一个引号名」⇒ `call_in_new_context("X", pair_id=…)` 全漏（2026-10-15 实证）。"""
    m = re.match(r"""^\s*["']([A-Za-z_][\w.]*)["']""", arg)
    return m.group(1) if m else None


WIRING_KEYS = ("jump_label", "on_click", "label", "jump", "goto", "target", "branch", "route")


def _is_wiring_key(k):
    """容器键是否表示「跳转目的地」（数据表接线线索）。
    ⛔ 别只认固定几个：`"wrong_branch": "d2_retro_wrong_rf1"` 这种键名变体会让 4 个 label 假红（2026-10-15 实证）。"""
    k = k.lower()
    return k in WIRING_KEYS or k.endswith(("_label", "_jump", "_branch", "_target", "_goto", "_route"))


def _owner_of(lines, idx0):
    """返回包含第 idx0 行的 label 名；⛔ 只认「最近一个**列 0** 语句是 label」且本行有缩进。
    旧写法「最近一个更早的 label」会把 label 之后的 `init python:`/`screen` 块误算进 label 体内
    ⇒ `def` 里的 `renpy.call("X")` 被当成死 label 的条件跳转而漏报（2026-10-15 实证 courtroom_rebuttal）。"""
    if not lines[idx0][:1].isspace():
        return None
    for j in range(idx0 - 1, -1, -1):
        code = strip_comment(lines[j])
        if not code.strip() or code[:1].isspace():
            continue
        m = re.match(r"^label\s+([A-Za-z_][\w.]*)\s*(?:\([^)]*\))?\s*:", code)
        return m.group(1) if m else None
    return None


def scan(root):
    """→ files[label 顺序] / labels{name:(file,lineno)} / body{name:文本} / 统计"""
    game = os.path.join(root, "YYZA", "game")
    files = []
    for dirpath, dirnames, filenames in os.walk(game):
        dirnames[:] = [d for d in dirnames if d not in ("cache", "saves", "bytecode", "tl")]
        for fn in filenames:
            if fn.endswith(".rpy"):
                files.append(os.path.relpath(os.path.join(dirpath, fn), root))
    files.sort(key=lambda p: p.replace("\\", "/"))

    labels = {}      # name -> (rel, lineno)
    bodies = {}      # name -> [行…]（含后续同文件行，直到下一个 label）
    order = []       # label 出现顺序（脚本顺序近似）
    stats = {"files": 0, "lines": 0, "menus": 0, "options": 0, "jumps": 0,
             "calls": 0, "dynamic": 0, "returns": 0, "menu_no_exit": [],
             "menu_objs": [], "menu_empty": [], "strlit": set(), "screen_refs": set(),
             "dyn_literals": set(), "instr_targets": set(), "dyn_sites": []}
    refs = {}        # target -> [来源描述]
    strlit = set()   # 全库字符串字面量（动态接线线索）
    screen_raw = set()   # label 体外的跳转目标（screen action / renpy.jump / init python）
    dyn_lit = set()      # `jump/call expression "前缀" + 变量` 里的字符串前缀/后缀
    instr = set()        # 指令字符串接线：`"on_click": "call xxx"` 里的 xxx
    dyn_sites = []       # 静态解析不出的动态目标点（盲区披露）

    for rel in files:
        lines, _ = read_lines(os.path.join(root, rel))
        stats["files"] += 1
        stats["lines"] += len(lines)
        # ── 全局扫描（⛔ 不限 label 体内：screen 块 / init python 都在体外） ──
        for idx0, raw in enumerate(lines):
            code = strip_comment(raw)
            if not code.strip():
                continue
            # 字符串字面量线索：⛔ 2026-10-15 修——原实现收「整行任何字符串」⇒ 资产名/flag 只要
            # 与 label 重名就洗白候选（实测最小反例 `$ play_bg("search_agency")`）。
            # ✅ 改为**只在容器值位置**认（键名白名单），并在报告里给出字符串所在行。
            for km in re.finditer(
                    r"""["']([A-Za-z_]\w*)["']\s*:\s*["']([A-Za-z_][\w.]*)["']""", code):
                if not _is_wiring_key(km.group(1)):
                    continue
                strlit.add(km.group(2))
                stats.setdefault("strlit_lines", {}).setdefault(km.group(2), (rel, idx0 + 1))
            # 指令字符串接线：整个字符串是一条 `call/jump 目标`
            for sm in re.finditer(r"""["']([^"']*)["']""", code):
                im = re.match(r"^\s*(?:call|jump)\s+([A-Za-z_][\w.]*)\s*$", sm.group(1))
                if im:
                    instr.add(im.group(1))
            for em in re.finditer(r"\b(?:jump|call)\s+expression\b([^\n]*)", code):
                tail = em.group(1)
                for lm in re.finditer(r"""["']([A-Za-z_][\w.]*)["']""", tail):
                    dyn_lit.add(lm.group(1))
                if '"' not in tail and "'" not in tail:
                    dyn_sites.append("%s:%d %s" % (rel, idx0 + 1, code.strip()))
            for m in RE_ACTION.finditer(code):
                if m.group(1) in ("Jump", "Call", "ShowMenu"):
                    lit = _first_literal(m.group(2))
                    if lit:
                        screen_raw.add(lit)
                    elif re.match(r"^[A-Za-z_]", m.group(2).strip()):
                        dyn_sites.append("%s:%d %s" % (rel, idx0 + 1, code.strip()))
            for m in RE_RENPY_JUMP_OPEN.finditer(code):
                arg = m.group(2)
                if '"' not in arg and "'" not in arg and idx0 + 1 < len(lines):
                    arg = arg + "\n" + strip_comment(lines[idx0 + 1])
                tgt = _first_literal(arg)
                if tgt:
                    # ⚠️ 不能立刻算「接线」：若它落在**不可达 label 体内**，就是死内容里的死跳转，
                    #    当成入口会把二级死内容整条洗白（2026-10-15 实证）⇒ 先记点，marks 之后再判归属。
                    # ⚠️ 归属必须按「列 0 结构行」判（_owner_of）：init python 里的 def 不算 label 体内。
                    stats.setdefault("renpy_jump_sites", []).append((rel, idx0, tgt))
                elif re.match(r"^[A-Za-z_]", arg.strip()):
                    dyn_sites.append("%s:%d %s" % (rel, idx0 + 1, code.strip()))
        # 该文件的 label 位置（行号 0 基）
        marks = []
        for i, ln in enumerate(lines):
            m = re.match(r"^label\s+([A-Za-z_][\w.]*)\s*(?:\([^)]*\))?\s*:", ln)
            if m:
                marks.append((i, m.group(1)))
        # renpy.jump("X") 归属判定（2026-10-15 加）：
        #   · label 体外（screen 块 / init python）⇒ **静态接线**，照认入口；
        #   · label 体内 ⇒ **条件接线**：只有所在 label 可达时才算入口（否则＝死内容里的死跳转）。
        for srel, sidx, tgt in stats.get("renpy_jump_sites", []):
            if srel != rel:
                continue
            owner = _owner_of(lines, sidx)
            if owner is None:
                screen_raw.add(tgt)
            else:
                stats.setdefault("body_jumps", {}).setdefault(owner, set()).add(tgt)
        for idx, (i, name) in enumerate(marks):
            end = marks[idx + 1][0] if idx + 1 < len(marks) else len(lines)
            full = name if "." not in name else name
            labels[full] = (rel, i + 1)
            order.append(full)
            bodies.setdefault(full, [])
            bodies[full].extend((rel, j + 1, lines[j]) for j in range(i + 1, end))

    # ── 逐 label 抽出边 ────────────────────────────────────────────────
    edges = {}       # name -> set(target)
    fall = {}        # name -> bool（**末尾是否可能顺序流走**；见 _tail_falls_through）
    for name, body in bodies.items():
        tgt = set()
        exit_ = False
        for rel, lineno, raw in body:
            ln = strip_comment(raw)
            if not ln.strip():
                continue
            if re.match(r"^\s*return\b", ln):
                exit_ = True
                stats["returns"] += 1
            for pat, kind in ((RE_JUMP, "jump"), (RE_CALL, "call")):
                for m in pat.finditer(ln):
                    stats["jumps" if kind == "jump" else "calls"] += 1
                    expr, t = m.group(1), m.group(2)
                    if expr or not t:
                        stats["dynamic"] += 1
                        continue
                    t2 = _resolve(t, name, labels)
                    if t2:
                        tgt.add(t2)
                        refs.setdefault(t2, []).append("%s:%d" % (rel, lineno))
                        exit_ = True
            for m in RE_ACTION.finditer(ln):
                kind, arg = m.group(1), m.group(2).strip()
                lit = _first_literal(arg)
                if kind in ("Jump", "Call", "ShowMenu") and lit:
                    t2 = _resolve(lit, name, labels)
                    if t2:
                        tgt.add(t2)
                        refs.setdefault(t2, []).append("%s:%d %s()" % (rel, lineno, kind))
                        exit_ = True
                elif kind == "Return":
                    exit_ = True
            for m in RE_RENPY_JUMP.finditer(ln):
                kind, arg = m.group(1), m.group(2).strip()
                lit = _first_literal(arg)
                if lit:
                    t2 = _resolve(lit, name, labels)
                    if t2:
                        tgt.add(t2)
                        refs.setdefault(t2, []).append("%s:%d renpy.%s()" % (rel, lineno, kind))
                        exit_ = True
                else:
                    stats["dynamic"] += 1
        edges[name] = tgt
        fall[name] = _tail_falls_through(body, labels[name][0])
        if exit_:
            stats["explicit_exit"] = stats.get("explicit_exit", 0) + 1

    # ── menu 解析（选项数 / 无出边选项体） ─────────────────────────────
    for rel in files:
        lines, _ = read_lines(os.path.join(root, rel))
        i = 0
        while i < len(lines):
            m = RE_MENU.match(strip_comment(lines[i]))
            if not m:
                i += 1
                continue
            mi = len(m.group(1))
            stats["menus"] += 1
            j = i + 1
            opts = []       # (lineno, indent, has_body)
            while j < len(lines):
                raw = lines[j]
                code = strip_comment(raw)
                if not code.strip():
                    j += 1
                    continue
                ind = len(raw) - len(raw.lstrip())
                if ind <= mi:
                    break
                if re.match(r'^\s*"', code) and code.rstrip().endswith(":"):
                    opts.append((j + 1, ind))
                j += 1
            stats["options"] += len(opts)
            # 选项体是否都有出边/出口
            for k, (lineno, ind) in enumerate(opts):
                body_end = opts[k + 1][0] - 1 if k + 1 < len(opts) else j
                seg = [strip_comment(x) for x in lines[lineno:body_end]]
                if not any(re.search(r"\b(jump|call|return)\b", x) for x in seg):
                    stats["menu_no_exit"].append("%s:%d" % (rel, lineno))
            stats["menu_objs"].append((rel, i + 1, len(opts)))
            i = j
    stats["strlit"] = strlit
    stats["dyn_literals"] = dyn_lit
    stats["instr_targets"] = instr
    stats["dyn_sites"] = dyn_sites
    stats["screen_refs"] = {t for t in screen_raw if t in labels}
    return files, labels, bodies, order, edges, fall, refs, stats


TERMINAL_TAIL = re.compile(r"^(?:return\b|jump\s|renpy\.jump\s*\(|renpy\.quit\s*\(|\$\s*renpy\.(?:jump|quit)\s*\()")


def _tail_falls_through(body, rel):
    """label 末尾是否可能**顺序流走**（fallthrough）。

    ⛔ 早先写法「体内只要出现 return/jump 就算无 fallthrough」是**错的**：本库实测
    `script/d1b_ch3.rpy:1120 player_speech_l1` 体内 `if not _spk_pool: … return` 是**条件**返回，
    末尾仍会顺序流入 `label _spk_pick_loop:`（Ren'Py 允许落到下一个 label）⇒ 该错误假设让
    `meta_blocked_a` 一族被误报成"不可达"。
    ✅ 正解＝只看**该 label 自身缩进层级的最后一条语句**：
       末尾是 `return`/`jump`/`renpy.jump`/`renpy.quit` ⇒ 不 fallthrough；
       末尾是 `if:`/`menu:`/`python:`/`while:` 等块头（分支走向不明）⇒ **保守判为 fallthrough**
       （本器是"找死内容"，宁可少报不可多报：多给可达性 ⇒ 少冤枉）。
    """
    lines = [(lineno, strip_comment(raw)) for _rel, lineno, raw in body]
    lines = [(n, c) for n, c in lines if c.strip()]
    if not lines:
        return True
    base = min(len(c) - len(c.lstrip()) for _n, c in lines)
    tails = [c.strip() for _n, c in lines if (len(c) - len(c.lstrip())) == base]
    if not tails:
        return True
    return not TERMINAL_TAIL.match(tails[-1])


def _resolve(t, cur_label, labels):
    """把 jump/call 目标解析为全局 label 名（支持 `.local` 相对写法）。"""
    if t.startswith("."):
        base = cur_label.split(".", 1)[0]
        cand = base + t
        return cand if cand in labels else None
    if t in labels:
        return t
    base = cur_label.split(".", 1)[0]
    if base and ("%s.%s" % (base, t)) in labels:
        return "%s.%s" % (base, t)
    return None


def reachability(labels, order, edges, fall, files, cross_file=True, extra_entries=()):
    """BFS。`fall[n]` 为真时，n 末尾会顺序流进脚本顺序里的下一个 label（跨文件近似加载序）。"""
    # 顺序流：label → 脚本顺序里的下一个 label（同文件直接用下一个；跨文件按 files 顺序）
    nxt = {}
    by_file = {}
    for nm in order:
        by_file.setdefault(labels[nm][0], []).append(nm)
    file_seq = sorted(by_file.keys(), key=lambda p: p.replace("\\", "/"))
    for fi, rel in enumerate(file_seq):
        lst = by_file[rel]
        for k, nm in enumerate(lst):
            if k + 1 < len(lst):
                nxt.setdefault(nm, []).append(lst[k + 1])
            elif cross_file and fi + 1 < len(file_seq):
                nxt.setdefault(nm, []).append(by_file[file_seq[fi + 1]][0])

    seen = set()
    q = [e for e in ENTRIES if e in labels]
    for e in extra_entries:
        if e in labels:
            q.append(e)
    cross_only = set()
    for e in q:
        seen.add(e)
    while q:
        cur = q.pop()
        outs = set(edges.get(cur, ()))
        if fall.get(cur, True):
            for t in nxt.get(cur, ()):
                outs.add(t)
                if labels[t][0] != labels[cur][0]:
                    cross_only.add(t)
        for t in outs:
            if t not in labels or t in seen:
                continue
            seen.add(t)
            q.append(t)
    return seen, cross_only, nxt


def _is_dev_label(n, rel):
    """开发/自测/演示入口：按设计用 `--warp` 或开发者手敲 `call test_xxx` 进入 ⇒ 信息级。

    ⚠️ 2026-10-15 修（**整文件免检 = 高等级漏报**）：原实现用裸子串（`"test" in b`），
    basename 含 `test` 的生产文件会被**整文件**归 FC-1b ⇒ 真死 label 被洗白。实测受影响：
    `YYZA/game/screens/courtroom_testimony.rpy`、`systems/testimony_reliability.rpy`、
    `systems/testimony_cross_check.rpy`（`testimony` 里含 `test`）⇒ 改**词界**判据。
    """
    b = os.path.basename(rel).lower()
    stem = b[:-4] if b.endswith(".rpy") else b
    if b.startswith("_") or DEV_FILE_RE.search(stem):
        return True
    return (n.startswith("_") or n.startswith("test_") or "_demo" in n
            or "_bench" in n or n.startswith("theater_") or n.startswith("cg_bench"))


def _load_allowlist(path):
    """登记制豁免表：label -> {why, ref, date}。⛔ 登记后必须自证（失效会报「豁免失效」）。"""
    if not os.path.isfile(path):
        return {}
    try:
        with io.open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        raise SystemExit("FATAL 豁免表无法解析：%s（%r）" % (path, e))
    if not isinstance(data, dict):
        raise SystemExit("FATAL 豁免表必须是 {label: {why,ref,date}} 对象")
    return {k: v for k, v in data.items() if not k.startswith("_")}


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    all_list = "--all" in args

    def _opt(flag):
        """取选项值。⚠️ 缺值必须**干净退 2**，⛔ 不许 IndexError 穿出（2026-10-15 修）。"""
        if flag not in args:
            return None
        i = args.index(flag) + 1
        if i >= len(args) or args[i].startswith("--"):
            print("🔴 %s 缺值 ⇒ 射程/豁免表无法确定，退出码 2（⛔ 不许空跑）" % flag)
            return ""
        return args[i]

    root = _opt("--root") or ROOT
    if root == "":
        return 2
    allow_path = _opt("--allowlist") or ALLOWLIST
    if allow_path == "":
        return 2
    allow = _load_allowlist(allow_path)
    limit = 10 ** 9 if all_list else 40

    files, labels, bodies, order, edges, fall, refs, stats = scan(root)
    print("=" * 78)
    print("全库静态流程/覆盖率分析（check_flow_coverage.py）")
    print("=" * 78)
    print("【扫描面自证】root=%s" % root)
    print("  .rpy 文件 %d ｜ 语句行 %d ｜ label %d ｜ menu %d ｜ menu 选项 %d"
          % (stats["files"], stats["lines"], len(labels), stats["menus"], stats["options"]))
    print("  jump 引用 %d ｜ call 引用 %d ｜ return %d ｜ 动态目标（表达式/变量）%d"
          % (stats["jumps"], stats["calls"], stats["returns"], stats["dynamic"]))
    print("  屏幕/函数型接线（label 体外 Jump/Call/ShowMenu/renpy.jump）%d 个目标 ｜ 字符串字面量线索 %d 个"
          " ｜ expression 拼接字面量 %d 个 ｜ 指令字符串接线 %d 个"
          % (len(stats["screen_refs"]), len(stats["strlit"]), len(stats["dyn_literals"]),
             len(stats["instr_targets"])))
    if not labels or not stats["menus"] or stats["options"] == 0:
        print("🔴 射程为空（label/menu/选项 有 0）⇒ 退出码 2（防静默空跑）")
        return 2

    # ── 第 1 轮：只认静态接线（入口 + label 体外显式跳转）
    seen, cross_only, nxt = reachability(labels, order, edges, fall, files, True,
                                         extra_entries=sorted(stats["screen_refs"]))
    # 「可达 label 体内」的 renpy.jump 也算静态接线（⚠️ 要先有第 1 轮 seen 才能判归属 ⇒ 跑两遍，
    # 第 2 遍把合格目标补进入口；⛔ 不可达 label 体内的 jump 不算，否则二级死内容被整体洗白）
    body_jumps = stats.get("body_jumps", {})
    body_extra = set()
    for o, ts in body_jumps.items():
        if o in seen or o in ENTRIES:
            body_extra |= ts
    if body_extra:
        seen, cross_only, nxt = reachability(labels, order, edges, fall, files, True,
                                             extra_entries=sorted(stats["screen_refs"] | body_extra))
    strlit = stats["strlit"]
    dyn_lit = stats["dyn_literals"]
    instr = stats["instr_targets"]
    dev, fc1c, fc1a0 = [], [], []
    clue = {}          # 动态接线线索命中的 label（第 2 轮当入口）
    for n in order:
        if n in seen:
            continue
        rel = labels[n][0]
        if _is_dev_label(n, rel):
            dev.append(n)
        elif n.startswith("pending_"):
            fc1c.append(n)
        elif n in strlit:
            clue[n] = "strlit"
        elif any(n.startswith(p) or n.endswith(p) for p in dyn_lit):
            clue[n] = "dyn"
        elif n in instr:
            clue[n] = "instr"
        else:
            fc1a0.append(n)
    # ── 第 2 轮：把动态接线线索全当入口，传播一次 ────────────────────
    # 语义：FC-1a ＝「**即使**假设所有字符串/拼接/指令串接线都生效，仍然进不去」
    body_extra2 = set(body_extra)
    for o, ts in body_jumps.items():
        if o in seen or o in clue:
            body_extra2 |= ts
    entries2 = sorted(stats["screen_refs"] | body_extra2 | set(clue))
    seen2, _, _ = reachability(labels, order, edges, fall, files, True, extra_entries=entries2)
    fc1a = [n for n in fc1a0 if n not in seen2]
    fc2d = [n for n in fc1a0 if n in seen2]
    fc2b = [n for n, k in clue.items() if k == "strlit"]
    fc2c = [n for n, k in clue.items() if k == "dyn"]
    fc2e = [n for n, k in clue.items() if k == "instr"]
    # 分类桶（给「豁免失效自查」用：⛔ 不能把「不在 FC-1a」一律写成「已可达」）
    bucket = {}
    for n in dev:
        bucket[n] = "FC-1b 开发/自测/演示入口"
    for n in fc1c:
        bucket[n] = "FC-1c pending_ 待接线（约定预留）"
    for n in fc2b:
        bucket[n] = "FC-2b 字符串线索（仅容器值位置）"
    for n in fc2c:
        bucket[n] = "FC-2c expression 拼接线索"
    for n in fc2e:
        bucket[n] = "FC-2e 指令字符串线索"
    for n in fc2d:
        bucket[n] = "FC-2d 动态线索第 2 轮可达"
    implicit = [n for n in order if n in seen and n not in refs and n not in ENTRIES]

    print("\n【FC-1a 真候选·不可达 label（连「动态接线全生效」的假设下仍进不去）】%d 个" % len(fc1a))
    new_dead = [n for n in fc1a if n not in allow]
    known_dead = [n for n in fc1a if n in allow]
    for n in fc1a[:limit]:
        tag = "已登记" if n in allow else "⛔未登记"
        print("  %s %s  (%s:%d)" % (tag, n, labels[n][0], labels[n][1]))
    if len(fc1a) > limit:
        print("  … 另有 %d 个（--all 列全）" % (len(fc1a) - limit))
    if known_dead:
        print("\n  ── 已登记豁免（登记制＋自证；来源 %s）──" % os.path.basename(allow_path))
        for n in known_dead:
            m = allow[n] if isinstance(allow[n], dict) else {}
            print("    · %s ｜ %s ｜ %s ｜ %s"
                  % (n, m.get("why", "?"), m.get("ref", "?"), m.get("date", "?")))

    # 豁免自证：登记了但①本次已可达②全库已无此 label ⇒ 登记失效，须清理
    #   ⚠️ 「已无此 label」只在**能判定管辖范围**时检查：真实根 或 显式 --allowlist。
    #      换根对照（`--root %TEMP%` 迷你树）＋默认表时，登记项本就不在被测树里 ⇒ ⛔ 不判失效
    #      （否则每条阳性对照都会假红）。
    strict_absent = (os.path.abspath(root) == os.path.abspath(ROOT)) or ("--allowlist" in args)
    stale = []
    for n in sorted(allow):
        if n in seen:
            stale.append((n, "本次实测**已可达**（登记失效，请从豁免表删除）"))
        elif n in labels and n not in fc1a:
            stale.append((n, "本次**不进 FC-1a**（现属 %s）⇒ 仍不可达，只是被判成有动态线索；"
                             "请人工复核线索真伪后决定是否保留登记"
                          % bucket.get(n, "其它非 FC-1a 桶")))
        elif n not in labels and strict_absent:
            stale.append((n, "全库**已无此 label**（登记失效，请从豁免表删除）"))
    if not strict_absent:
        print("\nℹ️ 换根运行（--root 非仓库根）＋默认豁免表 ⇒ 跳过「已无此 label」自查"
              "（登记项不在被测树内属预期；真实根运行会照查）")
    print("\n【豁免失效自查（⛔ 不允许「登记后永不复查」）】%d 项" % len(stale))
    for n, why in stale:
        print("  🔴 %s ｜ %s" % (n, why))

    print("\n【FC-1b 开发/自测/演示入口（按设计 --warp 或手敲 call，⛔ 信息级）】%d 个" % len(dev))
    for n in dev[:limit]:
        print("  · %s  (%s:%d)" % (n, labels[n][0], labels[n][1]))

    print("\n【FC-1c pending_ 待接线（约定预留）】%d 个" % len(fc1c))
    for n in fc1c[:limit]:
        print("  · %s  (%s:%d)" % (n, labels[n][0], labels[n][1]))

    print("\n【FC-2a 仅隐式流可达（无任何显式指向，排除入口/探针）】%d 个" % len(implicit))
    for n in implicit[:limit]:
        print("  ⚠️ %s  (%s:%d)" % (n, labels[n][0], labels[n][1]))

    print("\n【FC-2b 字符串接线候选（label 名出现在数据表/字典字面量里）】%d 个" % len(fc2b))
    for n in fc2b[:limit]:
        print("  · %s  (%s:%d)" % (n, labels[n][0], labels[n][1]))

    print("\n【FC-2c expression 拼接候选（`call expression \"前缀\"+变量`）】%d 个 ｜ 前缀字面量 %s"
          % (len(fc2c), sorted(dyn_lit)))
    for n in fc2c[:limit]:
        print("  · %s  (%s:%d)" % (n, labels[n][0], labels[n][1]))

    print("\n【FC-2d 因动态入口而可达（本身无静态指向，其上游是动态接线）】%d 个" % len(fc2d))
    for n in fc2d[:limit]:
        print("  · %s  (%s:%d)" % (n, labels[n][0], labels[n][1]))

    print("\n【FC-2e 指令字符串接线候选（`\"on_click\": \"call xxx\"` 形式）】%d 个" % len(fc2e))
    for n in fc2e[:limit]:
        print("  · %s  (%s:%d)" % (n, labels[n][0], labels[n][1]))

    print("\n【FC-4 依赖脚本顺序的跨文件隐式流】%d 个（脆弱接线，须人工核）" % len(cross_only))
    for n in sorted(cross_only)[:limit]:
        print("  · %s  (%s:%d)" % (n, labels[n][0], labels[n][1]))

    ds = stats["dyn_sites"]
    print("\n【盲区披露】静态解析不出的动态目标点 %d 处（这些行可能指向 FC-1a 里的任意 label）" % len(ds))
    for s in ds[:limit]:
        print("  ⚠️ %s" % s)

    hard = len(new_dead)
    print("\n" + "=" * 78)
    print("结论：FC-1a %d（其中未登记 %d ／ 已登记 %d） ／ FC-1b %d ／ FC-1c %d ／ FC-2a %d"
          " ／ FC-2b %d ／ FC-2c %d ／ FC-2d %d ／ FC-2e %d ／ FC-4 %d ／ 豁免失效 %d"
          % (len(fc1a), len(new_dead), len(known_dead), len(dev), len(fc1c), len(implicit),
             len(fc2b), len(fc2c), len(fc2d), len(fc2e), len(cross_only), len(stale)))
    print("      退出码判据：未登记新候选 %d ＋ 豁免失效 %d ⇒ %s"
          % (hard, len(stale), "rc=1（人工复核，⛔ 不等于失败）" if (hard or stale) else "rc=0"))
    if hard or stale:
        return 1
    print("✅ 无未登记新候选、豁免表自证通过")
    return 0


# ============================================================================
# 自检：%TEMP% 迷你树（⛔ 不碰项目、不跑游戏）
# ============================================================================
FIX_GOOD = """label start:
    menu:
        "去 A":
            jump a_end
        "去 B":
            jump b_end

label a_end:
    return

label b_end:
    return
"""

FIX_BAD = """label start:
    jump wired

label dead_branch_zz:
    "永远进不来"

label table_wired_zz:
    return

label expr_wired_zz:
    return

label instr_wired_zz:
    return

define TABLE_ZZ = {"jump_label": "table_wired_zz"}
define CLICK_ZZ = {"on_click": "call instr_wired_zz"}

label wired:
    call expression "expr_wired_" + _n
    menu:
        "唯一选项":
            "选完就忘"
    return
"""


FIX_CONN = """init python:
    def submit_zz():
        renpy.call_in_new_context("ml_ctx_zz",
                                  pid="x")
        renpy.call("aliased_zz")

label start:
    jump wired2

label dead_owner_zz:
    "死内容"
    renpy.jump("dead_child_zz")

label dead_child_zz:
    return

label ml_ctx_zz:
    return

label aliased_zz:
    return

label wired2:
    return

label branch_wired_zz:
    return

define RETRO_ZZ = {"wrong_branch": "branch_wired_zz"}
"""


def _write_rpy(path, text):
    """写自检 fixture（⛔ 一律走 wb_io：写盘门禁要求 + CRLF 归一）。"""
    wb_io.write_checked(path, text, "\r\n")


def selftest():
    base = os.path.join(os.environ.get("TEMP", HERE), "_st_ctrl_flow_%s" % time.strftime("%H%M%S"))
    g = os.path.join(base, "YYZA", "game")
    os.makedirs(g)
    checks = []
    try:
        # ① 健康树：应 rc=0
        with io.open(os.path.join(g, "main.rpy"), "w", encoding="utf-8", newline="") as f:
            f.write(FIX_GOOD.replace("\n", "\r\n"))
        rc = main(["--root", base])
        checks.append(("① 健康树 rc=0（实得 %d）" % rc, rc == 0))
        # ② 病树：应 rc=1 且点名 dead_branch_zz
        with io.open(os.path.join(g, "main.rpy"), "w", encoding="utf-8", newline="") as f:
            f.write(FIX_BAD.replace("\n", "\r\n"))
        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            rc = main(["--root", base, "--all"])
        finally:
            sys.stdout = old
        out = buf.getvalue()
        checks.append(("② 病树 rc=1（实得 %d）" % rc, rc == 1))
        checks.append(("② 点名不可达 label dead_branch_zz", "⛔未登记 dead_branch_zz" in out))
        checks.append(("② 数据表字符串接线 table_wired_zz 归 FC-2b（⛔ 不算不可达）",
                       "· table_wired_zz" in out and "⛔未登记 table_wired_zz" not in out))
        checks.append(("② expression 拼接 expr_wired_zz 归 FC-2c",
                       "· expr_wired_zz" in out))
        checks.append(("② 指令字符串接线 instr_wired_zz 归 FC-2e（⛔ 不算不可达）",
                       "· instr_wired_zz" in out and "⛔未登记 instr_wired_zz" not in out))
        # ③ 登记制豁免：登记 dead_branch_zz ⇒ 不再算新候选 ⇒ rc=0
        al = os.path.join(base, "allow.json")
        _write_fixture(al, {"dead_branch_zz": {"why": "自检用", "ref": "selftest",
                                               "date": "2026-10-14"}})
        rc = main(["--root", base, "--allowlist", al])
        checks.append(("③ 已登记 ⇒ rc=0（实得 %d）" % rc, rc == 0))
        # ④ 豁免失效自证：登记一个本次已可达的 label（wired，从 start jump 得到）＋ 一个全库不存在的
        #    ⇒ 必须**都**报失效且 rc=1（⛔ 不允许「登记后永不复查」）
        _write_fixture(al, {"dead_branch_zz": {"why": "自检用", "ref": "selftest", "date": "x"},
                            "wired": {"why": "本次已可达 ⇒ 应报失效", "ref": "selftest", "date": "x"},
                            "no_such_label_zz": {"why": "全库无此 label ⇒ 应报失效",
                                                 "ref": "selftest", "date": "x"}})
        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            rc = main(["--root", base, "--allowlist", al])
        finally:
            sys.stdout = old
        out2 = buf.getvalue()
        checks.append(("④ 豁免失效 ⇒ rc=1（实得 %d）" % rc, rc == 1))
        checks.append(("④ 点名「已可达」失效项 wired", "已可达" in out2 and "wired" in out2))
        checks.append(("④ 点名「已无此 label」失效项 no_such_label_zz",
                       "已无此 label" in out2 and "no_such_label_zz" in out2))
        # ⑤ 射程为空 ⇒ rc=2（防静默空跑）
        empty = os.path.join(base, "empty")
        os.makedirs(os.path.join(empty, "YYZA", "game"))
        rc_empty = main(["--root", empty])
        checks.append(("⑤ 射程为空 ⇒ rc=2（实得 %d）" % rc_empty, rc_empty == 2))
        # ⑥⑦⑧ 接线识别新护栏（2026-10-15 体检）：多行 renpy.call_in_new_context ／
        #         init python 里的 def（列 0 归属）／ 死 label 体内的 renpy.jump ／ *_branch 键
        _write_rpy(os.path.join(g, "conn.rpy"), FIX_CONN)
        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            rc3 = main(["--root", base, "--all"])
        finally:
            sys.stdout = old
        out3 = buf.getvalue()
        checks.append(("⑥ 多行 renpy.call_in_new_context 算接线（⛔ 不假红 ml_ctx_zz）",
                       "⛔未登记 ml_ctx_zz" not in out3))
        checks.append(("⑥ init python 的 def 内 renpy.call 算接线（⛔ 不假红 aliased_zz）",
                       "⛔未登记 aliased_zz" not in out3))
        checks.append(("⑦ 死 label 体内的 renpy.jump 目标仍算不可达（dead_child_zz）",
                       "⛔未登记 dead_child_zz" in out3))
        checks.append(("⑧ *_branch 键算数据表接线（branch_wired_zz 归 FC-2b，⛔ 不算不可达）",
                       "· branch_wired_zz" in out3 and "⛔未登记 branch_wired_zz" not in out3))
        # ⑨ 文件名词界判据：`testimony` ⛔ 不得整文件免检；`test_` 前缀仍归 FC-1b
        remove_safe(os.path.join(g, "conn.rpy"))
        _write_rpy(os.path.join(g, "testimony_zz.rpy"), "label witness_dead_zz:\n    return\n")
        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            rc4 = main(["--root", base, "--all"])
        finally:
            sys.stdout = old
        out4 = buf.getvalue()
        checks.append(("⑨ 文件名含 `testimony` ⛔ 不整文件免检（witness_dead_zz 仍点名）",
                       "⛔未登记 witness_dead_zz" in out4))
        remove_safe(os.path.join(g, "testimony_zz.rpy"))
        _write_rpy(os.path.join(g, "test_helper_zz.rpy"), "label dev_only_zz:\n    return\n")
        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            rc5 = main(["--root", base, "--all"])
        finally:
            sys.stdout = old
        out5 = buf.getvalue()
        checks.append(("⑨ 文件名 `test_helper_zz.rpy` 仍归 FC-1b（dev_only_zz ⛔ 不点名）",
                       "⛔未登记 dev_only_zz" not in out5 and "· dev_only_zz" in out5))
        checks.append(("⑨ 两个夹具树均按预期给出 rc（%d／%d）" % (rc4, rc5), rc4 == 1 and rc5 == 1))
    finally:
        cleanup_safe(base)
    print("\n" + "=" * 78)
    print("SELFTEST")
    print("=" * 78)
    ok = True
    for name, good in checks:
        print("  %s %s" % ("✅" if good else "❌", name))
        ok = ok and good
    print("结论：%s" % ("✅ SELFTEST PASS" if ok else "🔴 SELFTEST FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
