#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_probe_fixture_lines.py —— 探针历史夹具台词出处自检（只读 · 筛查器）

守什么
----------------------------------------------------------------------------
预览探针常往 `_history_list` 里塞 mock 台词来测长文本/滚动/极端字号。
这些台词只该是《有翼之暗》原作或正式剧本里的原文摘录；自创台词一旦混入，
预览图就会被误认成游戏内容（2026-12-22 QA187/QA185 实际发生过）。

扫描面
----------------------------------------------------------------------------
`tools/`、`tests/`、`YYZA/game/` 下文件名含 `probe` 的 `.rpy`：
  ① `rows = [ (who, args, what), ... ]` 里的三元组字符串；
  ② `_history_list = [ ... ]` 块里的 `what = "..."`；
  ③ 探针源码里任何 `.what = "..."` 直接赋值。
只检查含中文的夹具台词；`who`（角色名）、颜色、UI 占位提示不在射程。

出处语料
----------------------------------------------------------------------------
`脚本/原作/有翼之暗.md` ＋ `脚本/剧本/**/*.md`（跳过 .bak）＋
`YYZA/game/script/**/*.rpy`。比对时忽略空白差异（原作 md 可能硬换行）。

退出码
----------------------------------------------------------------------------
0 = 至少 1 行夹具台词，且全部能在出处语料中找到；
1 = 有找不到出处的夹具台词（REVIEW，不阻断，逐条点名）；
2 = 没有扫到任何夹具台词（扫描面为空，不可信，⛔ 不当「干净」）；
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

