#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：check_probe_save_isolation.py（判据 ⑳）。

三例：
① 混合夹具（1 已隔离＋1 未隔离）⇒ rc=1 且点名未隔离者
② 全隔离夹具 ⇒ rc=0
③ 空扫描面 ⇒ rc=2（⛔ 不许当绿）
"""
import os
import subprocess
import sys
import tempfile

from safe_rmtree import cleanup_safe

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_probe_save_isolation.py")

GOOD = '''SRC = "YYZA"
DST = "sandbox/YYZA"
shutil.copytree(SRC, DST, ignore=None)
from _probe_helpers import isolate_probe_saves
isolate_probe_saves(DST, "good")
'''
BAD = '''SRC = "YYZA"
DST = "sandbox/YYZA"
shutil.copytree(SRC, DST, ignore=None)
'''


def run(root):
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    ok = True
    tmp = tempfile.mkdtemp(prefix="ctrl_psi_")
    try:
        mixed = os.path.join(tmp, "mixed")
        os.makedirs(mixed)
        open(os.path.join(mixed, "good_probe.py"), "w", encoding="utf-8").write(GOOD)
        open(os.path.join(mixed, "bad_probe.py"), "w", encoding="utf-8").write(BAD)
        rc, out = run(mixed)
        c1 = (rc == 1 and "bad_probe.py" in out and "good_probe.py" not in
              out.split("RESULT")[0].split("未隔离")[1])
        print("① 混合夹具 rc=%s 点名bad=%s → %s" % (rc, "bad_probe.py" in out, "PASS" if c1 else "FAIL"))
        ok = ok and c1

        clean = os.path.join(tmp, "clean")
        os.makedirs(clean)
        open(os.path.join(clean, "good_probe.py"), "w", encoding="utf-8").write(GOOD)
        rc2, out2 = run(clean)
        print("② 全隔离夹具 rc=%s → %s" % (rc2, "PASS" if rc2 == 0 else "FAIL"))
        ok = ok and rc2 == 0

        empty = os.path.join(tmp, "empty")
        os.makedirs(empty)
        rc3, out3 = run(empty)
        print("③ 空扫描面 rc=%s（应 2）→ %s" % (rc3, "PASS" if rc3 == 2 else "FAIL"))
        ok = ok and rc3 == 2
    finally:
        cleanup_safe(tmp, on_fail="warn")

    print("CTRL: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
