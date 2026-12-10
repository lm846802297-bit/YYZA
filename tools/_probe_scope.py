# -*- coding: utf-8 -*-
"""_probe_scope.py —— 探针断言的「作用域解析」共享库（2026-10-26）。

⭐ 为什么单独抽出来：`check_probe_assert_stale.py` 与它的阳性对照都要用同一套
   作用域规则。⛔ 各写一份必漂移（同族教训：一个判据写两处，改一处必漏另一处）。

本库把「断言里的 `in <expr>`」解析成「该比对哪一小块实装文本」，共三类作用域：

  ① **函数返回常量**（措辞类）
        `_a5 = si_answer(...)` → `def si_answer` → `return SI_BAN_L5_MOTIVE[0]`
        → 取 `SI_BAN_L5_MOTIVE = ( … )` 常量块
     适用：断言对象是「某函数的返回值」。

  ② **变量指向的源文件**（结构类）
        `_toast_src = _rd(os.path.join("screens", "x.rpy"))`
        `_epi_src12 = io.open(os.path.join(..., "script", "epilogue.rpy"), ...)`
        → 取该实装文件全文（剥注释）
     适用：断言对象是「读进来的整份源码」。

  ③ **label 块切片**（结构类）
        `_blocks = {label: part …}`（由某份 src 按 `^label ` 切分）
        `_body = _blocks.get(_lab, "")`
        → 作用域＝该 src 里**所有** label 块（⛔ 不求精确到某一个 label：
          运行时才知道 `_lab` 是什么，静态求精确会假阳）
     适用：断言对象是「某个 label 的函数体」。

⛔ 三类都解析不出来 ⇒ 返回 `(None, 原因)`，调用方标「作用域未知」并跳过，
   ⛔ 不许退回「拿全库比」——那是 v1 假阳的成因（2026-10-26 实证）。
"""
import io
import os
import re

# ① 函数返回常量
RE_DEF = r"^\s*def\s+%s\s*\("
RE_RET_CONST = re.compile(r"return\s+([A-Z][A-Z0-9_]+)\s*\[")

# ② 变量 ← 源文件（两种读法：_rd(os.path.join(...)) 与 io.open(os.path.join(...))）
RE_RD_JOIN = re.compile(
    r'(\w+)\s*=\s*(?:_rd|_srch_rd|_read)\('
    r'\s*os\.path\.join\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)\s*\)')
RE_OPEN_JOIN = re.compile(
    r'(\w+)\s*=\s*(?:io\.)?open\(\s*os\.path\.join\([^,]+,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)')

# ③ label 块：`_blocks[lab] = part` 或 dict 推导；`_body = _blocks.get(...)`
RE_BLOCKS_GET = re.compile(r"(\w+)\s*=\s*(\w+)\.get\(\s*\w+\s*,")
RE_SRC_FROM_SPLIT = re.compile(r"(\w+)\s*=\s*re\.split\([^)]*\)\s*$|for\s+\w+\s+in\s+re\.split")
# `re.split(<任意正则>, <src>)` —— 正则里可能含 `)`，故从右往左找最后一个 `, <ident>)`
RE_SPLIT_SRC = re.compile(r"re\.split\((.*?),\s*(\w+)\s*\)\s*:", re.S)


def strip_comments(text):
    """剥 `#` 行注释（引号状态机）。"""
    out = []
    for line in text.split("\n"):
        quote = None
        cut = None
        i = 0
        while i < len(line):
            ch = line[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "#":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut])
    return "\n".join(out)


def _const_block(src, name):
    m = re.search(r"^\s*%s\s*=\s*\(" % re.escape(name), src, re.M)
    if not m:
        return None
    i = src.find("(", m.start())
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "(":
            depth += 1
        elif src[j] == ")":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    return None


def _func_body(src, name):
    m = re.search(RE_DEF % re.escape(name), src, re.M)
    if not m:
        return None
    rest = src[m.start():]
    nxt = re.search(r"\n\s*def\s+\w+\s*\(", rest[10:])
    return rest[:nxt.start() + 10] if nxt else rest


