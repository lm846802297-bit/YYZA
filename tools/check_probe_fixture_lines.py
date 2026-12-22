#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_probe_fixture_lines.py —— 探针夹具文案出处自检（只读 · 筛查器）

守什么
----------------------------------------------------------------------------
预览探针常往 `_history_list`、`choice`、`notify`/`confirm`、`bookmarks` 里塞 mock 文案来测
长文本/滚动/极端字号。这些文案只该是《有翼之暗》原作、正式剧本或游戏内现成
UI 文案的原文摘录；自创文案一旦混入，预览图就会被误认成游戏内容
（2026-12-22 QA187/QA185/QA157 实际发生过）。

扫描面
----------------------------------------------------------------------------
`tools/`、`tests/`、`YYZA/game/` 下文件名含 `probe` 的 `.rpy`（跳过 .bak）：
  ① 历史对话：`rows = [ (who, args, what), ... ]` 第三项、`_history_list`
     块内 `what = "..."`、以及任何 `.what = "..."` 直接赋值；
  ② 选项夹具：`caps/captions/choice_captions/choices = [ "...", ... ]`
     与任何 `caption = "..."`；
  ③ 通知/确认夹具：`renpy.notify(...)`、`show_screen("notify", ...)` 调用内
     的字符串，以及 `message = ...` 行内的字符串；
  ④ 书签夹具：`(store.)persistent.bookmarks = [{"text": "...", ...}]` 的
     `text` 字段与 `(store.)new_bookmark_text = "..."`；
  ⑤ AI 对话夹具：`(store.)ai_input_buffer = "..."` 与
     `ai_sessions[...] = / .extend([{"role": ..., "text": "..."}])` 的 `text`；
  ⑥ 内心独白夹具：`_qa_spec.get("msg", "...")` 默认文案；
  ⑦ 「我的推理」夹具：`attempt_log` 列表内 `c1 == "__tc__"` 的 `tc_text`
     （含同一文件内简单字符串变量赋值／字符串拼接）；
  ⑧ 追记夹具：`(store.)runtime_annotations = { cid: [(layer, "…"), ...] }`
     整表赋值与 `runtime_annotations[...] = [(layer, "…"), ...]` 单条赋值；
  ⑨ 词库夹具：`(store.)keyword_bank = ["…", ...]` 的词条文本。
  ⑩ 条件列表／重审／矛盾夹具：`_cfg["name"/"hint"/"derivation"]`、
     `_u["name"/"reconclusion"/"targets"/"overturn_points"]`、
     `_qa*_lines`／`rt_seq`／`rt_result`、`ContradictionPair.from_dict` 的
     标题／旧结论／重审碎片／记录标题与行文本。
  ⑪ 假设面板风格／残响夹具：`hs_style_label`／`hs_style_desc`／
     `hs_style_reaction`／`hs_resonance_text` 的赋值文本。
  ⑫ 存档槽夹具：`(slot, week_count, "章节名")` 三元行的章节名。
只检查含中文、长度 ≥2 的夹具文案；变量名、角色名、颜色、英文 key、断言说明
不在射程。

出处语料
----------------------------------------------------------------------------
`脚本/原作/有翼之暗.md` ＋ `脚本/剧本/**/*.md`（跳过 .bak）＋
`YYZA/game/**/*.rpy`（跳过文件名含 probe 与 .bak）。比对时忽略空白差异。

