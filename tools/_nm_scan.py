# -*- coding: utf-8 -*-
"""_nm_scan.py —— `check_namemap_write.py` 的扫描内核（双引擎：AST 精确 / 正则回退）。

🔴 为什么这个文件需要写一段「来历」（2026-11-06 重建）：
   `check_namemap_write.py` 自 2026-10-28 起就登记在 `tools/checkers.json`（kind=gate），
   并在其 note 里写明「抽出 `tools/_nm_scan.py`：① scan_ast 精确 ② scan_regex 回退」，
   但本文件**长期未进入 git**（2026-11-06 重建时 `git log --all` 零记录、`ls-tree HEAD` 零命中）。
   后果：该 gate 在**新克隆**里每次运行都
       `ModuleNotFoundError: No module named '_nm_scan'` ⇒ 崩溃 rc=1，
   **等于「改写 namemap ⇒ 玩家进不去游戏」这条判据从登记那天起一天都没在干净克隆生效**。
   2026-11-06 本轮按消费点重建（签名与行为以 `check_namemap_write.py` 的实际调用为准）；
   2026-12-10 已把本文件纳入 git（`.gitignore` 加 `!tools/_nm_scan.py` 例外，
   由 `check_head_clone_green.py` 克隆验收发现并复核）。

调用契约（⛔ 改这里要同步改消费点）：

  scan_ast(blk, aliases) -> list[(lineno, form, sym)]
      · blk    = 一段**纯 Python** 源码（消费点只把 `init python:` 的缩进体喂进来）
      · aliases= 别名变量名集合（如 `_nm = renpy.game.script.namemap` 里的 `_nm`）
      · lineno = **文件行号**。消费点按 `base = text[:init.end()].count("\\n") + lineno`
                 换算，而 `blk` 第 1 行 = init 的下一行 ⇒ 本函数返回 `node.lineno + 1`
                 （⚠️ 这里少加 1 会让整份报告的行号集体偏一行，属「坐标对、指向错」）
      · form   = 形态串（含「下标写入／复合赋值／别名写入／方法写入」关键词）
      · sym    = 容器标识（`namemap` 或别名变量名），供复核者定位

  scan_regex(line, aliases) -> list[str]
      · 单行正则回退；返回形态串列表（空列表＝本行无写入）
      · 只判「写入」，⛔ 不判 `namemap.get(...)`／`x in namemap` 这类只读查询

三条判据（与 gate 的 docstring 同源，⛔ 不猜）：
  ① `namemap["x"] = ...` 下标写入 —— 必须排除 `==` 比较
  ② `namemap.update/pop/clear/setdefault(...)` 方法写入
  ③ 先取别名再写 —— `_nm = ...namemap` 后 `_nm["x"] = ...`（最易漏）
  补：**复合赋值** `namemap["x"] += 1`／`|= {...}` 也是写入。
      正则版历史上漏这一族（`\\s*=(?!=)` 匹配不到 `=` 前有 `+` 的情况）；
      AST 版必须抓到 —— `ctrl_namemap_write.py` 的 `augassign` 案就是钉这一条的。

⛔ 只读：本模块不碰文件系统。
"""
from __future__ import annotations

import ast
import re
import textwrap

# 方法式写入：只认这四个（`.get()` / `.keys()` 等只读方法 ⛔ 不算）
WRITE_METHODS = ("update", "pop", "clear", "setdefault")

# 下标写入（含复合赋值 += |= -= 等；⛔ 排除 == 比较）
#   `(?![=])` 保证 `=` 后不紧跟 `=`；前缀组允许 `+ - * / % | & ^ @ // << >>`
_ASSIGN_TAIL = r"(?:[+\-*/%|&^@]|<<|>>|//)?=\s*(?!=)"
RE_SUBSCRIPT_ANY = re.compile(r"\bnamemap\s*\[[^\]]*\]\s*" + _ASSIGN_TAIL)
RE_METHOD_ANY = re.compile(r"\bnamemap\s*\.\s*(?:%s)\s*\(" % "|".join(WRITE_METHODS))


