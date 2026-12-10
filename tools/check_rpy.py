#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_rpy.py —— 《有翼之暗》静态检查器（最小版）
================================================================
落地 docs/architecture/控制清单.md 的 C-01 … C-14（可自动检查项）。

用法：
    python tools/check_rpy.py                 # 默认扫描 YYZA/game
    python tools/check_rpy.py YYZA/game       # 指定 game 目录
    python tools/check_rpy.py YYZA/game --report docs/architecture/check-report.md

退出码：0 = 无 🔴 致命；1 = 存在 🔴 致命（供 pre-commit / CI 阻断）。

边界（本轮有意保守）：
  · 执行序近似：仅用"文件内出现顺序 + ch01→ch10 文件名序"，不做 jump 图可达性。
  · C-03 / C-04 / C-08 在对应文件尚不存在时降级为 INFO，不阻断。
  · 只报「能确证」的问题；不确定的降级为 WARN，避免误伤。
  · C-14 只报「以引号开头、内容形如编号注释」的行。此类写法语法完全合法、
    `renpy lint` 不报，却会被当作对白显示给玩家，只有静态检查能抓。
  · 只扫描 `.rpy`；`.rpy.bak`（已停用文件）与 `.rpyc` 均不扫描，避免历史问题刷屏。
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict

# 🔴 2026-10-09 全检查修复：原脚本在 Windows PowerShell（GBK 控制台）下**崩在最后一行**——
#   `print("  🔴 FATAL=...")` 抛 UnicodeEncodeError ⇒ **扫描已完成但结果打印失败**，
#   等于这个检查器实际不可用（必须靠 `PYTHONIOENCODING=utf-8` 才能跑）。
#   ✅ 统一重配置 stdout 为 UTF-8（与项目其它工具同规，见 MEMORY_DETAIL §41.20）。
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

# ----------------------------------------------------------------------------
# 基础设施
# ----------------------------------------------------------------------------

SEV_FATAL = "FATAL"      # 🔴 阻断
SEV_WARN = "WARN"        # 🟠 警告
SEV_INFO = "INFO"        # 🟡 提示
SEV_PASS = "PASS"

findings: list[dict] = []


def add(cid, sev, msg, file=None, line=None):
    findings.append(dict(cid=cid, sev=sev, msg=msg, file=file, line=line))


