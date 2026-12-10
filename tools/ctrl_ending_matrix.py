#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_ending_matrix.py —— 阳性对照：`tools/check_ending_matrix.py`

【被验门禁】`tools/check_ending_matrix.py`：核 `脚本/结局矩阵/有翼之暗_结局矩阵.md`
    §2.2.1-C 表（表头 `| 解答／演出 |`，8 列）——
      ① 每行列数 = 表头列数（防插错列／语义错位）
      ② 表头须含 7 个必需字段名
    rc：0=通过／1=有问题／2=未找到表。

【沙箱基线（最小输入集）】只有这一个 Markdown：
    · `脚本/结局矩阵/有翼之暗_结局矩阵.md`

【注入（只改沙箱副本）】在表头**第一数据行之前**插一行 2 列残行：
        `| 探针行 | 缺列 |`
    ⇒ 命中 ① 的 FAIL 行（打印在 `⛔ 问题 N 条：` 之下）：
        `L236 列数 2 ≠ 表头 8：| 探针行 | 缺列 |`
    ⭐ 直接对应 2026-10-10 实测教训「往表里插行时列数错、语义错位」。

【为什么沙箱式】驱动器把门禁 ＋ 该 md 镜像到 `_st_ctrl/check_ending_matrix/`，
    **只在副本里注入**，跑完整目录删除 ⇒ 真实矩阵文档零触碰。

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
GATE = "check_ending_matrix.py"
DOC = "脚本/结局矩阵/有翼之暗_结局矩阵.md"

FILES = [DOC]

INJECTIONS = [{
    "rel": DOC,
    # 锚点＝表内第一条数据行（唯一），插到它前面 ⇒ 插在表头/分隔行之下（表内）
    "old": "| E7 夕颜独谋 | `e7_reveal` |",
    "new": "| 探针行 | 缺列 |\n| E7 夕颜独谋 | `e7_reveal` |",
}]

EXPECT = ["⛔ 问题 1 条", "列数 2 ≠ 表头 8"]

if __name__ == "__main__":
    sys.exit(run_control(
        gate=GATE,
        files=FILES,
        injections=INJECTIONS,
        expect=EXPECT,
        note="结局矩阵表：注入 2 列残行（列数与表头 8 不符）",
    
    base_rc=None, mut_rc_delta=1, base_allow_fail=True,))
