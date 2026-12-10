#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_observation_actions.py —— 门禁 `tools/check_observation_actions.py` 的**沙箱式阳性对照**（判据 35ek／35fg①）

做法：
    驱动器把门禁 ＋ 它读的 **8 个 `YYZA/game/script/*.rpy`**（≈0.99 MB，131 条 act_record 全在这 8 个文件里）
    复制到 `_st_ctrl/check_observation_actions/`，只改沙箱副本，跑门禁，断言：
      ⓪ 基线 rc=0（131 条全 PASS）
      ① 在 `d1_arrival.rpy` 的**玩家面 text** 里插入机制词 `flag`
         ⇒ 第 4 项「④C4 无机制词」应 FAIL，且必须打印出该违规行原文
    跑完自动删除沙箱（⛔ 全程未触碰真实仓库文件）。

⚠️ 为什么选 `flag` 而不是改 id／删文件：
    · ④C4 的正则＝`(flag|层名|机制词|解锁)` 扫**全文所有 `text="…"`**，
      而 ②「所有记录都有 text」/①「总数 ≥131」/⑤「id 唯一」**都不受影响**
      ⇒ 只翻 ④C4 一项，是**单变量**对照。
    · 门禁源码 L11 `G = os.path.join(os.getcwd(), "YYZA", "game")` ⇒ 按 cwd 解析，
      驱动器以 `cwd=<沙箱>` 跑 ⇒ ✅ 自动指向沙箱镜像（无需 patch_gate）。

用法：python tools/ctrl_observation_actions.py    （退出码 0＝对照成立／1＝抓不到）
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
GATE = "check_observation_actions.py"

# 门禁 FILES 常量的 8 个输入（原样镜像，⛔ 不含图片／音频）
FILES = [r"YYZA/game/script/d1_arrival.rpy",
         r"YYZA/game/script/d1b_ch3.rpy",
         r"YYZA/game/script/d2_encounter.rpy",
         r"YYZA/game/script/d3_amine.rpy",
         r"YYZA/game/script/d4_sizuma.rpy",
         r"YYZA/game/script/d8_l4_reveal.rpy",
         r"YYZA/game/script/epilogue.rpy",
         r"YYZA/game/script/manor.rpy"]

# d1_arrival.rpy L180 的玩家面文案（该行在全文唯一）
ANCHOR = 'text="（我也朝辻村挥了挥手：好久不见啊，警部。）"'

INJECTIONS = [{"rel": r"YYZA/game/script/d1_arrival.rpy",
               "old": ANCHOR,
               "new": 'text="（flag我也朝辻村挥了挥手：好久不见啊，警部。）"'}]

# ⚠️ 2026-10-12 m06545 实测订正：门禁的 FAIL 明细是
#    `FAIL ④C4 无机制词 | ['（flag我也朝辻村挥了挥手：好久不见啊，警部。）']`
#    —— **只回显违规文本、不含 `[文件:行号]`**（行号是另一个维度的输出）
#    ⇒ 期望值改为实测真实串（⛔ 不删断言，仅对齐实现）。
EXPECT = ["FAIL ④C4 无机制词",
          "flag我也朝辻村挥了挥手"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         base_rc=0, mut_rc=1,
                         note="玩家面 text 插入机制词 flag"))