def read(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""


def rpy_files(root):
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            if fn.endswith(".rpy"):
                out.append(os.path.join(dirpath, fn))
    return sorted(out)


def rel(p, root):
    try:
        return os.path.relpath(p, os.getcwd()).replace("\\", "/")
    except ValueError:
        return p


# ----------------------------------------------------------------------------
# 载入事实源
# ----------------------------------------------------------------------------

def load_canonical_ids(game_dir):
    """canonical ID 白名单（C-06 has() 引用已定义的判据）：
    - data/clues.rpy 的 H/R/U 前缀 ID（H01–H52 / R01–R28 / U01–U131，2-3 位）
    - data/clue_combinations.rpy 的 CLUES_H_NEW 键
      （H_xxx 组合件原料 + C_xxx 推理奖励线索；src=假设共振/假设反思等）

    ⚠️ 2026-09-29 扩展：原只搜 clues.rpy，导致 `has("C_推理共振")` 等
    C_ 前缀调用被误判为 FATAL（虽然它们在 CLUES_H_NEW 中已注册）。
    现在把两张表一起入白名单；正则要求 `": dict(` 结尾，避免误捕
    CLUE_COMBINATIONS 内部 `"required": ["H01", ...]` 里的字段名。
    """
    ids = set()
    # 1) clues.rpy 的 H/R/U 前缀 ID
    text = read(os.path.join(game_dir, "data", "clues.rpy"))
    # ⚠️ 2026-12-03 修：原 `\d{2}` 只认两位编号 ⇒ U100 起的三位数 ID（U101/U131…）
    #    全部落不进白名单，`has("U131")` 被误报 C-06 FATAL。改为 2-3 位。
    ids |= set(re.findall(r'"([HRU]\d{2,3})"\s*:\s*dict\(', text))
    # 2) clue_combinations.rpy 的 CLUES_H_NEW 键（H_xxx 组合件原料 + C_xxx 奖励线索）
    try:
        text2 = read(os.path.join(game_dir, "data", "clue_combinations.rpy"))
    except Exception:
        return ids
    m = re.search(r'define\s+CLUES_H_NEW\s*=\s*\{(.*?)\n\}', text2, re.DOTALL)
    if m:
        body = m.group(1)
        # 顶层键识别：缩进任意 + "KEY": dict(...)；⛔ 只匹 H_ 或 C_ 前缀，
        # 防止误捕 CLUE_COMBINATIONS 内部字段名（如 "required"/"title"/"text"）。
        for key in re.findall(r'^\s*"(H_[^"]+|C_[^"]+)"\s*:\s*dict\(', body, re.MULTILINE):
            ids.add(key)
    return ids


def load_flag_map(game_dir):
    """data/flag_map.json → {"map": 已解析别名, "pending": 待定别名}。"""
    p = os.path.join(game_dir, "data", "flag_map.json")
    empty = {"map": set(), "pending": set()}
    if not os.path.exists(p):
        return empty
    try:
        data = json.loads(read(p))
    except json.JSONDecodeError:
        return empty
    return {"map": set((data.get("map") or {}).keys()),
            "pending": set((data.get("pending") or {}).keys())}


def load_blanks(game_dir):
    """blank.rpy 的 {n: lv}。"""
    text = read(os.path.join(game_dir, "systems", "blank.rpy"))
    return {int(n): int(lv) for n, lv in re.findall(r"(\d+):\s*dict\(lv=(\d)", text)}


# ----------------------------------------------------------------------------
# C-01 menu 空选项死锁
# ----------------------------------------------------------------------------
MENU_UNCOND = re.compile(r'^\s*"[^"]+"\s*:\s*$')
MENU_COND = re.compile(r'^\s*"[^"]+"\s+if\s+.+:\s*$')


def check_menu_lines(path, text, root):
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if re.match(r"^\s*menu\b.*:\s*$", ln):
            base = len(ln) - len(ln.lstrip())
            uncond = cond = 0
            for j in range(i + 1, len(lines)):
                cur = lines[j]
                if not cur.strip():
                    continue
                ind = len(cur) - len(cur.lstrip())
                if ind <= base and not cur.strip().startswith("#"):
                    break
                if MENU_UNCOND.match(cur):
                    uncond += 1
                elif MENU_COND.match(cur):
                    cond += 1
            if cond and uncond == 0:
                add("C-01", SEV_FATAL,
                    "menu 无无条件选项（全被 if 挡住 → 玩家可能卡死）",
                    rel(path, root), i + 1)


# ----------------------------------------------------------------------------
# C-02 Flag 双写 / C-12 编号注释  （共用一遍扫描）
# ----------------------------------------------------------------------------
ADD_FLAG = re.compile(r'add_flag\(\s*["\']([HRU](?:_[\u4e00-\u9fff]+|\d{2}))["\']')
# 2026-09-18 扩展：碎片组合系统的 H 类线索用「H_中文名」命名（如 H_继承顺位），
#   原 [HRU]\d{2} 只扫编号式 ID；现兼容 H_中文 式，使 CLUES_H_NEW 条目进入 C-02 双写/孤儿扫描
ADD_CLUE = re.compile(r'add_clue\(\s*["\']([HRU](?:_[\u4e00-\u9fff]+|\d{2}))["\']')
REC_BLANK = re.compile(r'record_blank\(\s*(\d+)\s*\)')
WRITE_ANY = re.compile(r'\b(add_flag|add_clue|record_blank)\(')
CNOTE = re.compile(r'#\s*\[(?:H|R|U|Q|BLANK|S|M_[A-E])\s*\d+\]')  # 2026-09-14 补 Q：Q11 是合法类别；2026-10-06 补 M_：木更津讲义卡 M_A01…M_C05


def check_writes(path, text, root, id_to_labels, blank_seq):
    lines = text.splitlines()
    cur_label = None
    in_script = (os.sep + "script" + os.sep) in path
    for i, ln in enumerate(lines):
        stripped = ln.strip()
        is_comment = stripped.startswith("#") or stripped.startswith('"""') \
            or stripped.startswith("'''")
        m = re.match(r'^\s*label\s+([A-Za-z_]\w*)', ln)
        if m:
            cur_label = m.group(1)
            continue
        if is_comment:
            continue
        for rx in (ADD_FLAG, ADD_CLUE):
            for cid in rx.findall(ln):
                id_to_labels[cid].add(cur_label or "?")
        b = REC_BLANK.search(ln)
        if b:
            blank_seq.append((int(b.group(1)), rel(path, root), i + 1))
        # C-12：编号注释纪律——仅对 script/（剧本）生效。
        #       注释可隔着 add_flag/add_clue 与多行说明，向上扫描连续注释块即可。
        if in_script and WRITE_ANY.search(ln) and not re.match(r'^\s*def\b', ln):
            j = i - 1
            near = False
            while j >= 0:
                s = lines[j].strip()
                if not s or WRITE_ANY.search(lines[j]):
                    j -= 1
                    continue
                if s.startswith("#"):
                    if CNOTE.search(lines[j]):
                        near = True
                    j -= 1
                    continue
                break
            if not near:
                add("C-12", SEV_WARN,
                    "Flag 写入缺少编号注释（# [Hxx]/[Rxx]/[Uxx]/[BLANK nn]）",
                    rel(path, root), i + 1)


def check_double_write(id_to_labels, root):
    for cid, labels in sorted(id_to_labels.items()):
        labels = {x for x in labels if x != "?"}
        if len(labels) > 1:
            sev = SEV_INFO if cid.startswith("H") else SEV_FATAL
            # 探针设计内豁免（2026-09-29）：`_*probe*` label 是探针模拟写入
            #（_search_probe 块 13/14 断言挂点唯一性时故意双写）——非真实缺陷。
            # ⛔ 仅降级含探针 label 的组合；正篇之间的双写仍为 FATAL。
            # 2026-10-07 扩豁免：探针 label 未必含 "probe" 子串（如 `_nb_pages_audit_label`），
            #   下划线前缀 label 一律视为开发/探针 label。
            if any(("probe" in x) or x.startswith("_") for x in labels):
                sev = SEV_INFO
            add("C-02", sev,
                "同一 ID 在多个 passage 被写入：%s → %s" % (cid, sorted(labels)))


# ----------------------------------------------------------------------------
# C-03 dark_lines 隔离
# ----------------------------------------------------------------------------
def check_darklines(game_dir, files, root):
    dl = os.path.join(game_dir, "script", "dark_lines.rpy")
    if not os.path.exists(dl):
        add("C-03", SEV_INFO, "script/dark_lines.rpy 尚未落盘，跳过隔离检查")
        return
    dark = read(dl)
    labels = re.findall(r'^label\s+(BLANK_\d+)\b', dark, re.M)
    for f in files:
        if os.path.abspath(f) == os.path.abspath(dl):
            continue
        t = read(f)
        for lbl in labels:
            if re.search(r'\b(jump|call)\s+' + lbl + r'\b', t):
                add("C-03", SEV_FATAL, "明线引用了暗线 label %s" % lbl, rel(f, root))
        if "dark_lines" in t:
            add("C-03", SEV_FATAL, "明线文件提及 dark_lines（防剧透物理隔离被破坏）",
                rel(f, root))


# ----------------------------------------------------------------------------
# C-04 空白时间强度递增
# ⚠️ 2026-10-10：原实现查 `record_blank()`＋`BLANKS`——**该机制已于 2026-09-11 删除**
#    （record_blank 零调用、BLANKS 注册表不存在）⇒ `check_blank_order` 沦为**死检查**（永远跳过）。
#    ✅ 新增 `check_dark_lines_order`——改查**仍在用的文案层**：
#    `script/dark_lines.rpy` 的 `DARK_LINES["BLANK_XX"]` 等级必须递增，
#    且剧本中 `DARK_LINES['BLANK_XX']` 的**使用顺序**必须按等级非递减。
# ----------------------------------------------------------------------------
DARK_LINE_KEY = re.compile(r'"BLANK_(\d+)"\s*:')
DARK_LINE_USE = re.compile(r"DARK_LINES\[\s*['\"]BLANK_(\d+)['\"]\s*\]")


def check_dark_lines_order(game_dir, files):
    """C-04（活检查）：DARK_LINES 等级定义递增 ＋ 剧本使用顺序非递减。"""
    dl = os.path.join(game_dir, "script", "dark_lines.rpy")
    if not os.path.isfile(dl):
        add("C-04", SEV_INFO, "未见 script/dark_lines.rpy，跳过 DARK_LINES 检查")
        return
    try:
        with open(dl, encoding="utf-8") as fh:
            dt = fh.read()
    except Exception:
        return
    keys = [int(x) for x in DARK_LINE_KEY.findall(dt)]
    if not keys:
        add("C-04", SEV_WARN, "dark_lines.rpy 未定义任何 BLANK_XX 文案", "script/dark_lines.rpy")
        return
    if keys != sorted(keys):
        add("C-04", SEV_FATAL,
            "DARK_LINES 等级非递增（定义乱序）：%s" % keys, "script/dark_lines.rpy")
    # 使用顺序（按文件、行号排序后应等级非递减）
    used = []
    for f in files:
        if os.sep + "script" + os.sep not in f or f.endswith("dark_lines.rpy"):
            continue
        try:
            with open(f, encoding="utf-8") as fh:
                for i, ln in enumerate(fh, 1):
                    for m in DARK_LINE_USE.finditer(ln):
                        used.append((int(m.group(1)), rel(f, game_dir), i))
        except Exception:
            continue
    used.sort(key=lambda x: (x[1], x[2]))
    lv = [u[0] for u in used]
    if lv != sorted(lv):
        bad = [(u[0], u[1], u[2]) for u in used]
        add("C-04", SEV_WARN,
            "DARK_LINES 使用顺序非等级递增：%s" % (lv,), bad[0][1] if bad else None,
            bad[0][2] if bad else None)
    else:
        add("C-04", SEV_INFO,
            "DARK_LINES 等级递增 ✅（定义 %s ／ 使用 %d 处）" % (keys, len(used)))


def check_blank_order(blank_seq, blanks, root):
    if not blank_seq:
        add("C-04", SEV_INFO, "未见 record_blank() 调用，跳过强度检查")
        return
    lvs = []
    for n, f, line in blank_seq:
        lv = blanks.get(n)
        if lv is None:
            add("C-04", SEV_WARN, "record_blank(%d) 在 BLANKS 中无登记" % n, f, line)
            continue
        lvs.append((lv, n, f, line))
    only_lvs = [x[0] for x in lvs]
    if only_lvs != sorted(only_lvs):
        add("C-04", SEV_FATAL, "空白时间强度非单调不减（乱序）：%s" % only_lvs)
    if len(lvs) >= 1 and lvs[0][0] != 1:
        add("C-04", SEV_WARN, "第 1 次空白不是 Lv1（应为 Lv1）")
    if len(lvs) >= 2 and lvs[1][0] != 1:
        add("C-04", SEV_WARN, "第 2 次空白不是 Lv1（Lv1 应只出现在前 2 次）")
    if len(lvs) < 6:
        add("C-04", SEV_INFO,
            "空白时间仅 %d 次（完整为 6 次），跳过『末段须 Lv3』校验" % len(lvs))
    else:
        for k, (lv, n, f, line) in enumerate(lvs[-2:], start=len(lvs) - 1):
            if lv != 3:
                add("C-04", SEV_WARN,
                    "倒数第 %d 次空白不是 Lv3（Lv3 应只出现在最后 2 次）"
                    % (len(lvs) - k), f, line)


# ----------------------------------------------------------------------------
# C-05 数字分母
# ----------------------------------------------------------------------------
BAD_UI = [
    (re.compile(r'\d+\s*/\s*\d+'), "出现 x/y 形式分母"),
    (re.compile(r'共\s*\d+\s*[层个结局]'), "出现『共 N 层/个/结局』"),
    (re.compile(r'还有\s*\d+\s*[个层]'), "出现『还有 N 个』"),
    (re.compile(r'结局\s*\d'), "出现『结局 N』"),
    (re.compile(r'未解锁'), "出现『未解锁』（谱系图空位应留白）"),
    (re.compile(r'未解\s*\d+'), "出现『未解 N』"),
]


def check_denominators(path, text, root):
    in_code_file = path.endswith((".py",))
    in_doc = False
    for i, ln in enumerate(text.splitlines(), start=1):
        stripped = ln.strip()
        if in_code_file:
            continue
        if in_doc:
            if '"""' in ln or "'''" in ln:
                in_doc = False
            continue
        if stripped.startswith(('"""', "'''")):
            marker = stripped[:3]
            if stripped.count(marker) < 2:
                in_doc = True
            continue
        if stripped.startswith("#"):
            continue
        code_part = ln.split("#", 1)[0]
        code_head = code_part.lstrip()
        if not code_part.strip() or code_head.startswith(("define ", "default ", "return ", "source_ref", '"source_ref"')):
            continue
        if any(token in code_part for token in ("size=", "size (", "Transform(", "image_size(", "round(")):
            continue
        for rx, desc in BAD_UI:
            if rx.search(code_part):
                add("C-05", SEV_WARN, "%s：%s" % (desc, stripped[:60]),
                    rel(path, root), i)


# ----------------------------------------------------------------------------
# 共用：docstring 行 / 单行字符串内位置判定（误报抑制）
# ----------------------------------------------------------------------------
def doc_lines_of(text):
    """返回 docstring 覆盖的行号集合（0-based）。"""
    doc_lines = set()
    lines = text.splitlines()
    in_doc = False
    for i, ln in enumerate(lines):
        stripped = ln.lstrip()
        if in_doc:
            doc_lines.add(i)
            for q in ('"""', "'''"):
                if q in ln:
                    in_doc = False
                    break
            continue
        if stripped.startswith('"""') or stripped.startswith("'''"):
            doc_lines.add(i)
            q = stripped[:3]
            if q not in ln[ln.find(q) + 3:]:
                in_doc = True
    return doc_lines


def pos_in_string(text, pos):
    """pos 是否落在**同一行的字符串字面量内**（引号配平启发式）。
    2026-10-07 补：原 C-11 只查「紧邻前一字符是引号」，token 落在长字符串中间
    （前面是空格/文字）时漏判 → 误报。"""
    start = text.rfind("\n", 0, pos) + 1
    prefix = text[start:pos].replace('\\"', "").replace("\\'", "")
    return (prefix.count('"') % 2 == 1) or (prefix.count("'") % 2 == 1)


# ----------------------------------------------------------------------------
# C-06 has() 引用已定义
# ----------------------------------------------------------------------------
HAS_REF = re.compile(r'\bhas(?:_alias)?\(\s*["\']([A-Za-z_]\w*)["\']\s*\)')
# 🔴 2026-10-18 补词边界 \b（§五 线索门控批实证）：原正则无 \b，把 `nohu_has("N10")`
#    的尾巴误读成主线 `has()` flag 引用 ⇒ 鸦袋函数名撞出 C-06 FATAL 假阳性。
#    现仓命中面已量测（改前后 143→138，被排除 5 处：1＝该假阳性本体、
#    4＝注释行 `_has(`——本就被注释过滤排除，零实际判定损失；真 `has("H08")`
#    前是 `(`/空格/行首，\b 照常命中）。


def check_has_refs(all_text_by_file, canonical, aliases, root):
    for f, t in all_text_by_file.items():
        # 探针设计内豁免（2026-09-29）：`_*probe.rpy` 故意 has() 未定义 Flag
        #（V20/Q11）以验证 C-06 检查器本身的行为——非真实缺陷。
        base = os.path.basename(f)
        is_probe = base.startswith("_") and "_probe." in base
        # 2026-10-07 补：docstring / 注释行 / 字符串内的 has("…")（占位说明）不判。
        _docs = doc_lines_of(t)
        _lines = t.splitlines()
        for m in HAS_REF.finditer(t):
            cid = m.group(1)
            if cid not in canonical and cid not in aliases:
                line0 = t[:m.start()].count("\n")
                _s = _lines[line0].lstrip() if line0 < len(_lines) else ""
                if line0 in _docs or _s.startswith("#") or pos_in_string(t, m.start()):
                    continue
                line = line0 + 1
                if is_probe:
                    add("C-06", SEV_INFO,
                        "has() 引用了未定义的 flag：%s（探针设计内·验证 C-06 行为）" % cid,
                        rel(f, root), line)
                else:
                    add("C-06", SEV_FATAL,
                        "has() 引用了未定义的 flag：%s" % cid, rel(f, root), line)


# ----------------------------------------------------------------------------
# C-07 R 类可达
# ----------------------------------------------------------------------------
# 🔵 L5 周目线设计前瞻豁免（2026-09-13 登记）：
#   R11–R16 已被 state_machine STEP15 锁与 E4 变体 C 引用，但获取途径在
#   epilogue L5 段（N5′/week2 解锁）—— 属进度缺口，非错误。
#   ⛔ epilogue L5 段落盘后，本集合必须移除（届时 obtained 自然覆盖）。
KNOWN_FORWARD_REFS = {"R11", "R12", "R13", "R14", "R15", "R16"}


def check_r_reachable(all_text, root):
    referenced, obtained = set(), set()
    for f, t in all_text.items():
        referenced |= set(re.findall(r'has\(\s*["\'](R\d{2})["\']', t))
        obtained |= set(ADD_FLAG.findall(t))
        obtained |= set(ADD_CLUE.findall(t))
    unreachable = referenced - obtained - KNOWN_FORWARD_REFS
    for r in sorted(unreachable):
        add("C-07", SEV_FATAL, "R 类被引用但无任何获取途径：%s" % r)


# ----------------------------------------------------------------------------
# C-08 JSON 对齐
# ----------------------------------------------------------------------------
def check_json(project_root, known_flags, root):
    """分支图 JSON 校验：schema = {quests:[{nodes:[{node_id,branches,choices}]}],endings}"""
    import glob
    cands = glob.glob(os.path.join(project_root, "脚本", "分支图", "**",
                                   "winged_darkness_quest_graph.json"), recursive=True)
    if not cands:
        add("C-08", SEV_INFO, "未找到分支图 JSON，跳过")
        return
    seen_norms = {}
    for p in sorted(cands):
        try:
            data = json.loads(read(p))
        except json.JSONDecodeError as e:
            add("C-08", SEV_FATAL, "JSON 解析失败：%s" % e, rel(p, root))
            continue

        nodes = []
        for q in (data.get("quests") or []):
            nodes += [n for n in (q.get("nodes") or []) if isinstance(n, dict)]
        ids = {n.get("node_id") for n in nodes}
        endings = data.get("endings") or []
        if isinstance(endings, dict):
            ending_ids = set(endings.keys())
        else:
            ending_ids = {e.get("ending_id") for e in endings if isinstance(e, dict)}

        def nexts(n):
            out = []
            for br in (n.get("branches") or []):
                if isinstance(br, dict) and br.get("next"):
                    out.append(br["next"])
            for ch in (n.get("choices") or []):
                if isinstance(ch, dict) and ch.get("next"):
                    out.append(ch["next"])
            for key in ("next", "successors"):
                v = n.get(key)
                if isinstance(v, str):
                    out.append(v)
                elif isinstance(v, list):
                    for x in v:
                        out.append(x.get("to") if isinstance(x, dict) else x)
            return out

        targets = set()
        for n in nodes:
            targets |= {t for t in nexts(n) if t}

        # 悬空指针
        for n in nodes:
            for t in nexts(n):
                if t and t not in ids and t not in ending_ids:
                    add("C-08", SEV_WARN,
                        "JSON 悬空指针：%s → %s" % (n.get("node_id"), t), rel(p, root))

        # 单一入口
        entries = sorted(i for i in ids if i not in targets)
        if len(entries) != 1:
            add("C-08", SEV_FATAL,
                "JSON 入口不唯一（%d 个：%s）" % (len(entries), entries), rel(p, root))

        # N5_GATE 必须含 U 系列条件（T-FIX-001 ① / 真相圣经 F.9）
        gate = next((n for n in nodes if n.get("node_id") == "N5_GATE"), None)
        if gate is None:
            add("C-08", SEV_WARN, "JSON 无 N5_GATE 节点", rel(p, root))
        else:
            cond = " ".join((br.get("condition", "")
                             for br in (gate.get("branches") or [])))
            if "u_count" not in cond or "f_u11_timeline" not in cond:
                add("C-08", SEV_FATAL,
                    "N5_GATE 缺 U 系列条件（须含 counters.u_count >= 6 且 "
                    "flags.f_u11_timeline）", rel(p, root))

        # flags 对齐（variables.flags vs flag_map map/pending）
        var_flags = set(((data.get("variables") or {}).get("flags") or {}).keys())
        for x in sorted(var_flags - known_flags):
            add("C-08", SEV_INFO,
                "JSON flag 未在 flag_map.json 登记（map/pending）：%s" % x, rel(p, root))

        # 多份同名 JSON 一致性
        seen_norms.setdefault(os.path.basename(p), set()).add(
            json.dumps(data, sort_keys=True, ensure_ascii=False))
    for base, norms in seen_norms.items():
        if len(norms) > 1:
            add("C-08", SEV_WARN,
                "存在多份内容不一致的同名 JSON：%s（%d 种）" % (base, len(norms)))


# ----------------------------------------------------------------------------
# C-09 禁止裸写状态变量（仅 script/）
# ----------------------------------------------------------------------------
BANNED_WRITE = [
    (re.compile(r'\$\s*(layer|trust_kazuki|evidence_score)\s*(=[^=]|[+\-]=)'),
     "裸写状态变量（须走 set_layer/bump）"),
    (re.compile(r'collected\.append\('), "裸追加 collected（须走 add_clue）"),
    (re.compile(r'persistent\.(max_layer_ever|rewind_count|unlocked_blanks)\s*=(?!=)'),
     "裸写元状态（须走接口函数）"),
]


def check_naked_writes(path, text, root):
    for i, ln in enumerate(text.splitlines(), start=1):
        s = ln.strip()
        if s.startswith("#"):
            continue
        for rx, desc in BANNED_WRITE:
            if rx.search(ln):
                add("C-09", SEV_WARN, "%s：%s" % (desc, s[:60]), rel(path, root), i)


# ----------------------------------------------------------------------------
# C-10 add_clue 紧贴触发文本
# ----------------------------------------------------------------------------
BARE_STR = re.compile(r'^\s*(?:[A-Za-z_]\w*\s+)?"')
JMP = re.compile(r'^\s*(jump|call|scene|show|hide)\b')


def check_adjacency(path, text, root):
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if WRITE_ANY.search(ln):
            j = i - 1
            while j >= 0 and (not lines[j].strip()
                              or lines[j].strip().startswith("#")
                              or CNOTE.search(lines[j])):
                j -= 1
            if j < 0:
                continue
            prev = lines[j]
            if JMP.match(prev):
                # 章节入口/场景切换后的首条数据登记是合法挂载，不是脱节对白。
                if "chapter_title_intro" in prev or prev.strip().startswith("scene "):
                    continue
                add("C-10", SEV_WARN,
                    "add_clue/add_flag 与触发文本脱节（上方是 jump/scene 等）：%s"
                    % prev.strip()[:50], rel(path, root), i + 1)


# ----------------------------------------------------------------------------
# C-11 元状态必须 persistent.
# ----------------------------------------------------------------------------
META = ["max_layer_ever", "unlocked_blanks", "rewind_count",
        "post_l5_rewind_count", "achieved_endings", "n6_seen"]


def check_meta_prefix(path, text, root):
    # 预处理：标记 docstring 内行（含单行 docstring；2026-09-18 补——
    #   §五十 把裁定全文写进 get_visible_relations() 多行 docstring 中间行，
    #   原「行首 """ 排除」只盖首行，中间行漏网误报 C-11）
    doc_lines = doc_lines_of(text)
    for name in META:
        for m in re.finditer(r'(?<![\w.])' + name + r'(?![\w])', text):
            pre = text[max(0, m.start() - 11):m.start()]
            if pre.endswith("persistent."):
                continue
            # 字符串字面量（日志格式串 "…achieved_endings=%r"、getattr(persistent,"…") 等）不判
            #   2026-10-07 补：原只查「紧邻前一字符是引号」，token 落在长字符串中间漏判 → 误报
            if pos_in_string(text, m.start()):
                continue
            line0 = text[:m.start()].count("\n")
            if line0 in doc_lines:
                continue
            line = line0 + 1
            # 注释行 / docstring 行不判
            line_start = text.rfind("\n", 0, m.start()) + 1
            head = text[line_start:m.start()].lstrip()
            if head.startswith("#") or head.startswith('"""') or head.startswith("'''"):
                continue
            # 函数形参/定义处不判
            seg = text[max(0, m.start() - 40):m.start()]
            if "def " in seg.split("\n")[-1]:
                continue
            add("C-11", SEV_FATAL,
                "元状态 %s 未带 persistent. 前缀" % name,
                rel(path, root), line)


# ----------------------------------------------------------------------------
# C-13 终局文案不硬编码
# ----------------------------------------------------------------------------
TERMINAL = "事实真相真的如此吗"


def check_terminal_text(path, text, root):
    base = os.path.basename(path)
    allowed = base in ("endings.rpy", "stage.rpy", "ending_variants.rpy")
    if allowed:
        return
    for i, ln in enumerate(text.splitlines(), start=1):
        if TERMINAL in ln and not ln.strip().startswith("#"):
            add("C-13", SEV_WARN,
                "终局文案硬编码（应集中在 endings.rpy 常量）：%s" % ln.strip()[:50],
                rel(path, root), i)


# ----------------------------------------------------------------------------
# C-14 编号注释被写成字符串（会作为对白显示给玩家）
# ----------------------------------------------------------------------------
# 典型误写：    "# [H14] 菅彦被绑在十字架上……"     ← 多了引号，变成一句对白
# 正确写法：    # [H14] 菅彦被绑在十字架上……        ← 真正的注释
#
# 危害：该行语法完全合法，`renpy lint` 零报错，却会作为旁白/对白显示给玩家，
#       污染可见文本。C-12 只会报"缺少编号注释"，抓不到这个根因。
# 覆盖：双引号与单引号两种写法；H/R/U/S 编号与 BLANK nn。
COMMENT_AS_STRING = re.compile(
    r'^\s*["\']#\s*\[(?:[HRUS]\s*\d+|BLANK\s*\d+)\]')


def check_comment_as_string(path, text, root):
    """编号注释被误写成带引号的字符串 → 会被当作对白显示。"""
    for i, ln in enumerate(text.splitlines(), start=1):
        if COMMENT_AS_STRING.search(ln):
            add("C-14", SEV_WARN,
                "Flag 编号注释被写成了字符串（会作为对白显示），"
                "应改为真正的注释：# [Hxx]｜原文：%s" % ln.strip()[:60],
                rel(path, root), i)


# ----------------------------------------------------------------------------
# 主流程
# ----------------------------------------------------------------------------

def main(argv):
    game_dir = "YYZA/game"
    report_path = None
    positional = []
    it = iter(argv[1:])
    for a in it:
        if a == "--report":
            report_path = next(it, None)
        elif a.startswith("--"):
            pass
        else:
            positional.append(a)
    if positional:
        game_dir = positional[0]
    game_dir = os.path.abspath(game_dir)
    if not os.path.isdir(game_dir):
        print("!! game 目录不存在：%s" % game_dir)
        return 2
    # 项目根 = <proj>/YYZA/game 的上两级（YYZA 的上一级，脚本/ 与设计文档所在处）
    project_root = os.path.dirname(os.path.dirname(game_dir))

    canonical = load_canonical_ids(game_dir)
    flag_map = load_flag_map(game_dir)
    aliases = flag_map["map"]
    known_flags = flag_map["map"] | flag_map["pending"]
    blanks = load_blanks(game_dir)
    files = rpy_files(game_dir)
    all_text = {f: read(f) for f in files}

    id_to_labels = defaultdict(set)
    blank_seq = []
    for f in files:
        t = all_text[f]
        check_menu_lines(f, t, game_dir)
        check_writes(f, t, game_dir, id_to_labels, blank_seq)
        check_denominators(f, t, game_dir)
        check_adjacency(f, t, game_dir)
        check_meta_prefix(f, t, game_dir)
        check_terminal_text(f, t, game_dir)
        check_comment_as_string(f, t, game_dir)
        # script/ 专属
        if os.sep + "script" + os.sep in f:
            check_naked_writes(f, t, game_dir)

    check_double_write(id_to_labels, game_dir)
    check_darklines(game_dir, files, game_dir)
    check_blank_order(blank_seq, blanks, game_dir)
    check_dark_lines_order(game_dir, files)
    check_has_refs(all_text, canonical, aliases, game_dir)
    check_r_reachable(all_text, game_dir)
    check_json(project_root, known_flags, game_dir)

    # ---- 汇总 ----
    by = defaultdict(list)
    for x in findings:
        by[x["sev"]].append(x)
    fatal = by[SEV_FATAL]
    warn = by[SEV_WARN]
    info = by[SEV_INFO]

    lines = []
    lines.append("# check_rpy 报告（自动生成）\n")
    lines.append("> 目标：`%s`\n" % os.path.relpath(game_dir, os.getcwd()).replace("\\", "/"))
    lines.append("> 口径：静态启发式（见 tools/check_rpy.py 顶部边界说明）\n")
    lines.append("\n| 级别 | 数 |\n|---|---|\n")
    lines.append("| 🔴 FATAL | %d |\n| 🟠 WARN | %d |\n| 🟡 INFO | %d |\n"
                 % (len(fatal), len(warn), len(info)))

    def dump(title, items):
        lines.append("\n## %s（%d）\n" % (title, len(items)))
        if not items:
            lines.append("- 无\n")
            return
        for x in items:
            loc = ""
            if x["file"]:
                loc = " `%s`" % x["file"]
                if x["line"]:
                    loc += ":%d" % x["line"]
            lines.append("- **[%s]**%s %s\n" % (x["cid"], loc, x["msg"]))

    dump("🔴 致命（阻断提交）", fatal)
    dump("🟠 警告", warn)
    dump("🟡 提示", info)

    report = "".join(lines)

    print("=" * 68)
    print("check_rpy.py ｜ 目标 %s" % game_dir)
    print("  🔴 FATAL=%d  🟠 WARN=%d  🟡 INFO=%d" % (len(fatal), len(warn), len(info)))
    for x in fatal:
        print("  [FATAL][%s] %s %s" % (x["cid"], x["msg"], x["file"] or ""))
    print("=" * 68)

    if report_path:
        rp = report_path
        if not os.path.isabs(rp):
            rp = os.path.join(os.getcwd(), rp)
        os.makedirs(os.path.dirname(rp), exist_ok=True)
        with open(rp, "w", encoding="utf-8") as f:
            f.write(report)
        print("报告已写入：%s" % rp)

    return 1 if fatal else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
