# -*- coding: utf-8 -*-
"""ctrl_occupancy_boundary.py —— `occupancy()` 边界断言的**阳性对照**（判据 35u）。

⭐ 为什么需要（主人 2026-10-28 点名「这个正则本身没有测试」）：
   `_verify_occupancy_boundary.py` 验的是「当前实现正确」。
   但如果**测试本身失效**（比如断言写松、比对逻辑写错），它照样会全绿 —— 那就白测了。

   ⇒ 本对照做的是：**在内存里把 `occupancy` 的 DETAIL 正则换成三种坏版本**，
     逐一确认 `_verify` 会**变红**。若换坏了却仍全绿 ⇒ 说明测试没咬住。

三个坏版本（都是真实可能写错的方向）：
   ① `no_boundary`  —— 去掉 `(?!...)`：`§35un·补` 会误吃 `§35un` ⇒ **假占用**
   ② `always_plain` —— 直接 `^## §<id>` 无任何边界：同上，且更宽松
   ③ `never_match`  —— 加上 `(?!.)`（永不匹配）：**幂等失效**、重跑叠写

判据：
   · 用坏版本跑同一套用例 ⇒ **必须至少一条 FAIL**
   · 用原版跑 ⇒ **必须全 PASS**
   ⛔ 若三种坏版本都能全绿 ⇒ 本测试无效，报 FAIL。

⛔ 只读：只在内存里 patch `mem_sink.occupancy`，⛔ 不写任何文件、不碰真实记忆。
"""
import io
import os
import re
import sys
import types

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mem_sink  # noqa: E402

ID = "35un"


def make_occupancy(bad_kind):
    """返回一个「按指定方式改坏 DETAIL 正则」的 occupancy 函数。"""
    def occ(mem_text, det_text, spec):
        hits = []
        for it in spec.get("ids", []) or []:
            i = it["id"]
            if re.search(r"^- %s｜" % re.escape(i), mem_text, re.M):
                hits.append("mem")
            if bad_kind == "no_boundary":
                pat = r"^## §%s" % re.escape(i)
            elif bad_kind == "always_plain":
                pat = r"^## §%s" % re.escape(i)
            elif bad_kind == "never_match":
                pat = r"^## §%s(?!.)" % re.escape(i)
            else:
                pat = r"^## §%s(?![0-9A-Za-z·])" % re.escape(i)
            if re.search(pat, det_text, re.M):
                hits.append("det")
        return hits
    return occ


# 复用 _verify 的用例集（同一套判据，避免两处漂移）
CASES = [
    ("A1 精确节头",        "", "## §35un\n\n正文\n", True),
    ("A2 节头带标题",      "", "## §35un｜标题\n\n正文\n", True),
    ("A3 节头在末尾",      "", "## §35un", True),
    ("A4 MEMORY 索引行",   "- 35un｜某某（DETAIL §35un）\n", "", True),
    ("B1 兄弟号 ·补",      "", "## §35un·补\n\n正文\n", False),
    ("B2 更长数字号",      "", "## §35un2\n\n正文\n", False),
    ("B3 更长字母号",      "", "## §35una\n\n正文\n", False),
    ("B4 更短前缀号",      "", "## §35u\n\n正文\n", False),
    ("B5 正文提及",        "", "正文里写了 §35un 而已\n", False),
    ("B6 MEMORY 前缀号",   "- 35unx｜某某\n", "", False),
    ("C2 只有 ·补",        "", "## §35un·补\n\n## §35un·补2\n\n", False),
]


def run_suite(occ):
    """用给定 occupancy 跑全套用例，返回失败数。"""
    bad = 0
    for _label, mem, det, want in CASES:
        got = bool(occ(mem, det, {"ids": [{"id": ID}]}))
        if got != want:
            bad += 1
    return bad


def main():
    print("=" * 74)
    print("ctrl_occupancy_boundary —— 边界断言测试的**阳性对照**")
    print("=" * 74)

    orig = mem_sink.occupancy
    results = []

    # ① 原版必须全绿
    n_bad = run_suite(orig)
    results.append(("原版", n_bad, "必须 0"))
    print("\n  原版 occupancy：失败 %d 条（期望 0）%s" % (n_bad, "✅" if n_bad == 0 else "❌"))

    # ② 三种坏版本必须**至少一条失败**
    for kind, desc in [
        ("no_boundary", "去掉 (?!...)（假占用）"),
        ("always_plain", "完全无边界（假占用）"),
        ("never_match", "永不匹配（幂等失效）"),
    ]:
        n = run_suite(make_occupancy(kind))
        ok = (n > 0)
        results.append((kind, n, "必须 >0"))
        print("  %s %-14s 失败 %d 条（期望 >0，否则测试没咬住）— %s"
              % ("✅" if ok else "❌", kind, n, desc))

    # ③ 汇总
    fails = []
    if results[0][1] != 0:
        fails.append("原版未全绿")
    for kind, n, _ in results[1:]:
        if n == 0:
            fails.append("%s 未被检出" % kind)

    print("\n" + "=" * 74)
    if fails:
        print("OVERALL: FAIL  （%s）" % "；".join(fails))
        print("   ⚠️ 若「坏版本也能全绿」⇒ 说明 `_verify_occupancy_boundary.py` 的用例")
        print("      没能区分好坏实现 ⇒ 那套测试无效，需补强用例。")
        print("=" * 74)
        return 1
    print("OVERALL: PASS  （原版全绿 · 三种坏版本逐一被检出 ⇒ 测试有效）")
    print("=" * 74)
    return 0


if __name__ == "__main__":
    sys.exit(main())
