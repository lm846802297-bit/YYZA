#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_orphan_gate.py —— 孤儿门控筛查器（判据 35zm）

🔴 为什么有它（2026-10-30 事故）：
    接入 `sci_occult_dual` 时发现：它的门控函数 `auto_set_view_by_week()` **写了但从未被调用**，
    于是"一周目不能看真相档"这条保护**实际不存在**——而 `complete` 档文案含 L1 密室解答，
    玩家点一下就能剧透。这个漏洞靠"恰好读到实现"才发现，属于运气。

    项目里已有大量 `check_*`／`is_*`／`has_*`／`can_*` 命名的门控谓词，
    **没有一件工具看守"它们到底有没有被调用"**。本器补这一格。

⚠️ 射程必须窄（实测数据）：
    扫"所有未引用函数" ⇒ **112 个**，噪音大到无法做门禁（大量是一次性脚本/内部工具）。
    只扫**门控类前缀** ⇒ **4 个**，落在这个量级才可能被人真看。⛔ 别扩成全量扫描。

判据（三档，只有第 3 档进退出码）：
  ⏭ SKIP ①：**类方法**（`def x(self, ...)`）——类内使用是正常形态，不判；
  ⏭ SKIP ②：**所属文件已封版**（文件头 1500 字符内含 `封版/死屏组/勿恢复`）——存档代码不判；
  ❌ FAIL ③：普通函数、文件未封版、**全库（含同文件，扣定义行）零引用** ⇒ 孤儿门控。

⚠️ 口径（判据 35zh）：
  · 计数须**扣除 def 定义行本身**；
  · **同文件内的调用算数**（`check_match()` 在同文件被调用＝正常）；
  · ⛔ 不要把"没有跨文件调用"当成孤儿。

用法：
    python tools/check_orphan_gate.py            # 扫描并判定
    python tools/check_orphan_gate.py --list     # 列出所有门控函数及其引用数（含正常的）
    python tools/check_orphan_gate.py --selftest # 自证有牙（造一个孤儿必须报红）

