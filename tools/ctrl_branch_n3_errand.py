#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_n3_errand.py —— `tools/check_branch_n3_errand.py` 的**沙箱阳性对照**（判据 35dh④／35ek）

⭐ 2026-10-12（主人 m06246 甲案）**改写为沙箱式**：
   旧版对**真实** `n3_branch_errand.rpy` 注入 ＋ try/finally 复原；锚点用的是
   「（这间礼拜堂今晚装了很多东西。）」——该句已在 m04940 改为「这会儿摆了」，
   ⇒ 锚点失配 ⇒ 对照**静默失效**（元门禁 `check_gate_controls.py` 抓到 rc=1）。
   现改走 `tools/ctrl_branch_common.py`：只改 `_st_ctrl/<门禁名>/` 沙箱副本，
   ⛔ 不触碰真实游戏文件，且锚点失配会**显式报错**而不是静默通过。

注入 1 处（覆盖 2 条断言）：
   在「（这间礼拜堂这会儿摆了很多东西。）」前插一句
   「（但是，我没有回头。我记得每一张脸。）」
   ⇒ 同时含 L5 钥匙句「我没有回头」（⇒ ④）＋ Q-I 禁词「我记得」（⇒ ⑥）

用法：python tools/ctrl_branch_n3_errand.py     （退出码：0＝对照成立／1＝抽不到）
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
GATE = "check_branch_n3_errand.py"
FILES = ["n3_branch_errand.rpy", "n3_vote.rpy"]
OLD = '    "（这间礼拜堂这会儿摆了很多东西。）"'
INJ = [{"file": "n3_branch_errand.rpy", "old": OLD,
        "new": '    "（但是，我没有回头。我记得每一张脸。）"\n' + OLD}]
EXPECT = ["④⛔ 分支内不碰 L5 钥匙", "⑥Q-I 独白零禁词"]

if __name__ == "__main__":
    sys.exit(run_control(GATE, FILES, INJ, EXPECT))
