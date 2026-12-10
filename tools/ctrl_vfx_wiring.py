#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_vfx_wiring.py —— `tools/check_vfx_wiring.py` 的沙箱式阳性对照（判据 35fg）

⭐ 来历（2026-10-15）：`check_vfx_wiring.py` 登记为常跑门禁后须补对照，令元门禁
   `check_gate_controls.py` 的「全表覆盖」无缺口。

对照设计（只改沙箱副本，⛔ 不碰真实工程）：
   镜像 `YYZA/game/script/d4_sizuma.rpy`（该文件仅 L946 一处合法开棺雪续氛围段）⇒
   基线 rc=0（REAL=0 / DEAD-WRAP=0 / OK-CONT=1）；再在沙箱副本尾追加两类违规：
     · DEAD-WRAP：`$ vfx_snow_on(15)` 后紧跟 `movie_cutscene` 又跟同 tag off、其间无交互窗
     · REAL：`$ vfx_rain_on(15)` 后首个可执行语句是 `scene bg_xxx`（粒子从未渲染帧）

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败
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
GATE = "check_vfx_wiring.py"
TARGET = "YYZA/game/script/d4_sizuma.rpy"

# 沙箱副本尾部追加：一段干净交互后，先放视频包裹死对，再放清层死挂
INJECT = (
    "\n"
    "kagetsu \"（对照段落。）\"\n"
    "pause 0.5\n"
    "$ vfx_snow_on(15)\n"
    "$ renpy.movie_cutscene(\"ctrl_dead.mp4\")\n"
    "$ vfx_snow_off()\n"
    "kagetsu \"（对照段落二。）\"\n"
    "$ vfx_rain_on(15)\n"
    "scene bg_control_room\n"
)

sys.exit(run_control(
    gate=GATE,
    files=[TARGET],
    injections=[{"rel": TARGET, "append": INJECT}],
    expect=[
        "DEAD-WRAP",   # 视频包裹死对必须被抓出
        "REAL",        # 清层死挂必须被抓出
        "SUMMARY: REAL=1 DEAD-WRAP=1",   # 两类各恰好一条，注入后门禁转红（rc=1）
    ],
    note="镜像 d4_sizuma.rpy；追加视频包裹死对＋清层死挂 ⇒ REAL 与 DEAD-WRAP 各一亮",
))
