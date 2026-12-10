#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_downstream.py —— **沙箱式阳性对照**：tools/check_branch_downstream.py

【被验门禁】`tools/check_branch_downstream.py`（判据 35dc/35do 族）：
    · ② 每个从 `*_branch_*.rpy` 的 `default …(path|choice|branch)…=` 收集到的分支变量，
         须在**分支所在文件之外**被读取 ≥1 次（否则＝「选完就忘」）；
         例外＝门禁 EXEMPT 表里显式登记的**代价型**分支。
    · ③ 回响文案自检（C3 数字／C4 机制词／35dk 假线索／Q-I 禁词／剧透）。
    · ④ 原作文风断言：`# [回响BEG]…# [回响END]` 块内的 NPC 长台词（≥15 字）须带语气词，
         并有一条**自证断言**「扫到台词数 > 0」（0 ＝断言是摆设 ⇒ FAIL）。

【沙箱基线（最小输入集，⛔ 不复制整个 YYZA）】
    · `YYZA/game/script/d7_branch_cost.rpy`
        —— 分支文件，`default d7_cost_path` 已在门禁 EXEMPT 表登记
           （代价型：选「skip」即走独立结局 full_restart，无下游，合理）
        ⇒ ② 对它是「已登记豁免」PASS，因此基线**不依赖**任何镜像的读取方文件，
          最小化镜像面。
    · `YYZA/game/script/d5_makkato.rpy`
        —— 提供 1 个 `[分支回响…]` 块（供 ③ 扫描）＋ 1 个 `# [回响BEG]…# [回响END]`
           块（15 条 NPC 台词、0 条违风骨）⇒ 满足 ④ 的自证条款「扫到台词数 > 0」。

【注入（只改沙箱副本）】向 `d7_branch_cost.rpy` 尾追加一行
        `default ctrl_probe_path = None`
    ⇒ VARS 里多出一个分支变量，而沙箱全库**没有任何读取点** ⇒ 命中门禁 ② 的 FAIL 行：

        FAIL ②ctrl_probe_path 有下游读取（≥1） | n=0

    ⭐ 注入直接对应「选了就没有回响」这一被禁形态（判据 35dc 的延伸）。

【为什么沙箱式】驱动器 `tools/ctrl_gate_common.py` 把门禁脚本 ＋ 本表列出的输入
    镜像到 `_st_ctrl/check_branch_downstream/`，**只在副本里注入**，
    跑完（无论成败）整目录删除 ⇒ 真实工程文件零触碰，并发会话不会互相踩。

【本对照的元意义】它是元门禁 `tools/check_gate_controls.py` 白名单里
    「待补」的两条之一（另一条＝`tools/ctrl_branch_logic.py`）；
    补上后由主人撤该白名单条目。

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
GATE = "check_branch_downstream.py"

FILES = [
    "YYZA/game/script/d7_branch_cost.rpy",   # 分支文件（d7_cost_path 已登记豁免）
    "YYZA/game/script/d5_makkato.rpy",       # 回响块：供 ③ 扫描 ＋ ④ 自证（n>0）
]

INJECTIONS = [
    {
        "rel": "YYZA/game/script/d7_branch_cost.rpy",
        "append": "\ndefault ctrl_probe_path = None\n",
    },
]

EXPECT = ["②ctrl_probe_path 有下游读取（≥1）"]

if __name__ == "__main__":
    sys.exit(run_control(
        gate=GATE,
        files=FILES,
        injections=INJECTIONS,
        expect=EXPECT,
        note="分支下游回响：注入无下游读取的 default 分支变量（选完就忘）",
    ))
