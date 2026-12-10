#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_transition_audio_image.py —— `tools/check_transition_audio_image.py` 的沙箱式阳性对照（判据 35fg）

⭐ 来历（2026-10-12 豆包腔复核轮收尾）：`check_transition_audio_image.py` 是**并行会话新登记**的门禁
   （维度① `with` 转场引用有效性／② `play sound` 音频在盘／③ `image` tag 冲突），登记后元门禁
   `check_gate_controls.py` 立即报「有门禁无对照（gate 65 ｜ 已覆盖 64）」⇒ 本对照由 Lead 补做。

对照设计（只改沙箱副本，⛔ 不碰真实工程）：
   镜像 `YYZA/game/screens/notebook_link_editor.rpy`（该文件**无** `with <name>`／`play sound`／`image` 语句
   ⇒ 沙箱基线天然 rc=0）⇒ 再在副本尾追加四行：
     · 维度①：`with ctrl_missing_transition`（未定义自定义转场）
     · 维度②：`play sound "ctrl_missing_audio.ogg"`（沙箱 `game/` 下不存在该音频）
     · 维度③：两行 `image ctrl_dup_tag = <不同路径>.png`（同 tag 不同 basename ⇒ 冲突）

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
GATE = "check_transition_audio_image.py"
TARGET = "YYZA/game/screens/notebook_link_editor.rpy"

INJECT = (
    # ⚠️ 必须写成 `with <name>:`——门禁的 `WITH_RE = ^\s*with\s+(\w+)\s*[(:]` 要求名字后跟 `(` 或 `:`；
    #    只写 `with <name>` 不触发（首版踩过，对照当场报「未命中」）
    "    with ctrl_missing_transition:\n"
    '    play sound "ctrl_missing_audio.ogg"\n'
    'image ctrl_dup_tag = "ctrl_a.png"\n'
    'image ctrl_dup_tag = "ctrl_b.png"\n'
)

sys.exit(run_control(
    gate=GATE,
    files=[TARGET],
    injections=[{"rel": TARGET, "append": INJECT}],
    expect=[
        'with "ctrl_missing_transition" 未找到对应定义',   # 维度①
        'play sound "ctrl_missing_audio.ogg" 文件不存在',  # 维度②
        'image tag "ctrl_dup_tag" 被多个不同路径声明覆盖',  # 维度③
    ],
    note="镜像一个无 with/play sound/image 的 screens 文件；一注入点亮三维度",

    base_rc=None, mut_rc_delta=1, base_allow_fail=True,))
