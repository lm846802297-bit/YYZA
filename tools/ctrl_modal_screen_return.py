#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_modal_screen_return.py —— `tools/check_modal_screen_return.py` 的沙箱式阳性对照（判据 35fg／35fh）

⭐ 来历（2026-10-13）：`check_modal_screen_return.py` 为判据 **35fm** 新建的第 91 条门禁——
   `call screen` 的 modal 屏若无 `Return()` 出口 ⇒ 玩家点关闭后**脚本永久停住**（挂死）；
   2026-10-12 实锤 2 处 P0（`rewind_screen`／`timeline_screen`，均在主线 d1）。
   ⛔ lint 不渲染 screen（17i）⇒ 唯有静态专项扫能抓 ⇒ 必须配阳性对照，否则它自己也会"恒绿"。

对照设计（只改沙箱副本，⛔ 不碰真实工程）：
   镜像 `YYZA/game/screens/notebook_link_editor.rpy`（当前零问题）⇒ 基线 rc=0；
   再在沙箱副本尾追加**三个自足构造**，令三个判定分支各亮一次：
     · 分支① 未定义：`call screen ctrl_modal_not_defined_zz`（屏不存在 ⇒ 运行崩溃）
     · 分支② 无出口：`screen ctrl_modal_no_exit()` 内**没有任何 action**（最典型的挂死）
     · 分支③ 出口仅 Function：`textbutton "离开" action Function(ctrl_modal_nop)`
       —— `ctrl_modal_nop` 返回 None ⇒ 按 35eb **不结束交互**，是本项目已踩过的形态

🔴 同时反向守护"防假绿"：若有人把 GAME 路径改错（判据 7d 多剥一层），
   检查器会 rc=2 而非 0 ⇒ 本对照的「注入后必须命中」会失败 ⇒ 元门禁能抓到。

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
GATE = "check_modal_screen_return.py"
TARGET = "YYZA/game/screens/notebook_link_editor.rpy"

INJECT = (
    '\n'
    'init python:\n'
    '    def ctrl_modal_nop():\n'
    '        return None\n'
    '\n'
    'label ctrl_modal_probe_label:\n'
    '    call screen ctrl_modal_no_exit\n'
    '    call screen ctrl_modal_func_only\n'
    '    call screen ctrl_modal_not_defined_zz\n'
    '    return\n'
    '\n'
    'screen ctrl_modal_no_exit():\n'
    '    modal True\n'
    '    text "没有任何动作 ⇒ 无出口"\n'
    '\n'
    'screen ctrl_modal_func_only():\n'
    '    modal True\n'
    '    textbutton "离开" action Function(ctrl_modal_nop)\n'
)

sys.exit(run_control(
    gate=GATE,
    files=[TARGET],
    injections=[{"rel": TARGET, "append": INJECT}],
    expect=[
        "ctrl_modal_not_defined_zz",     # 分支① 未定义
        "无返回路径（挂死候选 35fm）",     # 分支② 无出口
        "出口仅 Function",                # 分支③ Function 返回 None 不结束交互
    ],
    note="镜像一个 screens 文件；注入「call 未定义屏」＋「屏内零 action」＋「出口仅 Function(nop)」⇒ 三个判定分支各一亮",

    base_rc=None, mut_rc_delta=1, base_allow_fail=True,))