退出码
----------------------------------------------------------------------------
0 = 至少 1 条夹具文案，且全部能在出处语料中找到；
1 = 有找不到出处的夹具文案（REVIEW，不阻断，逐条点名）；
2 = 没有扫到任何夹具文案（扫描面为空，不可信，⛔ 不当「干净」）；
3 = 环境不满足（找不到语料文件）。
`--selftest`：纯函数＋临时夹具自测，0=通过 / 1=失败。
"""
import ast
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
QUOTED_RE = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')

SOURCES = [
    os.path.join("脚本", "原作", "有翼之暗.md"),
    os.path.join("脚本", "剧本"),
    os.path.join("YYZA", "game"),
]
PROBE_ROOTS = [
    os.path.join("tools"),
    os.path.join("tests"),
    os.path.join("YYZA", "game"),
]


def _norm(s):
    return re.sub(r"\s+", "", s.replace("\ufeff", ""))


def _find_close(text, start, open_ch="[", close_ch="]"):
    """Return index of matching close bracket, respecting Python strings/comments."""
    depth = 0
    i = start
    n = len(text)
    while i < n:
        c = text[i]
        if c == "#":
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
            continue
        if c in ("'", '"'):
            q = c
            triple = text[i:i + 3] == q * 3
            if triple:
                i += 3
                while i < n:
                    if text[i] == "\\":
                        i += 2
                        continue
                    if text[i:i + 3] == q * 3:
                        i += 3
                        break
                    i += 1
                continue
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == q:
                    i += 1
                    break
                i += 1
            continue
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _line_at(text, pos):
    return text.count("\n", 0, pos) + 1


def _string_literals_in_span(body, base_line):
    """Extract (line_no, value) for double/single quoted strings in source body."""
    out = []
    for m in QUOTED_RE.finditer(body):
        try:
            val = ast.literal_eval(m.group(0))
        except Exception:
            continue
        if isinstance(val, str):
            out.append((base_line + body.count("\n", 0, m.start()), val))
    return out


def _parse_list_block(text, m_head):
    """Find `[` after match and return (block, open_pos, close_pos) or None."""
    ob = text.find("[", m_head.end() - 1)
    if ob < 0:
        return None
    cb = _find_close(text, ob)
    if cb < 0:
        return None
    return text[ob:cb + 1], ob, cb


def extract_fixture_lines(text):
    """Return sorted list of (line_no, kind, text) mock copy strings in a probe file."""
    found = []
    seen = set()

    def add(line_no, kind, val):
        if not isinstance(val, str):
            return
        v = val.strip()
        if len(v) < 2 or not CJK_RE.search(v):
            return
        key = (line_no, v)
        if key in seen:
            return
        seen.add(key)
        found.append((line_no, kind, v))

    # 收集同一文件内「括号内相邻字面量拼接」或单字面量的简单变量赋值，
    # 供 runtime_annotations / keyword_bank / attempt_log 引用时仍可检查出处。
    var_strings = {}
    pat_var = re.compile(
        r"(?ms)^[ \t]*([A-Za-z_][A-Za-z0-9_]*)[ \t]*=[ \t]*"
        r"(\(\s*(?:\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')"
        r"(?:\s*(?:\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'))*\s*\)"
        r"|\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')"
    )
    for vm in pat_var.finditer(text):
        try:
            val = ast.literal_eval(vm.group(2))
        except Exception:
            continue
        if isinstance(val, str):
            var_strings[vm.group(1)] = val

    def _str_val(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return n.value
        if isinstance(n, ast.Name):
            return var_strings.get(n.id)
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            left = _str_val(n.left)
            right = _str_val(n.right)
            if isinstance(left, str) and isinstance(right, str):
                return left + right
        return None

    def _emit_node(n, kind, base_line):
        """Emit grounded literal pieces from a fixture expression."""
        if n is None:
            return
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            add(base_line + getattr(n, "lineno", 1) - 1, kind, n.value)
            return
        if isinstance(n, ast.Name):
            val = var_strings.get(n.id)
            if isinstance(val, str):
                add(base_line + getattr(n, "lineno", 1) - 1, kind, val)
            return
        if isinstance(n, ast.BinOp):
            _emit_node(n.left, kind, base_line)
            if isinstance(n.op, ast.Add):
                _emit_node(n.right, kind, base_line)
            return
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            for e in n.elts:
                _emit_node(e, kind, base_line)
            return
        if isinstance(n, ast.JoinedStr):
            for v in n.values:
                _emit_node(v, kind, base_line)

    # ① rows = [ (who, args, what), ... ]
    for m in re.finditer(r"(?m)^[ \t]*rows[ \t]*=[ \t]*\[", text):
        parsed = _parse_list_block(text, m)
        if not parsed:
            continue
        block, ob, _ = parsed
        base_line = _line_at(text, ob)
        try:
            rows = ast.literal_eval(block)
        except Exception:
            rows = None
        if isinstance(rows, (list, tuple)):
            try:
                node = ast.parse("x = " + block, mode="exec").body[0].value
                elts = getattr(node, "elts", [])
            except Exception:
                elts = []
            if len(elts) == len(rows):
                for elt, row in zip(elts, rows):
                    if isinstance(row, (list, tuple)) and len(row) >= 3:
                        add(base_line + getattr(elt, "lineno", 1) - 1, "history", row[-1])
            else:
                for row in rows:
                    if isinstance(row, (list, tuple)) and len(row) >= 3:
                        add(base_line, "history", row[-1])
        else:
            for i, line in enumerate(block.splitlines()):
                lits = _string_literals_in_span(line, base_line + i)
                if lits:
                    add(base_line + i, "history", lits[-1][1])

    # ② _history_list = [ ... what = "..." ... ]
    for m in re.finditer(r"(?m)^[ \t]*(?:store\.)?_history_list[ \t]*=[ \t]*\[", text):
        parsed = _parse_list_block(text, m)
        if not parsed:
            continue
        block, ob, _ = parsed
        base_line = _line_at(text, ob)
        for wm in re.finditer(r"\bwhat\s*=\s*", block):
            lit_start = wm.end()
            if lit_start >= len(block) or block[lit_start] not in ("'", '"'):
                continue
            q = block[lit_start]
            triple = block[lit_start:lit_start + 3] == q * 3
            if triple:
                end = block.find(q * 3, lit_start + 3)
                literal = block[lit_start:end + 3] if end >= 0 else ""
            else:
                j = lit_start + 1
                while j < len(block):
                    if block[j] == "\\":
                        j += 2
                        continue
                    if block[j] == q:
                        j += 1
                        break
                    j += 1
                literal = block[lit_start:j]
            try:
                val = ast.literal_eval(literal)
            except Exception:
                continue
            add(base_line + block.count("\n", 0, wm.start()), "history", val)

    # ③ e.what = "..." / h.what = "..." assignments anywhere
    pat3 = re.compile(r"\.what\s*=\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")
    for m in pat3.finditer(text):
        try:
            val = ast.literal_eval(m.group(1))
        except Exception:
            continue
        add(_line_at(text, m.start()), "history", val)

    # ④ choice fixture lists: caps = [ "...", ... ]
    for m in re.finditer(r"(?m)^[ \t]*(?:caps|captions|choice_captions|choices)[ \t]*=[ \t]*\[", text):
        parsed = _parse_list_block(text, m)
        if not parsed:
            continue
        block, ob, _ = parsed
        base_line = _line_at(text, ob)
        try:
            vals = ast.literal_eval(block)
        except Exception:
            vals = None
        if isinstance(vals, (list, tuple)):
            try:
                node = ast.parse("x = " + block, mode="exec").body[0].value
                elts = getattr(node, "elts", [])
            except Exception:
                elts = []
            if len(elts) == len(vals):
                for elt, val in zip(elts, vals):
                    if isinstance(val, str):
                        add(base_line + getattr(elt, "lineno", 1) - 1, "choice", val)
            else:
                for val in vals:
                    if isinstance(val, str):
                        add(base_line, "choice", val)
        else:
            for i, line in enumerate(block.splitlines()):
                for _, val in _string_literals_in_span(line, base_line + i):
                    add(base_line + i, "choice", val)

    # ⑤ E(caption="...") / dict {"caption": "..."} direct string values
    pat5 = re.compile(r"\bcaption\s*=\s*(?:_\s*\(\s*)?(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")
    for m in pat5.finditer(text):
        try:
            val = ast.literal_eval(m.group(1))
        except Exception:
            continue
        add(_line_at(text, m.start()), "choice", val)

    # ⑥ renpy.notify(...) / show_screen("notify", ...) calls (multi-line safe)
    for m in re.finditer(r"\brenpy\.notify\s*\(|\bshow_screen\s*\(\s*[\"']notify[\"']", text):
        ob = text.find("(", m.start())
        if ob < 0:
            continue
        cb = _find_close(text, ob, "(", ")")
        if cb < 0:
            continue
        block = text[ob:cb + 1]
        base_line = _line_at(text, ob)
        for line_no, val in _string_literals_in_span(block, base_line):
            add(line_no, "notice", val)

    # ⑦ message = ... lines (confirm/layout/notify fixture args)
    for m in re.finditer(r"\bmessage\s*=", text):
        line_end = text.find("\n", m.end())
        if line_end < 0:
            line_end = len(text)
        seg = text[m.end():line_end]
        line_no = _line_at(text, m.start())
        for _, val in _string_literals_in_span(seg, line_no):
            add(line_no, "notice", val)

    # ⑧ bookmark fixtures: persistent.bookmarks = [{"text": "..."}] / new_bookmark_text = "..."
    for m in re.finditer(r"(?m)^[ \t]*(?:store\.)?persistent\.bookmarks[ \t]*=[ \t]*\[", text):
        parsed = _parse_list_block(text, m)
        if not parsed:
            continue
        block, ob, _ = parsed
        base_line = _line_at(text, ob)
        try:
            vals = ast.literal_eval(block)
        except Exception:
            vals = None
        if isinstance(vals, (list, tuple)):
            try:
                node = ast.parse("x = " + block, mode="exec").body[0].value
                elts = getattr(node, "elts", [])
            except Exception:
                elts = []
            if len(elts) == len(vals):
                for elt, val in zip(elts, vals):
                    if isinstance(val, dict) and isinstance(val.get("text"), str):
                        add(base_line + getattr(elt, "lineno", 1) - 1, "bookmark", val["text"])
            else:
                for val in vals:
                    if isinstance(val, dict) and isinstance(val.get("text"), str):
                        add(base_line, "bookmark", val["text"])
    pat8b = re.compile(r"(?:store\.)?new_bookmark_text\s*=\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")
    for m in pat8b.finditer(text):
        try:
            val = ast.literal_eval(m.group(1))
        except Exception:
            continue
        add(_line_at(text, m.start()), "bookmark", val)

    # ⑨ AI chat fixtures: ai_input_buffer = "...", ai_sessions[...] = / .extend([{"text": "..."}])
    pat9a = re.compile(r"\bai_input_buffer\s*=\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")
    for m in pat9a.finditer(text):
        try:
            val = ast.literal_eval(m.group(1))
        except Exception:
            continue
        add(_line_at(text, m.start()), "ai", val)
    for m in re.finditer(r"ai_sessions\[[^\]]+\](?:\.extend\s*\(\s*\[|\s*=\s*\[)", text):
        ob = text.rfind("[", m.start(), m.end())
        if ob < 0:
            continue
        cb = _find_close(text, ob)
        if cb < 0:
            continue
        block = text[ob:cb + 1]
        base_line = _line_at(text, ob)
        try:
            vals = ast.literal_eval(block)
        except Exception:
            vals = None
        if isinstance(vals, (list, tuple)):
            try:
                node = ast.parse("x = " + block, mode="exec").body[0].value
                elts = getattr(node, "elts", [])
            except Exception:
                elts = []
            if len(elts) == len(vals):
                for elt, val in zip(elts, vals):
                    if isinstance(val, dict) and isinstance(val.get("text"), str):
                        add(base_line + getattr(elt, "lineno", 1) - 1, "ai", val["text"])
            else:
                for val in vals:
                    if isinstance(val, dict) and isinstance(val.get("text"), str):
                        add(base_line, "ai", val["text"])

    # ⑩ monologue fixture default: _qa_spec.get("msg", "...")
    pat10 = re.compile(r"\.get\(\s*[\"']msg[\"']\s*,\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")
    for m in pat10.finditer(text):
        try:
            val = ast.literal_eval(m.group(1))
        except Exception:
            continue
        add(_line_at(text, m.start()), "monologue", val)

    # ⑪ 「我的推理」attempt_log 的 __tc__ 内阁手记夹具
    for m in re.finditer(
        r"(?m)^[ \t]*(?:[A-Za-z_][A-Za-z0-9_]*\.)?attempt_log[ \t]*=[ \t]*\[",
        text,
    ):
        parsed = _parse_list_block(text, m)
        if not parsed:
            continue
        block, ob, _ = parsed
        base_line = _line_at(text, ob)
        try:
            node = ast.parse("x = " + block, mode="exec").body[0].value
            elts = getattr(node, "elts", [])
        except Exception:
            elts = []

        for elt in elts:
            if not isinstance(elt, ast.Dict):
                continue
            kv = {}
            for k, v in zip(elt.keys, elt.values):
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    kv[k.value] = v
            c1n = kv.get("c1")
            if _str_val(c1n) != "__tc__":
                continue
            tn = kv.get("tc_text")
            if tn is None:
                continue
            add(base_line + getattr(elt, "lineno", 1) - 1, "thought", _str_val(tn))

    # ⑫ 追记夹具：runtime_annotations 整表 / 单条赋值
    def _emit_annotations_node(node, base_line):
        if isinstance(node, ast.Dict):
            for val in node.values:
                _emit_annotations_node(val, base_line)
        elif isinstance(node, (ast.List, ast.Tuple)):
            for elt in node.elts:
                if isinstance(elt, (ast.Tuple, ast.List)):
                    if len(elt.elts) >= 2:
                        _emit_node(elt.elts[1], "annotation", base_line)
                else:
                    _emit_node(elt, "annotation", base_line)
        else:
            _emit_node(node, "annotation", base_line)

    for m in re.finditer(
        r"(?m)^[ \t]*(?:\$[ \t]+)?(?:[A-Za-z_][A-Za-z0-9_]*\.)?runtime_annotations"
        r"[ \t]*=[ \t]*\{",
        text,
    ):
        ob = text.find("{", m.end() - 1)
        if ob < 0:
            continue
        cb = _find_close(text, ob, "{", "}")
        if cb < 0:
            continue
        block = text[ob:cb + 1]
        base_line = _line_at(text, ob)
        try:
            node = ast.parse("x = " + block, mode="exec").body[0].value
        except Exception:
            node = None
        if node is not None:
            _emit_annotations_node(node, base_line)

    for m in re.finditer(
        r"(?m)^[ \t]*(?:\$[ \t]+)?(?:[A-Za-z_][A-Za-z0-9_]*\.)?runtime_annotations"
        r"[ \t]*\[[^\]\n]*\][ \t]*=[ \t]*\[",
        text,
    ):
        ob = text.find("[", m.end() - 1)
        if ob < 0:
            continue
        cb = _find_close(text, ob)
        if cb < 0:
            continue
        block = text[ob:cb + 1]
        base_line = _line_at(text, ob)
        try:
            node = ast.parse("x = " + block, mode="exec").body[0].value
        except Exception:
            node = None
        if node is not None:
            _emit_annotations_node(node, base_line)

    # ⑬ 词库夹具：keyword_bank = ["…", ...]
    for m in re.finditer(
        r"(?m)^[ \t]*(?:\$[ \t]+)?(?:[A-Za-z_][A-Za-z0-9_]*\.)?keyword_bank[ \t]*=[ \t]*\[",
        text,
    ):
        parsed = _parse_list_block(text, m)
        if not parsed:
            continue
        block, ob, _ = parsed
        base_line = _line_at(text, ob)
        try:
            node = ast.parse("x = " + block, mode="exec").body[0].value
        except Exception:
            node = None
        if node is not None:
            for elt in getattr(node, "elts", []):
                _emit_node(elt, "keyword", base_line)

    # ⑭ 条件列表／重审／矛盾夹具：显式键赋值、目标/推翻点列表、
    #    重审碎片与结果字典、ContradictionPair.from_dict 字典。
    cond_visible_keys = {
        "title", "explanation", "hint", "claim", "label", "lines",
        "name", "derivation", "reconclusion", "message",
    }

    def _emit_cond_dict(node, base_line):
        if not isinstance(node, ast.Dict):
            return
        for k, v in zip(node.keys, node.values):
            if isinstance(k, ast.Constant) and isinstance(k.value, str) \
                    and k.value in cond_visible_keys:
                _emit_node(v, "conditional", base_line)
            elif isinstance(v, ast.Dict):
                _emit_cond_dict(v, base_line)
            elif isinstance(v, (ast.List, ast.Tuple)):
                for elt in v.elts:
                    if isinstance(elt, ast.Dict):
                        _emit_cond_dict(elt, base_line)

    for m in re.finditer(
        r'(?m)^[ \t]*(?:\$[ \t]+)?(?:[A-Za-z_][A-Za-z0-9_]*\.)*'
        r'[A-Za-z_][A-Za-z0-9_]*\[["\'](?:name|hint|derivation|reconclusion)["\']\]'
        r'[ \t]*=[ \t]*(.+)$',
        text,
    ):
        line_no = _line_at(text, m.start())
        try:
            node = ast.parse("x = " + m.group(1).strip(), mode="exec").body[0].value
        except Exception:
            continue
        _emit_node(node, "conditional", line_no)

    for m in re.finditer(
        r"(?m)^[ \t]*(?:\$[ \t]+)?(?:[A-Za-z_][A-Za-z0-9_]*\.)*"
        r"(?:_qa\d*_lines|rt_seq)[ \t]*=[ \t]*\[",
        text,
    ):
        parsed = _parse_list_block(text, m)
        if not parsed:
            continue
        block, ob, _ = parsed
        base_line = _line_at(text, ob)
        try:
            node = ast.parse("x = " + block, mode="exec").body[0].value
        except Exception:
            continue
        _emit_node(node, "conditional", base_line)

    for m in re.finditer(r"ContradictionPair\.from_dict\s*\(\s*\{", text):
        ob = text.find("{", m.start())
        if ob < 0:
            continue
        cb = _find_close(text, ob, "{", "}")
        if cb < 0:
            continue
        block = text[ob:cb + 1]
        base_line = _line_at(text, ob)
        try:
            node = ast.parse("x = " + block, mode="exec").body[0].value
        except Exception:
            continue
        _emit_cond_dict(node, base_line)

    for m in re.finditer(
        r'(?m)^[ \t]*(?:\$[ \t]+)?(?:[A-Za-z_][A-Za-z0-9_]*\.)*'
        r'[A-Za-z_][A-Za-z0-9_]*\[["\'](?:targets|overturn_points)["\']\]'
        r'[ \t]*=[ \t]*\[',
        text,
    ):
        parsed = _parse_list_block(text, m)
        if not parsed:
            continue
        block, ob, _ = parsed
        base_line = _line_at(text, ob)
        try:
            node = ast.parse("x = " + block, mode="exec").body[0].value
        except Exception:
            continue
        for elt in getattr(node, "elts", []):
            if isinstance(elt, ast.Dict):
                _emit_cond_dict(elt, base_line)

    for m in re.finditer(
        r"(?m)^[ \t]*(?:\$[ \t]+)?(?:[A-Za-z_][A-Za-z0-9_]*\.)*"
        r"rt_result[ \t]*=[ \t]*\{",
        text,
    ):
        ob = text.find("{", m.end() - 1)
        if ob < 0:
            continue
        cb = _find_close(text, ob, "{", "}")
        if cb < 0:
            continue
        block = text[ob:cb + 1]
        base_line = _line_at(text, ob)
        try:
            node = ast.parse("x = " + block, mode="exec").body[0].value
        except Exception:
            continue
        _emit_cond_dict(node, base_line)

    # ⑮ 假设面板风格／残响夹具：hs_style_* / hs_resonance_text 单行赋值。
    for m in re.finditer(
        r"(?m)^[ \t]*(?:\$[ \t]+)?(?:[A-Za-z_][A-Za-z0-9_]*\.)*"
        r"(hs_style_label|hs_style_desc|hs_style_reaction|hs_resonance_text)"
        r"[ \t]*=[ \t]*(.+)$",
        text,
    ):
        line_no = _line_at(text, m.start())
        try:
            node = ast.parse("x = " + m.group(2).strip(), mode="exec").body[0].value
        except Exception:
            continue
        _emit_node(node, "style", line_no)

    # ⑯ 存档槽夹具：`(slot, week_count, "章节名")` 三元行的章节名。
    for m in re.finditer(
        r"(?m)^[ \t]*\([ \t]*\d+[ \t]*,[ \t]*\d+[ \t]*,[ \t]*"
        r"(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')[ \t]*\)",
        text,
    ):
        line_no = _line_at(text, m.start())
        try:
            val = ast.literal_eval(m.group(1))
        except Exception:
            continue
        add(line_no, "save_chapter", val)

    found.sort(key=lambda x: x[0])
    return found


def load_corpus(root):
    files = []
    for rel in SOURCES:
        p = os.path.join(root, rel)
        if os.path.isfile(p):
            files.append(p)
        elif os.path.isdir(p):
            for dp, dn, fn in os.walk(p):
                dn[:] = [d for d in dn if d not in (".git", "__pycache__", "cache", "saves")]
                for f in fn:
                    low = f.lower()
                    if ".bak" in low:
                        continue
                    if rel == os.path.join("YYZA", "game") and "probe" in low:
                        continue
                    if low.endswith(".md") or low.endswith(".rpy"):
                        files.append(os.path.join(dp, f))
    chunks = []
    for p in sorted(set(files)):
        try:
            chunks.append(open(p, encoding="utf-8", errors="ignore").read())
        except Exception:
            continue
    if not chunks:
        return None, files
    return _norm("\n".join(chunks)), sorted(set(files))


def iter_probe_files(root):
    seen = set()
    for rel in PROBE_ROOTS:
        base = os.path.join(root, rel)
        if not os.path.isdir(base):
            continue
        for dp, dn, fn in os.walk(base):
            dn[:] = [d for d in dn if d not in (".git", "__pycache__", "cache", "saves")]
            for f in fn:
                low = f.lower()
                if not low.endswith(".rpy") or "probe" not in low or ".bak" in low:
                    continue
                p = os.path.join(dp, f)
                rp = os.path.realpath(p)
                if rp in seen:
                    continue
                seen.add(rp)
                yield p


def scan(root):
    corpus, corpus_files = load_corpus(root)
    if corpus is None:
        return {"rc": 3, "probe_files": 0, "fixture_files": 0, "fixture_lines": 0,
                "ungrounded": [], "corpus_files": [], "error": "找不到出处语料"}
    probe_files = 0
    fixture_files = 0
    total = 0
    ungrounded = []
    for p in iter_probe_files(root):
        probe_files += 1
        try:
            text = open(p, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        lines = extract_fixture_lines(text)
        if not lines:
            continue
        fixture_files += 1
        for line_no, kind, val in lines:
            total += 1
            if _norm(val) not in corpus:
                rel = os.path.relpath(p, root).replace("\\", "/")
                ungrounded.append((rel, line_no, kind, val))
    rc = 1 if ungrounded else (2 if total == 0 else 0)
    return {"rc": rc, "probe_files": probe_files, "fixture_files": fixture_files,
            "fixture_lines": total, "ungrounded": ungrounded,
            "corpus_files": corpus_files, "error": ""}


def selftest():
    cases = []
    src = 'rows = [\n    (None, {}, "原文甲。"),\n    ("甲", {"color": "#fff"}, "原文乙"),\n]\n'
    lines = extract_fixture_lines(src)
    cases.append(("rows_extract", len(lines) == 2 and [x[2] for x in lines] == ["原文甲。", "原文乙"]))
    src2 = 'rows = [\n    (None, {}, "“原文丙。”他说，然后离开。"),\n]\n'
    l2 = extract_fixture_lines(src2)
    cases.append(("rows_literal", len(l2) == 1 and l2[0][2].startswith("“原文丙")))
    src3 = '''store._history_list = [
    E(who="甲", who_args={"color": "#5A7BA8"},
      what="历史夹具一。"),
    E(who=None, who_args={},
      what="历史夹具二。"),
]
'''
    l3 = extract_fixture_lines(src3)
    cases.append(("history_list", [x[2] for x in l3] == ["历史夹具一。", "历史夹具二。"]))
    src4 = 'x = Object()\nx.what = "赋值夹具。"\n'
    l4 = extract_fixture_lines(src4)
    cases.append(("what_assign", [x[2] for x in l4] == ["赋值夹具。"]))
    src5 = '''def f():
    caps = [
        "选项夹具一。",
        "选项夹具二。",
    ]
'''
    l5 = extract_fixture_lines(src5)
    cases.append(("choice_caps", len(l5) == 2 and all(x[1] == "choice" for x in l5)
                  and [x[2] for x in l5] == ["选项夹具一。", "选项夹具二。"]))
    src6 = 'items = [E(caption="直接选项夹具。", action=None)]\n'
    l6 = extract_fixture_lines(src6)
    cases.append(("choice_caption_direct", len(l6) == 1 and l6[0][1] == "choice"))
    src7 = 'renpy.show_screen("notify", message=_qa_spec.get("message", "通知夹具。"))\n'
    l7 = extract_fixture_lines(src7)
    cases.append(("notify_get_default", len(l7) == 1 and l7[0][1] == "notice" and l7[0][2] == "通知夹具。"))
    src8 = 'renpy.notify("书签夹具。")\n'
    l8 = extract_fixture_lines(src8)
    cases.append(("notify_call", len(l8) == 1 and l8[0][2] == "书签夹具。"))
    src9 = '    message=_("确认夹具。"),\n'
    l9 = extract_fixture_lines(src9)
    cases.append(("message_assign", len(l9) == 1 and l9[0][1] == "notice" and l9[0][2] == "确认夹具。"))
    src10 = '''persistent.bookmarks = [
    {"text": "书签夹具一。", "color": "red"},
    {"text": "书签夹具二。", "color": "green"},
]
'''
    l10 = extract_fixture_lines(src10)
    cases.append(("bookmark_list", len(l10) == 2 and all(x[1] == "bookmark" for x in l10)
                  and [x[2] for x in l10] == ["书签夹具一。", "书签夹具二。"]))
    src11 = 'store.new_bookmark_text = "书签输入夹具。"\n'
    l11 = extract_fixture_lines(src11)
    cases.append(("bookmark_input", len(l11) == 1 and l11[0][1] == "bookmark"
                  and l11[0][2] == "书签输入夹具。"))
    src12 = '''store.ai_sessions["kisarazu"].extend([
    {"role": "user", "text": "AI夹具一。", "layer_mode": None},
])
'''
    l12 = extract_fixture_lines(src12)
    cases.append(("ai_sessions", len(l12) == 1 and l12[0][1] == "ai"
                  and l12[0][2] == "AI夹具一。"))
    src13 = 'store.ai_input_buffer = "AI输入夹具。"\n'
    l13 = extract_fixture_lines(src13)
    cases.append(("ai_input", len(l13) == 1 and l13[0][1] == "ai"
                  and l13[0][2] == "AI输入夹具。"))
    src14 = '_msg = str(_qa_spec.get("msg", "独白夹具。"))\n'
    l14 = extract_fixture_lines(src14)
    cases.append(("monologue_msg", len(l14) == 1 and l14[0][1] == "monologue"
                  and l14[0][2] == "独白夹具。"))
    src15 = '''st.attempt_log = [
    {"c1": "H01", "c2": "H06"},
    {"c1": "__tc__", "tc_text": "手记夹具。"},
]
'''
    l15 = extract_fixture_lines(src15)
    cases.append(("attempt_log_literal", len(l15) == 1 and l15[0][1] == "thought"
                  and l15[0][2] == "手记夹具。"))
    src16 = '''_long_note = (
    "手记夹具一。"
    "手记夹具二。"
)
st.attempt_log = [
    {"c1": "__tc__", "tc_text": _long_note},
]
'''
    l16 = extract_fixture_lines(src16)
    cases.append(("attempt_log_var", len(l16) == 1 and l16[0][1] == "thought"
                  and l16[0][2] == "手记夹具一。手记夹具二。"))
    src17 = '''_ann = (
    "批注夹具一。"
    "批注夹具二。"
)
st.runtime_annotations = {
    "H01": [(1, _ann), (1, "批注夹具三。")],
    "style_profile": [(1, "我的走法：" + _ann)],
}
'''
    l17 = extract_fixture_lines(src17)
    cases.append(("runtime_annotations_dict",
                  [x[2] for x in l17 if x[1] == "annotation"] == [
                      "批注夹具一。批注夹具二。", "批注夹具三。",
                      "我的走法：", "批注夹具一。批注夹具二。"]))
    src18 = '''_long = (
    "批注夹具甲。"
    "批注夹具乙。"
)
st.runtime_annotations["U11"] = [(7, _long * 2)]
'''
    l18 = extract_fixture_lines(src18)
    cases.append(("runtime_annotations_subscript",
                  len(l18) == 1 and l18[0][1] == "annotation"
                  and l18[0][2] == "批注夹具甲。批注夹具乙。"))
    src19 = '''_kw = "词条夹具甲。"
st.keyword_bank = ["词条夹具乙。", _kw]
'''
    l19 = extract_fixture_lines(src19)
    cases.append(("keyword_bank_literal",
                  len(l19) == 2 and [x[1] for x in l19] == ["keyword", "keyword"]
                  and [x[2] for x in l19] == ["词条夹具乙。", "词条夹具甲。"]))
    src20 = '''_cond_long = (
    "原文甲。"
    "原文乙。"
)
_cfg = {}
_cfg["name"] = "原文甲。"
_cfg["hint"] = _cond_long
_cfg["derivation"] = _cond_long
_u["reconclusion"] = "原文乙。"
'''
    l20 = extract_fixture_lines(src20)
    cases.append(("conditional_subscript",
                  [x[2] for x in l20 if x[1] == "conditional"] == [
                      "原文甲。", "原文甲。原文乙。", "原文甲。原文乙。", "原文乙。"]))
    src21 = '''_long = "原文甲。原文乙。"
_u["targets"] = [
    {"kind": "a", "claim": "原文甲。"},
    {"kind": "b", "claim": _long},
]
_u["overturn_points"] = [{"id": "o1", "label": "原文乙。"}]
'''
    l21 = extract_fixture_lines(src21)
    cases.append(("conditional_targets",
                  [x[2] for x in l21 if x[1] == "conditional"] == [
                      "原文甲。", "原文甲。原文乙。", "原文乙。"]))
    src22 = '''_qa68_lines = [
    "原文甲。",
    "原文乙。",
]
rt_result = {"success": False, "message": "原文乙。"}
$ rt_seq = [
    ("step", "原文甲。"),
    ("step", "原文乙。"),
]
'''
    l22 = extract_fixture_lines(src22)
    cases.append(("conditional_lines_seq_result",
                  [x[2] for x in l22 if x[1] == "conditional"] == [
                      "原文甲。", "原文乙。", "原文乙。", "原文甲。", "原文乙。"]))
    src23 = '''_pair_long = "原文甲。原文乙。"
pair = ContradictionPair.from_dict({
    "title": "原文甲。",
    "left_record": {
        "title": "原文乙。",
        "lines": ["原文甲。", "原文乙。"],
    },
    "right_record": {
        "title": "原文甲。",
        "lines": ["原文乙。"],
    },
    "explanation": _pair_long,
    "hint": "原文甲。",
})
'''
    l23 = extract_fixture_lines(src23)
    cases.append(("conditional_contradiction_pair",
                  [x[2] for x in l23 if x[1] == "conditional"] == [
                      "原文甲。", "原文乙。", "原文甲。", "原文乙。", "原文甲。",
                      "原文乙。", "原文甲。原文乙。", "原文甲。"]))
    src24 = '''_style_long = (
    "原文甲。"
    "原文乙。"
)
st.hs_style_label = "原文甲。"
st.hs_style_desc = "原文乙。"
st.hs_style_reaction = _style_long
st.hs_resonance_text = "原文甲。原文乙。"
'''
    l24 = extract_fixture_lines(src24)
    cases.append(("style_fields",
                  [x[2] for x in l24 if x[1] == "style"] == [
                      "原文甲。", "原文乙。", "原文甲。原文乙。", "原文甲。原文乙。"]))
    src25 = '''items = [
    (1, 2, "原文甲。"),
    (2, 1, "原文乙。"),
]
'''
    l25 = extract_fixture_lines(src25)
    cases.append(("save_chapter_tuples",
                  [x[2] for x in l25 if x[1] == "save_chapter"] == ["原文甲。", "原文乙。"]))
    norm_corpus = _norm("原文甲。\n原文乙\n历史夹具一。历史夹具二。赋值夹具。选项夹具一。选项夹具二。"
                        "直接选项夹具。通知夹具。书签夹具。书签夹具一。书签夹具二。书签输入夹具。"
                        "AI夹具一。AI输入夹具。独白夹具。确认夹具。手记夹具。")
    cases.append(("norm_match", all(_norm(x) in norm_corpus for x in [
        "原文甲。", "原文乙", "历史夹具一。", "通知夹具。", "确认夹具。"])))
    cases.append(("empty_probe", extract_fixture_lines('label splashscreen:\n    pass\n') == []))
    with tempfile.TemporaryDirectory(prefix="qa_probe_fixture_") as td:
        os.makedirs(os.path.join(td, "脚本", "原作"))
        os.makedirs(os.path.join(td, "YYZA", "game", "script"))
        os.makedirs(os.path.join(td, "tools", "src"))
        open(os.path.join(td, "脚本", "原作", "有翼之暗.md"), "w", encoding="utf-8").write("原文甲。\n原文乙\n")
        open(os.path.join(td, "YYZA", "game", "script", "x.rpy"), "w", encoding="utf-8").write('    "选项夹具一。"\n')
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(src)
        r1 = scan(td)
        cases.append(("e2e_grounded", r1["rc"] == 0 and r1["fixture_lines"] == 2))
        bad = 'rows = [\n    (None, {}, "原文甲。"),\n    (None, {}, "自创夹具。"),\n]\n'
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(bad)
        r2 = scan(td)
        cases.append(("e2e_ungrounded", r2["rc"] == 1 and len(r2["ungrounded"]) == 1))
        bad_choice = 'def f():\n    caps = ["自创选项。"]\n'
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(bad_choice)
        r2b = scan(td)
        cases.append(("e2e_ungrounded_choice", r2b["rc"] == 1 and r2b["ungrounded"][0][2] == "choice"))
        bad_thought = 'st.attempt_log = [{"c1": "__tc__", "tc_text": "自创手记。"}]\n'
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(bad_thought)
        r2c = scan(td)
        cases.append(("e2e_ungrounded_thought", r2c["rc"] == 1 and r2c["ungrounded"][0][2] == "thought"))
        bad_ann = 'st.runtime_annotations = {"H01": [(1, "自创批注。")]}\n'
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(bad_ann)
        r2d = scan(td)
        cases.append(("e2e_ungrounded_annotation", r2d["rc"] == 1 and r2d["ungrounded"][0][2] == "annotation"))
        bad_kw = 'st.keyword_bank = ["自创词条。"]\n'
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(bad_kw)
        r2e = scan(td)
        cases.append(("e2e_ungrounded_keyword", r2e["rc"] == 1 and r2e["ungrounded"][0][2] == "keyword"))
        bad_cond = '_cfg["name"] = "自创条件。"\n'
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(bad_cond)
        r2f = scan(td)
        cases.append(("e2e_ungrounded_conditional", r2f["rc"] == 1 and r2f["ungrounded"][0][2] == "conditional"))
        bad_style = 'st.hs_style_label = "自创风格。"\n'
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(bad_style)
        r2g = scan(td)
        cases.append(("e2e_ungrounded_style", r2g["rc"] == 1 and r2g["ungrounded"][0][2] == "style"))
        bad_save = 'items = [\n    (1, 2, "自创章节。"),\n]\n'
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(bad_save)
        r2h = scan(td)
        cases.append(("e2e_ungrounded_save_chapter", r2h["rc"] == 1 and r2h["ungrounded"][0][2] == "save_chapter"))
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write("label splashscreen:\n    pass\n")
        r3 = scan(td)
        cases.append(("e2e_empty", r3["rc"] == 2 and r3["fixture_lines"] == 0))
    ok = sum(1 for _, passed in cases if passed)
    for name, passed in cases:
        print(("  ✅ " if passed else "  ❌ ") + name)
    print("SELFTEST %d/%d %s" % (ok, len(cases), "PASS" if ok == len(cases) else "FAIL"))
    return 0 if ok == len(cases) else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    root = ROOT
    if "--root" in argv:
        try:
            root = os.path.abspath(argv[argv.index("--root") + 1])
        except Exception:
            print("用法：check_probe_fixture_lines.py [--root <仓库根>] [--selftest]")
            return 3
    r = scan(root)
    print("=" * 78)
    print("探针夹具文案出处自检  check_probe_fixture_lines.py")
    print("=" * 78)
    print("扫描探针文件：%d 个 ｜ 含夹具文件：%d 个 ｜ 夹具文案：%d 条 ｜ 出处语料：%d 个文件"
          % (r["probe_files"], r["fixture_files"], r["fixture_lines"], len(r["corpus_files"])))
    if r.get("error"):
        print("❌ " + r["error"])
    elif r["rc"] == 2:
        print("⚠️ 扫描面为空：没有发现任何探针夹具文案（⛔ 不等于干净）")
    elif r["rc"] == 0:
        print("✅ 全部夹具文案均可在《原作》、正式剧本或游戏内 UI 文案中找到原文出处")
    else:
        print("🔍 未找到出处的夹具文案 %d 条（须改为原文摘录或删除）：" % len(r["ungrounded"]))
        for rel, line_no, kind, val in r["ungrounded"]:
            preview = val.replace("\n", " ")[:72]
            print("   - [%s] %s:%d  %s%s" % (kind, rel, line_no, preview, "…" if len(val) > 72 else ""))
    print("RESULT: %s" % {0: "PASS", 1: "REVIEW", 2: "EMPTY_SCOPE", 3: "ENV"}[r["rc"]])
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))