#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/ctrl_eol_corruption.py —— **阳性对照**：`tools/check_eol_corruption.py`

## 对照什么

沙箱里给一个**干净**的 .rpy 副本尾部追加一行以 `\r\r\n` 结尾的文本 ⇒
门禁须从「0 个违规文件」变「1 个违规文件」，且打印出含「双重转换污染」的 FAIL 行。

## 为什么用**差分式**（base_rc=None ＋ mut_rc_delta=1）

本门禁的基线 rc ＝ **违规文件数**。并行会话随时可能把仓库弄脏（正是本门禁要抓的
事故）⇒ 若硬编码 `base_rc=0`，本对照会**每天假红**，而真实原因与本门禁是否灵敏无关。
差分式只问「本门禁对本次注入敏感吗」：Δ 必须 == +1。门禁整体失灵 ⇒ Δ=0 ⇒ 依旧判红
（判据 35ft／35gf：治对照假红在**调用层**，⛔ 改 base_rc=0）。

## 为什么用 b"\r\r" 而不是 b"\r\r\n" 做注入体

驱动器 `_wr()` 用 `newline=""`（不做换行翻译），注入体里的 `\r\r\n` 会**原样落盘**；
但万一将来驱动器改为文本模式（\n→\r\n 翻译），`\r\r\n` 会变 `\r\r\r\n` —— 仍然是
**连续两个回车** ⇒ 门禁照样命中。以「连续回车」为判据 ⇒ 对驱动器实现细节**免疫**。
"""
import os
import sys

# 🔴 35hk：本文件会 print ⛔（GBK 控制台编不出）⇒ 无护栏则 UnicodeEncodeError 自崩
#    ⇒ 被 run_checks／check_gate_controls 判 CRASH／假红。**必须在 import sys 之后**。
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_eol_corruption.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 沙箱输入：挑一个**当前干净**的剧本文件（⛔ 不写死行号／md5，只用作载体）
SAMPLE = "YYZA/game/script/d2_encounter.rpy"

# 注入体：一行以「连续两个回车」结尾的文本
# 🔴 2026-11-03（判据 35eg·补·二阶效应，m07170①）：**注入体 ⛔ 不带尾部 \n**。
#    旧体 `…1\r\r\n` 走文本追加分支 ⇒ 过驱动器 `_eol_fix`（两向 EOL 对齐）：
#    `"\r\r\n"` 含子串 `"\r\n"` ⇒ 被归一成 `"\r\n"` —— 载体是 **LF 文件**时
#    （d2_encounter.rpy 已被并行会话整文件转 LF）落盘只剩**单个** `\r` ⇒
#    门禁「连续两回车」判据 Δ=+0 ⇒ 假红。去掉尾部 `\n` 后体内无 `\n`，
#    `_eol_fix` 两向都原样放行（归一无 `\r\n` 可吃；展开无 `\n` 可换）⇒ 免疫。
INJECT = "    $ _ctrl_eol_marker = 1\r\r"

if __name__ == "__main__":
    if not os.path.exists(os.path.join(ROOT, SAMPLE)):
        print("⛔ 沙箱输入载体不存在：%s（换一个干净的文本文件）" % SAMPLE)
        sys.exit(1)
    sys.exit(run_control(
        gate=GATE,
        files=[SAMPLE],
        injections=[{"rel": SAMPLE, "append": INJECT}],
        expect=["双重转换污染"],
        base_rc=None,          # 差分式：接受任意基线（基线脏＝外部改动，⛔ 不算本对照失败）
        mut_rc_delta=1,        # 注入 1 个文件 ⇒ 违规文件数须 +1
        note="注入 1 个 \\r\\r 文件 ⇒ 违规数须 +1（差分式，与仓库是否干净解耦）",
    ))