SOURCES = [
    os.path.join("脚本", "原作", "有翼之暗.md"),
    os.path.join("脚本", "剧本"),
    os.path.join("YYZA", "game", "script"),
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
    pat = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')
    for m in pat.finditer(body):
        try:
            val = ast.literal_eval(m.group(0))
        except Exception:
            continue
        if isinstance(val, str):
            out.append((base_line + body.count("\n", 0, m.start()), val))
    return out


def extract_fixture_lines(text):
    """Return list of (line_no, text) history-fixture dialogue strings in a probe file."""
    found = []
    seen = set()

    def add(line_no, val):
        if not isinstance(val, str):
            return
        v = val.strip()
        if len(v) < 2 or not CJK_RE.search(v):
            return
        key = (line_no, v)
        if key in seen:
            return
        seen.add(key)
        found.append(key)

    # ① rows = [ (who, args, what), ... ]
    for m in re.finditer(r"(?m)^[ \t]*rows[ \t]*=[ \t]*\[", text):
        ob = text.find("[", m.start())
        cb = _find_close(text, ob)
        if cb < 0:
            continue
        block = text[ob:cb + 1]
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
                        add(base_line + getattr(elt, "lineno", 1) - 1, row[-1])
            else:
                for row in rows:
                    if isinstance(row, (list, tuple)) and len(row) >= 3:
                        add(base_line, row[-1])
        else:
            # fallback: last string literal on each row line
            for i, line in enumerate(block.splitlines()):
                lits = _string_literals_in_span(line, base_line + i)
                if lits:
                    add(base_line + i, lits[-1][1])

    # ② _history_list = [ ... what = "..." ... ]
    for m in re.finditer(r"(?m)^[ \t]*(?:store\.)?_history_list[ \t]*=[ \t]*\[", text):
        ob = text.find("[", m.start())
        cb = _find_close(text, ob)
        if cb < 0:
            continue
        block = text[ob:cb + 1]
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
            add(base_line + block.count("\n", 0, wm.start()), val)

    # ③ e.what = "..." / h.what = "..." assignments anywhere
    pat3 = re.compile(r"\.what\s*=\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")
    for m in pat3.finditer(text):
        try:
            val = ast.literal_eval(m.group(1))
        except Exception:
            continue
        add(_line_at(text, m.start()), val)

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
                dn[:] = [d for d in dn if d not in (".git", "__pycache__")]
                for f in fn:
                    if f.endswith(".md") and ".bak" not in f.lower():
                        files.append(os.path.join(dp, f))
                    elif f.endswith(".rpy") and ".bak" not in f.lower():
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
        for line_no, val in lines:
            total += 1
            if _norm(val) not in corpus:
                rel = os.path.relpath(p, root).replace("\\", "/")
                ungrounded.append((rel, line_no, val))
    rc = 1 if ungrounded else (2 if total == 0 else 0)
    return {"rc": rc, "probe_files": probe_files, "fixture_files": fixture_files,
            "fixture_lines": total, "ungrounded": ungrounded,
            "corpus_files": corpus_files, "error": ""}


def selftest():
    cases = []
    # 1 rows grounded
    src = 'rows = [\n    (None, {}, "原文甲。"),\n    ("甲", {"color": "#fff"}, "原文乙"),\n]\n'
    lines = extract_fixture_lines(src)
    cases.append(("rows_extract", len(lines) == 2 and [x[1] for x in lines] == ["原文甲。", "原文乙"]))
    # 2 rows long literal with commas/quotes
    src2 = 'rows = [\n    (None, {}, "“原文丙。”他说，然后离开。"),\n]\n'
    cases.append(("rows_literal", extract_fixture_lines(src2) == [] or extract_fixture_lines(src2)[0][1].startswith("“原文丙")))
    # 3 history_list what=
    src3 = '''store._history_list = [
    E(who="甲", who_args={"color": "#5A7BA8"},
      what="历史夹具一。"),
    E(who=None, who_args={},
      what="历史夹具二。"),
]
'''
    l3 = extract_fixture_lines(src3)
    cases.append(("history_list", [x[1] for x in l3] == ["历史夹具一。", "历史夹具二。"]))
    # 4 .what assignment
    src4 = 'x = Object()\nx.what = "赋值夹具。"\n'
    cases.append(("what_assign", [x[1] for x in extract_fixture_lines(src4)] == ["赋值夹具。"]))
    # 5 whitespace-insensitive match
    norm_corpus = _norm("原文甲。\n原文乙\n历史夹具一。历史夹具二。赋值夹具。")
    cases.append(("norm_match", _norm("原文甲。") in norm_corpus and _norm("原文乙") in norm_corpus))
    # 6 no fixture
    cases.append(("empty_probe", extract_fixture_lines('label splashscreen:\n    pass\n') == []))
    # 7 end-to-end temp tree grounded / ungrounded / empty
    with tempfile.TemporaryDirectory(prefix="qa_probe_fixture_") as td:
        os.makedirs(os.path.join(td, "脚本", "原作"))
        os.makedirs(os.path.join(td, "tools", "src"))
        open(os.path.join(td, "脚本", "原作", "有翼之暗.md"), "w", encoding="utf-8").write("原文甲。\n原文乙\n")
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(src)
        r1 = scan(td)
        cases.append(("e2e_grounded", r1["rc"] == 0 and r1["fixture_lines"] == 2))
        open(os.path.join(td, "tools", "src", "_t_probe.rpy"), "w", encoding="utf-8").write(src3)
        r2 = scan(td)
        cases.append(("e2e_ungrounded", r2["rc"] == 1 and len(r2["ungrounded"]) == 2))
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
    print("探针历史夹具台词出处自检  check_probe_fixture_lines.py")
    print("=" * 78)
    print("扫描探针文件：%d 个 ｜ 含夹具文件：%d 个 ｜ 夹具台词：%d 行 ｜ 出处语料：%d 个文件"
          % (r["probe_files"], r["fixture_files"], r["fixture_lines"], len(r["corpus_files"])))
    if r.get("error"):
        print("❌ " + r["error"])
    elif r["rc"] == 2:
        print("⚠️ 扫描面为空：没有发现任何探针历史夹具台词（⛔ 不等于干净）")
    elif r["rc"] == 0:
        print("✅ 全部夹具台词均可在《原作》或正式剧本中找到原文出处")
    else:
        print("🔍 未找到出处的夹具台词 %d 行（须改为原文摘录或删除）：" % len(r["ungrounded"]))
        for rel, line_no, val in r["ungrounded"]:
            preview = val.replace("\n", " ")[:72]
            print("   - %s:%d  %s%s" % (rel, line_no, preview, "…" if len(val) > 72 else ""))
    print("RESULT: %s" % {0: "PASS", 1: "REVIEW", 2: "EMPTY_SCOPE", 3: "ENV"}[r["rc"]])
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))