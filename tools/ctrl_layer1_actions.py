#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：层1 修正验证门禁 check_layer1_actions.py（判据 35dh④：每条判据都要阳性对照）。

门禁读取面（见 tools/check_layer1_actions.py）：
    ① NEW_LINES —— 5 个剧本文件的「新文案必须落地」断言（`d1_arrival.rpy` 等）
    ②③④ `YYZA/game/systems/action_system.rpy` —— act_note_visit/act_visits/声明/零分母注释
    ④ 6 个剧本文件里的 `act_note_visit("<aid>")` 接线
    ⑤ 宪法自检（机制词）—— 只作用于 NEW_LINES 文本，不受文件改动影响
    无 sys.exit 之外的依赖；纯文本 + 纯 Python 等价模拟 ⇒ 可完全沙箱化。

本对照注入：删掉 d1_arrival.rpy 里「上次推它的时候，铁门冰得刺手。这次也是。」那一句
（2026-10-12 主人 m05631 改动后的规范文案），制造「① 文案未落地」红灯。
期望：门禁打印 `FAIL 文案落地 d1_arrival.rpy: 上次推它的时候，铁门冰得刺手。这次也是。 | 未找到`
      ⇒ rc 由 0 变 1。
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
        gate="check_layer1_actions.py",
        files=[
            "YYZA/game/systems/action_system.rpy",
            "YYZA/game/script/d1_arrival.rpy",
            "YYZA/game/script/d2_encounter.rpy",
            "YYZA/game/script/d3_amine.rpy",
            "YYZA/game/script/d5_makkato.rpy",
            "YYZA/game/script/d6_kagamigi.rpy",
        ],
        injections=[{
            "rel": "YYZA/game/script/d1_arrival.rpy",
            "old": '        "（上次推它的时候，铁门冰得刺手。这次也是。）"',
            "new": "",
        }],
        expect=["FAIL 文案落地 d1_arrival.rpy", "汇总: PASS="],
        note="层1 门禁：删掉规范文案 ⇒ ① 零重复/落地断言应红灯",
    ))
