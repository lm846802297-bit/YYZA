#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/rt_tab.py —— notebook_3d「重审」页签真机渲染验证。

副本跑：splashscreen → 二周目+前置齐态 → 调 get_journal_pages() 断言页签存在
→ 渲染 notebook_3d_screen/retrial_panel 无 NameError → rt_trigger_dlc 置 notify。
结果写 rt_tab_results.txt，然后 renpy.quit()。用法：python tests/rt_tab.py

覆盖（P1-4 DLC 页签验收）：
  · T1 二周目+前置齐 → rt_has_any/rt_available_ids
  · T2 get_journal_pages() 含 title=重审/kicker=RETRIAL/rt_retrial_list
  · T3 一周目态 → 无重审页签（零吸引/零分母）
  · T4 渲染 notebook_3d_screen（二周目态）→ 无 NameError
  · T5 rt_open_panel → retrial_panel 渲染
  · T6 rt_trigger_dlc → rt_pending_notify
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_tab")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

import sys
import sys
import sys
import sys
import sys
## 2026-11-21 第二十一刀：统一启动层（崩溃重试 + 校正 cwd=SDK 目录），见 tools/run_with_retry.py
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import install_retry_patch
install_retry_patch()

RESULTS_NAME = "rt_tab_results.txt"

from _probe_helpers import (probe_ignore, isolate_probe_saves, link_or_copy,
                            break_copy, probe_fixture_rpy)


def build():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)
    shutil.copytree(SRC, DST, ignore=probe_ignore, copy_function=link_or_copy)
    isolate_probe_saves(DST, tag="tab")
    script_src = os.path.join(SRC, "game", "script")
    script_dst = os.path.join(DST, "game", "script")
    if os.path.exists(script_src):
        shutil.copytree(script_src, script_dst,
                        dirs_exist_ok=True, ignore=probe_ignore, copy_function=break_copy)
    probe_file = os.path.join(HERE, "zz_rt_tab_probe.rpy")
    with open(probe_file, "r", encoding="utf-8") as f:
        probe_content = f.read()
    with open(os.path.join(DST, "game", "zz_rt_tab.rpy"), "w", encoding="utf-8") as f:
        f.write(probe_fixture_rpy() + "\n" + probe_content)
    saves_dir = os.path.join(RT, "saves")
    os.makedirs(saves_dir, exist_ok=True)


def run():
    env = dict(os.environ)
    env["RENPY_PATH_TO_SAVES"] = os.path.join(RT, "saves")
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    try:
        p = subprocess.run([SDK, DST], env=env, cwd=os.path.dirname(SDK), timeout=120,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode("utf-8", "replace")
    return out


def main():
    build()
    out = run()

    bad = []
    for fname in ("errors.txt", "traceback.txt"):
        p = os.path.join(DST, "game", fname)
        if os.path.exists(p):
            content = open(p, encoding="utf-8").read()
            if content.strip():
                bad.append((fname, content[:1200]))
    if bad:
        for fname, content in bad:
            print(f"--- {fname} ---")
            print(content)
        print("判定: FAIL（运行时错误）")
        return 1

    rfile = os.path.join(DST, RESULTS_NAME)
    if not os.path.exists(rfile):
        print("✗ 未生成结果文件，splashscreen 可能未执行。Ren'Py 输出尾部：")
        print("\n".join(out.splitlines()[-25:]))
        return 1
    lines = [l for l in open(rfile, encoding="utf-8").read().splitlines() if l.strip()]
    npass = sum(1 for l in lines if l.startswith("PASS"))
    nfail = sum(1 for l in lines if l.startswith("FAIL"))
    shutil.copyfile(rfile, os.path.join(HERE, RESULTS_NAME))
    print("=" * 62)
    print("notebook_3d「重审」页签真机渲染验证")
    print("  PASS=%d  FAIL=%d" % (npass, nfail))
    for l in lines:
        print("   ", l)
    print("=" * 62)
    if nfail or npass == 0:
        print("结论：失败")
        return 1
    print("结论：全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
