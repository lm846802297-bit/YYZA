#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_d3_deadlock.py —— `tools/check_branch_d3_deadlock.py` 的**沙箱式阳性对照**（判据 35dh④）

⭐ 2026-10-15 由「改真文件＋try/finally 复原」旧式改造为沙箱式（与 35je 同批整治）：
   旧式在真机写入/还写窗口内，并行会话若编辑同一文件（如 `d3_amine.rpy`）
   会被**静默覆盖**（数据丢失），且进程被硬杀会留 `.bak_ctrl_*` 残留。
   现经 `tools/ctrl_branch_common.py` 镜像到 **OS 临时目录**沙箱（判据 35je），
   ⛔ 不碰真实工程文件。

注入（只改沙箱副本）：插一句**抢 R20 内容**的旁白
  「（夕颜一直和我在一起，她是唯一有不在场证明的人。）」
预期命中（按 **FAIL 标题文本**判定，判据 35es②）：
  「④⛔ 不抢 R20 内容（夕颜不在场证明）」

用法：python tools/ctrl_branch_d3_deadlock.py    （退出码：0＝对照成立／1＝抽不到）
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
GATE = "check_branch_d3_deadlock.py"
FILES = ['d3_branch_deadlock.rpy', 'd3_amine.rpy']
INJ = [{'file': 'd3_branch_deadlock.rpy',
        'old': '    "（我没有走开。）"',
        'new': ('    "（夕颜一直和我在一起，她是唯一有不在场证明的人。）"\n'
                '    "（我没有走开。）"')}]
EXPECT = ['④⛔ 不抢 R20 内容（夕颜不在场证明）']

if __name__ == "__main__":
    sys.exit(run_control(GATE, FILES, INJ, EXPECT))
