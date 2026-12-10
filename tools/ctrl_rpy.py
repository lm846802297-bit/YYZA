#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_rpy.py

判据命中目标：C-01「menu 无无条件选项（全被 if 挡住 → 玩家可能卡死）」（第 160 行）
    —— 注入＝在某剧本文件**尾部追加**一个**只含条件选项**的 menu 块：
           `menu:` → 下一行起**缩进更浅**的 `"…" if False:` ⇒ 第 145-159 行
           （base=0；`MENU_COND` 命中 1 次、`MENU_UNCOND` 命中 0 次）
           ⇒ `cond and uncond == 0` 成立 ⇒ 门禁打印
             `  [FATAL][C-01] menu 无无条件选项（全被 if 挡住 → 玩家可能卡死） …`
           ⇒ rc=1（第 797 行 `return 1 if fatal else 0`）。
    ⭐ 选 C-01 的理由：它只看**语法缩进形态**、不依赖其它文件的 flag 定义
      ⇒ 单点注入即可稳定产生 **1 条 FATAL**，基线不受扰动。
    ⛔ 只改沙箱副本；真实工程文件不动。

输入裁剪说明：门禁第 720 行 `rpy_files(game_dir)` 会 **walk 整个 `YYZA/game`** ⇒
    为让基线与真实工程一致（FATAL=0），本对照镜像 `YYZA/game` 下**全部 `.rpy`**
    （实测 304 个 / 5.3MB），⛔ **不复制** YYZA 的图片/音频（1.3GB）。
    ⚠️ 门禁第 476 行还会 walk `<proj>/脚本/分支图/**` 找 JSON（找不到＝INFO 降级）、
       第 105 行读 `data/clue_combinations.rpy`、第 98 行读 `data/clues.rpy`
       —— 均在上述 rpy 清单内或按缺失降级，故基线保持 FATAL=0。
"""
import glob
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402
# 🔴 35hk（2026-10-14）：本器 print 含 ✅/🔴/⚠ 等**非 GBK** 字符 —— 管道下（本机 cp936）
#    会 UnicodeEncodeError 自崩，且只在错误／重试路径触发 ⇒ 真因被藏掉。自带护栏，
#    ⛔ 别指望调用方设 PYTHONIOENCODING（父进程 encoding= 只管父端解码）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

GATE = "check_rpy.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ⛔ 不复制整个 YYZA：只列 .rpy（门禁第 68-71 行只收 .rpy）
# 🔴 必须用**相对路径**（反斜杠）：驱动器 `ctrl_gate_common.py:137` 是
#    `os.path.join(ROOT, rel)` —— 若 rel 是绝对路径，`os.path.join` 会**丢弃 ROOT**
#    ⇒ src == dst == 真实工程文件 ⇒ `copy2` 抛 PermissionError(32)（实测 2026-10-11）。
FILES = sorted(
    os.path.relpath(p, ROOT)
    for p in glob.glob(os.path.join(ROOT, "YYZA", "game", "**", "*.rpy"), recursive=True)
)

TARGET = os.path.join("YYZA", "game", "script", "d0_detective.rpy")

# 尾追加：缩进 0 的 `menu:` + 缩进 4 的**条件**选项 ⇒ C-01（纯条件 menu）
INJECTIONS = [{
    "rel": TARGET,
    "append": (
        "\n"
        "menu:\n"
        '    "（沙箱注入：纯条件 menu）" if False:\n'
        "        pass\n"
    ),
}]

EXPECT = ["[FATAL][C-01] menu 无无条件选项"]

if __name__ == "__main__":
    for _attempt in range(1, 5):
        try:
            _rc = run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                              expect=EXPECT, note="尾部追加纯条件 menu（C-01）")
            break
        except (PermissionError, FileNotFoundError, OSError) as _e:
            if _attempt >= 4:
                raise
            print("\u26a0\ufe0f  第 %d 次运行遇瞬时文件锁：%s ⇒ 重试" % (_attempt, _e))
            time.sleep(0.6 * _attempt)
    else:
        _rc = 1
    sys.exit(_rc)