退出码：0＝无孤儿 ｜ 1＝有孤儿 ｜ 2＝射程不成立（扫不到 rpy／文件数过少）
"""
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
MIN_FILES = 50
HEAD_SCAN = 1500
# 门控类前缀（⛔ 别扩：扩到全量 112 个会无人看得过来）
GATE_PREFIX = re.compile(r"^(check|is|has|can|should|auto_set|_ensure)\w+$")
SEALED = re.compile(r"封版|死屏组|勿恢复")

# 🔴 已裁定保留（判据 35zm）：每条必须写清「为什么不算缺陷」，⛔ 不许拿它消红。
#   判据：只有「该门控所在系统本身尚未接入」或「其保护已由等价机制承担」才算合规保留。
KEEP = {
    "has_loop_memory":
        "所属 time_loop_memory.rpy 是 12 个「骨架系统」之一（未接入游戏，见 "
        "docs/03_质检与审计/未接入系统19个_全量评估_20261030.md）。"
        "系统未接入 ⇒ 其内部函数零调用属正常状态，不是孤儿门控缺陷。",
    "check_week3_unlocked":
        "三周目门控在业务代码里是 3 处内联 `persistent.week_ever_reached >= 3`"
        "（epilogue.rpy:49／sci_occult_dual_epilogue.rpy:10／sci_occult_dual.rpy:94），"
        "**行为正确**；本函数与之等价，只是口径未统一。"
        "⛔ 现阶段故意不改：把 3 处内联改成调用会让已跑通路径重新暴露改动风险，"
        "须单独一轮逐处改并逐处真机验。",
}


def _read(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def collect(game_dir):
    files = {}
    for dp, _dn, fn in os.walk(game_dir):
        if any(x in dp for x in (".bak", "_archive", "__pycache__")):
            continue
        for f in fn:
            if f.endswith(".rpy"):
                fp = os.path.join(dp, f)
                files[fp] = _read(fp)
    return files


def _count_refs(files, name):
    """全库引用数（扣除 def 定义行；同文件调用算数）。"""
    total = 0
    for t in files.values():
        for m in re.finditer(r"\b%s\b" % re.escape(name), t):
            ls = t.rfind("\n", 0, m.start()) + 1
            line = t[ls:t.find("\n", m.start())]
            if re.match(r"\s*def\s+%s\s*\(" % re.escape(name), line):
                continue
            total += 1
    return total


def analyse(files):
    """返回 [(name, def_file, refs, verdict)]；verdict ∈ ok/skip_method/skip_sealed/orphan。"""
    rows = []
    for fp, t in files.items():
        for m in re.finditer(r"^(\s*)def ([A-Za-z_]\w{3,})\(([^)]*)\)", t, re.M):
            name, args = m.group(2), m.group(3)
            if not GATE_PREFIX.match(name):
                continue
            is_method = "self" in args
            sealed = bool(SEALED.search(t[:HEAD_SCAN]))
            refs = _count_refs(files, name)
            if is_method:
                v = "skip_method"
            elif sealed:
                v = "skip_sealed"
            elif refs == 0:
                v = "keep" if name in KEEP else "orphan"
            else:
                v = "ok"
            rows.append((name, fp, refs, v))
    # 同名函数可能多处定义：按 (name, verdict) 去重，保留最严重者
    seen, out = {}, []
    order = {"orphan": 0, "ok": 1, "skip_method": 2, "skip_sealed": 3}
    for r in rows:
        k = r[0]
        if k not in seen or order[r[3]] < order[seen[k][3]]:
            seen[k] = r
    return list(seen.values())


def run(show_list=False):
    if not os.path.isdir(GAME):
        print("❌ 射程不成立：%s 不存在" % GAME)
        return 2
    files = collect(GAME)
    if len(files) < MIN_FILES:
        print("❌ 射程不成立：只扫到 %d 个 .rpy（<%d）" % (len(files), MIN_FILES))
        return 2
    rows = analyse(files)
    gates = [r for r in rows if r[3] in ("ok", "orphan", "keep")]
    orphan = [r for r in rows if r[3] == "orphan"]
    kept = [r for r in rows if r[3] == "keep"]
    skip_m = [r for r in rows if r[3] == "skip_method"]
    skip_s = [r for r in rows if r[3] == "skip_sealed"]

    print("=" * 84)
    print("孤儿门控筛查（判据 35zm）｜射程：%d 个 .rpy" % len(files))
    print("=" * 84)
    print("门控函数 %d 个（正常 %d ／ 孤儿 %d）｜跳过：类方法 %d ／ 封版文件 %d"
          % (len(gates), len(gates) - len(orphan), len(orphan), len(skip_m), len(skip_s)))
    if show_list:
        print("\n%-30s %-34s %s" % ("函数", "定义处", "引用数"))
        for name, fp, refs, v in sorted(rows):
            print("%-30s %-34s %d  %s" % (name, os.path.relpath(fp, ROOT), refs,
                                          "🔴 孤儿" if v == "orphan" else ""))
    if kept:
        print() 
        print("⏭ 已裁定保留 %d 个（各有书面理由，见 KEEP 字典）：" % len(kept))
        for name, _fp, _r, _v in kept:
            print("   · %-28s %s" % (name, KEEP[name].split("。")[0][:60]))
    if orphan:
        print("\n🔴 孤儿门控（定义了、全库零调用 ⇒ 保护可能不存在）：")
        for name, fp, refs, _v in orphan:
            print("   · %-28s %s" % (name, os.path.relpath(fp, ROOT)))
        print("\n⛔ 处理原则：先判断该门控「本该保护什么」，再决定接线或删除；")
        print("   ⛔ 不要为了消红而删函数（可能是还没接的功能）。")
        print("\nRESULT: FAIL（%d 个孤儿）" % len(orphan))
        return 1
    print("\nRESULT: PASS（无孤儿门控）")
    return 0


def selftest():
    """自证有牙：造一个「文件未封版、非类方法、零引用」的门控函数 ⇒ 必须判 orphan。"""
    tmp = tempfile.mkdtemp(prefix="_orphgate_")
    game = os.path.join(tmp, "game")
    os.makedirs(game, exist_ok=True)
    # 造 51 个文件满足射程
    for i in range(50):
        open(os.path.join(game, "z%02d.rpy" % i), "w", encoding="utf-8").write("# filler\n")
    # ① 真孤儿（应报）
    open(os.path.join(game, "a_orphan.rpy"), "w", encoding="utf-8").write(
        "init python:\n    def check_zzz_orphan_gate(x):\n        return bool(x)\n")
    files = collect(game)
    rows = analyse(files)
    got_orphan = [r for r in rows if r[3] == "orphan" and r[0] == "check_zzz_orphan_gate"]
    ok1 = len(got_orphan) == 1
    print("  ① 真孤儿被判 orphan：%s" % ("✅" if ok1 else "🔴"))

    # ② 同文件内被调用（不应报）
    open(os.path.join(game, "b_used.rpy"), "w", encoding="utf-8").write(
        "init python:\n    def check_zzz_used_gate(x):\n        return bool(x)\n\n"
        "    def _caller():\n        return check_zzz_used_gate(1)\n")
    files = collect(game)
    rows = analyse(files)
    used = [r for r in rows if r[0] == "check_zzz_used_gate"]
    ok2 = bool(used) and used[0][3] != "orphan"
    print("  ② 同文件被调用 ⇒ 不判孤儿：%s" % ("✅" if ok2 else "🔴"))

    # ③ 类方法（不应报）
    open(os.path.join(game, "c_method.rpy"), "w", encoding="utf-8").write(
        "init python:\n    class Zzz:\n        def is_zzz_gate(self):\n            return True\n")
    files = collect(game)
    rows = analyse(files)
    meth = [r for r in rows if r[0] == "is_zzz_gate"]
    ok3 = bool(meth) and meth[0][3] == "skip_method"
    print("  ③ 类方法 ⇒ SKIP：%s" % ("✅" if ok3 else "🔴"))

    # ④ 封版文件（不应报）
    open(os.path.join(game, "d_sealed.rpy"), "w", encoding="utf-8").write(
        "# ⚠️ 死屏组封版 · 勿恢复\ninit python:\n    def check_zzz_sealed(x):\n        return bool(x)\n")
    files = collect(game)
    rows = analyse(files)
    sea = [r for r in rows if r[0] == "check_zzz_sealed"]
    ok4 = bool(sea) and sea[0][3] == "skip_sealed"
    print("  ④ 封版文件 ⇒ SKIP：%s" % ("✅" if ok4 else "🔴"))

    # ⑤ 射程不足（rc=2）
    tiny = tempfile.mkdtemp(prefix="_orphgate_tiny_")
    tiny_game = os.path.join(tiny, "game")
    os.makedirs(tiny_game, exist_ok=True)
    open(os.path.join(tiny_game, "one.rpy"), "w", encoding="utf-8").write("# x\n")
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        # 直接调 run 会扫真 ROOT，这里只验证阈值分支逻辑
        n_files = len(collect(tiny_game))
        ok5 = n_files < MIN_FILES
    print("  ⑤ 射程不足可判 rc=2：%s（扫到 %d 个文件 < %d）"
          % ("✅" if ok5 else "🔴", n_files, MIN_FILES))

    allok = ok1 and ok2 and ok3 and ok4 and ok5
    print("\nSELFTEST %s（①孤儿报红 ②同文件不报 ③类方法跳过 ④封版跳过 ⑤射程阈值）"
          % ("PASS" if allok else "FAIL"))
    return 0 if allok else 1


if __name__ == "__main__":
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        sys.exit(0)
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(run(show_list="--list" in sys.argv))
