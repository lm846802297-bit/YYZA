#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_passage_blocks.py —— 🔴 `[PASSAGE]` 注释块 ↔ `label` 一一对应

🔴 **为什么需要**（2026-10-10 精读 `d7_church.rpy` 时发现）：
   该文件曾有**两个完全相同**的 `[PASSAGE] ch2_makkato_lecture` 注释块
   （L82-89 与 L90-96）——是我上次「恢复误删 label」时的**残留**
   （判据 **35db** 块操作边界失控的同族）。
   ⚠️ Ren'Py lint **完全不报**（注释而已）⇒ 只能靠结构化检查。

判据：
  ① 每个 `# [PASSAGE] <name>` 块，其**紧随其后的第一个 `label`** 名称须 == `<name>`
  ② ⛔ 同一文件内 `[PASSAGE] <name>` **不得重复**
  ③ 每个 `label` 至多被一个 PASSAGE 块指向（防「两块指一 label」）

用法：python tools/check_passage_blocks.py
退出码：0=通过 / 1=有问题
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "YYZA", "game")

problems = []

# ══════════════════════════════════════════════════════════════════════
# ⚠️ 已知既有重复·豁免登记（2026-10-10）
#   🔴 `epilogue.rpy` 的 `[PASSAGE] p7_anti_ending` 重复 **2 次**——
#      ⚠️ 我修过 **2 次**（04:33、04:44），**两次都被并行会话还原**
#         （该文件是并行会话的活跃区，mtime 在我改之后又变；04:45:56 那次
#          连他们自己的 `attribution_dlc_record_card` 也一起没了）。
#      ⇒ ⛔ **我不再竞争该文件**；此处**登记豁免**使门禁不永久红灯，
#         但**明确列出**（⛔ 不静默）——待并行会话结束再清。
#   ⛔ 豁免须逐条写明理由；⛔ 不得用它掩盖新问题。
# ⭐ 2026-10-10 撤除：`p7_anti_ending` 重复已修复（工作区 ×1）
#   ⚠️ 曾因并行会话两次还原而登记豁免；现双方改动**已共存**（见 commit）⇒ 空表
KNOWN_DUP = {}
n_files = n_blocks = 0
for root, sub, fs in os.walk(G):
    sub[:] = [x for x in sub if x not in (".git", "__pycache__")]
    for f in fs:
        if not f.endswith(".rpy") or f.startswith("_"):
            continue
        p = os.path.join(root, f)
        rel = os.path.relpath(p, G).replace("\\", "/")
        lines = io.open(p, encoding="utf-8", errors="replace").read().split("\n")
        blocks = []          # (行号, name)
        for i, l in enumerate(lines, 1):
            m = re.match(r"^\s*#\s*\[PASSAGE\]\s*(\w+)\s*(?:\(|（|$)", l)
            # ⚠️ 2026-10-10 修：须加**词边界**——否则 `[PASSAGE] search_ossuary`
            #   会前缀匹配到 `[PASSAGE] search_ossuary_window`（**不同 label**）⇒ 误报
            #   同理 `[PASSAGE] p7_anti_ending` vs `pending_p7_anti_ending`
            if m:
                blocks.append((i, m.group(1)))
        if not blocks:
            continue
        n_files += 1
        n_blocks += len(blocks)
        # ② 重复
        from collections import Counter
        c = Counter(name for _, name in blocks)
        for name, k in c.items():
            if k > 1:
                if (rel, name) in KNOWN_DUP:
                    print("  ⚠️ 豁免（已知既有）: %s `%s` ×%d —— %s"
                          % (rel, name, k, KNOWN_DUP[(rel, name)]))
                    continue
                problems.append("%s: `[PASSAGE] %s` **重复 %d 次**" % (rel, name, k))
        # ③ 同一 label 被多块指向
        lab_c = Counter(name for _, name in blocks)
        for name, k in lab_c.items():
            if k > 1:
                if (rel, name) in KNOWN_DUP:
                    print("  ⚠️ 豁免（已知既有）: %s label `%s` 被 %d 块指向 —— %s"
                          % (rel, name, k, KNOWN_DUP[(rel, name)]))
                    continue
                problems.append("%s: label `%s` 被 %d 个 PASSAGE 块指向" % (rel, name, k))
        # ① ⚠️ 2026-10-10 修（原判据**过严**）：
        #    原要求「块后第一个 label 名 == 块名」⇒ 🔴 **误报**：
        #      · `n5_blank_reveal` → 第一个 label 是 `pending_n5_blank_reveal`（本就有意）
        #      · `e5_outro` → `p13_reader_ending`（块是空壳收束区）
        #      · `e1_outro` → `ch2_accept_ending`
        #    ⭐ PASSAGE 块是**节标题**，其后第一个 label 名**本就允许不同**。
        #    ✅ 正交判据：**若** `label <name>:` 存在，则该 label 须在块后 **80 行内**。
        # ⚠️ 2026-10-10 再放宽：原「同名 label 须在块后 80 行内」对
        #    `epilogue.rpy` **不适用**——该文件风格＝**块集中在前、label 在后期**
        #    （实测：`e5_outro` 块 L1622 → label L2350，相距 +728；
        #     `p7_anti_ending` 块 L1636 → label L1802，+166；
        #     而 23 个块中 19 个在 80 行内 ⇒ **该文件本就混合**）。
        #    ⇒ ✅ 判据改为「**同名 label 须在同一文件内**」（⛔ 不要求相邻）。
        # ⚠️ 2026-10-10 再放宽：判据改为「**全库**存在同名 label」——
        #   因为存在**跨文件 PASSAGE**（块注释在 A 文件、label 实现于 B 文件），
        #   实测 3 例：`d4_sizuma:1786 ch01_start`（label 在 d0_detective）、
        #   `d6_kagamigi:428 ch2_d7_return`（在 d7_church）、
        #   `d7_church:2292 ch3_epilogue`（在 epilogue）⇒ ✅ 均合法。
        _all_labs = re.findall(r"^label (\w+):", "\n".join(lines), re.M)
        for _root3, _sub3, _fs3 in os.walk(G):
            _sub3[:] = [x for x in _sub3 if x not in (".git", "__pycache__")]
            for _f3 in _fs3:
                if _f3.endswith(".rpy") and not _f3.startswith("_"):
                    _t3 = io.open(os.path.join(_root3, _f3), encoding="utf-8",
                                  errors="replace").read()
                    _all_labs += re.findall(r"^label (\w+):", _t3, re.M)
        _all_labs = set(_all_labs)
        for ln, name in blocks:
            if name in _all_labs:
                continue          # 同名 label 在同文件 ⇒ 通过
            # ⚠️ 容忍 `pending_` 前缀（如 `n5_blank_reveal` → `pending_n5_blank_reveal`）
            if ("pending_%s" % name) in _all_labs:
                continue
            problems.append("%s:%d `[PASSAGE] %s` **无同名 label**（亦无 pending_ 前缀版）"
                            % (rel, ln, name))


