#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：check_style_reachability.py（style_note 消费点分支可达性）

注入：在 ORDER 的第一个文件 `script/d1_arrival.rpy` **第 1 行**前置一条
      `style_active_level() == 3` 消费点 —— 此时累积值 ap=0（无前置 style_note），
      该分支必然不可达。
期望：检查器必须把它列入「不可达分支」，报出 文件:行号 ＋ 调用式 ＋ 此前累积值。

⛔ 本文件只在 `_st_ctrl/` 沙箱里操作副本，不触碰真实仓库文件。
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
GATE = "check_style_reachability.py"

TARGET = "YYZA/game/script/d1_arrival.rpy"

# ORDER 的 10 个文件（顺序即累积顺序）
FILES = [
    TARGET,
    "YYZA/game/script/d1b_ch3.rpy",
    "YYZA/game/script/d2_encounter.rpy",
    "YYZA/game/script/d3_amine.rpy",
    "YYZA/game/script/d4_sizuma.rpy",
    "YYZA/game/script/d5_makkato.rpy",
    "YYZA/game/script/d6_kagamigi.rpy",
    "YYZA/game/script/d7_church.rpy",
    "YYZA/game/script/d8_l4_reveal.rpy",
    "YYZA/game/script/epilogue.rpy",
]

# 第 1 行、累积 ap=0 ⇒ 3 永远不可达
INJECTIONS = [{"rel": TARGET, "prepend": "style_active_level() == 3\n"}]

EXPECT = [
    "不可达分支 1 个",                 # 计数
    "script/d1_arrival.rpy:1",         # 文件:行号（违规行本体）
    "active_level()==3",               # 消费式
    "此前=+0",                          # 此前累积
]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                         expect=EXPECT, base_rc=0, mut_rc=1,
                         note="在累积值为 0 处注入 style_active_level()==3 死分支"))
