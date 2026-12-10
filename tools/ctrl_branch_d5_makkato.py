#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_d5_makkato.py —— `tools/check_branch_d5_makkato.py` 的**沙箱阳性对照**（判据 35dh④／35ek）

⭐ 立项理由：本门禁建于「每条判据都要阳性对照」规则之前；旧 note 里的
   「已做阳性对照」结论已无脚本可重跑 ⇒ 归零。本对照**可重跑**。

⛔ 不写真实游戏文件：经 `tools/ctrl_branch_common.py` 复制到 `_st_ctrl/` 沙箱，**只改副本**。

注入 4 处（覆盖 7 类断言）：
   ① 文件尾追加一个假 label：含「第 3 种」（计数）、「我想起了…」（Q-I 禁词）
      与 `jump d9_ctrl_nonexistent`（断链）
   ② 定点复制首 label（`label X:` × 2）⇒ **label 无重复**
   ③ 把 `if check_week2_unlocked():` 改成 `if False:` ⇒ **门控消失**
      ⇒ 同时点亮「⑤二周目 meta 用 check_week2_unlocked」、「⑤meta 段可定位」、
      「⑤meta 段内有玩家面文案」（正则失配 ⇒ 段空 ⇒ 两条防静默断言同时报警）
   ④ 把段内一句换成「（主谋是他。）」⇒ **⑤meta 段内 ⛔ 不含真相词**
预期命中（按 **FAIL 标题文本**判定，判据 35es②）：「C3 无计数」、「Q-I」、「零断链」、
   「label 无重复」、「⑤meta 段可定位」、「⑤meta 段内有玩家面文案」、「⑤meta 段内 ⛔ 不含真相词」

⚠️ 2026-10-12 m10893（判据 35ga）：③④ 是为**新加的三条段内断言**补的阳性对照。
   ⛔ 没有它们，那三条断言就是「从未红过」＝恒绿（判据 35fw①）。

用法：python tools/ctrl_branch_d5_makkato.py    （退出码：0＝对照成立／1＝抽不到）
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
GATE = "check_branch_d5_makkato.py"
FILES = ['d5_branch_makkato.rpy', 'd5_makkato.rpy']
INJ = [{'file': 'd5_branch_makkato.rpy', 'append': 'label d9_ctrl_probe:\n    "（这是第 3 种。）"\n    "（我想起了那件事。）"\n    jump d9_ctrl_nonexistent\n'}, {'file': 'd5_branch_makkato.rpy', 'old': 'label d5_branch_point:', 'new': 'label d5_branch_point:\nlabel d5_branch_point:'}, {'file': 'd5_branch_makkato.rpy', 'old': '    if check_week2_unlocked():', 'new': '    if False:'}, {'file': 'd5_branch_makkato.rpy', 'old': '        "（我为什么会在这儿？）"', 'new': '        "（主谋是他。）"'}]
EXPECT = ['C3 无计数', 'Q-I', '零断链', 'label 无重复', '⑤meta 段可定位',
          '⑤meta 段内有玩家面文案', '⑤meta 段内 ⛔ 不含真相词']

if __name__ == "__main__":
    sys.exit(run_control(GATE, FILES, INJ, EXPECT))