def _is_nm(node, aliases):
    """该表达式是否指向 namemap（直接属性链，或别名变量）。"""
    if isinstance(node, ast.Attribute) and node.attr == "namemap":
        return "namemap"
    if isinstance(node, ast.Name) and node.id in aliases:
        return node.id
    return None


def _sub_form(who, aug):
    """下标写入的形态串。别名容器要带「别名写入」关键词（对照件按子串断言）。"""
    parts = []
    if aug:
        parts.append("复合赋值")
    if who == "namemap":
        parts.append("下标写入")
    else:
        parts.append("别名写入")
        parts.append("下标写入")
    return "·".join(parts)


def _hit_sub(target, aliases, out, lineno, aug=False):
    """target 若是 `X[...]` 且 X 指向 namemap ⇒ 记一条写入。"""
    if not isinstance(target, ast.Subscript):
        return
    who = _is_nm(target.value, aliases)
    if not who:
        return
    out.append((lineno + 1, _sub_form(who, aug), who))


def scan_ast(blk, aliases):
    """扫描一段纯 Python 源码，返回 [(文件行号, 形态, 容器)]。

    ⚠️ 调用方负责在 `ast.parse` 抛 SyntaxError 时回退到 scan_regex（.rpy 常混 Ren'Py 语句）。

    🔴 2026-11-06 修：消费点切出来的块**保留 `init python:` 下的 4 空格缩进**，
       直接 `ast.parse` 必报 `unexpected indent` ⇒ 历史上 AST 引擎**从未生效**、
       全部静默落到正则回退（正则漏掉复合赋值 ⇒ 假绿风险回来）。
       这里先 `textwrap.dedent`：只删公共前导空白，**不改行数**，行号换算不受影响。
    """
    aliases = set(aliases or ())
    out = []
    tree = ast.parse(textwrap.dedent(blk))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                _hit_sub(t, aliases, out, node.lineno)
        elif isinstance(node, ast.AnnAssign):
            # x: T = v —— 有值才是写入；纯注解不算
            if node.value is not None:
                _hit_sub(node.target, aliases, out, node.lineno)
        elif isinstance(node, ast.AugAssign):
            _hit_sub(node.target, aliases, out, node.lineno, aug=True)
        elif isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Attribute) and f.attr in WRITE_METHODS:
                who = _is_nm(f.value, aliases)
                if who:
                    out.append((node.lineno + 1, "方法写入(.%s)" % f.attr, who))
    return out


def scan_regex(line, aliases):
    """单行正则回退：返回形态串列表（空＝无写入）。

    ⚠️ 已知局限（AST 版无此问题）：字符串里恰好出现 `namemap["x"] =` 时会被误报；
    但 .rpy 的 init python 块正常能过 AST，回退只用于整块含 Ren'Py 语句的文件。
    """
    s = line or ""
    if s.lstrip().startswith("#"):
        return []
    forms = []
    if RE_METHOD_ANY.search(s):
        for m in re.finditer(r"\bnamemap\s*\.\s*(%s)\s*\(" % "|".join(WRITE_METHODS), s):
            forms.append("方法写入(.%s)" % m.group(1))
    if RE_SUBSCRIPT_ANY.search(s):
        forms.append("下标写入" if not _has_aug(s, "namemap") else "复合赋值·下标写入")
    # 别名写入（保守：仅当该行确实是 `别名[...] 赋值`）
    for a in sorted(set(aliases or ())):
        pat = r"\b%s\s*\[[^\]]*\]\s*%s" % (re.escape(a), _ASSIGN_TAIL)
        if re.search(pat, s):
            forms.append("别名写入" if not _has_aug(s, a) else "复合赋值·别名写入")
    return forms


def _has_aug(s, name):
    """该行对 name 的下标写入是否带复合赋值前缀（+ - * / % | & ^ @ // << >>）。"""
    pat = r"\b%s\s*\[[^\]]*\]\s*(?:[+\-*/%%|&^@]|<<|>>|//)=" % re.escape(name)
    return bool(re.search(pat, s))
