#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_encoding_guard.py —— 编码护栏时序门禁（判据 35hk）

🔴 为什么需要它（2026-10-13 实测）：
  本项目所有工具／门禁靠 `sys.stdout.reconfigure(encoding="utf-8")` 才能在 Windows
  **GBK** 环境下打印 ✅／❌／⛔ 等字符。而 `run_checks.py`（第 62 行）与
  `check_gate_controls.py`（第 165 行）都用**管道**抓子进程 stdout，且**都不设
  `PYTHONIOENCODING`** ⇒ 子进程 stdout 落到 GBK ⇒ 门禁**一 print 非 GBK 字符就
  `UnicodeEncodeError` 自崩** ⇒ 被 `run_checks.py` 判 CRASH／FAIL（判据 35gw 实测：
  6 个 `ctrl_*` 阳性对照因此假红）。
  更早的历史批量补丁曾把这段护栏**插在 `import sys` 之前**（`check_lessons_compliance.py`
  第 386 行记载「94 个文件」）⇒ 2026-10-13 实测 **31 个工具一运行即
  `NameError: name 'sys' is not defined`**，其中包括 `generate_attribution_matrix.py`
  （被登记检查器 `verify_file25.py` 调用）。
  ⇒ 本条把该不变量变成**每次回归可见的红灯**，⛔ 不要再靠人肉 grep。

核：
  A 全量 `tools/*.py`：**模块导入期**会执行到的 `sys` 使用 ⛔ 不得早于模块级 `import sys`
    （漏了 = 一 import 就 NameError；护栏块**本身**要用 sys ⇒ 必须排在 import sys 之后）
    · 射程＝模块级 if/for/with/try/class 体；⛔ 不下钻函数体 ⇒ 「函数内 import sys
      ＋ 函数内护栏」这种**合法**写法不得被误报（2026-10-14 审计修正）
  B 登记检查器（`checkers.json`）：若送往 **stdout／stderr** 的文本里含 GBK 编不出的
    字符（如 ✅❌⛔🔴），则**必须有编码护栏**，且护栏须在**首个此类输出之前**
    · 只查实参 ⇒ ⛔ 不误伤「只在注释／docstring 里出现 emoji」的文件
    · 「护栏」只认**真代码**：写在注释／docstring 里提一句 ⛔ 不算
      （2026-10-14 审计：旧实现用正则搜整行 ⇒ 会被注释骗绿）
    · 往 `open(..., encoding=…)` 的流写 ⛔ 不算违例（2026-10-14 审计：防假阳性）
  C 自证（纯内存）：A／B／D／E 的判定器对「正例／反例」都要给对 ⇒ 防「门禁恒绿」
    （含 2026-10-14 审计新补的 4 个反例：假护栏／docstring 假护栏／安全流写入／函数内 import）
  D **spawn python 的调用**必须给子进程 UTF-8 环境：「模块级
    `os.environ.setdefault("PYTHONIOENCODING", "utf-8")`」或该调用自带 `env=`
    · 射程＝登记检查器 ＋ `tools/ctrl_*.py`（阳性对照族 —— 正是被
      `check_gate_controls.py` ⑤ 拉起的对象）
    · 为什么：父进程传 `encoding=` 只影响**父端解码**，⛔ 不改子进程 stdout 编码；
      子进程落 GBK ⇒ 它自己一 print ✅ 就崩（2026-10-14 实测：`ctrl_gate_common._run()`
      不传 env ⇒ 6 个 `ctrl_*` 假红；本器即为此不变量立红灯）
    · 常量**传递解析**（`cmd = [PY, …]`，`PY = sys.executable`）—— ⛔ 少做一层就漏报
    · 护栏判定走 AST（模块导入期真的调了 `os.environ.setdefault`／`os.environ["X"]=`）
      ⇒ 注释／docstring 里提一句 ⛔ 不算（同核 B 的教训）
  E 模块级已把子进程设为 UTF-8（核 D 合规）时，**父端解码也必须显式 UTF-8**：
    `subprocess(..., text=True)` 不给 `encoding=` ⇒ 父进程按 locale(cp936) 解码子进程的
    UTF-8 输出 ⇒ mojibake／`UnicodeDecodeError`（2026-10-14 实测 3 处：
    `agnes_gen_batch_20260917.py:535`／`agnes_gen_triptych.py:172`／`check_kanban_index.py:123`）
    · 射程同核 B／D；`text=False`／`universal_newlines=False`／无模块级保障 ⛔ 不判（防误伤）
    · ⭐ 与核 D 是**一对**：核 D 治「子进程自己崩」，核 E 治「父端读子进程崩」——
      只修 D 会把编码问题从子进程搬到父进程

