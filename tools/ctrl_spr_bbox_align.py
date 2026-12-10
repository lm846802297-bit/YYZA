#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_spr_bbox_align.py —— `tools/check_spr_bbox_align.py` 的**沙箱阳性对照**（判据 35dh④／35pe／35lh）

⭐ 立项理由：C 方案（包围盒对齐）验算器 2026-10-23 建成时**未登记 checkers.json**
   （⇒ 一键回归不跑它，`check_lessons_compliance` 的 35cc 长期亮 REVIEW）。按 35pe
   「升 gate 前先跑元门禁：约定 check_x.py → ctrl_x.py」，本对照是先决条件；
   同时按 35pd 给门禁补了退出码语义（原版无 sys.exit ⇒ 恒 rc=0＝假绿）。

⛔ 不写真实工程文件：经 `tools/ctrl_gate_common.py` 复制到 OS 临时目录沙箱，**只改副本**。
   门禁硬编码的仓库绝对路径由驱动器 `_patch_gate` 自动改写指向沙箱（35jf fail-closed 兜底）。

🔴 为什么注入「bbox 宽度爆表」而不是改系列目标高：
   本器的 ① 同系列一致性在 C 方案下是**结构恒真**——`fit()` 里 nh = round(chh × tg/chh)
   ＝ tg（系列目标高），同系列成员共享同一 tg ⇒ 极差恒 0（真机实测全部 0.0px 即此）。
   真正有牙的是 **② 屏内溢出**（nw = round(cw × z) 随 bbox 宽变化，可超 1920）与
   ③ 回落画布逻辑。⇒ 注入必须打在 ② 上才有鉴别力；打 ① 会得到「恒不红」的空转对照。

注入 1 处（沙箱内）：
    `images_spr_png.rpy` 的 `_SPR_BBOX["spr_marie_01_ne"] = (0, 57, 816, 1400)`
    ⇒ 右边界 816 → 3000（crop 宽 816→3000）
    ⇒ 复现 spr_fit_alpha：z = 1018/1343 ≈ 0.7579，nw = round(3000×z) ≈ 2274 > 1920
    ⇒ 命中 ② 屏内溢出，OVERALL: CHECK，rc 0 → 1。

预期命中（按**输出文本子串**判定，判据 35es②）：
    "[X] spr_marie_01_ne"   # ② 溢出清单出现该图（形如 "   [X] spr_marie_01_ne   2274x1018"）

用法：python tools/ctrl_spr_bbox_align.py    （退出码：0＝对照成立／1＝抓不到）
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

GATE = "check_spr_bbox_align.py"
# 🔴 2026-10-25 判据 35ua：三表已从 `images_spr_png.rpy` 拆到 `images_spr_bbox.rpy`
#    （判据 35sg）⇒ ①沙箱镜像必须两份都带，否则门禁读三表会 FileNotFoundError
#    ②注入点也在 bbox 文件里（旧版写 png 文件＝锚点永不命中、对照恒假红）。
FILES = ["YYZA/game/images_spr_png.rpy", "YYZA/game/images_spr_bbox.rpy"]
INJECTIONS = [{
    "rel": "YYZA/game/images_spr_bbox.rpy",
    "old": '    _SPR_BBOX["spr_marie_01_ne"] = (0, 57, 816, 1400)',
    "new": '    _SPR_BBOX["spr_marie_01_ne"] = (0, 57, 3000, 1400)',
}]
EXPECT = ["[X] spr_marie_01_ne"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝C 方案 crop 后渲染宽超出 1920（溢出屏幕）",
                         base_rc=0, mut_rc=1))
