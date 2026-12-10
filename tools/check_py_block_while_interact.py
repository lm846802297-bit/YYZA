#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查「init python 块内 while + 交互」的读档重放风险（screen 筛查器）。

借鉴清单 §三十一·J·②（2026-11-15 · 🟡 可做）： Ren'Py 官方 save_load/rollback 文档指出，
`init python:` 块内的 `while` 循环若含交互语句（display_menu / renpy.say / call screen /
renpy.input），在**读档重放（rollback replay）**时会重新执行该函数；若循环退出条件依赖
「交互返回值」而 skip 模式下交互可能返回 None / 自动选首项 ⇒ 读档后可能**无限循环卡死**。

本仓实证（2026-11-16）：唯一同形＝`systems/flags.rpy` 的「章节节奏仪式」函数，已带
[已确认幂等] 语义（注释明写：skip 短路、二周目 `chapter_reflect_done` 跳过、真实选项恒可点）。
脚本级 `while`（`$ x = 0` 后跟 `while`，如 manor.rpy:297/:1938）**不在本器射程**——
那些走 Ren'Py 脚本 while（官方推荐范式），读档重放由引擎语义保证安全。

判据：
  - 扫描 YYZA/game 下 .rpy（剔除 .bak_*／.rpyc）
  - 识别「python 块内、且在某个函数体内」的 `while` 语句
  - 该 while 循环体内命中交互调用（display_menu / renpy.say / call screen / renpy.input
    / renpy.pause(interact=True)）⇒ 记一条候选
  - 剥 `#` 行注释（状态机，避免把注释里的 "while"/"display_menu" 当命中）
  - `[已确认幂等]`／`[idempotent]` 白名单：函数 docstring 或 while 前 8 行注释含该标记 ⇒ 抑制
  - ⛔ 分母自证（判据 35ny）：若扫到的「python 块内 while」总数为 0 ⇒ rc=2「不可信」，不恒绿

退出码：0=无候选且扫描面非空（PASS）／1=有候选待人工复核（REVIEW）／2=扫描面为空（不可信）
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_GAME = os.path.join("YYZA", "game")


def _game_dir():
    """支持 --root <dir> 或 --root=<dir>（阳性对照用沙箱夹具，⛔ 不读真仓）。"""
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--root" and i + 1 < len(args):
            return args[i + 1]
        if a.startswith("--root="):
            return a.split("=", 1)[1]
    return _GAME

# 交互调用形态（剥注释后按正则匹配）
_INTERACT_RE = re.compile(
    r"\b(renpy\.display_menu|renpy\.say|renpy\.input|renpy\.call_screen|"
    r"renpy\.pause|display_menu|call_screen)\s*\("
)
_WHILE_RE = re.compile(r"^\s*while\b")
_FUNC_DEF_RE = re.compile(r"^\s*def\s+\w+\s*\(")
_PY_BLOCK_RE = re.compile(r"^\s*(init\s+)?python\b")
# 白名单标记（写在注释 / docstring 里）
_WHITELIST_RE = re.compile(r"\[已确认幂等\]|\[idempotent\]", re.IGNORECASE)


def _strip_comment(line: str) -> str:
    """剥行注释，保留字符串字面量内的 #。"""
    out = []
    in_s = None
    i = 0
    while i < len(line):
        ch = line[i]
        if in_s:
            if ch == "\\":
                i += 2
                continue
            if ch == in_s:
                in_s = None
            out.append(ch)
        else:
            if ch in "\"'":
                in_s = ch
                out.append(ch)
            elif ch == "#":
                break
            else:
                out.append(ch)
        i += 1
    return "".join(out)


def _iter_rpy_files():
    for root, dirs, files in os.walk(_game_dir()):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fn in files:
            if fn.endswith(".rpy") and ".bak" not in fn:
                yield os.path.join(root, fn)


