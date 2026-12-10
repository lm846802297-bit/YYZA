# -*- coding: utf-8 -*-
"""_verify_occupancy_boundary.py —— `mem_sink.occupancy()` 边界断言的定向验证（2026-10-28）。

⭐ 为什么单独测它（主人 2026-10-28 点名）：
   `occupancy()` 是 mem_sink 幂等的**唯一防线** —— 重跑时靠它判「该编号已占用」而拒绝落库。
   其中 DETAIL 侧用的是**带负向断言的**正则：

       ^## §<id>(?![0-9A-Za-z·])

   这个 `(?!...)` 是为防「`35un` 误吃 `35un·补`」而加的（本仓常用 `§<号>·补` 表示补丁节）。
   但它**从未被测过** —— 一旦这行正则被改坏：
     · 少写 `(?!...)` ⇒ 并发会话写 `35un·补` 时，本器以为 `35un` 已占用 ⇒ **假占用** ⇒ 合法落库被拒（rc=2）
     · 写成 `(?!.)` 之类 ⇒ 永远不判占用 ⇒ **幂等失效** ⇒ 重跑叠写

   两条错都不报警，只会让「记忆落库」静默出错 —— 所以必须钉死。

本脚本用**直接调用 occupancy()** 的方式（不跑整个 apply），逐案核对：

  正向（该判占用）：
    A1 精确节头 `## §35un`                        ⇒ 命中
    A2 节头带后缀标题 `## §35un｜标题`            ⇒ 命中
    A3 节头后接换行（行尾）                       ⇒ 命中
    A4 MEMORY 索引行 `- 35un｜…`                  ⇒ 命中
  反向（⛔ 不该判占用 —— 这是边界断言的核心）：
    B1 兄弟号 `## §35un·补`                       ⇒ 不命中（★ 本测试存在的理由）
    B2 更长的数字号 `## §35un2`                   ⇒ 不命中
    B3 更长的字母号 `## §35una`                   ⇒ 不命中
    B4 前缀号 `## §35u`（比 35un 短）              ⇒ 不命中
    B5 只提到编号、不是节头 `正文里写 §35un`       ⇒ 不命中
    B6 MEMORY 索引行前缀 `- 35unx｜…`             ⇒ 不命中
  混合：
    C1 同时有 `35un` 与 `35un·补`                 ⇒ 命中（因为 35un 确实在）
    C2 只有 `35un·补` 而无 `35un`                 ⇒ 不命中（★ 最容易错的场景）

⛔ 只读：不写盘、不碰真实记忆文件；纯内存字符串比对。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mem_sink  # noqa: E402

ID = "35un"


def spec_of(i=ID):
    return {"ids": [{"id": i}]}


CASES = [
    # (标签, mem_text, det_text, 期望命中?, 说明)
    ("A1 精确节头",              "", "## §35un\n\n正文\n", True, "最基本形态"),
    ("A2 节头带标题",            "", "## §35un｜标题\n\n正文\n", True, "`｜` 是分隔符"),
    ("A3 节头在文件末尾",        "", "## §35un", True, "行尾无换行"),
    ("A4 MEMORY 索引行",         "- 35un｜某某（DETAIL §35un）\n", "", True, "MEMORY 侧命中"),
    ("B1 兄弟号 ·补",            "", "## §35un·补\n\n正文\n", False, "★ 本测试核心：不得误吃"),
    ("B2 更长数字号",            "", "## §35un2\n\n正文\n", False, "数字后缀"),
    ("B3 更长字母号",            "", "## §35una\n\n正文\n", False, "字母后缀"),
    ("B4 更短前缀号",            "", "## §35u\n\n正文\n", False, "35u 不应命中 35un"),
    ("B5 正文提及",              "", "正文里写了 §35un 而已\n", False, "非节头"),
    ("B6 MEMORY 前缀号",         "- 35unx｜某某\n", "", False, "索引行前缀"),
    ("C1 二者同在",              "", "## §35un·补\n\n## §35un\n\n", True, "有真的就命中"),
    ("C2 只有 ·补",              "", "## §35un·补\n\n## §35un·补2\n\n", False, "★ 最易错：全都不该命中"),
    ("C3 只有 ·补 + 正文提及",   "", "## §35un·补\n正文提到 §35un\n", False, "仍不该命中"),
]


def main():
    print("=" * 74)
    print("mem_sink.occupancy() 边界断言 · 定向验证")
    print("=" * 74)
    print("被测正则（DETAIL 侧）：^## §<id>(?![0-9A-Za-z·])")
    print()

    bad = 0
    for label, mem, det, want, note in CASES:
        hits = mem_sink.occupancy(mem, det, spec_of())
        got = bool(hits)
        ok = (got == want)
        print("  %s %-22s 命中=%-5s 期望=%-5s  %s" % (
            "✅" if ok else "❌", label, got, want, note))
        if not ok:
            bad += 1
            print("       实际 hits: %r" % (hits,))

    print("\n" + "-" * 74)
    if bad:
        print("OVERALL: FAIL  （%d/%d 不符）⇒ occupancy 边界断言已被改坏或失效"
              % (bad, len(CASES)))
        print("   ⚠️ 后果提醒：少 `(?!...)` ⇒ 并发写 `§<号>·补` 时**假占用**、合法落库被拒；")
        print("              写成永远不匹配 ⇒ **幂等失效**、重跑叠写。两条都不报警。")
        return 1
    print("OVERALL: PASS  （%d/%d：正向能命中 · 兄弟号/超集/正文提及均不误吃）" % (len(CASES), len(CASES)))

    # 追加：直接验证「幂等真的靠它」——兄弟号存在时，apply 必须**允许**写入
    print("\n" + "-" * 74)
    print("附加验证：DETAIL 已有 `§35un·补` 时，写 `§35un` 必须**放行**（不判假占用）")
    import tempfile
    import io

    tmp = tempfile.mkdtemp(prefix="occ_boundary_")
    mem_p = os.path.join(tmp, "MEMORY.md")
    det_p = os.path.join(tmp, "MEMORY_DETAIL.md")
    io.open(mem_p, "w", encoding="utf-8", newline="").write("# MEMORY\n\n## 临时分组\n- 其他\n")
    io.open(det_p, "w", encoding="utf-8", newline="").write(
        "# DETAIL\n\n## §35un·补\n\n已有的补节正文。\n")

    spec = {"ids": [{
        "id": "35un",
        "title": "边界断言用临时节",
        "group": "## 临时分组",
        "index": "- 35un｜边界自证（DETAIL §35un）",
        "body": "正文。",
    }]}
    rc, notes = mem_sink.apply(spec, mem_path=mem_p, det_path=det_p, calm_sec=0, quiet=True)
    det_after = io.open(det_p, encoding="utf-8").read()
    wrote = "## §35un｜边界断言用临时节" in det_after
    ok2 = (rc == 0 and wrote)
    print("  %s apply rc=%s ｜ 新节已写入=%s" % ("✅" if ok2 else "❌", rc, wrote))
    for n in notes:
        print("     · %s" % n)
    if not ok2:
        print("  ❌ **假占用**：兄弟号 `§35un·补` 存在时，`§35un` 被误判已占用 ⇒ 合法落库被拒")
        print("OVERALL: FAIL")
        return 1
    print("  ✅ 未误判为已占用（边界断言有效）")
    print("\nOVERALL: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
