#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_ending_layer_semantics.py —— 阳性对照：`tools/check_ending_layer_semantics.py`

【被验门禁】`tools/check_ending_layer_semantics.py`：核
    `record_ending(N)` / `show_ending(layer=N)` 的 N 是**层号**——
      ① 0 ≤ N ≤ 7（越界即问题）
      ② 分支文件层号不低于该时点下限（MIN_LAYER 表）
      ③ 同一 label 内 record_ending 与 show_ending 的 N 必须一致
    rc：0=通过／1=有问题。⛔ 门禁无 `FAIL` 前缀行，红灯只印 `⛔ 问题 N 条：` ＋ 逐条。

【沙箱基线（最小输入集）】只需一个仍保留显式 record/show 配对的结局文件：
    · `YYZA/game/script/epilogue.rpy`
      —— E4 收束段内 `$ record_ending(4, ...)` ＋ `call show_ending(layer=4)`
         同值、在界内；既有大文件只查范围与段内一致性，不套用新增分支下限。
      （⛔ 门禁只走 `YYZA/game/**/*.rpy`，不依赖任何其他文件。）

【注入（只改沙箱副本）】把层号 4 改成越界的 9：
        `$ record_ending(4, ...)`  →  `$ record_ending(9, ...)`
    ⇒ 一次注入同时命中两条判据（门禁打印）：
        `…: 层号 9 越界（应 0–7）`
        `…: record_ending(9) 与 show_ending(layer=4) 不一致`
    ⭐ 对应被禁形态「层号＝任意 id」——会让「周目＝认知深度」失真。

【为什么沙箱式】驱动器把门禁 ＋ 该 rpy 镜像到 `_st_ctrl/check_ending_layer_semantics/`，
    **只在副本里注入**，跑完整目录删除 ⇒ 真实剧本零触碰。

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败。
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
GATE = "check_ending_layer_semantics.py"
SRC = "YYZA/game/script/epilogue.rpy"

FILES = [SRC]

INJECTIONS = [{
    "rel": SRC,
    "old": '$ record_ending(4, getattr(store, "week_count", 1))',
    "new": '$ record_ending(9, getattr(store, "week_count", 1))',
}]

EXPECT = ["层号 9 越界（应 0–7）",
          "record_ending(9) 与 show_ending(layer=4) 不一致"]

if __name__ == "__main__":
    sys.exit(run_control(
        gate=GATE,
        files=FILES,
        injections=INJECTIONS,
        expect=EXPECT,
        note="结局层号语义：层号 4 → 越界的 9（越界 ＋ record/show 不一致）",
    ))