def scan_file(path):
    """返回该文件的候选列表 [(line_no, why)]。"""
    try:
        with io.open(path, encoding="utf-8") as f:
            lines = f.readlines()
    except (OSError, UnicodeDecodeError):
        return []

    n = len(lines)
    candidates = []

    # 先标记每行所属状态：是否在 python 块内 / 是否在某函数体内
    in_py_block = False      # 当前是否在 init python / python 块内
    py_block_indent = 0      # python 块的缩进列
    in_func = False          # 当前是否在函数体内（python 块内的 def）
    func_indent = 0

    # 预处理：剥注释后的代码行
    code = []
    for raw in lines:
        stripped = _strip_comment(raw)
        code.append(stripped.rstrip("\n"))

    # 收集每行上下文
    while_flags = []  # (idx, line_no, indent, in_func_at_here)
    for i, raw in enumerate(lines):
        cod = code[i]
        indent = len(cod) - len(cod.lstrip())
        stripped = cod.strip()

        # python 块结束判定：非空行且缩进 <= py_block_indent
        if in_py_block and stripped and indent <= py_block_indent and i > 0:
            in_py_block = False
            in_func = False
        if in_func and stripped and indent <= func_indent:
            in_func = False

        # 进入 python 块
        if _PY_BLOCK_RE.match(cod) and stripped.endswith(":"):
            in_py_block = True
            py_block_indent = indent
            in_func = False
            continue

        # python 块内的函数定义
        if in_py_block and _FUNC_DEF_RE.match(cod):
            in_func = True
            func_indent = indent
            continue

        # 记录 while（仅 python 块 + 函数体内）
        if in_py_block and in_func and _WHILE_RE.match(cod):
            while_flags.append((i, i + 1, indent))

    # 对每个 while，取循环体（比 while 缩进更深、直到缩进回退）扫描交互调用
    for idx, line_no, w_indent in while_flags:
        body_end = idx + 1
        while body_end < n:
            cod = code[body_end]
            if not cod.strip():
                body_end += 1
                continue
            ind = len(cod) - len(cod.lstrip())
            if ind <= w_indent:
                break
            body_end += 1

        body_code = "\n".join(code[idx + 1: body_end])
        # 白名单：while 前后 8 行含 [已确认幂等]
        ctx = "\n".join(lines[max(0, idx - 8): idx]) + "\n" + "\n".join(lines[idx: body_end])
        if _WHITELIST_RE.search(ctx):
            continue

        m = _INTERACT_RE.search(body_code)
        if m:
            candidates.append((line_no, f"python块函数体内 while(L{line_no}) 含交互调用 {m.group(1)}"))
    return candidates


def main():
    total_whiles = 0
    all_cands = []
    for path in _iter_rpy_files():
        cands = scan_file(path)
        total_whiles += _count_py_func_whiles(path)
        if cands:
            all_cands.append((path, cands))

    if total_whiles == 0 and not all_cands:
        print("扫描面为空：未找到任何「python 块内 while」⇒ 不可信（判据 35ny）")
        return 2

    print(f"扫描 {sum(1 for _ in _iter_rpy_files())} 个 .rpy，python块函数体内 while 共 {total_whiles} 处")
    if not all_cands:
        print("✅ 无候选（0 处 while 含交互且未白名单）")
        return 0

    total = sum(len(c) for _, c in all_cands)
    print(f"⚠️ 候选 {total} 处（python块函数体内 while 含交互，待人工复核读档重放风险）：")
    for path, cands in all_cands:
        rel = path.replace("\\", "/")
        for line_no, why in cands:
            print(f"  {rel}:{line_no}  {why}")
    return 1


def _count_py_func_whiles(path):
    """计数 python 块函数体内 while 总数（供分母自证），不计白名单。"""
    try:
        with io.open(path, encoding="utf-8") as f:
            lines = f.readlines()
    except (OSError, UnicodeDecodeError):
        return 0
    code = [_strip_comment(r).rstrip("\n") for r in lines]
    in_py = False
    py_ind = 0
    in_func = False
    func_ind = 0
    count = 0
    for i, raw in enumerate(lines):
        cod = code[i]
        indent = len(cod) - len(cod.lstrip())
        stripped = cod.strip()
        if in_py and stripped and indent <= py_ind:
            in_py = False
            in_func = False
        if in_func and stripped and indent <= func_ind:
            in_func = False
        if _PY_BLOCK_RE.match(cod) and stripped.endswith(":"):
            in_py = True
            py_ind = indent
            in_func = False
            continue
        if in_py and _FUNC_DEF_RE.match(cod):
            in_func = True
            func_ind = indent
            continue
        if in_py and in_func and _WHILE_RE.match(cod):
            count += 1
    return count


if __name__ == "__main__":
    sys.exit(main())
