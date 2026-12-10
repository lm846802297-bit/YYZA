#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_action_endings.py —— 阳性对照：`tools/check_action_endings.py`

门禁读什么（8 个文件，G＝ROOT/YYZA/game）：
  systems/action_system.rpy · data/ending_variants.rpy · script/epilogue.rpy ·
  script/d5_makkato.rpy · script/d6_kagamigi.rpy · script/d3_amine.rpy ·
  script/d4_sizuma.rpy · script/d7_church.rpy
哪类违规打印哪行：逐条 `ck(标题, 条件)` ⇒ 条件不成立打印 `FAIL <标题>`（带 detail），
  末尾 `汇总: PASS=x FAIL=y`，rc=1。

阳性对照覆盖两条触发条件。D5 将探索门槛从 3 提高到 4，D6 将首次重访
  改成每次重访均播放回忆。门禁应分别报告层2-A 和层2-B 失败。

⛔ 只改沙箱副本 `_st_ctrl/check_action_endings/`，不触碰真实工程文件。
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
GATE = "check_action_endings.py"
D5 = "YYZA/game/script/d5_makkato.rpy"
D6 = "YYZA/game/script/d6_kagamigi.rpy"

FILES = [
    "YYZA/game/systems/action_system.rpy",
    "YYZA/game/data/ending_variants.rpy",
    "YYZA/game/script/epilogue.rpy",
    "YYZA/game/script/d5_makkato.rpy",
    D6,
    "YYZA/game/script/d3_amine.rpy",
    "YYZA/game/script/d4_sizuma.rpy",
    "YYZA/game/script/d7_church.rpy",
]
INJECTIONS = [{
    "rel": D5,
    "old": "act_count() >= 3",
    "new": "act_count() >= 4",
}, {
    "rel": D6,
    "old": 'if act_visits("d6_visit_hisae_room") == 2:',
    "new": 'if act_visits("d6_visit_hisae_room") >= 2:',
}]
EXPECT = ["FAIL 层2-A 探索≥3 → d5 追记", "FAIL 层2-B 第二次勘验 → 香月回忆日纱"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝层2-A 探索门槛或层2-B 首次重访条件被改动"))
