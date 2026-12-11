# -*- coding: utf-8 -*-
"""check_cond_undefined.py —— 剧本层 `if`/`elif`/`while`/menu 选项条件里的未定义标识符（运行时 NameError）。

为什么是真崩溃：Ren'Py 在**运行到该行**才求值条件；拼错变量名 / 引用从未
default/define 的名字 ⇒ NameError，整段剧情卡死（lint 不报这类）。
现有 check_python_undefined 只扫 `$` 单行，本器补这块射程。

口径（有界启发式，⛔ 结果须人工 triage）：
  ① 收集 store 已定义名：default/define（裸名）/transform/image/screen/label/
     def/class/import X/from X import Y ＋ Ren'Py 内置对象 ＋ Python 内建
  ② 只在**剧本层**扫（跳过 `python:`/`init python:` 块，块内是函数作用域）
  ③ 抓三种形态：
       C1  `if COND:` / `elif COND:` / `while COND:`（行首这些关键字）
       C2  menu 选项 `"文本" if COND:`
       C3  screen 内 `showif COND:` / `if COND:`（⚠️ 屏参数易误报，单列）
  ④ 条件里剥字符串、跳过 `.` 之后的属性名、跳过关键字/内建
  ⇒ 不在 ① 集合者 = 候选

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

RE_DEFINE = re.compile(r"^\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\s*=")
RE_DEFAULT = re.compile(r"^\s*default\s+([A-Za-z_][A-Za-z0-9_]*)\s*=")
RE_TRANSFORM = re.compile(r"^\s*transform\s+([A-Za-z_][A-Za-z0-9_]*)")
RE_IMAGE = re.compile(r"^\s*image\s+([A-Za-z_][A-Za-z0-9_]*)\s*=")
RE_SCREEN = re.compile(r"^\s*screen\s+([A-Za-z_][A-Za-z0-9_]*)")
RE_LABEL = re.compile(r"^\s*label\s+([A-Za-z_][A-Za-z0-9_]*)")
RE_DEF = re.compile(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_]*)")
RE_CLASS = re.compile(r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)")
RE_IMPORT = re.compile(r"^\s*import\s+([A-Za-z_][A-Za-z0-9_.]*)")
RE_FROM = re.compile(r"^\s*from\s+[A-Za-z_][A-Za-z0-9_.]*\s+import\s+([A-Za-z_][A-Za-z0-9_, ]*)")
RE_STORE_ASSIGN = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)")
# 赋值行（含 `$ ` 前缀 / 元组解包 `a, b = ...`）：统一用 LHS 抽名
RE_ANY_ASSIGN = re.compile(r"^\s*(?:\$\s*)?(.+?)\s*=(?!=)")
# import X as Y
RE_IMPORT_AS = re.compile(r"^\s*import\s+[A-Za-z_][A-Za-z0-9_.]*\s+as\s+([A-Za-z_][A-Za-z0-9_]*)")

KEYWORDS_ASSIGN_SKIP = ("if", "elif", "else", "while", "for", "return",
                        "def", "class", "assert", "with", "try", "except",
                        "raise", "import", "from", "del", "global", "print")


def lhs_names(lhs):
    """从赋值 LHS 抽定义名：`a, b` ⇒ {a,b}；`a.b` ⇒ {a}；`a[i]` ⇒ {a}。"""
    lhs = lhs.strip()
    if not lhs:
        return set()
    # 比较/条件表达式不算赋值
    first = lhs.split()[0] if lhs.split() else ""
    if first in KEYWORDS_ASSIGN_SKIP:
        return set()
    out = set()
    m = IDENT.match(lhs)
    if m:
        out.add(m.group(0))
    # 元组解包：逗号分隔的裸名
    if "," in lhs and "(" not in lhs.split(",")[0]:
        for part in lhs.split(","):
            mm = IDENT.match(part.strip())
            if mm:
                out.add(mm.group(0))
    return out

# for 循环目标（`for x in ...` / `for x, y in ...` / `for (a, b), c in ...`）
RE_FOR = re.compile(r"^\s*for\s+(.+?)\s+in\s")
# label 形参：label NAME(a, b=None):
RE_LABEL_DEF = re.compile(r"^\s*label\s+([A-Za-z_][A-Za-z0-9_.]*)\s*\((.*?)\)\s*:")
# screen 声明与形参：screen NAME(a, b=1, **kw):
RE_SCREEN_DEF = re.compile(r"^\s*screen\s+([A-Za-z_][A-Za-z0-9_]*)\s*\((.*?)\)\s*:")
# def 形参
RE_DEF_DEF = re.compile(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\((.*?)\)")

RE_IF = re.compile(r"^\s*(?:if|elif|while)\s+(.+?)\s*:\s*(?:#.*)?$")
RE_MENU_OPT = re.compile(r'^\s*(?:"[^"]*"|\'[^\']*\')\s+if\s+(.+?)\s*:\s*(?:#.*)?$')
RE_SHOWIF = re.compile(r"^\s*showif\s+(.+?)\s*:\s*(?:#.*)?$")

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

KEYWORDS = {
    "if", "elif", "else", "while", "for", "in", "not", "and", "or", "is",
    "None", "True", "False", "lambda", "return", "def", "class", "import",
    "from", "as", "pass", "break", "continue", "with", "try", "except",
    "finally", "raise", "yield", "global", "assert", "del", "async", "await",
}
BUILTINS = {
    "len", "range", "int", "str", "float", "bool", "list", "dict", "set",
    "tuple", "min", "max", "sum", "abs", "any", "all", "sorted", "enumerate",
    "zip", "map", "filter", "getattr", "hasattr", "setattr", "isinstance",
    "type", "print", "round", "reversed", "int", "chr", "ord", "format",
    "repr", "open", "Exception", "ValueError", "KeyError", "TypeError",
    "callable", "issubclass", "property", "super", "object", "bytes",
    # Python 内建 eval：Ren'Py test DSL 的 `if eval <expr>:` 也会走本器，
    # 不登记时会把 DSL 关键字当未定义 store 名（2026-12-11 实证）。
    "eval",
    # Ren'Py 内建函数/配置查询
    "CurrentScreenName", "GamepadExists", "renpy", "config", "persistent",
}
STORE_OBJECTS = {
    "renpy", "store", "persistent", "config", "gui", "build", "audio",
    "ui", "im", "imatrix", "character", "nvl", "preferences", "layout",
    "renpy.store", "main_menu", "quick_menu", "achievement", "updater",
    "default_mouse", "style", "theme", "screen", "transform", "image",
    "_return", "_in_replay", "_history_list", "_game_menu_screen",
}


def _params_from(inner):
    """从形参串里抽名字：'a, b=1, *args, **kw' ⇒ {a, b, args, kw}。"""
    out = set()
    depth = 0
    cur = []
    parts = []
    for ch in inner:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur)); cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    for p in parts:
        p = p.strip()
        if not p:
            continue
        nm = p.split("=")[0].strip().lstrip("*").strip()
        m = IDENT.match(nm)
        if m:
            out.add(m.group(0))
    return out


def strip_strings(s):
    """把字符串字面量替换为占位，避免把字符串里的词当标识符。"""
    out = []
    i = 0
    n = len(s)
    quote = None
    while i < n:
        ch = s[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
            out.append(" ")
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            out.append(" ")
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def strip_comment(line):
    """去行末注释（不在字符串内）。"""
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in ('"', "'"):
            quote = ch
        elif ch == "#":
            return line[:i]
        i += 1
    return line


def bare_idents(expr):
    """抽裸标识符（跳过 `.` 之后的属性名、跳过关键字参数名 `kw=`）。"""
    s = strip_strings(expr)
    out = []
    for m in IDENT.finditer(s):
        name = m.group(0)
        start = m.start()
        # 前一个非空白字符是 '.' ⇒ 属性访问，跳过
        j = start - 1
        while j >= 0 and s[j] in " \t":
            j -= 1
        if j >= 0 and s[j] == ".":
            continue
        # 后一个非空白字符是 '='（且非 '=='）⇒ 关键字参数名，跳过
        k = m.end()
        while k < len(s) and s[k] in " \t":
            k += 1
        if k < len(s) and s[k] == "=" and (k + 1 >= len(s) or s[k + 1] != "="):
            continue
        out.append(name)
    return out


def collect_defined(files):
    defined = set()
    for rel, lines in files.items():
        for raw in lines:
            code = strip_comment(raw)
            for rx in (RE_DEFINE, RE_DEFAULT, RE_TRANSFORM, RE_IMAGE,
                       RE_SCREEN, RE_LABEL, RE_DEF, RE_CLASS):
                m = rx.match(code)
                if m:
                    defined.add(m.group(1).split()[0])
            # 任意赋值行（`$ a, b = ...` / `name = ...` / 元组解包）
            m = RE_ANY_ASSIGN.match(code)
            if m:
                defined |= lhs_names(m.group(1))
            # import X as Y
            m = RE_IMPORT_AS.match(code)
            if m:
                defined.add(m.group(1))
            # screen 形参 / def 形参
            m = RE_SCREEN_DEF.match(code)
            if m:
                defined |= _params_from(m.group(2))
            m = RE_DEF_DEF.match(code)
            if m:
                defined |= _params_from(m.group(2))
            # for 循环目标（含嵌套解包：取 for 与 in 之间全部裸名）
            m = RE_FOR.match(code)
            if m:
                for part in IDENT.finditer(m.group(1)):
                    defined.add(part.group(0))
            # label 形参
            m = RE_LABEL_DEF.match(code)
            if m:
                defined |= _params_from(m.group(2))
            m = RE_IMPORT.match(code)
            if m:
                defined.add(m.group(1).split(".")[0])
            m = RE_FROM.match(code)
            if m:
                for part in m.group(1).split(","):
                    nm = part.strip().split(" as ")[-1].strip()
                    if nm:
                        defined.add(nm)
            m = RE_STORE_ASSIGN.match(code)
            if m:
                defined.add(m.group(1))
    defined |= BUILTINS | STORE_OBJECTS | KEYWORDS
    return defined


def main():
    files = {}
    for dp, dn, fns in os.walk(ROOT):
        for fn in fns:
            if fn.endswith(".rpy"):
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, ROOT).replace("\\", "/")
                try:
                    with io.open(p, encoding="utf-8", errors="replace") as f:
                        files[rel] = f.read().splitlines()
                except Exception:
                    pass

    defined = collect_defined(files)

    cands = []
    for rel, lines in files.items():
        in_py = False
        py_indent = None
        for idx, raw in enumerate(lines, 1):
            code = strip_comment(raw)
            st = code.strip()
            if not st:
                continue
            indent = len(code) - len(code.lstrip())

            # python 块进出
            if re.match(r"^(init\s+)?(python|early\s+python|python\s+early)\s*:", st) \
                    or st in ("init python:", "python:"):
                in_py = True
                py_indent = indent
                continue
            if in_py:
                if py_indent is not None and indent <= py_indent:
                    in_py = False
                else:
                    continue

            for rx in (RE_IF, RE_MENU_OPT, RE_SHOWIF):
                m = rx.match(code)
                if not m:
                    continue
                expr = m.group(1)
                for name in bare_idents(expr):
                    if name in KEYWORDS:
                        continue
                    if name in defined:
                        continue
                    cands.append((rel, idx, name, raw.strip()))
                break

    print("扫描 .rpy: %d 个文件" % len(files))
    print("已定义 store 名: %d 个" % len(defined))
    if not cands:
        print("\n=== 候选: 0（条件里没有未定义标识符） ===")
        return 0
    print("\n=== 候选 %d 处（须人工 triage：可能是拼错名/真漏定义/局部变量）===" % len(cands))
    for rel, idx, name, src in cands:
        print("  %s:%d  [%s]  %s" % (rel, idx, name, src))
    return 1


if __name__ == "__main__":
    sys.exit(main())
