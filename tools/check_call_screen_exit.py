#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""call screen 出口检查器 —— 屏若没有任何"结束交互"的动作，call screen 会永久等 _return。

🔴 为什么 lint 看不见（2026-11-07 实证）：
    `call screen X` 的实现是 show_screen(X, _transient=True) + ui.interact()
    （SDK renpy/exports/statementexports.py:327-341）。
    交互只在 Return / Jump / Call 等**抛出结束**的动作下返回；
    `Hide(...)` / `renpy.hide_screen(...)` 只是把屏移出场景列表
    （SDK renpy/display/screen.py:1464-1485），**不会**让 ui.interact 返回。
    ⇒ 屏上只有 Hide 时：点了按钮屏消失、脚本永远卡在 call screen 那一行
       （玩家看到黑屏/底图，点哪都没反应，只能 Esc/主菜单逃出）。

已踩实例（本器就是为它建的）：
    systems/crime_scene_rewind.rpy —— 2026-10-13 fix 以「finish_rewind 内已 hide_screen」
    为由删掉 `Return()`，四个现场回溯入口全部点「离开」即挂死；2026-11-07 复原。

判定口径（宁可漏报也不误报）：
    1. 只看 `call screen NAME` / `renpy.call_screen("NAME")` 打开的屏；
    2. 出口动作集：Return / Jump / Call / ShowMenu / MainMenu / Start / Quit /
       EndInteraction / return_statement / jump_out_of_context；
    3. `use` 子屏与 `Function(fn)` 里的 `renpy.return_statement()` 都算出口
       （子屏递归 3 层；fn 在任意文件里 `def fn` 的块内出现 return_statement）；
    4. 文件名含 probe 的探针文件整份跳过（探针自造样本，不算游戏面）；
    5. 找不到屏定义 ⇒ 跳过（可能是动态屏名，不猜）。

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

RE_SCREEN = re.compile(r'^screen\s+([A-Za-z_][\w]*)\s*(?:\(|:)')
RE_CALL_STMT = re.compile(r'\bcall\s+screen\s+([A-Za-z_][\w]*)')
RE_CALL_FN = re.compile(r'(?:renpy\.)?call_screen\s*\(\s*[\'"]([A-Za-z_][\w]*)[\'"]')
RE_EXIT = re.compile(
    r'\b(?:Return|Jump|Call|ShowMenu|MainMenu|Start|Quit|EndInteraction|'
    r'return_statement|jump_out_of_context)\s*[\(\b]')
RE_USE = re.compile(r'^\s*use\s+([A-Za-z_][\w]*)', re.M)
RE_FUNCTION = re.compile(r'\bFunction\s*\(\s*([A-Za-z_][\w]*)')
RE_DEF = re.compile(r'^([ \t]*)def\s+([A-Za-z_][\w]*)\s*\(', re.M)


def code_only(text):
    """去掉注释与三引号文档串；普通字符串保留（call_screen 的名字在字符串里）。"""
    out = []
    in_triple = None
    for line in text.split("\n"):
        buf = []
        i, n = 0, len(line)
        while i < n:
            if in_triple:
                j = line.find(in_triple, i)
                if j < 0:
                    buf.append(" " * (n - i))
                    i = n
                    break
                buf.append(" " * (j + 3 - i))
                in_triple = None
                i = j + 3
                continue
            ch = line[i]
            if ch == "#":
                buf.append(" " * (n - i))
                i = n
                break
            if line.startswith('"""', i) or line.startswith("'''", i):
                in_triple = line[i:i + 3]
                buf.append(" " * 3)
                i += 3
                continue
            if ch in ('"', "'"):
                q = ch
                j = i + 1
                while j < n:
                    if line[j] == "\\":
                        j += 2
                        continue
                    if line[j] == q:
                        j += 1
                        break
                    j += 1
                buf.append(line[i:j])
                i = j
                continue
            buf.append(ch)
            i += 1
        out.append("".join(buf))
    return "\n".join(out)


def screen_bodies(text):
    """返回 [(name, body)]；body＝缩进块（到下一个顶格非空行为止）。"""
    lines = text.split("\n")
    res = []
    i = 0
    while i < len(lines):
        m = RE_SCREEN.match(lines[i])
        if not m:
            i += 1
            continue
        name = m.group(1)
        body = []
        j = i + 1
        while j < len(lines):
            ln = lines[j]
            if ln.strip() == "":
                body.append(ln)
                j += 1
                continue
            if not ln.startswith((" ", "\t")):
                break
            body.append(ln)
            j += 1
        res.append((name, "\n".join(body)))
        i = j
    return res


