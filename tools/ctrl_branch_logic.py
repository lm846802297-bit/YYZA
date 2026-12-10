#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_logic.py —— 阳性对照：`tools/check_branch_logic.py`

【被验门禁】`tools/check_branch_logic.py`（BL-1 死锁／BL-2 闸门多源一致性／BL-3 消费点）：
    · BL-1（硬错，rc=1）：vote 分支与其 check_layer_lock 门需求不可能同时满足；
    · BL-2（硬错，rc=1）：**层门表在多源之间不一致**——4 个权威源：
          ① 代码 `YYZA/game/data/clue_combinations.rpy` 的 LAYER_CONFIRMATION_GROUPS
          ② `脚本/真相圣经/真相圣经_形式化规范.md` §7.2 表 `| L1 | {R01, R02} |`
          ③ `tools/verify_formal_spec.py` 的 spec_gates 期望
          ④ `脚本/真相圣经/truth_bible_ontology.json`
          打印 `  🔴 L%d 不一致` ＋ 各源取值；
    · BL-3（软提示，rc=2）：vote 返回值在 script/ 下无消费点。

【沙箱基线（最小输入集）】只镜像 ① 与 ② 两个源 ——
    ⭐ 多源**两两一致**是「4 源全一致」的子集 ⇒ 只留 2 源时基线必然仍无 BL-2 问题；
       同时⛔ 不镜像 `systems/state_machine.rpy` 与 `script/` ⇒ votes/labels 为空
       ⇒ BL-1／BL-3 天然为空，基线 rc=0（⛔ 不靠白名单，靠输入面收窄）。
    · `YYZA/game/data/clue_combinations.rpy`（源 ①）
    · `脚本/真相圣经/真相圣经_形式化规范.md`（源 ②）

【注入（只改沙箱副本）】给代码侧 L2 的闸门多加一个虚构 flag：
        `2: ["R05", "R26"],`  →  `2: ["R05", "R26", "R99"],`
    ⇒ 源 ① 说 L2={R05,R26,R99}，源 ② 仍说 {R05,R26} ⇒ 命中 BL-2 的 FAIL 行：
        `  🔴 L2 不一致` ＋ `🔴 存在硬错（BL-1/BL-2）⇒ 退出码 1`。
    ⭐ 直接对应被禁形态「层门表被单方面改动而未同步下游」。

【为什么沙箱式】驱动器 `tools/ctrl_gate_common.py` 把门禁 ＋ 本表输入镜像到
    `_st_ctrl/check_branch_logic/`，**只在副本里注入**，跑完整目录删除。

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败。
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
GATE = "check_branch_logic.py"
CODE = "YYZA/game/data/clue_combinations.rpy"
SPEC = "脚本/真相圣经/真相圣经_形式化规范.md"

FILES = [CODE, SPEC]

INJECTIONS = [{
    "rel": CODE,
    "old": '2: ["R05", "R26"],',
    "new": '2: ["R05", "R26", "R99"],',
}]

EXPECT = ["🔴 L2 不一致", "存在硬错（BL-1/BL-2）"]

if __name__ == "__main__":
    sys.exit(run_control(
        gate=GATE,
        files=FILES,
        injections=INJECTIONS,
        expect=EXPECT,
        note="闸门多源一致性：代码侧私自给 L2 加虚构 flag R99（文档未同步）",
    ))
