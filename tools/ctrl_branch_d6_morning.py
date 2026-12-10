#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_d6_morning.py —— `tools/check_branch_d6_morning.py` 的**沙箱阳性对照**（判据 35dh④／35ek）

⭐ 立项理由：本门禁建于「每条判据都要阳性对照」规则之前；旧 note 里的
   「已做阳性对照」结论已无脚本可重跑 ⇒ 归零。本对照**可重跑**。

⛔ 不写真实游戏文件：经 `tools/ctrl_branch_common.py` 复制到 `_st_ctrl/` 沙箱，**只改副本**。

注入 2 处（覆盖 4 类断言）：
   ① 文件尾追加一个假 label：含「第 3 种」（计数）、「我想起了…」（Q-I 禁词）
      与 `jump d9_ctrl_nonexistent`（断链）
   ② 追加一行**缺右引号**的旁白 ⇒ **引号成对**
预期命中（按 **FAIL 标题文本**判定，判据 35es②）：「C3 无计数」、「Q-I」、「零断链」、「引号成对」

用法：python tools/ctrl_branch_d6_morning.py    （退出码：0＝对照成立／1＝抽不到）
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
GATE = "check_branch_d6_morning.py"
FILES = ['d6_branch_morning.rpy', 'd6_kagamigi.rpy']
INJ = [{'file': 'd6_branch_morning.rpy', 'append': 'label d9_ctrl_probe:\n    "（这是第 3 种。）"\n    "（我想起了那件事。）"\n    jump d9_ctrl_nonexistent\n'}, {'file': 'd6_branch_morning.rpy', 'append': 'label d9_ctrl_probe_q:\n    "（这一句故意缺了右引号。\n'}]
EXPECT = ['C3 无计数', 'Q-I', '零断链', '引号成对']

if __name__ == "__main__":
    sys.exit(run_control(GATE, FILES, INJ, EXPECT))