⚠️ 读不出／列不出（`OSError`）时本器报**可读违例**，⛔ 不抛 traceback
   （2026-10-14 审计：`tools/` 下若出现名为 `*.py` 的目录，`open()` 会
   `IsADirectoryError` ⇒ 被 `run_checks.py` 判 CRASH，掩盖真正判据）。

本器支持 `--root <目录>`（或环境变量 `ENCGUARD_ROOT`）指向沙箱副本，
供阳性对照 `ctrl_encoding_guard.py` 注入违例、证明本器**红得起来**。

退出码：0＝通过 ｜ 1＝有违例
"""
import ast
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_argv = sys.argv[1:]
if "--root" in _argv:
    ROOT = os.path.abspath(_argv[_argv.index("--root") + 1])
elif os.environ.get("ENCGUARD_ROOT"):
    ROOT = os.path.abspath(os.environ["ENCGUARD_ROOT"])
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")

# 「有护栏」的等价写法（文档用；⭐ 判定一律走 guard_line() 的 AST 版本，
#  ⛔ 不要用这个正则搜整行 —— 注释／docstring 会骗过它，见 2026-10-14 审计）
GUARD_DOC = "sys.stdout|sys.stderr .reconfigure ｜ io.TextIOWrapper ｜ PYTHONIOENCODING ｜ PYTHONUTF8"

_gbk_cache = {}

# ── 缓存（判据 35ss·补 · 慢器第三招：同文件只读一次／只 parse 一次／只 walk 一次）──
# 原实现：核 A 读+parse 787 个 .py；核 B／D／E 又把同一批 253 个文件**各读+各 parse
# 一遍**（＝4 轮），且每个判定各自 `ast.walk(tree)` ⇒ profile 实测
# `ast.walk` 1,877,812 次／`iter_child_nodes` 4,434,090 次／`compile` 1,570 次。
# 判定逻辑⛔ 一字未改：只是把「同一棵树、同一次遍历结果」复用起来。
_PARSE_CACHE = {}      # path -> (src|None, tree|None, err|None)
# ⚠️ 下面四个缓存**用树对象本身做键**（强引用）：⛔ 别改成 id(tree) —— id 会在对象回收后复用，核 C 的自证用一次性小树，实测立刻串味（自证由 PASS 变 FAIL）。
_NODES = {}      # tree -> list(ast.walk(tree))
_MODEXEC = {}    # tree -> list(模块导入期会执行的节点)
_CONSTS = {}     # tree -> {NAME: 源码片段}
_SPAWN = {}      # tree -> [(Call 节点, 是否已传 env=)]


def _load(path, name):
    """读一次 ＋ 解析一次（err 记忆异常的 str，用于保持原有报错措辞）。"""
    hit = _PARSE_CACHE.get(path)
    if hit is not None:
        return hit
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
    except OSError as e:
        hit = (None, None, "read:%s" % type(e).__name__)
    else:
        try:
            hit = (src, ast.parse(src, filename=name), None)
        except SyntaxError as e:
            hit = (src, None, "syntax:%s" % e)
    _PARSE_CACHE[path] = hit
    return hit


def _nodes(tree):
    """`list(ast.walk(tree))` 每棵树只算一次（⭐ 下游只读遍历结果，⛔ 不要原地改）。"""
    key = tree
    hit = _NODES.get(key)
    if hit is None:
        hit = list(ast.walk(tree))
        _NODES[key] = hit
    return hit



def non_gbk_chars(s):
    """返回 s 里第一个「GBK 编不出」的字符（无则 None）。"""
    for ch in s:
        hit = _gbk_cache.get(ch)
        if hit is None:
            try:
                ch.encode("gbk")
                hit = ""
            except UnicodeEncodeError:
                hit = ch
            _gbk_cache[ch] = hit
        if hit:
            return hit
    return None


# ── 作用域：模块「导入期会执行」的节点（⛔ 不下钻函数/lambda 体）──
_SCOPE_STOP = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def _walk_module_exec(node):
    """遍历模块导入期真正会执行的节点（下钻 if/for/with/try/class 体，⛔ 不钻函数体）。

    2026-10-14 审计修正：旧实现直接 `ast.walk(模块级语句)`，会钻进函数体 ⇒ 把
    「函数内 `import sys` ＋ 函数内护栏」这种**合法**写法误判为
    「用 sys 但全文件无模块级 import sys」（假阳性，实测已复现）。
    """
    for child in ast.iter_child_nodes(node):
        if isinstance(child, _SCOPE_STOP):
            continue          # 函数体不在导入期执行
        yield child
        yield from _walk_module_exec(child)


def _modexec(tree):
    """`list(_walk_module_exec(tree))` 每棵树只算一次。"""
    key = tree
    hit = _MODEXEC.get(key)
    if hit is None:
        hit = list(_walk_module_exec(tree))
        _MODEXEC[key] = hit
    return hit


def module_import_line(tree, mod="sys"):
    """模块导入期可见的 `import sys` 行号（含写在模块级 if/try 里的）。"""
    for node in _modexec(tree):
        if isinstance(node, ast.Import):
            if any(a.name.split(".")[0] == mod for a in node.names):
                return node.lineno
        elif isinstance(node, ast.ImportFrom):
            if any(a.name == mod for a in node.names):
                return node.lineno
    return None


def any_import_line(tree, mod="sys"):
    """全文件（含函数体）任意处的 `import sys` 行号 —— 只用于区分报错措辞。"""
    for node in _nodes(tree):
        if isinstance(node, ast.Import):
            if any(a.name.split(".")[0] == mod for a in node.names):
                return node.lineno
        elif isinstance(node, ast.ImportFrom):
            if any(a.name == mod for a in node.names):
                return node.lineno
    return None


def first_module_level_use_line(tree, name="sys"):
    """模块导入期**最早**出现 `name` 这个 Name 的行号（⛔ 不含函数体内的使用）。"""
    best = None
    for sub in _modexec(tree):
        if isinstance(sub, ast.Name) and sub.id == name:
            if best is None or sub.lineno < best:
                best = sub.lineno
    return best


def _is_std_stream(node):
    """`sys.stdout`／`sys.stderr`／`sys.__stdout__`／`sys.__stderr__` 这类属性访问。"""
    return (isinstance(node, ast.Attribute)
            and node.attr in ("stdout", "stderr", "__stdout__", "__stderr__"))


def safe_stream_names(tree):
    """绑定自 `open(..., encoding=…)` 的名字 ⇒ 往它写**不受 locale 编码影响**。

    2026-10-14 审计修正：旧实现把所有 `.write()` 都当 stdout 写盘 ⇒
    `open("x", "w", encoding="utf-8").write("✅")` 被判违例（假阳性，实测已复现）。
    ⚠️ 未显式指定 encoding 的 `open()` ⛔ 不在豁免内（它确实会按 locale 崩）。
    """
    safe = set()
    for node in _nodes(tree):
        tgt = val = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            tgt, val = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign):
            tgt, val = node.target, node.value
        elif isinstance(node, ast.withitem):
            tgt, val = node.optional_vars, node.context_expr
        if not isinstance(tgt, ast.Name) or not isinstance(val, ast.Call):
            continue
        f = val.func
        nm = f.id if isinstance(f, ast.Name) else getattr(f, "attr", "")
        if nm == "open" and any(k.arg == "encoding" for k in val.keywords):
            safe.add(tgt.id)
    return safe


def scan_bad_prints(tree, safe=None):
    """返回 [(行号, 字符)]：送往 stdout／stderr 的**字符串实参**里含 GBK 编不出的字符。

    计入：`print(...)`（除非 `file=` 指向显式 encoding 的流）、`x.write(...)`
    （除非 x 绑自显式 encoding 的 `open()`）。
    """
    safe = safe_stream_names(tree) if safe is None else safe
    hits = []

    def _bad_text(args):
        for a in args:
            for sub in ast.walk(a):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    b = non_gbk_chars(sub.value)
                    if b:
                        return b
                elif isinstance(sub, ast.JoinedStr):
                    for p in sub.values:
                        if (isinstance(p, ast.Constant)
                                and isinstance(p.value, str)):
                            b = non_gbk_chars(p.value)
                            if b:
                                return b
        return None

    for node in _nodes(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        is_print = isinstance(fn, ast.Name) and fn.id == "print"
        is_write = isinstance(fn, ast.Attribute) and fn.attr == "write"
        if not (is_print or is_write):
            continue
        if is_print:
            safe_file = any(k.arg == "file" and isinstance(k.value, ast.Name)
                            and k.value.id in safe for k in node.keywords)
            if safe_file:
                continue
            b = _bad_text(node.args)
        else:
            if isinstance(fn.value, ast.Name) and fn.value.id in safe:
                continue
            b = _bad_text(node.args)
        if b:
            hits.append((node.lineno, b))
    return hits


def guard_line(tree):
    """**真代码**里的编码护栏行号（⛔ 注释／docstring 里提一句不算）；无则 None。

    2026-10-14 审计修正：旧实现 `GUARD_PAT.search(整行)` 会被注释骗过 ——
    `check_rpy.py` 的注释里正写着「必须靠 PYTHONIOENCODING=utf-8」，
    若该文件有非 GBK print，就会被判「已有护栏」（假阴性，实测已复现）。
    """
    cand = []
    for node in _nodes(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if isinstance(f, ast.Attribute):
            if f.attr == "reconfigure" and _is_std_stream(f.value):
                cand.append(node.lineno)
            elif f.attr == "TextIOWrapper":
                cand.append(node.lineno)
        elif isinstance(f, ast.Name) and f.id == "TextIOWrapper":
            cand.append(node.lineno)
    # 环境变量写法：字符串常量里出现 PYTHONIOENCODING／PYTHONUTF8（⛔ 排除 docstring）
    docs = set()
    for node in _nodes(tree):
        if isinstance(node, (ast.Module, ast.ClassDef,
                             ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", None)
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                docs.add(id(body[0].value))
    for node in _nodes(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in docs or not node.value.strip():
            continue
        if re.search(r"PYTHONIOENCODING|PYTHONUTF8", node.value):
            cand.append(node.lineno)
    return min(cand) if cand else None


def check_order(tree):
    """核 A：返回违例描述或 None。"""
    use = first_module_level_use_line(tree, "sys")
    if use is None:
        return None
    imp = module_import_line(tree, "sys")
    if imp is None:
        if any_import_line(tree, "sys") is not None:
            return ("L%d 在模块导入期用 sys，但 `import sys` 只写在函数内"
                    "（模块级没有）⇒ 一 import 就 NameError" % use)
        return "L%d 用 sys 但全文件无 `import sys`" % use
    if imp > use:
        return "L%d 用 sys，而 `import sys` 在 L%d（护栏必须排在 import sys 之后）" % (use, imp)
    return None


def check_guard(tree):
    """核 B：返回违例描述或 None。"""
    bad = scan_bad_prints(tree)
    if not bad:
        return None
    gl = guard_line(tree)
    if gl is None:
        return "print／write 含非 GBK 字符（L%d 有 %r）却无编码护栏" % (bad[0][0], bad[0][1])
    first = min(b[0] for b in bad)
    if gl > first:
        return "编码护栏在 L%d，晚于首个非 GBK 输出（L%d）⇒ 护栏没生效" % (gl, first)
    return None


# ── 核 D：spawn python 的调用必须给子进程 UTF-8 环境 ──
_ENV_KEYS = ("PYTHONIOENCODING", "PYTHONUTF8")


def _module_consts(tree, src):
    key = tree
    hit = _CONSTS.get(key)
    if hit is None:
        hit = _module_consts_raw(tree, src)
        _CONSTS[key] = hit
    return hit


def _module_consts_raw(tree, src):
    """`NAME -> [赋值节点…]` 表（含嵌套作用域，按 ast.walk 顺序；首个**非空**片段优先）。

    ⚠️ 只用于解析 subprocess 首参里的名字（`cmd`／`PY` 之类），**启发式**：
    宁可漏报（把 python spawn 判成非 python），⛔ 不可误报成 spawn python。

    2026-10-25（判据 35ss·补）：原实现对**每个**赋值都立刻调 `ast.get_source_segment`，
    而该函数内部每次都 `_splitlines_no_ff(整份源码)` ⇒ profile 实测 7,826 次
    `_splitlines_no_ff`／1.05s（占本器 1/3），而真正被问到的名字只有 subprocess 首参里
    那几个。⇒ 改成「先存节点，`_const_src` 到真要判定时才取段」；取值口径
    （首个非空赋值优先）逐条不变。
    """
    consts = {}
    for node in _nodes(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            tgts = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in tgts:
                if isinstance(t, ast.Name):
                    consts.setdefault(t.id, []).append(node.value)
    return consts


def _const_src(consts, name, src):
    """名字的首个**非空**源码片段（与旧实现「val 为空则 continue」等价）。"""
    for nd in consts.get(name, ()):
        val = ast.get_source_segment(src, nd) or ""
        if val:
            return val
    return ""



def _resolves_to_python(name, consts, src, depth=3, seen=None):
    """名字是否**传递地**指向 python 解释器。

    ⛔ 传递解析必须做：`tools/check_gate_controls.py` 的调用是
    `cmd = [PY, os.path.join(TOOLS, cf)]` ＋ `PY = sys.executable` ——
    只解析一层会让它漏网（2026-10-14 实测踩过）。
    """
    seen = set() if seen is None else seen
    if depth <= 0 or name in seen or name not in consts:
        return False
    seen.add(name)
    val = _const_src(consts, name, src)
    if not val:
        return False
    if re.search(r"sys[.]executable|[]python", val, re.I):
        return True
    for nm in re.findall(r"[A-Za-z_][A-Za-z_0-9]*", val):
        if _resolves_to_python(nm, consts, src, depth - 1, seen):
            return True
    return False



def spawn_python_calls(tree, src):
    key = tree
    hit = _SPAWN.get(key)
    if hit is None:
        hit = _spawn_python_calls_raw(tree, src)
        _SPAWN[key] = hit
    return hit


def _spawn_python_calls_raw(tree, src):
    """疑似「spawn python」的 subprocess 调用 ⇒ [(节点, 是否已传 env=)]。"""
    consts = _module_consts(tree, src)
    out = []
    for node in _nodes(tree):
        if not (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"):
            continue
        blob = [ast.get_source_segment(src, node) or ""]
        if node.args:
            arg0 = node.args[0]
            blob.append(ast.get_source_segment(src, arg0) or "")
            for sub in ast.walk(arg0):
                if isinstance(sub, ast.Name) and _resolves_to_python(sub.id, consts, src):
                    blob.append("python")
        b = " ".join(blob)
        if re.search(r"sys\.executable|\bpython", b, re.I):
            out.append((node, any(k.arg == "env" for k in node.keywords)))
    return out


def spawn_python_sites(tree, src):
    """疑似「spawn python」的 subprocess 调用 ⇒ [(行号, 是否已传 env=)]。"""
    return [(n.lineno, he) for n, he in spawn_python_calls(tree, src)]


def has_module_env_guard(tree):
    """模块**导入期真的**设了 `PYTHONIOENCODING`／`PYTHONUTF8` ⇒ True。

    ⛔ 注释／docstring 里提一句不算（同核 B 的教训：字面匹配会被骗绿）。
    """
    for node in _modexec(tree):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "setdefault"):
            for a in node.args:
                if (isinstance(a, ast.Constant) and isinstance(a.value, str)
                        and a.value in _ENV_KEYS):
                    return True
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            tgts = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in tgts:
                if (isinstance(t, ast.Subscript)
                        and isinstance(t.value, ast.Attribute)
                        and t.value.attr == "environ"
                        and isinstance(t.slice, ast.Constant)
                        and isinstance(t.slice.value, str)
                        and t.slice.value in _ENV_KEYS):
                    return True
    return False


def check_child_env(tree, src):
    """核 D：返回违例描述或 None。"""
    sites = spawn_python_sites(tree, src)
    if not sites:
        return None
    if has_module_env_guard(tree):
        return None
    miss = [ln for ln, has_env in sites if not has_env]
    if not miss:
        return None
    return ("L%s spawn python 子进程却未给它 UTF-8 环境 ⇒ 子进程 stdout 落 GBK，"
            "它自己一 print 非 GBK 字符就 UnicodeEncodeError（正解：模块级 "
            'os.environ.setdefault("PYTHONIOENCODING", "utf-8") 或逐调用 env=）'
            % ",".join(str(x) for x in miss))


def check_parent_decode(tree, src):
    """核 E：模块级已把子进程设为 UTF-8 ⇒ **父端解码也必须显式 UTF-8**。

    机理：`os.environ.setdefault("PYTHONIOENCODING", "utf-8")` 会让子进程按 UTF-8 输出，
    而 `subprocess.run(..., text=True)` **不给 `encoding=`** 时父进程按本机 locale（中文
    Windows ＝ cp936）解码 ⇒ 子进程一旦打非 GBK 字符，父端就 mojibake 或
    `UnicodeDecodeError`（＝把刚修好的子进程编码问题换成父端解码问题）。
    返回违例描述或 None。
    """
    if not has_module_env_guard(tree):
        return None
    bad = []
    for node, _has_env in spawn_python_calls(tree, src):
        kw = {k.arg: k.value for k in node.keywords if k.arg}
        is_text = False
        for kname in ("text", "universal_newlines"):
            v = kw.get(kname)
            if isinstance(v, ast.Constant) and v.value is True:
                is_text = True
        if not is_text:
            continue
        if "encoding" not in kw:
            bad.append(node.lineno)
    if not bad:
        return None
    return ("L%s 模块级已把子进程设为 UTF-8，但父端 `text=True` 未给 `encoding=` ⇒ "
            "父进程按 locale(cp936) 解码子进程的 UTF-8 输出（mojibake／UnicodeDecodeError）。"
            '正解：补 encoding="utf-8", errors="replace"'
            % ",".join(str(x) for x in sorted(set(bad))))


def main():
    show = "--list" in sys.argv
    ok = True
    print("=" * 96)
    print("编码护栏时序门禁  check_encoding_guard.py  ｜ ROOT=%s" % ROOT)
    print("=" * 96)

    # ── 核 A：全量 tools/*.py ──
    a_bad, n_a = [], 0
    try:
        _names_a = sorted(os.listdir(TOOLS)) if os.path.isdir(TOOLS) else []
    except OSError as e:
        _names_a = []
        a_bad.append("tools/ 列不出（%s）" % type(e).__name__)
    for name in _names_a:
        if not name.endswith(".py"):
            continue
        p = os.path.join(TOOLS, name)
        src, tree, err = _load(p, name)
        if err and err.startswith("read:"):
            a_bad.append("%s：读不出（%s）—— ⛔ 不抛 traceback，按违例报" % (name, err[5:]))
            continue
        if err:
            a_bad.append("%s：语法错（%s）" % (name, err[7:]))
            continue
        n_a += 1
        v = check_order(tree)
        if v:
            a_bad.append("%s：%s" % (name, v))

    # ── 核 B／D 的射程：登记检查器 ＋ tools/ctrl_*.py（阳性对照族）──
    cj = os.path.join(TOOLS, "checkers.json")
    scope = []
    if os.path.isfile(cj):
        try:
            reg = json.load(open(cj, encoding="utf-8"))["checkers"]
        except (OSError, ValueError, KeyError) as e:
            reg = []
            b_bad_reg_err = "checkers.json 读不出（%s）" % type(e).__name__
        else:
            b_bad_reg_err = None
        scope.extend(ent.get("file", "") for ent in reg)
    else:
        b_bad_reg_err = None
    scope.extend(n for n in (os.listdir(TOOLS) if os.path.isdir(TOOLS) else [])
                 if n.startswith("ctrl_") and n.endswith(".py"))
    scope = sorted(set(x for x in scope if x.endswith(".py")))

    # ── 核 B：登记检查器编码护栏 ──
    b_bad, n_b = [], 0
    if b_bad_reg_err:
        b_bad.append(b_bad_reg_err)
    for f in scope:
        p = os.path.join(TOOLS, f)
        if not os.path.isfile(p):
            continue
        src, tree, err = _load(p, f)
        if err and err.startswith("read:"):
            b_bad.append("%s：读不出（%s）" % (f, err[5:]))
            continue
        n_b += 1
        if err:
            b_bad.append("%s：语法错（%s）" % (f, err[7:]))
            continue
        v = check_guard(tree)
        if v:
            b_bad.append("%s：%s" % (f, v))

    # ── 核 D：spawn python ⇒ 子进程必须有 UTF-8 环境 ──
    d_bad, n_d = [], 0
    for f in scope:
        p = os.path.join(TOOLS, f)
        if not os.path.isfile(p):
            continue
        src, tree, err = _load(p, f)
        if err and err.startswith("read:"):
            d_bad.append("%s：读不出（%s）" % (f, err[5:]))
            continue
        if err:
            continue                                   # 语法错已由核 B 报过
        n_d += 1
        v = check_child_env(tree, src)
        if v:
            d_bad.append("%s：%s" % (f, v))

    # ── 核 E：模块级 UTF-8 保障 ⇒ 父端 text=True 必须显式 encoding ──
    e_bad, n_e = [], 0
    for f in scope:
        p = os.path.join(TOOLS, f)
        if not os.path.isfile(p):
            continue
        src, tree, err = _load(p, f)
        if err:
            continue                                   # 读不出／语法错已由核 B 报过
        n_e += 1
        v = check_parent_decode(tree, src)
        if v:
            e_bad.append("%s：%s" % (f, v))

    # ── 核 C：自证（纯内存）──
    _pre = ('if hasattr(sys.stdout, "reconfigure"):\n'
            '    sys.stdout.reconfigure(encoding="utf-8")\n'
            "import sys\n")
    _post = ('import sys\n'
             'if hasattr(sys.stdout, "reconfigure"):\n'
             '    sys.stdout.reconfigure(encoding="utf-8")\n')
    _ok_guard = ('import sys\n'
                 'if hasattr(sys.stdout, "reconfigure"):\n'
                 '    sys.stdout.reconfigure(encoding="utf-8")\n'
                 'print("\u2705")\n')
    # ⚠️ 2026-10-14 审计反例 1：护栏只写在**注释**里 ⇒ 必须仍判违例（旧实现会被骗绿）
    _fake_guard_cmt = ('import sys\n'
                       '# sys.stdout.reconfigure(encoding="utf-8")  # 只是注释提一句\n'
                       'print("\u2705")\n')
    # ⚠️ 反例 2：护栏只写在 **docstring** 里 ⇒ 必须仍判违例
    _fake_guard_doc = ('"""须写 sys.stdout.reconfigure(encoding=\\"utf-8\\")"""\n'
                       'print("\u2705")\n')
    # ⚠️ 反例 3：写「显式 encoding 的文件」⛔ 不是 stdout 违例（防假阳性）
    _safe_write = ('import sys\n'
                   'f = open("o.txt", "w", encoding="utf-8")\n'
                   'f.write("\u2705")\n'
                   'print("plain")\n')
    # ⚠️ 反例 4：函数内 `import sys` ＋ 函数内护栏 ＝ 合法（核 A ⛔ 不得误报）
    _local_import = ('def main():\n'
                     '    import sys\n'
                     '    sys.stdout.reconfigure(encoding="utf-8")\n'
                     '    print("\u2705")\n'
                     'main()\n')
    # 核 D 自证用源文本（⭐ 必须传真源码：判定器要靠 get_source_segment 解析常量）
    _d_missing = ('import subprocess\nimport sys\n'
                  'subprocess.run([sys.executable, "x.py"])\n')
    _d_ok = ('import os\nimport subprocess\nimport sys\n'
             'os.environ.setdefault("PYTHONIOENCODING", "utf-8")\n'
             'subprocess.run([sys.executable, "x.py"])\n')
    _d_percall = ('import subprocess\nimport sys\n'
                  'subprocess.run([sys.executable, "x.py"], env=dict())\n')
    _d_comment = ('import subprocess\nimport sys\n'
                  '# os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 只写在注释里\n'
                  'subprocess.run([sys.executable, "x.py"])\n')
    _d_partial = ('import subprocess\nimport sys\n'
                  'subprocess.run([sys.executable, "x.py"], env=dict())\n'
                  'subprocess.run([sys.executable, "y.py"])\n')
    _d_git = 'import subprocess\nsubprocess.run(["git", "status"])\n'
    _d_indirect = ('import subprocess\nimport sys\n'
                   'PY = sys.executable\n'
                   'cmd = [PY, "x.py"]\n'
                   'subprocess.run(cmd)\n')
    # 核 E 自证用源文本（2026-10-14 加）
    _e_mismatch = ('import os\nimport subprocess\nimport sys\n'
                   'os.environ.setdefault("PYTHONIOENCODING", "utf-8")\n'
                   'subprocess.run([sys.executable, "x.py"], text=True)\n')
    _e_ok_enc = ('import os\nimport subprocess\nimport sys\n'
                 'os.environ.setdefault("PYTHONIOENCODING", "utf-8")\n'
                 'subprocess.run([sys.executable, "x.py"], text=True,\n'
                 '               encoding="utf-8", errors="replace")\n')
    _e_no_text = ('import os\nimport subprocess\nimport sys\n'
                  'os.environ.setdefault("PYTHONIOENCODING", "utf-8")\n'
                  'subprocess.run([sys.executable, "x.py"], capture_output=True)\n')
    _e_no_module = ('import subprocess\nimport sys\n'
                    'subprocess.run([sys.executable, "x.py"], text=True)\n')
    self_ok = (
        check_order(ast.parse(_pre)) is not None
        and check_order(ast.parse(_post)) is None
        and check_order(ast.parse("print(1)\n")) is None
        and check_order(ast.parse(_local_import)) is None
        and check_guard(ast.parse('print("\u2705")\n')) is not None
        and check_guard(ast.parse(_ok_guard)) is None
        # ⛔ 只在 docstring 里出现 emoji ⇒ 不算违例（防误伤）
        and check_guard(ast.parse('"""\u2705"""\nprint("a")\n')) is None
        # 2026-10-14 审计补的 4 条（假阴性／假阳性各 2）
        and check_guard(ast.parse(_fake_guard_cmt)) is not None
        and check_guard(ast.parse(_fake_guard_doc)) is not None
        and check_guard(ast.parse(_safe_write)) is None
        # 护栏晚于首个非 GBK print ⇒ 仍算违例
        and check_guard(ast.parse('print("\u2705")\n'
                                  'import sys\nsys.stdout.reconfigure(encoding="utf-8")\n'))
        is not None
        # 核 D 自证（2026-10-14 加）：缺 env ⇒ 违例；模块级保障／逐调用 env ⇒ 合规；
        # 注释里提一句 ⛔ 不算；非 python spawn ⛔ 不得误报；常量传递解析必须生效
        and check_child_env(ast.parse(_d_missing), _d_missing) is not None
        and check_child_env(ast.parse(_d_ok), _d_ok) is None
        and check_child_env(ast.parse(_d_percall), _d_percall) is None
        and check_child_env(ast.parse(_d_comment), _d_comment) is not None
        and check_child_env(ast.parse(_d_git), _d_git) is None
        and check_child_env(ast.parse(_d_indirect), _d_indirect) is not None
        # 逐调用点判定：只点名缺 env 的 L4，⛔ 不连坐已传 env 的 L3
        and "L4" in (check_child_env(ast.parse(_d_partial), _d_partial) or "")
        and "L3" not in (check_child_env(ast.parse(_d_partial), _d_partial) or "")
        # 核 E 自证（2026-10-14 加）：有模块级 UTF-8 保障 ＋ text=True 无 encoding ⇒ 违例；
        # 补了 encoding／没 text=True／没有模块级保障 ⇒ 合规（不误伤）
        and check_parent_decode(ast.parse(_e_mismatch), _e_mismatch) is not None
        and check_parent_decode(ast.parse(_e_ok_enc), _e_ok_enc) is None
        and check_parent_decode(ast.parse(_e_no_text), _e_no_text) is None
        and check_parent_decode(ast.parse(_e_no_module), _e_no_module) is None
    )

    if show and (a_bad or b_bad or d_bad or e_bad):
        for t in a_bad + b_bad + d_bad + e_bad:
            print("   - %s" % t)

    print("核 A 全量 tools/*.py 模块级 sys 时序 | 检查 %d 个 ｜ 违例 %d" % (n_a, len(a_bad)))
    print("核 B 编码护栏（登记检查器＋ctrl_*）| 检查 %d 个 ｜ 违例 %d" % (n_b, len(b_bad)))
    print("核 C 判定器自证（正例／反例）  | %s" % ("PASS" if self_ok else "FAIL"))
    print("核 D 子进程 UTF-8 环境（spawn python）| 检查 %d 个 ｜ 违例 %d" % (n_d, len(d_bad)))
    print("核 E 父端解码（有 UTF-8 保障 ⇒ text=True 须给 encoding）| 检查 %d 个 ｜ 违例 %d"
          % (n_e, len(e_bad)))
    print()
    if a_bad:
        print("🔴 核 A 违例（护栏/使用早于 import sys ⇒ 一 import 就 NameError）：")
        for t in a_bad:
            print("     %s" % t)
    if b_bad:
        print("🔴 核 B 违例（非 GBK print 无有效护栏 ⇒ GBK 管道下自崩）：")
        for t in b_bad:
            print("     %s" % t)
    if d_bad:
        print("🔴 核 D 违例（spawn python 未给子进程 UTF-8 环境 ⇒ 子进程自身崩）：")
        for t in d_bad:
            print("     %s" % t)
    if e_bad:
        print("🔴 核 E 违例（子进程已 UTF-8 但父端按 locale 解码 ⇒ 父端 mojibake／解码崩）：")
        for t in e_bad:
            print("     %s" % t)
    ok = not a_bad and not b_bad and not d_bad and not e_bad and self_ok
    print()
    print("汇总: %s（核 A %d 违例 ｜ 核 B %d 违例 ｜ 核 D %d 违例 ｜ 核 E %d 违例 ｜ 自证 %s）"
          % ("PASS" if ok else "FAIL", len(a_bad), len(b_bad), len(d_bad), len(e_bad),
             "PASS" if self_ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
