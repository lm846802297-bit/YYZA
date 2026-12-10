#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_d1_arrive.py —— `tools/check_branch_d1_arrive.py` 的**沙箱式阳性对照**（判据 35dh④）

⭐ 2026-10-15 由「改真文件＋try/finally 复原」旧式改造为沙箱式（与 35je 同批整治）：
   旧式在真机写入/还写窗口内，并行会话若编辑同一文件（如 `d1_arrival.rpy`）
   会被**静默覆盖**（数据丢失），且进程被硬杀会留 `.bak_ctrl_*` 残留。
   现经 `tools/ctrl_branch_common.py` 镜像到 **OS 临时目录**沙箱（判据 35je），
   ⛔ 不碰真实工程文件。

注入（只改沙箱副本）：在分支文件里同时插两行——
  ① 「（门口没看到警车。我们大概没来晚。）」⇒ 否定既有七条
  ② 「（我留意到那尊雕像的铁靴不见了。）」⇒ 碰未解之物（H17·C13）
预期命中（按 **FAIL 标题文本**判定，判据 35es②）：
  「④⛔ 不否定既有七条」「④C13 ⛔ 不碰未解之物（此刻玩家到 L0）」

用法：python tools/ctrl_branch_d1_arrive.py    （退出码：0＝对照成立／1＝抽不到）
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
GATE = "check_branch_d1_arrive.py"
FILES = ['d1_branch_arrive.rpy', 'd1_arrival.rpy']
INJ = [{'file': 'd1_branch_arrive.rpy',
        'old': '    "（从车到门廊，是一段不长的路。）"',
        'new': ('    "（门口没看到警车。我们大概没来晚。）"\n'
                '    "（我留意到那尊雕像的铁靴不见了。）"\n'
                '    "（从车到门廊，是一段不长的路。）"')}]
EXPECT = ['④⛔ 不否定既有七条', '④C13 ⛔ 不碰未解之物（此刻玩家到 L0）']

if __name__ == "__main__":
    sys.exit(run_control(GATE, FILES, INJ, EXPECT))
