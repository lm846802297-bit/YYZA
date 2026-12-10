#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：check_style_prose.py（新增文案 Q-I 禁词扫描）

注入：把 `YYZA/game/script/d1_arrival.rpy` 里那条**已被白名单命中**的香月独白
      （前 7 行含 `# [行动后果扩展 · …]`＋`# [调查风格两轴 · …]`＋`$ style_note(…)`）
      改写成含禁词「我想起」的版本。
期望：扫描器必须报出该行 —— 类别「反思」＋文件名:行号＋禁词原文。

⛔ 本文件只在 `_st_ctrl/` 沙箱里操作副本，不触碰真实仓库文件。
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
GATE = "check_style_prose.py"

TARGET = "YYZA/game/script/d1_arrival.rpy"

FILES = [
    TARGET,
    "YYZA/game/script/d1b_ch3.rpy",
    "YYZA/game/script/d2_encounter.rpy",
    "YYZA/game/script/d3_amine.rpy",
    "YYZA/game/script/d4_sizuma.rpy",
    "YYZA/game/script/d5_makkato.rpy",
    "YYZA/game/script/d6_kagamigi.rpy",
    "YYZA/game/script/d7_church.rpy",
    "YYZA/game/script/d8_l4_reveal.rpy",
    "YYZA/game/script/epilogue.rpy",
    "YYZA/game/script/manor.rpy",
]

# 真实仓库 d1_arrival.rpy L207（唯一）——干净基线，必须零违规
OLD = "（别看他一副邻家大叔的样子，真到了案子上，那目光能把人剥开一层。）"
# 只改一个词：无禁词 → 命中「反思」类禁词「我想起」
NEW = "（我想起他一副邻家大叔的样子，真到了案子上，那目光能把人剥开一层。）"

INJECTIONS = [{"rel": TARGET, "old": OLD, "new": NEW}]

EXPECT = [
    "[反思] script\\d1_arrival.rpy:",        # 类别 + 文件（⛔ 2026-10-15 改：原期望写死「:207」违反
                                          #   判据 35es②「expect 按标题文本、⛔ 不按行号」——d1_arrival
                                          #   行数一变（如本次演出修正 +13 行）独白已漂到 :208，对照即
                                          #   误报「不成立」。⛔ run_control 用 `e in out` **字面**匹配
                                          #   （ctrl_gate_common.py:391）故此处不可写正则；去行号后仍严格
                                          #   要求「类别+文件+禁词+计数」四项齐现，判据强度不减）
    "禁词「我想起」",                        # 命中的禁词原文
    "违规 1 处",                             # 违规计数
]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                         expect=EXPECT, base_rc=0, mut_rc=1,
                         note="注入 Q-I 禁词「我想起」到已入白名单的新增块独白"))
