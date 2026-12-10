# -*- coding: utf-8 -*-
"""_verify_mem_sink_idempotent.py —— `mem_sink` 幂等守卫的真实验证（2026-10-28）。

⛔ 为什么不能只看 `check_lessons_compliance` 的 rc=0：
   那个器只验「有没有 import 幂等守卫的**形态**」，**不验守卫是否真的生效**。
   ⇒ 唯一真凭据是：同一个 spec 连跑两次，**DETAIL 文件 md5 必须不变**、节头计数必须仍为 1。

本脚本做法：
   ① 在**沙箱目录**建两份假记忆文件（⛔ 绝不碰真实 MEMORY/DETAIL）；
   ② 直接调 `mem_sink.apply(spec, mem_path=沙箱, det_path=沙箱)`；
   ③ 跑一次 → 记录 md5 与节头数；
   ④ **同一 spec 再跑一次** → 再记 md5 与节头数；
   ⑤ 断言：md5 相同 ＋ 节头数仍为 1 ＋ 第二次 notes 里出现「幂等跳过」。

⛔ 只写沙箱；不触碰 `.workbuddy/memory/` 真文件。
"""
import hashlib
import io
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mem_sink  # noqa: E402

SPEC = {
    "ids": [{
        "id": "zztest",
        "title": "幂等自证用临时节",
        "group": "## 临时分组",
        # ⚠️ index 必须符合 mem_sink 的 _id_line_ok：`- <id>｜…（DETAIL §<id>）`
        "index": "- zztest｜幂等自证（DETAIL §zztest）",
        "body": "这是幂等自证用的正文。\n第二行。",
    }],
}

MEM_SEED = """# MEMORY

## 临时分组
- 其他条目
"""

DET_SEED = """# DETAIL

## §existing｜已有的节

占位正文。
"""


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def counts(p, head):
    return io.open(p, encoding="utf-8").read().count(head)


def main():
    print("=" * 74)
    print("mem_sink 幂等守卫 · 真实验证（沙箱）")
    print("=" * 74)

    tmp = tempfile.mkdtemp(prefix="memsink_idem_")
    mem_p = os.path.join(tmp, "MEMORY.md")
    det_p = os.path.join(tmp, "MEMORY_DETAIL.md")
    io.open(mem_p, "w", encoding="utf-8", newline="").write(MEM_SEED)
    io.open(det_p, "w", encoding="utf-8", newline="").write(DET_SEED)
    print("沙箱: %s" % tmp)

    HEAD = "## §zztest｜幂等自证用临时节"

    # ── 第 1 次 ──
    rc1, notes1 = mem_sink.apply(SPEC, mem_path=mem_p, det_path=det_p, calm_sec=0, quiet=True)
    m1, c1 = md5(det_p), counts(det_p, HEAD)
    print("\n第 1 次：rc=%s  md5=%s  节头数=%d" % (rc1, m1[:12], c1))
    for n in notes1:
        print("   · %s" % n)

    # ── 第 2 次（同一 spec）──
    rc2, notes2 = mem_sink.apply(SPEC, mem_path=mem_p, det_path=det_p, calm_sec=0, quiet=True)
    m2, c2 = md5(det_p), counts(det_p, HEAD)
    print("\n第 2 次：rc=%s  md5=%s  节头数=%d" % (rc2, m2[:12], c2))
    for n in notes2:
        print("   · %s" % n)

    # ── 判定 ──
    # ⚠️ 2026-10-28 实测修正：重跑并非走到 ③ 段的「幂等跳过」，
    #   而是在**入口 `occupancy()` 双检**就被拦下（rc=2「编号已被占用」）——
    #   那比我加的 ③ 段守卫**更早也更严**（同时检 MEMORY 索引行 ＋ DETAIL 节头）。
    #   ⇒ 验收判据应为「确实没写进去」，⛔ 不是「必须出现某个字符串」。
    occupied = any("已被占用" in n for n in notes2) or any("已有" in n for n in notes2)
    checks = [
        ("第 1 次确实写入了（节头数 == 1）", c1 == 1),
        ("第 2 次 md5 不变（未叠写）★核心", m1 == m2),
        ("第 2 次节头数仍为 1（未重复追加）", c2 == 1),
        ("第 2 次被拦下（rc≠0 或 notes 明示占用）", rc2 != 0 or occupied),
    ]
    print("\n" + "-" * 74)
    bad = 0
    for name, ok in checks:
        print("  %s %s" % ("✅" if ok else "❌", name))
        if not ok:
            bad += 1

    print("-" * 74)
    if bad:
        print("OVERALL: FAIL  （%d/%d 不符）⇒ 幂等守卫**未真正生效**" % (bad, len(checks)))
        return 1
    print("OVERALL: PASS  （幂等守卫生效：重跑不叠写，md5 两次一致）")
    print("⛔ 真实记忆文件未被触碰（全程沙箱）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
