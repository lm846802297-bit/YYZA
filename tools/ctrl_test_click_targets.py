#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_test_click_targets.py —— check_test_click_targets.py 的阳性对照（2026-12-15）

三段式：
  ① 基线：跑检查器，必须 rc=0（零疑似）；
  ② 注入：把 N4 往返回归里的「〔再翻翻手账〕」改成错字「〔再翻翻手帐〕」⇒ 检查器必须 rc=1 且点名该条；
  ③ 还原：按备份回写，md5 必须与注入前一致，再跑必须回到 rc=0。

⛔ 只改 tests/ 下的这一个文本，不碰剧本、不碰玩家存档。任何一段不符合预期即 rc=1。

用法：python -X utf8 tools/ctrl_test_click_targets.py
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys

# 子进程跑检查器时必须是 UTF-8：父端 encoding= 只管解码，不改子进程 stdout 编码
# （判据：check_encoding_guard.py 核 D —— 模块级 setdefault 即合规）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, "tools", "check_test_click_targets.py")
TARGET = os.path.join(ROOT, "tests", "renpy_n4_journal_roundtrip_regression.rpy")
GOOD = "〔再翻翻手账〕"
BAD = "〔再翻翻手帐〕"
BAK = TARGET + ".bak_ctrl_click"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_checker():
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", CHECKER],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main():
    if not os.path.isfile(TARGET):
        print("ERROR: 目标测试文件不存在：%s" % TARGET)
        return 1

    steps = []

    rc, out = run_checker()
    ok = rc == 0
    steps.append(("① 基线 rc=0", ok, "rc=%d" % rc))

    before = md5(TARGET)
    with io.open(TARGET, "r", encoding="utf-8", newline="") as f:
        text = f.read()
    if GOOD not in text:
        print("ERROR: 目标文件里找不到「%s」——夹具已漂移，请更新本对照脚本" % GOOD)
        return 1
    shutil.copy2(TARGET, BAK)
    with io.open(TARGET, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace(GOOD, BAD))

    rc2, out2 = run_checker()
    hit = "疑似笔误" in out2 and BAD in out2 and GOOD in out2
    steps.append(("② 注入错字 rc=1 且点名", rc2 == 1 and hit, "rc=%d hit=%s" % (rc2, hit)))

    with io.open(BAK, "r", encoding="utf-8", newline="") as f:
        restored = f.read()
    with io.open(TARGET, "w", encoding="utf-8", newline="") as f:
        f.write(restored)
    # 备份文件删不掉不该让对照失败（判据 35rd：清理降级为 best-effort）
    try:
        os.remove(BAK)
    except OSError:
        pass
    after = md5(TARGET)
    steps.append(("③ 还原 md5 一致", before == after, "before=%s after=%s" % (before[:12], after[:12])))

    rc3, _ = run_checker()
    steps.append(("④ 还原后 rc=0", rc3 == 0, "rc=%d" % rc3))

    print("=" * 70)
    print("ctrl_test_click_targets —— 阳性对照")
    print("=" * 70)
    failed = 0
    for name, ok, detail in steps:
        print("%s  %-26s  %s" % ("✅ PASS" if ok else "❌ FAIL", name, detail))
        if not ok:
            failed += 1
    print("-" * 70)
    if failed:
        print("❌ 阳性对照未通过（%d 段失败）" % failed)
        return 1
    print("✅ 四段全部通过：检查器能抓住「一字之差」，且不误伤基线")
    return 0


if __name__ == "__main__":
    sys.exit(main())