def read_src(root, rel):
    """读实装源文件并剥注释。rel 用正斜杠或反斜杠都行。"""
    p = os.path.join(root, *rel.replace("\\", "/").split("/"))
    if not os.path.exists(p):
        return None
    return strip_comments(io.open(p, encoding="utf-8", errors="replace").read())


def scope_func_const(probe_text, expr, impl_blob):
    """① 函数返回常量。返回 (scope, 说明)。"""
    m = re.match(r"^(\w+)", expr.strip())
    if not m:
        return None, "表达式无变量名"
    var = m.group(1)
    a = re.search(r"^\s*%s\s*=\s*(\w+)\(" % re.escape(var), probe_text, re.M)
    if not a:
        return None, "`%s` 非函数赋值" % var
    func = a.group(1)
    body = _func_body(impl_blob, func)
    if body is None:
        return None, "实装无 `def %s`" % func
    consts = set(RE_RET_CONST.findall(body))
    if not consts:
        return None, "`%s` 无 return 常量" % func
    parts = [b for b in (_const_block(impl_blob, c) for c in sorted(consts)) if b]
    if not parts:
        return None, "常量 %s 定义块未找到" % "/".join(sorted(consts))
    return "\n".join(parts), "函数 %s → 常量 %s" % (func, "/".join(sorted(consts)))


def scope_src_var(probe_text, expr, root):
    """② 变量指向的源文件。返回 (scope, 说明)。"""
    m = re.match(r"^(\w+)", expr.strip())
    if not m:
        return None, "表达式无变量名"
    var = m.group(1)
    for rx in (RE_RD_JOIN, RE_OPEN_JOIN):
        a = re.search(r"^\s*%s\s*=\s*" % re.escape(var), probe_text, re.M)
        if not a:
            continue
        # 在该变量赋值行附近找 join 参数
        seg = probe_text[a.start():a.start() + 400]
        mm = rx.search(seg)
        if mm and mm.group(1) == var:
            rel = mm.group(2).rstrip("/\\") + "/" + mm.group(3)
            t = read_src(root, rel)
            if t is None:
                return None, "源文件不存在：%s" % rel
            return t, "`%s` ← %s" % (var, rel)
    return None, "`%s` 非源文件读取" % var


def scope_label_blocks(probe_text, expr, root):
    """③ label 块切片：`_body = _blocks.get(...)` → `_blocks` 由某份 src 切分。"""
    m = re.match(r"^(\w+)", expr.strip())
    if not m:
        return None, "表达式无变量名"
    var = m.group(1)
    g = re.search(r"^\s*%s\s*=\s*(\w+)\.get\(" % re.escape(var), probe_text, re.M)
    if not g:
        return None, "`%s` 非 blocks.get 取值" % var
    blocks_var = g.group(1)
    # 找 `for X in re.split(..., SRC)` 或 `SPLIT = re.split(..., SRC)`
    sp = RE_SPLIT_SRC.search(probe_text)
    if not sp:
        return None, "未找到 re.split(…, src) 形态"
    src_var = sp.group(2)
    # src_var 必须是指向源文件的变量
    t, why = scope_src_var(probe_text, src_var, root)
    if t is None:
        return None, "切分源 `%s` 无法解析（%s）" % (src_var, why)
    # 取该 src 全部 label 块（⛔ 不求精确到某一个）
    blocks = re.split(r"(?m)^(?=\s*label\s+)", t)
    if len(blocks) < 2:
        return None, "源 `%s` 无 label 块" % src_var
    return "\n".join(blocks[1:]), "`%s` ← `%s`.get → %s 的 label 块" % (var, blocks_var, src_var)


def resolve(probe_text, expr, root, impl_blob):
    """总入口：依次试 ①②③，返回 (scope, 类别, 说明)。"""
    for fn, kind in (
        (lambda: scope_func_const(probe_text, expr, impl_blob), "措辞·返回常量"),
        (lambda: scope_src_var(probe_text, expr, root), "结构·源文件"),
        (lambda: scope_label_blocks(probe_text, expr, root), "结构·label块"),
    ):
        scope, why = fn()
        if scope:
            return scope, kind, why
    return None, None, why
