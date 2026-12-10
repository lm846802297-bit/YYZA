#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_verify_truth_tables.py —— 阳性对照：`tools/_verify_truth_tables.py`

门禁读什么：`YYZA/game/data/reasoning_chains.rpy` 里 `"truth_table": True` 的链，
  逐格验算形如 `X→Y` 的蕴含列。
哪类违规打印哪行：某格值与该行指派矛盾 ⇒ `   <cid>: 列 <h> = <got> 应为 <want>（L=…, R=…）`，
  并在末尾打印 `⛔ TRUTH_TABLE FAIL（N）`，rc=1。

阳性对照：RC_L5_002 真值表末行（`✅ 唯一解`，指派 J=F,K=F,G=F）里，
  把蕴含列 `G→K` 的 T 改成 F（唯一命中）⇒ 期望门禁打印
  `RC_L5_002: 列 G→K = F 应为 T（G=F, K=F）`。

⛔ 只改沙箱副本 `_st_ctrl/_verify_truth_tables/`，不触碰真实工程文件。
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
GATE = "_verify_truth_tables.py"
SRC = "YYZA/game/data/reasoning_chains.rpy"

FILES = [SRC]
INJECTIONS = [{
    "rel": SRC,
    "old": '["F", "F", "F", "T", "T", "T", ""], "mark": "✅ 唯一解"',
    "new": '["F", "F", "F", "F", "T", "T", ""], "mark": "✅ 唯一解"',
}]
EXPECT = ["RC_L5_002: 列 G→K = F 应为 T（G=F, K=F）"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝RC_L5_002 手写真值表 G→K 列算错一格"))
