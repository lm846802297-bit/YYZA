#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_d4_snow.py —— `tools/check_branch_d4_snow.py` 的**沙箱阳性对照**（判据 35dh④／35ek）

⭐ 立项理由：本门禁建于「每条判据都要阳性对照」规则之前；旧 note 里的
   「已做阳性对照」结论已无脚本可重跑 ⇒ 归零。本对照**可重跑**。

⛔ 不写真实游戏文件：经 `tools/ctrl_branch_common.py` 复制到 `_st_ctrl/` 沙箱，**只改副本**。

注入 3 处（覆盖 5 类断言）：
   ① 文件尾追加一个假 label：含「第 3 种」（计数）、「我想起了…」（Q-I 禁词）
      与 `jump d9_ctrl_nonexistent`（断链）
   ② 定点复制首 label（`label X:` × 2）⇒ **label 无重复**
   ③ 注释掉 `register_rejoin_trace("d4_snow_newplace")` ⇒ **回主线足迹键集少一键**
      （2026-10-12 m06246：该断言已从聚合计数改为**键集断言**，故补此注入）
预期命中（按 **FAIL 标题文本**判定，判据 35es②）：「C3 无计数」、「Q-I」、「零断链」、
   「label 无重复」、「键集断言」

用法：python tools/ctrl_branch_d4_snow.py    （退出码：0＝对照成立／1＝抽不到）
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_branch_common import run_control

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_branch_d4_snow.py"
# 2026-10-13 补：nohu_ending_main.rpy（label nohu_main，d4_branch_snow:284 的合法 jump 目标）
#   必须随沙箱复制——检查器 ⑧零断链已改收全库 label，沙箱缺此文件会把合法 jump 判成断链 ⇒ 基线不干净。
FILES = ['d4_branch_snow.rpy', 'd4_sizuma.rpy', 'nohu_ending_main.rpy']
INJ = [{'file': 'd4_branch_snow.rpy', 'append': 'label d9_ctrl_probe:\n    "（这是第 3 种。）"\n    "（我想起了那件事。）"\n    jump d9_ctrl_nonexistent\n'}, {'file': 'd4_branch_snow.rpy', 'old': 'label d4_branch_point:', 'new': 'label d4_branch_point:\nlabel d4_branch_point:'}, {'file': 'd4_branch_snow.rpy', 'old': '    $ register_rejoin_trace("d4_snow_newplace")', 'new': '    # [ctrl] $ register_rejoin_trace("d4_snow_newplace")'}]
EXPECT = ['C3 无计数', 'Q-I', '零断链', 'label 无重复', '键集断言']

if __name__ == "__main__":
    sys.exit(run_control(GATE, FILES, INJ, EXPECT))
