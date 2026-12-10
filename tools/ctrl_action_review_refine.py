#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/ctrl_action_review_refine.py —— 阳性对照：`tools/check_action_review_refine.py`

门禁读什么（2 个文件）：
  systems/action_system.rpy · screens/action_review.rpy
哪类违规打印哪行：`ck(标题, 条件)` ⇒ 不成立打印 `FAIL <标题>`，末尾汇总，rc=1。
  其中宪法项「③C3 静默精选（无「还有N条」）」判据＝
  `not re.search(r"(还有|剩余|共)\s*\d+\s*[条行]", rv) and "静默精选" in rv`
  ⇒ 只要回顾屏文案里出现「还有 N 条」，该项必 FAIL。

阳性对照：往 screens/action_review.rpy 尾追加一行玩家面文案 `text "还有 5 条未显示"`
  （＝精选被写成「暴露被省略的条数」，违 C3 零分母）
  ⇒ 期望门禁打印 `FAIL ③C3 静默精选（无「还有N条」）`。

⛔ 只改沙箱副本 `_st_ctrl/check_action_review_refine/`，不触碰真实工程文件。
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
GATE = "check_action_review_refine.py"
RV = "YYZA/game/screens/action_review.rpy"

FILES = [
    "YYZA/game/systems/action_system.rpy",
    "YYZA/game/screens/action_review.rpy",
]
INJECTIONS = [{
    "rel": RV,
    "append": 'text "还有 5 条未显示"',
}]
EXPECT = ["FAIL ③C3 静默精选（无「还有N条」）"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝回顾屏暴露被省略条数（C3 零分母）"))
