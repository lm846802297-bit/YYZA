#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_d0_prologue.py —— `tools/check_branch_d0_prologue.py` 的**沙箱式阳性对照**（判据 35dh④）

⭐ 2026-10-15 由「改真文件＋try/finally 复原」旧式改造为沙箱式（与 35je 同批整治）：
   旧式在真机写入/还写窗口内，并行会话若编辑同一文件会被**静默覆盖**（数据丢失），
   且进程被硬杀（含被 safe-delete 护栏打死）会留 `.bak_ctrl_*` 残留（历史上积了 316 个）。
   现经 `tools/ctrl_branch_common.py` 镜像到 **OS 临时目录**沙箱（判据 35je），
   ⛔ 不碰真实工程文件。

注入（只改沙箱副本）：在分支文件里同时插两行——
  ① 「（我看清了，署名是今镜伊都，约十二月二日。）」⇒ 提前看信的内容
  ② 「（他看过了，可又装作没看过。）」⇒ 否定既有断言
预期命中（按 **FAIL 标题文本**判定，判据 35es②）：
  「④⛔ 不提前看信的内容（H24 等）」「④⛔ 不否定既有四条断言」

用法：python tools/ctrl_branch_d0_prologue.py    （退出码：0＝对照成立／1＝抽不到）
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
GATE = "check_branch_d0_prologue.py"
FILES = ['d0_branch_prologue.rpy', 'd0_detective.rpy']
INJ = [{'file': 'd0_branch_prologue.rpy',
        'old': '    "（信在我手里。）"',
        'new': ('    "（我看清了，署名是今镜伊都，约十二月二日。）"\n'
                '    "（他看过了，可又装作没看过。）"\n'
                '    "（信在我手里。）"')}]
EXPECT = ['④⛔ 不提前看信的内容（H24 等）', '④⛔ 不否定既有四条断言']

if __name__ == "__main__":
    sys.exit(run_control(GATE, FILES, INJ, EXPECT))
