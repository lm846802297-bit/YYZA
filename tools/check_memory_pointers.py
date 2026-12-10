#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""记忆指针完整性检查 —— 防「MEMORY 指向不存在的 DETAIL 细则」。

🔴 为什么需要它（2026-10-10 Round 4 取证）：
    本项目的记忆体系是**两层**：
      · `MEMORY.md`＝**索引版**（判据名 ＋ 一句硬话 ＋ **指针**）
      · `MEMORY_DETAIL.md`＝**细则仓**
    ⇒ **指针是两层之间的唯一连接**。若指针指向不存在的细则，
      则「按需开细则」这条路径**静默断裂** —— 后人按指针去找，**找不到**。
    ⭐ 实测（Round 4）**4 条幽灵指针**：
      `35ca` / `35cb` / `35cc` / `35bc` —— MEMORY 都写着
      「→ 细则见 `MEMORY_DETAIL.md` §附录·MEMORY 瘦身裁下条文」，
      而 DETAIL 的该存档节里**只有 10 条**（`35af/ag/ah/au/aw/ax/az/bb/bd/bg`），
      **这 4 条不在**（多种搜法全部 ❌：字面/正则/大小写/去空格）。
    ⇒ 比「幽灵引用」（指向不存在的**文件**）更严重 —— 这是指向不存在的**细则**，
      而**记忆体系依赖它**。

⭐ 判据（三层，由严到宽）：
    ① **编号式指针**：MEMORY 行内含 `35xx` ＋ 含「细则」⇒ DETAIL 必须有该编号
    ② **节名式指针**：MEMORY 行含「→ 细则…`MEMORY_DETAIL.md` §<节名>」
       ⇒ DETAIL 必须有该节名
    ③ ⛔ 两者都无 ⇒ 不算指针（如纯「见 MEMORY.md」自引）

用法：
    python tools/check_memory_pointers.py          # 检查
    python tools/check_memory_pointers.py --list   # 列出所有指针

退出码：0 = 无幽灵指针 ｜ 1 = 有幽灵指针 ｜ 2 = 文件缺失
"""
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

MEM = ".workbuddy/memory/MEMORY.md"
DET = ".workbuddy/memory/MEMORY_DETAIL.md"

CODE_RE = re.compile(r"\b3[0-9][a-z]{1,2}\b")
SEC_RE = re.compile(r"§[^\s，。（）()「」【】]+")
PTR_RE = re.compile(r"→\s*细则[^\n]*")
# ⭐ 条目**主语编号**（行首的 `- **35xx` / `35xx`）——
#    🔴 2026-10-10 首跑证伪后加：原用「整行所有编号」判 ⇒ **误判**。
#    实例：`35ca` 那行同时提到 `35y`/`35t`/`35af`（都已存在）⇒ 被判「有对应」，
#    而**主语 `35ca` 的细则其实不存在**。
#    ✅ 正解：**只判条目主语编号**（指针是给这个条目的细则）。
SUBJ_RE = re.compile(r"^\s*(?:-\s*)?\*{0,2}(3[0-9][a-z]{1,2})\b")


def main():
    args = sys.argv[1:]
    if not os.path.exists(MEM) or not os.path.exists(DET):
        print("!! 记忆文件缺失")
        return 2

    mem = open(MEM, encoding="utf-8").read()
    det = open(DET, encoding="utf-8").read()
    lines = mem.split("\n")

    pointers, ghosts = [], []
    for i, l in enumerate(lines, 1):
        if "细则" not in l or "MEMORY_DETAIL" not in l:
            continue
        # ⭐ 只取**条目主语编号**（⛔ 不用整行所有编号 —— 会把行内引用的
        #    其他编号（都已存在）当成"有对应" ⇒ 漏报，见 SUBJ_RE 注释）
        m = SUBJ_RE.match(l)
        codes = [m.group(1)] if m else []
        secs = SEC_RE.findall(l)
        # 规则③：既无编号又无节名 → 不算指针，跳过
        if not codes and not secs:
            continue
        ok_code = any(re.search(rf"\b{re.escape(c)}\b", det) for c in codes)
        # ② 节名式：仅当**无主语编号**时才用节名判（否则以编号为准）
        ok_sec = (not codes) and any(s in det for s in secs)
        rec = (i, codes, secs, l.strip()[:80])
        if ok_code or ok_sec:
            pointers.append(rec)
        else:
            ghosts.append(rec)

    if "--list" in args:
        print(f"{'行':>6} {'编号':24} {'节名':34} 状态")
        print("─" * 108)
        for i, codes, secs, txt in pointers + ghosts:
            st = "✅" if (i, codes, secs, txt) in pointers else "❌"
            print(f"L{i:<5} {str(codes):24} {str(secs)[:34]:34} {st}")
        print(f"\n总指针 {len(pointers)+len(ghosts)}；幽灵 {len(ghosts)}")
        return 1 if ghosts else 0

    print("=" * 96)
    print("记忆指针完整性（MEMORY.md → MEMORY_DETAIL.md）")
    print("=" * 96)
    print(f"  指针总数: {len(pointers) + len(ghosts)}")
    print(f"  ✅ 有对应细则: {len(pointers)}")
    print(f"  ❌ **幽灵指针**: {len(ghosts)}")

    if ghosts:
        print()
        print("⛔ 幽灵指针（MEMORY 指向不存在的 DETAIL 细则）：")
        for i, codes, secs, txt in ghosts:
            print(f"\n   MEMORY.md L{i}")
            print(f"      编号: {codes}")
            print(f"      节名: {secs}")
            print(f"      原文: {txt[:88]}")
        print()
        print("⇒ 处置（⛔ 不擅自改记忆，先报告；见 35ba）：")
        print("   ① 把细则**补进** DETAIL 的对应存档节（推荐 —— 指针本来就该有内容）")
        print("   ② 或删除该指针（若细则确实不需要）")
        print("   ③ 或改为「无细则」标注")
        return 1

    print()
    print("✅ 所有指针都有对应细则")
    return 0


if __name__ == "__main__":
    sys.exit(main())
