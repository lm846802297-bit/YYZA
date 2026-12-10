#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_clues.py —— `tools/check_clues.py` 的**沙箱式阳性对照**（判据 35dh④／35ek／35fg①）

对照思路（⛔ 不写任何真实工程文件）：
    输入镜像＝`YYZA/game/data/clues.rpy`（字典来源）＋ 一个真实 `.rpy`（引用扫描样本）。
    注入＝往那个 `.rpy` 尾部追加一行 `$ has("R99")`（R99 在 clues.rpy 里**未定义**）
    ⇒ 门禁的「引用但未定义」扫描应打印 `MISSING DEF: R99`。

⚠️ 本器的 EXPECT 是**文本**而非退出码：`check_clues.py` 全文**没有 `sys.exit(...)`**
   ⇒ 它永远 rc=0，红灯只体现在 stdout 的 `MISSING DEF:` 行
   （⇒ 它的「红灯」在 `run_checks.py` 汇总里不可见；这是本次对照体检的发现之一）。
   2026-10-12 m06545 已给该门禁补上退出码 ⇒ 本对照升级为**文本 + rc=1** 双断言。

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_clues.py"
FILES = [
    "YYZA/game/data/clues.rpy",
    "YYZA/game/script/d0_branch_prologue.rpy",
]
INJECTIONS = [
    {"rel": "YYZA/game/script/d0_branch_prologue.rpy",
     "append": '\n    $ has("R99")\n'},
]
EXPECT = ["MISSING DEF: R99", "RESULT: FAIL"]

if __name__ == "__main__":
    sys.exit(run_control(
        gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
        mut_rc=1,      # m06545 起该门禁有退出码：注入后必须 rc=1
        note="check_clues.py 引用未定义编号 ⇒ 文本 + rc=1",
    ))
