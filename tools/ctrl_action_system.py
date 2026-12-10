#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_action_system.py —— 阳性对照：`tools/check_action_system.py`

门禁读什么（15 个文件，ROOT/YYZA/game 下）：
  script/epilogue.rpy · systems/action_system.rpy · screens/action_review.rpy ·
  systems/player_behavior.rpy ·
  script/{d1_arrival,d1b_ch3,d2_encounter,d3_amine,d4_sizuma,d5_makkato,
          d6_kagamigi,d7_church,d8_l4_reveal}.rpy ·
  data/statement_flips.rpy · systems/statement_flip.rpy
哪类违规打印哪行：`ck(tag, 条件)` ⇒ 不成立打印 `FAIL <tag>`（+detail），末尾汇总，rc=1。
  P3 行动点接线判据＝ `'act_record("d6_visit_hisae_room"' in d6` 等字面断言。

阳性对照：d6_kagamigi.rpy 里把行动点 id 由 `d6_visit_hisae_room` 改成
  `d6_visit_hisae_rooms`（唯一命中；命名仍合法，故只应触发那一条 P3 断言）
  ⇒ 期望门禁打印 `FAIL P3 行动点 d6 访日纱房间`。

⛔ 只改沙箱副本 `_st_ctrl/check_action_system/`，不触碰真实工程文件。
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
GATE = "check_action_system.py"
D6 = "YYZA/game/script/d6_kagamigi.rpy"

FILES = [
    "YYZA/game/script/epilogue.rpy",
    "YYZA/game/systems/action_system.rpy",
    "YYZA/game/screens/action_review.rpy",
    "YYZA/game/systems/player_behavior.rpy",
    "YYZA/game/script/d1_arrival.rpy",
    "YYZA/game/script/d1b_ch3.rpy",
    "YYZA/game/script/d2_encounter.rpy",
    "YYZA/game/script/d3_amine.rpy",
    "YYZA/game/script/d4_sizuma.rpy",
    "YYZA/game/script/d5_makkato.rpy",
    "YYZA/game/script/d6_kagamigi.rpy",
    "YYZA/game/script/d7_church.rpy",
    "YYZA/game/script/d8_l4_reveal.rpy",
    "YYZA/game/data/statement_flips.rpy",
    "YYZA/game/systems/statement_flip.rpy",
]
INJECTIONS = [{
    "rel": D6,
    "old": 'act_record("d6_visit_hisae_room"',
    "new": 'act_record("d6_visit_hisae_rooms"',
}]
EXPECT = ["FAIL P3 行动点 d6 访日纱房间"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝P3 行动点 d6 访日纱房间接线被改名"))
