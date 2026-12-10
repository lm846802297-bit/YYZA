#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_transform_defined.py —— `tools/check_transform_defined.py` 的**沙箱阳性对照**（判据 35dh④／35ek）

⭐ 立项理由：本门禁 2026-10-13 新增（判据 35fm 族），按「每条门禁都要阳性对照」规则
   必须配一个**可重跑**的对照，否则 `check_gate_controls.py` 的 ②/③ 会长期红灯。

⛔ 不写真实工程文件：经 `tools/ctrl_gate_common.py` 复制到 `_st_ctrl/` 沙箱，**只改副本**。

注入 1 处（沙箱内）：FILES 已补全定义源 stage.rpy＋theater.rpy（判据 35oo·2026-10-20），保证基线零候选 ⇒ 注入后候选恰 1。
    往 `YYZA/game/script/d8_l4_reveal.rpy` 追加一个假 label，含
    `show bg_test_zzz at zzz_undefined_transform`
    ⇒ 该 transform 名全库未定义 ⇒ 期望门禁列出 `zzz_undefined_transform` 并 rc=1。

预期命中（按 **输出文本子串**判定，判据 35es②）：
    "zzz_undefined_transform"      # 候选名出现在 triage 清单里
    "候选（不在 已定义/内置）：1"     # 恰好 1 个候选

用法：python tools/ctrl_transform_defined.py    （退出码：0＝对照成立／1＝抓不到）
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
GATE = "check_transform_defined.py"
FILES = [
    "YYZA/game/script/d8_l4_reveal.rpy",
    # 2026-10-20 判据 35oo：沙箱需包含检查器 transform 定义的**来源文件**，否则
    # 未镜像的定义源 ⇒ d8 现存 `at sprite_center` 成假候选 ⇒ 基线 rc=1 ⇒ 差分 Δ=0 恒红
    # （检查器扫全库 .rpy 收集 transform 定义；sprite_* 定义在 stage.rpy，theater_* 在 theater.rpy）
    "YYZA/game/systems/stage.rpy",
    "YYZA/game/systems/theater.rpy",
]
INJECTIONS = [{
    "rel": "YYZA/game/script/d8_l4_reveal.rpy",
    "append": (
        "label zzz_ctrl_probe_transform:\n"
        "    scene bg_test_zzz at zzz_undefined_transform\n"
        "    return\n"
    ),
}]
EXPECT = ["zzz_undefined_transform", "候选（不在 已定义/内置）：1"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝at <transform> 引用了一个全库未定义的 transform 名",
    base_rc=None, mut_rc_delta=1, base_allow_fail=True,))
