#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/ctrl_claim_vs_git.py —— **阳性对照**：`tools/check_claim_vs_git.py`

## 对照什么

沙箱里给一份文档副本**追加一条改写声明**（「原：…／改：…」），其「新文本」在任何 .rpy 里
都不存在 ⇒ 取证器须从「0 条候选」变「1 条候选」，并打印出含「取证不落地」的 FAIL 行。

## 为什么用差分式（base_rc=None ＋ mut_rc_delta=1）

本器 rc ＝ 0/1（有无候选）。并行会话随时可能往 `docs/**` 里加新的「原：/改：」声明
（正是本器要盯的东西）⇒ 若硬编码 `base_rc=0`，本对照会随仓库脏而**假红**，
而那与"本器是否灵敏"无关。差分式只问 Δ==+1；本器整体失灵 ⇒ Δ=0 ⇒ 依旧判红
（判据 35ft／35gf：治对照假红在**调用层**，⛔ 改 base_rc=0）。

## 沙箱里的 git 语义

沙箱位于仓库目录内 ⇒ `git rev-parse` 仍返回 true ⇒ 会跑真实 `git log --all -S`，
但注入的新文本是随机串 ⇒ 必然零命中 ⇒ 落入「git 全历史零命中」档，候选成立。
（对照只验证「声明→候选」这条链路，⛔ 不依赖历史里真有该文本。）
"""
import os
import sys

# 🔴 35hk：本文件会 print ⛔／✅（GBK 编不出）⇒ 无护栏则 UnicodeEncodeError 自崩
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
GATE = "check_claim_vs_git.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 沙箱输入载体（⛔ 不写死行号/md5；只用作「文档」与「代码」各一份）
DOC = "docs/03_质检与审计/行尾双重转换污染审计_20261015.md"
CODE = "YYZA/game/script/d2_encounter.rpy"

# 注入体：一条「原：/改：」声明，新文本是确定不存在的随机串
INJECT = ("\n\n## 阳性对照注入段\n\n"
          "- 原：`_CTRL_OLD_TEXT_MARKER`\n"
          "- 改：`_CTRL_NEW_TEXT_MARKER_9f3a`\n")

if __name__ == "__main__":
    for p in (DOC, CODE):
        if not os.path.exists(os.path.join(ROOT, p)):
            print("⛔ 沙箱输入载体不存在：%s（换一个存在的 md／rpy）" % p)
            sys.exit(1)
    sys.exit(run_control(
        gate=GATE,
        files=[DOC, CODE],
        injections=[{"rel": DOC, "append": INJECT}],
        expect=["取证不落地"],
        base_rc=None,        # 差分式：接受任意基线
        mut_rc_delta=1,      # 注入 1 条声明 ⇒ 候选须 +1
        note="注入 1 条「原/改」声明 ⇒ 候选数须 +1（差分式，与仓库是否干净解耦）",
    ))
