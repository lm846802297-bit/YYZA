#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""slim_memory.py —— MEMORY.md 瘦身器：超长判据条目的**细则下沉**

━━ 为什么需要它 ━━
`MEMORY.md` 的写入规范是「**判据名 ＋ 一句硬话 ＋ 指针**」，
但实测 39 条判据里 **10 条超 400 字符**（最长 572），共 5112 字符
—— 已偏离规范，且 MEMORY.md 达 23017/26000（88.5%）。
本器把超长条目的**细则原文下沉** `MEMORY_DETAIL.md`，主文件压成
「判据名 ＋ 一句硬话 ＋ 指针」。范式同 `MEMORY_DETAIL.md` 里既有的
「§§附录·MEMORY.md v9/v10 瘦身裁下条文」。

用法：
    python tools/slim_memory.py --dry-run    # 只报告，不改（推荐先跑）
    python tools/slim_memory.py --apply      # 实际执行（自动 .bak ＋ 三段式写盘）

⛔ 退出码：0＝无需瘦身或已执行 ｜ 1＝有超长条目（--dry-run 时）｜ 2＝异常
"""
import os
import re
import shutil
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEM = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY.md")
DET = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY_DETAIL.md")

THRESHOLD = 400          # 超此字符数的条目视为「细则」应下沉
KEEP_CHARS = 130         # 主文件保留的「一句硬话」长度上限


def split_eol(t):
    crlf, lf = t.count("\r\n"), t.count("\n")
    if crlf and crlf == lf:
        return "\r\n"
    if crlf == 0:
        return "\n"
    return None


def main():
    if "--help" in sys.argv or "-h" in sys.argv:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    dry = "--dry-run" in sys.argv or "--apply" not in sys.argv
    if not os.path.exists(MEM):
        print("❌ MEMORY.md 不存在"); return 2

    m = open(MEM, "rb").read().decode("utf-8")
    eol = split_eol(m)
    if eol is None:
        print("❌ MEMORY.md 混合行尾，停手"); return 2
    lines = m.splitlines()

    idx = [i for i, l in enumerate(lines) if re.match(r"^- \*\*3[0-9][a-z]{1,2} ", l)]
    over = [(i, lines[i]) for i in idx if len(lines[i]) > THRESHOLD]

    print("=" * 90)
    print("MEMORY.md 瘦身%s" % ("（dry-run，⛔ 未改动）" if dry else "（--apply，将实际执行）"))
    print("=" * 90)
    print("  当前 %d 字符 / %d 行 ｜ 判据 %d 条 ｜ 超 %d 字符者 **%d 条**"
          % (len(m), len(lines), len(idx), THRESHOLD, len(over)))
    if not over:
        print("  ✅ 无需瘦身")
        return 0

    saved = 0
    plan = []
    for i, l in over:
        m2 = re.match(r"^- \*\*(3[0-9][a-z]{1,2})\s*(.*)$", l)
        cid = m2.group(1) if m2 else "?"
        # 保留「判据名」＝开头的粗体段（**含其后的（日期）括注**）
        b1 = l.find("**")
        b2 = l.find("**", b1 + 2)
        head = l[:b2 + 2] if b1 >= 0 and b2 > b1 else l[:KEEP_CHARS]
        # 粗体段后常跟「（2026-10-10 …）」括注 —— 一并保留（它是判据名的一部分）
        tail = l[b2 + 2:] if b2 > b1 else ""
        mdate = re.match(r"^（[^）]{0,40}）", tail)
        if mdate:
            head = head + mdate.group(0)
            tail = tail[mdate.end():]
        # 硬话 ＝ 剩余部分里首个「：」/「。」之前的一句（若为空则不加）
        hard = re.split(r"[：。；\n]", tail.lstrip("：　 "), maxsplit=1)[0].strip()
        hard = hard[:KEEP_CHARS]
        if hard:
            hard = hard.rstrip("）)") + "。"
        newline = "%s%s → 细则见 `MEMORY_DETAIL.md` §附录·MEMORY 瘦身裁下条文（%s）" % (
            head, ("　" + hard) if hard else "　", cid)
        plan.append((i, cid, l, newline))
        saved += len(l) - len(newline)

    print("  预计可省 **%d** 字符 ⇒ 瘦身后约 %d 字符" % (saved, len(m) - saved))
    print()
    for i, cid, old, new in plan:
        print("  L%-5d %-6s %d → %d 字符" % (i + 1, cid, len(old), len(new)))
    print()

    if dry:
        print("⛔ dry-run 结束。确认无误后跑 `--apply`。")
        return 1

    # ── 实际执行 ──
    today = date.today().strftime("%Y-%m-%d")
    SECT = "## §§附录·%s MEMORY 瘦身裁下条文（原文存档 · 索引在 MEMORY.md）" % today

    d = open(DET, "rb").read().decode("utf-8")
    deol = split_eol(d)
    if deol is None:
        print("❌ MEMORY_DETAIL.md 混合行尾，停手"); return 2

    if SECT in d:
        print("⚠️ 存档节已存在，跳过下沉（避免重复）")
    else:
        # 🔴 2026-10-10 修（**撞号事故**）：原先下沉节用 `### 35af（原 L200）` 作标题
        #   ⇒ 与 DETAIL 里**并行会话已有的** `### 35af（…卷4/7）` **撞号 ×3**
        #   （`check_memory_ids.py` 报「真重复 3」）⇒ 一键回归 FAIL。
        #   ⭐ 教训：**下沉节不能沿用 MEMORY 的编号** —— DETAIL 里可能有同号的不同内容。
        #   ⇒ 改为**带来源前缀的标题**（`AGENTS/MEMORY 瘦身裁下 · <编号>`），⛔ 不占编号空间。
        blob = "\n\n---\n\n" + SECT + "\n\n" + \
               "> ⭐ 由 `tools/slim_memory.py` 于 %s 生成：把 MEMORY.md 里超 %d 字符的\n" % (today, THRESHOLD) + \
               "> 判据条目**原文搬迁**至此（⛔ 不删不改），主文件留「判据名＋一句硬话＋指针」。\n" + \
               "> ⚠️ **本节标题刻意不带 `### 35xx` 编号** —— 避免与 DETAIL 既有的同号条目撞号\n" + \
               "> （2026-10-10 实测：沿用编号导致 `35af/35ag/35ah` 三处真重复，回归 FAIL）。\n\n"
        for i, cid, old, new in plan:
            blob += "### MEMORY 瘦身裁下 · %s（原 L%d）\n\n%s\n\n" % (cid, i + 1, old)
        d_new = d.rstrip() + blob.replace("\n", deol) + deol
        shutil.copy2(DET, DET + ".bak")
        with open(DET + ".tmp", "w", encoding="utf-8", newline="") as f:
            f.write(d_new)
        os.replace(DET + ".tmp", DET)
        print("✅ DETAIL 已下沉（%d 条）" % len(plan))

    # 替换 MEMORY.md 的超长行（**从后往前**，避免行号漂移）
    for i, cid, old, new in sorted(plan, key=lambda x: -x[0]):
        lines[i] = new
    m_new = eol.join(lines) + eol
    shutil.copy2(MEM, MEM + ".bak")
    with open(MEM + ".tmp", "w", encoding="utf-8", newline="") as f:
        f.write(m_new)
    os.replace(MEM + ".tmp", MEM)

    print("✅ MEMORY.md %d → %d 字符（省 %d）" % (len(m), len(m_new), len(m) - len(m_new)))
    print()
    print("⚠️ 后续必做：① `python tools/gen_memory_index.py`（重建 DETAIL 节索引）")
    print("             ② `python tools/verify_agents_inject.py`（护栏）")
    print("             ③ `python tools/run_checks.py`（回归）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
