#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_report_index.py

判据命中目标：第 54 行「⛔ 行号越界 %d（%s）」
    —— 注入＝在索引块**第一条**（`REPORT-INDEX-BEGIN` 之后的那一行）**再插一条索引行**，
       其行号写成 `999999` ⇒ 第 53 行 `if ln < 1 or ln > len(lines)` 成立
       ⇒ 门禁打印 `  ⛔ 行号越界 999999（CTRL 沙箱注入：越界条目）`，rc=1（第 73 行）。
    ⭐ 这正是该门禁要防的「索引条目指向不存在的行」；条目文本由我控制 ⇒ EXPECT 稳定。
    ⛔ 只改沙箱副本，真实 `docs/` 文件不动。

🔴 踩坑记录（前两版对照都失败，留痕）：
    ① 首版用驱动器的 `prepend` ⇒ 注入文本与原 L1 **并成同一行**
       （该报告是 **CRLF** 文件，prepend 只做 `"<文本>\\n" + 全文` 的字符串拼接）。
    ② 二版改用「尾追加一行使总行数 +1」⇒ **仍未命中**。实测根因：
       · 该报告含 **11 处裸 LF**（`\\n`）与正文同行（用 CRLF 切分时它们**嵌在段内**）；
       · 门禁第 35 行只按 `\\r\\n` 切分 ⇒ 段数 4015；L169 实测＝`## 判定三分法（读本表前必读）`
         （**不是**空行）⇒ 行号 +1 **不会**让 L169 落到空行上。
       ⇒ 教训：⛔ 别假设「加一行 ⇒ 行号整体下移」，必须先实测该文件切分后的真实行数。
    ③ 终版选**行号越界**判据：与切分口径无关（`len(lines)` 在 4015–4026 之外也照样越界），
       且 EXPECT 文本里带我自己写的条目名 ⇒ 命中即证明是这份注入触发的。

输入裁剪说明：门禁只读 1 个文件——第 22 行 `TARGET = ROOT/docs/02_系统设计/推理游戏借鉴机制总报告.md`。
"""
import os
import shutil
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

GATE = "check_report_index.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 🔴 必须用**相对路径**（`os.path.join` 形式）：驱动器 `ctrl_gate_common.py:137` 是
#    `os.path.join(ROOT, rel)`，绝对路径会**丢弃 ROOT** ⇒ src == dst ⇒ copy2 抛 WinError 32。
TARGET = os.path.join("docs", "02_系统设计", "推理游戏借鉴机制总报告.md")

# 🔴 锚点必须是**索引块自身的标记行**，⛔ 不得用某个索引条目（判据 35gl）：
#   条目的行号会随报告正文合法增删而陈旧（实害：E6 收据订正块在报告头插 8 行 ⇒ 原锚点
#   「| **169** | **判定三分法……** |」变成 176，对照报「锚点在沙箱副本命中 0 次」假失败）。
#   `REPORT-INDEX-BEGIN` 标记全文唯一且**永不随正文行号漂移**。
BEGIN_MARK = "<!-- REPORT-INDEX-BEGIN -->"
OOB_ROW = "| 999999 | CTRL 沙箱注入：越界条目 |"


def _preclean():
    """清残留沙箱（防上次中断残留导致 `copy2` 抛 WinError 32）。"""
    p = os.path.join(ROOT, "_st_ctrl", GATE.replace(".py", ""))
    for _ in range(5):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return True
        time.sleep(0.4)
    print("\U0001f534 残留沙箱无法清理：%s" % p)
    return False


INJECTIONS = [{"rel": TARGET,
               "old": BEGIN_MARK + "\r\n",
               "new": BEGIN_MARK + "\r\n" + OOB_ROW + "\r\n"}]

EXPECT = ["⛔ 行号越界 999999（CTRL 沙箱注入：越界条目）"]

if __name__ == "__main__":
    for _attempt in range(1, 5):
        if not _preclean():
            sys.exit(1)
        try:
            _rc = run_control(gate=GATE, files=[TARGET], injections=INJECTIONS,
                              expect=EXPECT,
                              note="索引块首插一条行号越界（999999）的条目",
                              base_rc=None, mut_rc_delta=1, base_allow_fail=True)
            break
        except (PermissionError, FileNotFoundError, OSError) as _e:
            if _attempt >= 4:
                raise
            print("\u26a0\ufe0f  第 %d 次运行遇文件锁：%s ⇒ 清沙箱后重试" % (_attempt, _e))
            time.sleep(0.6 * _attempt)
    else:
        _rc = 1
    sys.exit(_rc)
