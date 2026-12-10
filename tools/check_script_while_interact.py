#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_script_while_interact.py —— §二十九·H 判据落器：python 块内 while+交互的读档重放风险

取证＝Ren'Py 官方 `save_load_rollback.html`（2026-11-15 全文已读）：
  「存档发生在**语句起始**处；Python `while` 循环内若含玩家交互，读档会回到
   `while` 开头重跑。」官方推荐写法＝**用 Ren'Py 脚本 `while` 而非 Python `while`**。
  ⇒ 「python 块内 while + 玩家交互」是**静默失败**类：lint 全绿、画面正常，
    只有玩家在读档/回退后才发现演出跳帧/重放。

本器定位 = **screen 筛查器（WARN 复审，⛔ 不算失败）**。

判定语义（2026-11-15 第二版·修首版两 bug）：
  扫描所有 `python:` / `init python:` / `python hide:` 块内的 `while`，分三种处置：
    ① while 位于块内某 `def` 函数体内 ⇒ **白名单**（交互边界由调用方的脚本语句接管，
       例 `flags.rpy` `chapter_reflect()` 的 while 被各章 `$ chapter_reflect(...)` 语句包裹；
       `estate_walktime.rpy` Dijkstra 纯计算）——首版因 `kind=='python'` 重复条件把整个
       init 块跳过、白名单理由错成「init」，此版改为逐 while 判函数体归属。
    ② while 在块**顶层**（不在任何函数体内）且块是 `init python:` ⇒ **安全**（init 期执行，非存档期）。
    ③ while 在块**顶层**且块是 `python:` / `python hide:`（运行期）且体含交互 ⇒ **WARN**。
  白名单②④另含：文件名 `_` 开头的探针/一次性件（`_*probe*`／`_*tmp*`，不入库纯留底）。
  纯计算 while（无交互）⇒ 不在射程（官方坑只在含交互时触发）。

交互调用（while 体出现即算玩家交互边界）：
  `call screen`／`renpy.say`／`renpy.input`／`renpy.imagemap`／`renpy.call_screen`／
  `renpy.pause`／`renpy.display_menu`／顶层 `menu`。

判据出处：`参考资料/开源仓库借鉴清单_全游戏开发.md` §二十九·H；
本仓现况（2026-11-15 实测）：**零真命中**——现有 python 块 while 均在函数体内＝白名单；
含交互的循环其余均为**脚本 while**（`personality_interrogation`／`ai_brain/brain_select`）＝官方推荐写法。

退出码：0=无 WARN / 2=有 WARN（需人工复核，**非失败**；screen 语义见 checkers.json）
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.environ.get(
    "SWI_ROOT",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "YYZA", "game"))

# ── 交互调用（while 体内出现即算玩家交互边界）──
INTERACT = re.compile(
    r'\b(renpy\.display_menu|renpy\.call_screen|renpy\.say|renpy\.input|'
    r'renpy\.imagemap|renpy\.pause|call\s+screen|\bmenu\b)')

PYTHON_HEAD = re.compile(r'^(\s*)(init\s+python|python\s+hide|python)(\s*):')
WHILE_HEAD = re.compile(r'^(\s*)while\b')


def is_probe(rel):
    b = os.path.basename(rel)
    return b.startswith('_') and ('probe' in b or 'tmp' in b)


def scan_file(path, stats):
    """返回 WARN 列表：[(while行号, python块种类, 首个交互行文本)]"""
    warns = []
    if is_probe(path):
        return warns
    lines = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
    n = len(lines)
    i = 0
    while i < n:
        m = PYTHON_HEAD.match(lines[i])
        if not m:
            i += 1
            continue
        kind = m.group(2)            # init python / python hide / python
        base = len(m.group(1))
        # 块结束
        j = i + 1
        while j < n:
            L = lines[j]
            if not L.strip() or L.strip().startswith('#'):
                j += 1
                continue
            if (len(L) - len(L.lstrip())) <= base:
                break
            j += 1
        block_end = j
        stats['blocks'] += 1
        # 块内顶层 def（缩进 == base+4）
        funcs = []
        for k in range(i + 1, block_end):
            fm = re.match(r'^(\s*)def\s+', lines[k])
            if fm and len(fm.group(1)) == base + 4:
                funcs.append((k, len(fm.group(1))))
        # 扫块内 while
        k = i + 1
        while k < block_end:
            wm = WHILE_HEAD.match(lines[k])
            if not wm:
                k += 1
                continue
            wbase = len(wm.group(1))
            wline = k + 1
            # while 体范围
            e = k + 1
            while e < block_end:
                B = lines[e]
                if not B.strip():
                    e += 1
                    continue
                if (len(B) - len(B.lstrip())) <= wbase:
                    break
                e += 1
            stats['whiles'] += 1
            # 归属：函数体内？
            infunc = None
            for fln, find in funcs:
                if k >= fln and wbase > find:
                    infunc = (fln + 1, find)
            # 体含交互？
            body = lines[k + 1:e]
            hit = None
            for t, bl in enumerate(body):
                if INTERACT.search(bl):
                    hit = body[t].strip()
                    break
            if hit:
                if infunc:
                    stats['wl_func'] += 1          # 白名单①：函数体
                elif kind == 'init python':
                    stats['wl_init'] += 1          # 白名单②：init 期顶层
                else:
                    warns.append((wline, kind, hit))   # WARN③：运行期顶层
            k = e
        i = block_end
    return warns


def main():
    stats = {'blocks': 0, 'whiles': 0, 'wl_func': 0, 'wl_init': 0}
    warns_all = []
    for dirpath, _, files in os.walk(ROOT):
        for fn in sorted(files):
            if not fn.endswith('.rpy'):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, ROOT).replace(os.sep, '/')
            for wl, kind, hit in scan_file(path, stats):
                warns_all.append((rel, wl, kind, hit))

    # 扫描面非空断言（判据 35ny：0 命中恒绿最危险）
    ok_scan = stats['whiles'] > 0

    print("=" * 64)
    print("check_script_while_interact  ｜ 官方判据：python块内 while+交互 ⇒ 读档重放")
    print("=" * 64)
    print(f"扫描面：python块 {stats['blocks']} 个，其中 while {stats['whiles']} 条")
    print(f"  白名单·函数体内（调用方脚本语句拥有交互边界）＝ {stats['wl_func']}")
    print(f"  白名单·init 期顶层（非存档期）＝ {stats['wl_init']}")
    if warns_all:
        print(f"  ⚠️ WARN（运行期 python块 顶层 while 含交互）＝ {len(warns_all)}")
        for rel, wl, kind, hit in warns_all:
            print(f"     - {rel}:{wl}  [{kind}]  首个交互：{hit[:50]}")
    else:
        print("  ⚠️ WARN ＝ 0（当前无风险；同形新代码将被此器抓出）")
    print("-" * 64)
    if not ok_scan:
        print("RESULT: FAIL  ｜ 扫描面为空（while 总数=0）＝不可信（判据 35ny）")
        return 1
    if warns_all:
        print(f"RESULT: REVIEW  ｜ {len(warns_all)} 处待人工复核（screen 语义，⛔ 非失败）")
        return 2
    print("RESULT: PASS  ｜ 0 处 python块内 while+交互")
    return 0


if __name__ == '__main__':
    sys.exit(main())
