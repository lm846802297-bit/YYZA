#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_p18p19_endings.py —— 门禁 `tools/check_p18p19_endings.py` 的**沙箱式阳性对照**（判据 35ek／35fg①）

做法：
    驱动器把门禁 ＋ 它读的 **8 个输入**（4 个 .rpy ＋ 4 张 p18 CG，≈3.18 MB）复制到
    `_st_ctrl/check_p18p19_endings/`，只改沙箱副本，跑门禁，断言：
      ⓪ 基线 rc=0（21 项全 PASS）
      ① 从沙箱副本 `script/epilogue.rpy` 删掉**第 4 条** `unlock_cg("cg_p18_spectator_alt3")`
         ⇒ 第 ④ 项「p18 解锁 4 张（定稿＋3 候选）」实测 n=3 ⇒ FAIL，rc=1，
            且必须打印出该违规行
    跑完自动删除沙箱（⛔ 全程未触碰真实仓库文件；⛔ 未镜像 1.33 GB 的整个 YYZA）。

⚠️ 为什么锚点取 `cg_p18_spectator_alt3` 那一整行：
    · ④ 项判据＝`len(re.findall(r'unlock_cg\\("cg_p18_spectator', seg18)) == 4`，
      且门禁把实测条数打进详情（`… | n=%d`）⇒ 删 1 条即 n=3，是**可取证**的单变量差异。
    · 该行（`epilogue.rpy:2114`）在全文**唯一**（驱动器要求定点替换命中恰 1 次）。
    · 同文件另有 ⑥「p18 CG 已声明」「④p18 CG 文件在盘」等项，**均不受删 1 条 unlock 影响**
      ⇒ 只有 ④ 翻红。

⚠️ 为什么只镜像这 8 个输入：
    门禁只读 `script/epilogue.rpy`／`images_bg.rpy`／`images_cg.rpy`／`script/d7_church.rpy`
    ＋ `images/cg/cg_p18_spectator.jpg`（`os.path.exists` 断言）⇒ 其余素材与本门禁无关。

用法：python tools/ctrl_p18p19_endings.py    （退出码 0＝对照成立／1＝抓不到）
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
GATE = "check_p18p19_endings.py"

FILES = [r"YYZA/game/script/epilogue.rpy",
         "YYZA/game/images_bg.rpy",
         "YYZA/game/images_cg.rpy",
         r"YYZA/game/script/d7_church.rpy",
         r"YYZA/game/images/cg/cg_p18_spectator.jpg"]

# 🔴 2026-10-12 m06545 实测订正：旧锚点结尾带了 `\n` —— `epilogue.rpy` 是 **CRLF**
#    （驱动器 `_rd(newline="")` 保留 `\r\n`）⇒ 命中 0 次、对照直接中止。
#    ⇒ 改为**不含换行**的行内锚点，并把该行替换成注释（保持行数、只删解锁语义）。
INJECTIONS = [{"rel": r"YYZA/game/script/epilogue.rpy",
               "old": '    $ unlock_cg("cg_p18_spectator_alt3")',
               "new": '    # ⛔ 阳性对照注入：本行解锁已移除（仅沙箱副本）'}]

EXPECT = ["FAIL ④p18 解锁 4 张（定稿＋3 候选）",
          "n=3"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         base_rc=0, mut_rc=1,
                         note="删 1 条 unlock_cg ⇒ 解锁数 4→3"))