def def_bodies(text):
    """收集 [(name, body)]：def 块体。"""
    res = []
    for m in RE_DEF.finditer(text):
        indent = len(m.group(1).replace("\t", "    "))
        name = m.group(2)
        start = text.find("\n", m.start())
        if start < 0:
            continue
        lines = text[start + 1:].split("\n")
        body = []
        for ln in lines:
            if ln.strip() == "":
                body.append(ln)
                continue
            cur = len(ln) - len(ln.lstrip(" \t"))
            cur = cur if "\t" not in ln[:cur] else len(ln[:cur].replace("\t", "    "))
            if cur <= indent:
                break
            body.append(ln)
        res.append((name, "\n".join(body)))
    return res


def main():
    files = []
    for dirpath, _dirnames, filenames in os.walk(ROOT):
        for fn in filenames:
            if fn.endswith(".rpy"):
                files.append(os.path.join(dirpath, fn))

    all_screens = {}
    all_defs = {}
    call_sites = {}
    probes_skipped = 0

    for path in files:
        base = os.path.basename(path)
        try:
            with io.open(path, "r", encoding="utf-8", errors="replace") as f:
                raw = f.read()
        except OSError:
            continue
        code = code_only(raw)
        for m in RE_DEF.finditer(raw):
            all_defs.setdefault(m.group(2), []).append(raw)
        if "probe" in base:
            probes_skipped += 1
            continue
        for lineno, line in enumerate(code.split("\n"), 1):
            for m in RE_CALL_STMT.finditer(line):
                call_sites.setdefault(m.group(1), []).append(
                    (os.path.relpath(path, ROOT), lineno, line.strip()))
            for m in RE_CALL_FN.finditer(line):
                call_sites.setdefault(m.group(1), []).append(
                    (os.path.relpath(path, ROOT), lineno, line.strip()))
        for name, body in screen_bodies(raw):
            all_screens.setdefault(name, []).append((os.path.relpath(path, ROOT), body))

    def fn_returns(fname, seen=None):
        if seen is None:
            seen = set()
        if fname in seen:
            return False
        seen.add(fname)
        for raw in all_defs.get(fname, []):
            for nname, body in def_bodies(raw):
                if nname == fname and "return_statement" in code_only(body):
                    return True
        return False

    def has_exit(name, depth=0, seen=None):
        if seen is None:
            seen = set()
        if name in seen or depth > 3:
            return False
        seen.add(name)
        for _rel, body in all_screens.get(name, []):
            code = code_only(body)
            if RE_EXIT.search(code):
                return True
            for m in RE_FUNCTION.finditer(code):
                if fn_returns(m.group(1)):
                    return True
            for m in RE_USE.finditer(code):
                if has_exit(m.group(1), depth + 1, seen):
                    return True
        return False

    cands = []
    for name in sorted(call_sites):
        if name not in all_screens:
            continue
        if has_exit(name):
            continue
        cands.append((name, call_sites[name], all_screens[name]))

    # 第二类：屏里某些按钮只 hide 自己、不 Return ⇒ 那一个按钮点下去照样悬挂
    #   （整个屏有别的 Return 出口不算——只有那条路径死）。只认"hide 的名字 == 本屏名"，
    #   hide 别的屏（关内部小浮层）是正当代码，⛔ 不报。
    self_hide = []
    for name in sorted(call_sites):
        if name not in all_screens:
            continue
        pat = re.compile(r'(?:hide_screen|Hide)\s*[\(,]\s*[\'"](%s)[\'"]' % re.escape(name))
        seen_lines = set()
        for rel, body in all_screens[name]:
            for line in code_only(body).split("\n"):
                if not pat.search(line):
                    continue
                if RE_EXIT.search(line) or "Return" in line:
                    continue
                key = line.strip()
                if not key or key in seen_lines:
                    continue
                seen_lines.add(key)
                self_hide.append((name, rel, key))

    print("扫描 .rpy: %d 个（探针文件跳过 %d 个）" % (len(files), probes_skipped))
    print("call screen 打开的屏: %d 个（可定位定义 %d 个）"
          % (len(call_sites), sum(1 for n in call_sites if n in all_screens)))
    print()

    if cands:
        print("=== 候选 %d：call screen 的屏没有任何出口动作（会永久等 _return）===" % len(cands))
        for name, sites, defs in cands:
            print("  ▸ %s" % name)
            for rel, lineno, line in sites[:3]:
                print("      call 点 %s:%d  %s" % (rel, lineno, line))
            print("      定义 %s" % ", ".join(rel for rel, _b in defs))
        print()

    if self_hide:
        print("=== 候选 %d：call screen 的屏里「只 hide 自己、不 Return」的按钮（该路径悬挂）==="
              % len(self_hide))
        for name, rel, line in self_hide:
            print("  ▸ %-30s %s  %s" % (name, rel, line))
        print()

    if cands or self_hide:
        return 1

    print("=== 候选: 0（每个 call screen 的屏都有 Return/Jump/Call 等出口，且无 hide-only 按钮） ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
