#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：看板索引行号校验 check_kanban_index.py（判据 35dh④：每条判据都要阳性对照）。

门禁机制（见 tools/check_kanban_index.py）：
    读 `docs/00_看板与总览/` 下三份文档，逐行抓「自动索引」表格行
    `| §<编号> | <标题> | <日期> | <行号> |`，校验该行号指向的行确实是 `## …` 且含该编号。
    退出码＝错处条数（0＝全绿）。

本对照注入：往 `开发进度.md` **尾部追加**一行伪造索引行，行号取 999999（必越界）
⇒ 门禁报 `⛔ 行号越界 999999（§CTRL99）`，该文档 bad=1 ⇒ rc 由 0 变 1。
（只追加、不改正文，故不会牵动其余索引行；沙箱副本内改，真实文档零改动。）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
if __name__ == "__main__":
    sys.exit(run_control(
        gate="check_kanban_index.py",
        files=[
            # 🔴 2026-10-27（判据 35vl）：**基线文件也必须镜像**。
            #   症状：沙箱里没有 kanban_order_baseline.json ⇒ 基线视为空
            #   ⇒ 34 处**已豁免的历史乱序**全被算成「新增」⇒ 对照 rc=34 假红
            #   （真实工程 rc=0，check_gate_controls ⑤ 却红）。
            "tools/kanban_order_baseline.json",
            "docs/00_看板与总览/开发进度.md",
            "docs/00_看板与总览/待办清单_20260915.md",
            "docs/00_看板与总览/历史轮次章节_归档_20260929.md",
        ],
        injections=[{
            "rel": "docs/00_看板与总览/开发进度.md",
            "append": "| §CTRL99 | 阳性对照伪造条目 | 2026-10-12 | 999999 |\n",
        }, {
            # 🔴 35vn（2026-10-27）：完备性分支的阳性对照 —— 追加一个**正文有、索引没有**的章节
            #   ⇒ 门禁应在「索引漏收」行里打出该章标题（只提示不拦，rc 仍由上面那条注入给到 1）。
            #   ⚠️ 断言的必须是**注入独有**的串（章节标题），⛔ 不能断言「索引漏收 N 个」这种
            #      基线也可能有的串——实测基线本就漏收（并行会话新追加）⇒ 该串恒现 ⇒ 元门禁假红。
            #   🔴 2026-11-03 锚更新（m07170①）：原注入「九百九十九」已被**真章占用**——
            #      索引 813 条里本就有 §999 ⇒ body 重复键不进 miss ⇒「漏收」行永不打印；
            #      且 999 追加在最大章 1059 之后 ⇒ 触发 35ub「新增章号乱序」＋1 ⇒ rc=2（假红）。
            #      改用 **9999（九千九百九十九）**：大于现行最大章（1059）⇒ 不乱序；
            #      body 无此键 ⇒ 必进「索引漏收」明细行 ⇒ 标题可断言。
            "rel": "docs/00_看板与总览/开发进度.md",
            "append": "\n## 九千九百九十九、阳性对照伪造章节（应被索引完备性判据抓到）\n",
        }],
        expect=["行号越界 999999", "共 1 处问题", "阳性对照伪造章节"],
        note="看板索引门禁：追加一条行号越界的索引行 ⇒ 应红灯",
    ))
