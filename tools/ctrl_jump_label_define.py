#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_jump_label_define.py —— `tools/check_jump_label_define.py` 的沙箱式阳性对照（判据 35fg）

⭐ 来历（2026-10-12）：`check_jump_label_define.py` 是**并行会话新登记**的门禁
   （三维度：①`jump`/`call` 引用的 label 是否存在 ②`label` 重复定义 ③`define` 重复定义），
   登记后元门禁 `check_gate_controls.py` 报「有门禁无对照」（gate 66 ｜ 已覆盖 65 ｜ missing 1）
   ⇒ 本对照由 Lead 补做，令「全表覆盖」无缺口。

对照设计（只改沙箱副本，⛔ 不碰真实工程）：
   ⚠️ **基线干净是本对照成立的前提**——本门禁会**全局**扫 `YYZA/game/**`，若镜像
      `script/d0_detective.rpy` 这类含跨文件 `jump`/`call` 的文件，沙箱里那些目标 label
      不存在 ⇒ 基线自带 2 条候选、rc=1（实测：`call "d0_prologue_point"`／`jump "ch1_arrive"`）。
   ⇒ 改镜像 **`YYZA/game/script/week_intro_hints.rpy`**（40 行，纯 `label`＋`centered`＋`pause`
      ＋`return`，**零 `jump`/`call`/`define`** ⇒ 沙箱基线天然 rc=0）。
   再在副本尾追加 6 行，一次点亮三维度：
     · 维度① `jump ctrl_missing_label_zz`（沙箱内无该 label 定义）
     · 维度② `label ctrl_dup_label_zz:` ×2（同名 label 定义两次）
     · 维度③ `define ctrl_dup_define_zz = 1` ×2（同名 define 两次）
   ⚠️ 注入用**独一无二的 `ctrl_` 前缀**，避免与真实工程任何既有名字撞名而污染基线判定。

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
GATE = "check_jump_label_define.py"
TARGET = "YYZA/game/script/week_intro_hints.rpy"

INJECT = (
    "\n"
    "label ctrl_dup_label_zz:\n"
    "    jump ctrl_missing_label_zz\n"
    "label ctrl_dup_label_zz:\n"
    "    return\n"
    "define ctrl_dup_define_zz = 1\n"
    "define ctrl_dup_define_zz = 2\n"
)

sys.exit(run_control(
    gate=GATE,
    files=[TARGET],
    injections=[{"rel": TARGET, "append": INJECT}],
    expect=[
        "① jump-call",           # 维度①：`jump "ctrl_missing_label_zz" 未找到对应 label 定义`
        "② label-dup",           # 维度②：`label "ctrl_dup_label_zz" 被多次定义`
        "③ define-dup",          # 维度③：`define "ctrl_dup_define_zz" 被多次定义`
    ],
    note="镜像一个既有 script 文件；尾追加「跳不存在的 label ＋ 同名 label ×2 ＋ 同名 define ×2」"
         "⇒ 维度①②③ 各一亮",

    base_rc=None, mut_rc_delta=1, base_allow_fail=True,))
