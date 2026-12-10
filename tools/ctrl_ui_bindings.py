#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_ui_bindings.py —— `tools/check_ui_bindings.py` 的沙箱式阳性对照（判据 35fg）

⭐ 来历（2026-10-12 m06545）：`check_ui_bindings.py` 是**并行会话新登记**的门禁（判据 35ff 系列：
   ①`font=` 引用的字体文件须在 `game/` ②`{b}`/`{/b}` 配对 ③同屏 `key` 重复），
   本对照由 Lead 补做，令元门禁 `check_gate_controls.py` 的「全表覆盖」无缺口。

对照设计（只改沙箱副本，⛔ 不碰真实工程）：
   镜像 `YYZA/game/screens/notebook_link_editor.rpy`（该文件当前零问题）⇒
   基线 rc=0；再在沙箱副本尾追加一个 screen 块，一次命中三个维度：
     · 维度①：`font "ctrl_missing.ttf"`（`game/` 下不存在且不在内置字体白名单）
     · 维度②：`text "{b}未闭合"`（`{b}`×1 vs `{/b}`×0）
     · 维度③：同一**非分支**层级两个 `key "K_ESCAPE"`（判据 35fw 修好本维度后必须能红）

🔴 2026-10-12 修（判据 35fw）：旧版维度③**恒绿**（旧 `depth` 取首个非空行缩进 ⇒ 立刻 break）。
   本对照现补维度③ 注入 ⇒ 若该维度再退回恒绿，本对照会报「未命中」而失败（=元门禁能抓到）。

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
GATE = "check_ui_bindings.py"
TARGET = "YYZA/game/screens/notebook_link_editor.rpy"

# 沙箱副本尾部追加：一个自足 screen 块，三个维度各一亮
INJECT = (
    '\n'
    'screen ctrl_ui_bindings_probe():\n'
    '    vbox:\n'
    '        text "对照" font="ctrl_missing.ttf"\n'
    '        text "{b}未闭合"\n'
    '        key "K_ESCAPE" action NullAction()\n'
    '        key "K_ESCAPE" action NullAction()\n'
)

sys.exit(run_control(
    gate=GATE,
    files=[TARGET],
    injections=[{"rel": TARGET, "append": INJECT}],
    expect=[
        "未在 game/ 目录找到",   # 维度① 命中文本
        "不配对",               # 维度② 命中文本
        '重复绑定',             # 维度③ 命中文本（判据 35fw 修好后必须能红）
    ],
    note="镜像一个 screens 文件；注入「font 不存在」＋「{b} 未闭合」＋「同屏两个 K_ESCAPE」⇒ 维度①②③ 各一亮",

    base_rc=None, mut_rc_delta=1, base_allow_fail=True,))
