#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_clue_semantics.py —— `check_clue_semantics.py` 的**沙箱式阳性对照**
（判据 35u／35fq／35ln；2026-10-17 随 scan_forms 等价变换〔960 次重编译 → 5 通用
预编译 pattern，8.3s→0.43s〕同批建立）

为什么必须有
----------------------------------------------------------------------------
本器射程＝全库 .rpy 的 5 种线索登记形态。2026-10-17 的提速改造把「逐 cid×5 形态
动态拼 pattern」反转为「5 个通用 pattern 一次扫描＋按 (reg序×形态序×位置序) 重组」——
这正是最容易被「提速改错语义」的形态（顺序／边界／E 形态取首中）。
⇒ 等价性已由**双实跑 stdout 逐字节 diff** 证明（.bak_prefast vs 新版，2310B 全同）；
本对照补另一半：**注入已知违规，断言仍必被命中**（防恒绿＝35ek／35fh）。

⚠️ 登记归属（判据 35lr）：`check_clue_semantics.py` 在 checkers.json 是 `kind:screen`
⇒ 其对照**不进**元门禁 check_gate_controls ⑤（⑤ 只实跑 kind=gate 的对照）。
本文件＝手动/本对照自跑；⛔ 勿将其塞进 UNSAFE_REAL_WRITERS（本文件是沙箱式、
零真实写入）——同轮 35lr 的 screen 条目教训：危险但不在射程 ⇒ 注释留痕即可。

对照内容（三条红路径各注一组）
----------------------------------------------------------------------------
A. 基线：镜像真实 game ⇒ rc=0（与真实仓库同基线）
B. 注入①语义漂移＋可达性：探针 A 定义 screen、探针 B `show_screen` 引用之
   ⇒ A 为 REACHABLE；A 内 `{"id": "R08", "name": "对照注入的完全无关假名"}`
   与注册表「译名破绽」零语义重合 ⇒ 【1】真漂移＋【2】REACHABLE ⇒ rc=1
C. 注入②玩家面术语：A 内 `add_clue("R08", ..., text="…overlay…")`
   ⇒ 【1b】必须点名 overlay（此路径不改 rc，断言走 stdout）
D. 注入③双层命名前提：A 内 `text "译名破绽被硬编码上屏对照"`
   ⇒ audit_dual_layer 必须报「双层命名前提被打破」
E. 还原：删探针 ⇒ rc 回 0（差分式，防基线被动过）

退出码：0=对照通过 ｜ 1=对照失败（末行含失败台名，判据 35ll）
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe, remove_safe, rmdir_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, "tools", "check_clue_semantics.py")
GAME = os.path.join(ROOT, "YYZA", "game")
SANDBOX_GAME = ("YYZA", "game")
SANDBOX_CHECKER = ("tools", "check_clue_semantics.py")

# 探针 A：screen 定义（被 B 引用 ⇒ REACHABLE）＋三条红路径注入行（全为代码行，非注释）
PROBE_A = (
    "screen _ctrl_cs_probe():\n"
    "    text \"译名破绽被硬编码上屏对照\"\n"
    "    $ add_clue(\"R08\", title=\"对照标题\", text=\"对照注入（overlay）机制的假文案\")\n"
    "    $ _ctrl_cs_dict = {\"id\": \"R08\", \"name\": \"对照注入的完全无关假名\"}\n"
)
PROBE_B = "show_screen _ctrl_cs_probe\n"


def mirror_into(sandbox):
    """镜像真实 game 的 .rpy（跳过 __pycache__/cache/saves）＋ checker 副本。"""
    copied = 0
    for dirpath, dirnames, filenames in os.walk(GAME):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves")]
        for fn in filenames:
            if not fn.endswith(".rpy"):
                continue
            src = os.path.join(dirpath, fn)
            rel = os.path.relpath(src, GAME)
            dst = os.path.join(sandbox, *SANDBOX_GAME, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    dst = os.path.join(sandbox, *SANDBOX_CHECKER)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(CHECKER, dst)
    return copied


def run_in(sandbox):
    """在沙箱里跑真器副本，返回 (rc, stdout)。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run(
        [sys.executable, os.path.join(sandbox, *SANDBOX_CHECKER)],
        capture_output=True, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def main():
    fails = []
    sandbox = tempfile.mkdtemp(prefix="ctrl_clue_sem_")
    pa = os.path.join(sandbox, *SANDBOX_GAME, "_ctrl_cs_probe_a.rpy")
    pb = os.path.join(sandbox, *SANDBOX_GAME, "_ctrl_cs_probe_b.rpy")
    try:
        n = mirror_into(sandbox)

        def ck(name, ok, extra=""):
            print(("  PASS " if ok else "  FAIL ") + name
                  + ((" | " + extra) if extra else ""))
            if not ok:
                fails.append(name)

        print("=" * 88)
        print("阳性对照 · check_clue_semantics.py（沙箱式 35fq／35u；35lr 提速批）")
        print("=" * 88)
        print("  沙箱根：%s" % sandbox)
        print("  镜像 .rpy %d 个（真实仓库零写入）" % n)

        # A. 基线
        rc0, o0 = run_in(sandbox)
        ck("A 基线 rc=0（镜像与真实仓库同基线）", rc0 == 0, "rc=%d" % rc0)

        # B/C/D. 注入三条红路径
        io_mode = "w"
        with open(pa, io_mode, encoding="utf-8", newline="\n") as f:
            f.write("# -*- coding: utf-8 -*-\n" + PROBE_A)
        with open(pb, io_mode, encoding="utf-8", newline="\n") as f:
            f.write("# -*- coding: utf-8 -*-\n" + PROBE_B)
        rc1, o1 = run_in(sandbox)
        ck("B 注入后 rc=1（漂移∩可达 ⇒ 红灯）", rc1 == 1, "rc=%d" % rc1)
        ck("B【1】点名注入假名", "对照注入的完全无关假名" in o1)
        ck("B【1】点名 R08 注册表名", "译名破绽" in o1)
        ck("B【2】分级为 REACHABLE", re.search(r"REACHABLE\s+（\d+ 处）", o1) is not None
           and "_ctrl_cs_probe_a.rpy" in o1)
        ck("C【1b】点名 overlay 术语上屏",
           "术语「overlay」" in o1)
        ck("D 双层命名前提被打破（title 硬编码上屏）",
           "双层命名前提被打破" in o1)

        # E. 还原
        remove_safe(pa)
        remove_safe(pb)
        rc2, o2 = run_in(sandbox)
        ck("E 还原后 rc=0", rc2 == 0, "rc=%d" % rc2)
        ck("E 探针文件已删", not os.path.exists(pa) and not os.path.exists(pb))

        print()
        if fails:
            print("⛔ 阳性对照失败 %d 项：%s" % (len(fails), " / ".join(fails)))
            return 1
        print("✅ 阳性对照通过 —— A 基线 ＋ B/C/D 三红路径全命中 ＋ E 还原回基线"
              "（沙箱式·真实仓库零写入）")
        return 0
    finally:
        cleanup_safe(sandbox)


if __name__ == "__main__":
    sys.exit(main())
