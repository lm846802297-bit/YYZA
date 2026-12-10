#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_script_while_interact.py —— check_script_while_interact 的阳性对照

判据 35u（恒绿只有阳性对照能证）：
在**临时沙箱**（tempfile.mkdtemp，⛔ 不碰真仓）里构造 5 个最小 .rpy 样本，
把 ROOT 指向沙箱，跑 check_script_while_interact，逐例比对退出码与 WARN 数。

⚠️ 沙箱清理（2026-11-15 实测）：tempfile 临时区被运行时 `CHAT_REFERENCE_PROTECTED`
   保护，`shutil.rmtree` 会 PermissionError ⇒ ⛔ 不主动删沙箱（临时区由运行时回收）。
   每例用**独立沙箱**，互不污染。

五例（一拦四白 + 一不可信）：
  A 运行期 `python:` 块**顶层** while + `renpy.say`  ⇒ rc=2 REVIEW（WARN=1）
  B 运行期 `python:` 块顶层 while **纯计算**（无交互） ⇒ rc=0 PASS（不误报）
  C 沙箱无任何 python块-while ⇒ rc=1 FAIL（扫描面空＝不可信，判据 35ny）
  D `python:` 块内 while 位于 **def 函数体内** + 交互 ⇒ rc=0 PASS（白名单①）
  E `init python:` 块顶层 while + 交互 ⇒ rc=0 PASS（白名单②：init 期非存档）

设计要点：不改被测器逻辑，只注入不同输入；每例断言「注入真的生效」（判据 35u）。
退出码：0=对照成立 / 1=有对照不符
"""
import importlib.machinery
import importlib.util
import io
import os
import re
import sys
import tempfile
import contextlib

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_script_while_interact.py")

# 样本：python 块一律放在**顶层**（缩进 0），与真实 .rpy 一致
CASE_A = """python:
    i = 0
    while i < 3:
        renpy.say(None, "count [i]")
        i += 1

label start:
    "hi"
"""

CASE_B = """python:
    total = 0
    while total < 3:
        total += 1

label start:
    "hi"
"""

CASE_D = """python:
    def loop_interact():
        i = 0
        while i < 3:
            renpy.say(None, "count [i]")
            i += 1

label start:
    "hi"
"""

CASE_E = """init python:
    i = 0
    while i < 3:
        renpy.say(None, "count [i]")
        i += 1

label start:
    "hi"
"""

CASE_C = """label start:
    "hi"
"""


def load_checker_with_root(game):
    """以环境变量 SWI_ROOT 指向沙箱，重新加载被测器（对真仓默认行为零影响）。"""
    os.environ["SWI_ROOT"] = game
    loader = importlib.machinery.SourceFileLoader("checker_under_test_%d" % id(game), CHECKER)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    if getattr(mod, 'ROOT', None) != game:
        raise RuntimeError("ROOT 未指向沙箱（实际 %r）" % getattr(mod, 'ROOT', None))
    return mod


def run_case(name, content, expect_rc, expect_warn):
    sb = tempfile.mkdtemp(prefix="ctrl_swi_")
    game = os.path.join(sb, "YYZA", "game")
    os.makedirs(game, exist_ok=True)
    io.open(os.path.join(game, "case.rpy"), "w", encoding="utf-8").write(content)
    mod = load_checker_with_root(game)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mod.main()
    out = buf.getvalue()
    m = re.search(r'while (\d+) 条', out)
    got_whiles = int(m.group(1)) if m else -1
    # WARN 数：PASS 行「WARN ＝ 0」或 REVIEW 行「WARN（运行期 python块 顶层 while 含交互）＝ N」
    m2 = (re.search(r'WARN ＝ (\d+)', out)
          or re.search(r'WARN（[^）]*）＝ (\d+)', out))
    got_warn = int(m2.group(1)) if m2 else -1
    ok = (rc == expect_rc) and (got_warn == expect_warn)
    print(f"  [{'✅' if ok else '❌'}] {name}: rc={rc}(期望{expect_rc}) "
          f"WARN={got_warn}(期望{expect_warn}) while={got_whiles}")
    return ok


def main():
    print("=" * 64)
    print("ctrl_script_while_interact  ｜ 阳性对照：一拦四白 + 一不可信")
    print("=" * 64)
    r = []
    r.append(run_case("A 运行期python块顶层 while+交互", CASE_A, 2, 1))
    r.append(run_case("B python块顶层 while 纯计算(不误报)", CASE_B, 0, 0))
    r.append(run_case("C 空扫描面(不可信)", CASE_C, 1, 0))
    r.append(run_case("D while 在 def 函数体内(白名单①)", CASE_D, 0, 0))
    r.append(run_case("E init python 顶层 while+交互(白名单②)", CASE_E, 0, 0))
    print("-" * 64)
    if all(r):
        print(f"CTRL: PASS  ｜ 对照成立：{sum(r)}/{len(r)} 例符合预期（沙箱交运行时回收）")
        return 0
    print(f"CTRL: FAIL  ｜ {len(r)-sum(r)} 例不符（见上）")
    return 1


if __name__ == '__main__':
    sys.exit(main())
