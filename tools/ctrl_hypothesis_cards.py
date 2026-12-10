#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：假设卡四段式质检 check_hypothesis_cards.py（判据 35dh④：每条判据都要阳性对照）。

门禁机制（见 tools/check_hypothesis_cards.py）：
    默认目标＝`脚本/真相圣经/有翼之暗_伪解答库.md`（由 __file__ 上溯定位 ⇒ 沙箱内即沙箱副本）
    每张卡（`#### <ID> · 标题`）校验：① 四段标记齐全 ②【反证（要点）】逐条编号 ③ 每条要点有回指
    退出码＝违规总数（0＝全绿，rc 非 0 即红灯）

本对照注入：把 A1 卡的段落标记 `【投放】` 改成 `【投放`（吃掉右括号）
⇒ 标记不再匹配 SECTION_MARKS ⇒ 触发 `[缺段] A1 · 另一把钥匙 ｜ ✅ L1 采用 → 缺 【投放】`
⇒ rc 由 0 变 1（违规 1 处）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
if __name__ == "__main__":
    sys.exit(run_control(
        gate="check_hypothesis_cards.py",
        files=[
            "脚本/真相圣经/有翼之暗_伪解答库.md",
        ],
        injections=[{
            "rel": "脚本/真相圣经/有翼之暗_伪解答库.md",
            # A1 卡（首张卡）的 【投放】标记，原文唯一
            "old": "【投放】第六章末 · 木更津（原作依据 L5293／L5307／L5323／L5331）",
            "new": "【投放第六章末 · 木更津（原作依据 L5293／L5307／L5323／L5331）",
        }],
        expect=["[缺段] A1", "缺 【投放】"],
        note="假设卡门禁：吃掉 A1 卡【投放】标记 ⇒ 缺段违规应红灯",
    ))
