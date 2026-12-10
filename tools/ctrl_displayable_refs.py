#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_displayable_refs.py —— `tools/check_displayable_refs.py` 的沙箱式阳性对照（判据 35fg）

⭐ 来历（2026-10-12 豆包腔复核轮）：`check_displayable_refs.py` 是**并行会话新登记**的门禁
   （judgment 35ff 系列：①`add`/`use` 资源引用是否存在 ②`tooltip` 引用有效性 ③`timer` 泄漏），
   登记后元门禁 `check_gate_controls.py` 立即报「有门禁无对照」⇒ 本对照由 Lead 补做，
   令「全表覆盖」无缺口。

对照设计（只改沙箱副本，⛔ 不碰真实工程）：
   镜像 `YYZA/game/screens/notebook_link_editor.rpy`（该文件**零** `add`/`use`/`timer`/`tooltip` 语句
   ⇒ 沙箱基线天然干净）⇒ 再在副本尾追加两行：
     · 维度①：`add "ctrl_missing_asset.png"`（沙箱 `game/` 下不存在 ⇒ 命中 add-path）
     · 维度③：`timer 15.0 action=NullAction()`（无清理关键字且 >10s ⇒ 命中「无清理动作」＋「超长且无清理」）

⚠️ 已知缺陷（本对照**无法**覆盖，2026-10-12 实读源码记录）：
   维度② `check_tooltip_refs()` 的判据写作
   `if var not in defined_vars and not re.match(r'^[a-zA-Z_]\\w*$', var)` ——
   即**只有「不是普通标识符」的 var 才报**，普通变量名一律放行 ⇒ 该维度对未定义变量**近乎恒绿**（假阴性）。
   修它需改 `check_displayable_refs.py` 本体（并行会话文件，⛔ 本次不动），仅登记。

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
GATE = "check_displayable_refs.py"
TARGET = "YYZA/game/screens/notebook_link_editor.rpy"

# 沙箱副本尾部追加：一行触发维度①（资源不存在），一行触发维度③（timer 无清理且超长）
INJECT = (
    '    add "ctrl_missing_asset.png"\n'
    '    timer 15.0 action=NullAction()\n'
)

sys.exit(run_control(
    gate=GATE,
    files=[TARGET],
    injections=[{"rel": TARGET, "append": INJECT}],
    expect=[
        "ctrl_missing_asset.png",   # 维度① 命中：add-path 文件不存在
        "无清理动作",               # 维度③ 命中
        "超长且无清理",             # 维度③ 命中（>10s）
    ],
    note="镜像一个零引用的 screens 文件；注入「add 不存在的图」＋「timer 15s 无清理」⇒ 维度①③ 各一亮",

    base_rc=None, mut_rc_delta=1, base_allow_fail=True,))
