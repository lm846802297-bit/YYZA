#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_image_defined.py —— `tools/check_image_defined.py` 的**沙箱阳性对照**（判据 35dh④／35ek）

⭐ 立项理由：本门禁 2026-10-13 新增（判据 35fm 族），按「每条门禁都要阳性对照」规则
   必须配一个**可重跑**的对照，否则 `check_gate_controls.py` 的 ②/③ 会长期红灯。

⛔ 不写真实工程文件：经 `tools/ctrl_gate_common.py` 复制到 `_st_ctrl/` 沙箱，**只改副本**。

🔴 为什么挑 `data/statement_flips.rpy` 当宿主（而不是 d8_l4_reveal.rpy）：
    本门禁的「已定义 image」里有 `YYZA/game/images/` 下的**自动图**（实测 3,243 个文件 ≈ 300 MB），
    而沙箱按 `ctrl_gate_common` 的约定**只镜像文本输入**（此处 1 个 .rpy）⇒ 沙箱里
    `images/` 目录不存在 ⇒ 若宿主是剧本文件（含大量 show/scene），基线会自带几十条
    强候选（真实仓库跑是 0 强候选，干净），对照随之**恒定假红**。
    ⇒ 挑一个**本身零 show/scene** 的数据 .rpy 当宿主：沙箱基线 rc=0（零候选），
      注入 1 条 `scene zzz_undefined_image` ⇒ rc=1，判据干净且与仓库是否带图**解耦**。

注入 1 处（沙箱内）：
    往 `YYZA/game/data/statement_flips.rpy` 追加 `scene zzz_undefined_image`
    ⇒ base 完全未定义 ⇒ 期望出现在 triage 清单里且 rc=1。

预期命中（按 **输出文本子串**判定，判据 35es②）：
    "zzz_undefined_image"   # 候选名出现在清单里

用法：python tools/ctrl_image_defined.py    （退出码：0＝对照成立／1＝抓不到）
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
GATE = "check_image_defined.py"
FILES = ["YYZA/game/data/statement_flips.rpy"]
INJECTIONS = [{
    "rel": "YYZA/game/data/statement_flips.rpy",
    "append": (
        "label zzz_ctrl_probe_image:\n"
        "    scene zzz_undefined_image\n"
        "    return\n"
    ),
}]
EXPECT = ["zzz_undefined_image"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝scene 引用了一个全库未定义的 image tag",
    base_rc=None, mut_rc_delta=1, base_allow_fail=True,))
