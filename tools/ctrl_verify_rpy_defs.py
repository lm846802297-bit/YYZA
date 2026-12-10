#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：verify_rpy_defs.py（.rpy 关键函数定义存在性）

注入：把 `YYZA/game/data/attribution_matrix.rpy` 里唯一一处
      `def attribution_edge(` 改名为 `def attribution_edge_ctrl_renamed(`。
期望：门禁必须报 `MISSING: …::attribution_edge` 并给出 FAIL 计数。

⛔ 本文件只在 `_st_ctrl/` 沙箱里操作副本，不触碰真实 .rpy。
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
GATE = "verify_rpy_defs.py"

TARGET = "YYZA/game/data/attribution_matrix.rpy"

FILES = [
    "YYZA/game/systems/hypothesis_system.rpy",
    TARGET,
    "YYZA/game/data/attribution_dlc.rpy",
    "YYZA/game/data/presence_matrix.rpy",
    "YYZA/game/data/co_conspiracy.rpy",
    "YYZA/game/data/dead_relay.rpy",
    "YYZA/game/data/w_series.rpy",
]

INJECTIONS = [{
    "rel": TARGET,
    "old": "def attribution_edge(",
    "new": "def attribution_edge_ctrl_renamed(",
}]

EXPECT = [
    "MISSING: YYZA/game/data/attribution_matrix.rpy::attribution_edge",  # 违规行本体
    "RPY DEF VERIFY: FAIL (1 missing)",                                   # FAIL 计数
]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                         expect=EXPECT, base_rc=0, mut_rc=1,
                         note="改名 def attribution_edge( ⇒ 定义缺失必须被抓"))
