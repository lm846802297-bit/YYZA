#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_n3_unwritten.py —— `tools/check_branch_n3_unwritten.py` 的**沙箱式阳性对照**（判据 35dh④／35eh）

⭐ 2026-10-15 由「改真文件＋try/finally 复原」旧式改造为沙箱式（与 35je 同批整治）：
   旧式在真机写入/还写窗口内，并行会话若编辑同一文件（如 `n3_vote.rpy`）
   会被**静默覆盖**（数据丢失），且进程被硬杀会留 `.bak_ctrl_*` 残留。
   现镜像到 **OS 临时目录**沙箱（判据 35je），⛔ 不碰真实工程文件。

⚠️ 两点与分支族其它对照不同：
  ① 本门禁 `glob` 整个 `YYZA/game/**/*.rpy`（交叉核对面＝全库）⇒ 沙箱必须镜像
     **全部 .rpy**（⛔ 少镜像一个文件就可能造成假红，同 `ctrl_branches_reread` 的理由）；
  ② 输入跨 `script/`＋`systems/`＋`data/`＋`screens/` 多个子目录 ⇒ 走**通用驱动器**
     `ctrl_gate_common.run_control`（它自动建父目录；`ctrl_branch_common` 只建
     `YYZA/game/script/` 一层，2026-10-15 实测 copy2 FileNotFoundError）。

三注入（只改沙箱副本，逐条证明断言真能命中）：
  ① 回填判据 35cs 的原逐字同句 ⇒「④35cs 改写锁」FAIL
  ② 注入结论句「（凶手是他。）」⇒「④⛔ 不给结论（C6 丙型不裁定）」FAIL
  ③ 删掉 `$ renpy.full_restart()` ⇒「④结局三件套」FAIL
    （⛔ 不能换成注释行：门禁查 `"renpy.full_restart()" in _epi` 是**原文子串**，
      注释里含该串仍算命中 ⇒ 必须真删；锚点不带行尾 ⇒ CRLF/LF 均免疫，判据 35fm）

预期命中（按 **FAIL 标题文本**判定，判据 35es②）见 EXPECT。

用法：python tools/ctrl_branch_n3_unwritten.py    （退出码：0＝对照成立／1＝抽不到）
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
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = "check_branch_n3_unwritten.py"
BR = "YYZA/game/script/n3_branch_unwritten.rpy"

NEW_LINE = '    "（他没有追问我少的那一条。礼拜堂里，谁都没有再开口。）"'
DUP_LINE = '    "（木更津不需要我作答。礼拜堂里，只有沉默。）"'
CONCL = '    "（凶手是他。）"'
FR = "    $ renpy.full_restart()"
CS_COMMENT = '    # 🔴 2026-10-11 修（判据 35cs · 35ei）'


def _all_rpy():
    """门禁 glob 整个 YYZA/game ⇒ 现场枚举全部 .rpy（同 ctrl_branches_reread 的理由）。"""
    out = []
    base = os.path.join(ROOT, "YYZA", "game")
    for root, sub, fs in os.walk(base):
        sub[:] = [x for x in sub if x not in (".git", "__pycache__")]
        for f in fs:
            if f.endswith(".rpy"):
                out.append(os.path.relpath(os.path.join(root, f), ROOT)
                           .replace("\\", "/"))
    return sorted(out)


FILES = _all_rpy()

INJECTIONS = [
    # ② 结论句：插在被改写行之后
    {"rel": BR, "old": NEW_LINE, "new": NEW_LINE + "\n" + CONCL},
    # ① 回填 35cs 原逐字同句（插在修注释之前）
    {"rel": BR, "old": CS_COMMENT, "new": DUP_LINE + "\n" + CS_COMMENT},
    # ③ 删 full_restart（替换为空行；锚点不带行尾 ⇒ EOL 无关）
    {"rel": BR, "old": FR, "new": ""},
]

EXPECT = [
    "FAIL ④结局三件套：`$ renpy.full_restart()`（⛔ 不停在半路）",
    "FAIL ④⛔ 不给结论（C6 丙型不裁定）",
    "FAIL ④35cs 改写锁：原逐字同句**已不在**分支文件",
]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                         expect=EXPECT,
                         # 门禁 ⑤「闭环判据已固化为专属门禁并登记」断言
                         # os.path.exists(沙箱tools/check_ending_variant_marks.py)
                         # ⇒ 伴随门禁必须一并镜像（只查存在、不运行）
                         extra_tools=["check_ending_variant_marks.py"],
                         note="三注入：35cs 回填＋结论句＋删 full_restart（全库镜像）"))