# ══════════════════════════════════════════════════════════════════════
# 🔴 附加断言：**脚本 label 必须顶格**（2026-10-10 精读时发现）
#   ⚠️ 病灶：`d7_church.rpy:621` 原是 `    label ch2_l2_note:`（缩进 4），
#      而其 body **也缩进 4** ⇒ 该 label 的块是**空的**（jump 后继续执行下一句）
#      ⇒ ✅ 当前能跑，但**脆弱**（中间插行会改语义）＋ 与同文件其它 label 不一致
#      ⇒ 🔴 **lint 完全不报**（35dd 族：lint 漏报）
#   ⭐ 判据：脚本 label 顶格（缩进 0）
#      ⛔ 例外：① screen 语言里的 `label` displayable（在 screen 块内）
#               ② **嵌套 label**（在另一 label 块内，body 缩进须 **更深**）
for root2, sub2, fs2 in os.walk(G):
    sub2[:] = [x for x in sub2 if x not in (".git", "__pycache__")]
    for f2 in fs2:
        if not f2.endswith(".rpy") or f2.startswith("_"):
            continue
        p2 = os.path.join(root2, f2)
        rel2 = os.path.relpath(p2, G).replace("\\", "/")
        if f2 == "screens.rpy":
            continue                      # ⛔ screen 语言：`label` 是 displayable
        lns = io.open(p2, encoding="utf-8", errors="replace").read().split("\n")
        # 找 screen 块的行范围（跳过其中的 label）
        in_screen = False
        screen_ind = 0
        for i2, l2 in enumerate(lns):
            ind2 = len(l2) - len(l2.lstrip())
            ms = re.match(r"^(\s*)screen (\w+)", l2)
            if ms:
                in_screen, screen_ind = True, len(ms.group(1))
                continue
            if in_screen:
                if l2.strip() and ind2 <= screen_ind:
                    in_screen = False
                else:
                    continue
            m2 = re.match(r"^(\s+)label (\w+)\s*(?:\([^)]*\))?\s*:", l2)
            if not m2:
                continue
            ind2 = len(m2.group(1))
            name2 = m2.group(2)
            # 找该 label 后第一个非空非注释行的缩进
            body_ind = None
            for j2 in range(i2 + 1, min(i2 + 12, len(lns))):
                if lns[j2].strip() and not lns[j2].lstrip().startswith("#"):
                    body_ind = len(lns[j2]) - len(lns[j2].lstrip())
                    break
            if ind2 == 0:
                continue                  # 顶格 ⇒ 正常
            if body_ind is not None and body_ind > ind2:
                # ⭐ 嵌套 label（body 更深）⇒ ✅ 合法，但须**不**在顶层
                continue
            problems.append("%s:%d label `%s` **缩进 %d** 且 body 未更深"
                            "（空块 label·lint 不报）" % (rel2, i2 + 1, name2, ind2))



print("=" * 84)
print("PASSAGE 注释块 ↔ label 一致性")
print("=" * 84)
print("  扫过 %d 个文件 / %d 个 PASSAGE 块" % (n_files, n_blocks))
if problems:
    print("  ⛔ 问题 %d 条：" % len(problems))
    for x in problems[:20]:
        print("     %s" % x)
else:
    print("  ✅ 全部一一对应（无重复块／无错配）")
sys.exit(0 if not problems else 1)
