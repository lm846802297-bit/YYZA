#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_archive_refs.py —— `tools/check_archive_refs.py` 的沙箱式阳性对照（判据 35oq 机制化）

做法：
  · 镜像一个**真实归档件**（被移走脚本：归档目录内、`tools/` 根无同名）＋一个活代码文件；
  · 基线：活代码零引用 ⇒ rc=0；
  · 注入：在活代码文件尾追加一条 `subprocess.run(...)` 指向该归档件 ⇒ 期望 rc 0→1
    且命中「真调用」（证明门禁真能判红，⛔ 不是空转）。

⛔ 全程只改沙箱副本，真实工程零写入。

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATE = "check_archive_refs.py"
# 真实归档件（被移走：tools/ 根无同名）＋ 活代码注入点（沙箱内会被镜像）
# 🔴 2026-11-06 修复：原先写死 `_archive_products_20261020/_slim_memory_manual.py`，
#    该归档目录退役后对照件直接「输入不存在」崩溃（check_gate_controls 判「对照件崩溃」硬红）。
#    ⇒ 改为运行时从现存归档区取第一个 `.py`，归档再改名/退役也不会崩；
#      找不到时给一行可读原因并 rc=1，⛔ 不留 Traceback（判据 35oq 机制化）。
_THIS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_THIS)


def _pick_archive():
    """返回 (归档脚本相对仓库根路径, 归档目录相对路径)；无归档 ⇒ (None, None)。"""
    import glob
    for pat in ("tools/_archive_legacy_checkers_*", "tools/_archive*", "tools/probes_archive"):
        for d in sorted(glob.glob(os.path.join(_ROOT, pat))):
            if not os.path.isdir(d):
                continue
            pys = sorted(f for f in os.listdir(d) if f.endswith(".py"))
            if pys:
                rel_f = os.path.relpath(os.path.join(d, pys[0]), _ROOT).replace(os.sep, "/")
                rel_d = os.path.relpath(d, _ROOT).replace(os.sep, "/")
                return rel_f, rel_d
    return None, None


ARCH_FILE, ARCH_DIR = _pick_archive()
if not ARCH_FILE:
    print("🔴 对照件输入不存在：现存归档区里找不到任何 .py（对照无法成立）")
    sys.exit(1)
LIVE_FILE = "tools/check_lint.py"

INJECT = (
    "\n"
    "# ctrl 注入：活代码对「被移走脚本」的真调用（判据 35oq）\n"
    'subprocess.run([sys.executable, r"%s"])\n' % ARCH_FILE
)

sys.exit(run_control(
    gate=GATE,
    files=[ARCH_FILE, LIVE_FILE],
    injections=[{"rel": LIVE_FILE, "append": INJECT}],
    expect=["真调用"],
    args=["--archive-root", ARCH_DIR],
    note="镜像 1 归档件＋1 活代码；注入真调用 ⇒ rc 0→1",
    base_rc=None, mut_rc_delta=1, base_allow_fail=True,
))
