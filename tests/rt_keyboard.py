#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/rt_keyboard.py —— 键盘环 / 焦点环真机回归。

副本跑：splashscreen → store 级断言（键位契约 + focus API + 焦点环捕获 + 键盘导航）
→ 写 rt_keyboard_results.txt → renpy.quit()。用法：python tests/rt_keyboard.py

覆盖（开发进度.md:392「键盘环实跑：按键冲突/焦点环真机回归」）：
  K1 键位映射契约（Tab=历史/S=手帐/F=全屏/F12=截图/Ctrl=快进；toggle_skip 清空）
  K2 focus 模块 API 基础
  K3 focus_ordered(±1) 键盘环移动可执行
  K4 get_focus_rect("default") 焦点环捕获
  K5 help / keyboard_help 渲染无 NameError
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
RT = os.path.join(HERE, "_rt_keyboard")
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

RESULTS_NAME = "rt_keyboard_results.txt"

from _probe_helpers import probe_ignore, isolate_probe_saves


def build():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    isolate_probe_saves(DST, tag="keyboard")
    script_src = os.path.join(SRC, "game", "script")
    script_dst = os.path.join(DST, "game", "script")
    if os.path.exists(script_src):
        shutil.copytree(script_src, script_dst,
                        dirs_exist_ok=True, ignore=probe_ignore)
    probe_file = os.path.join(HERE, "zz_rt_keyboard_probe.rpy")
    with open(probe_file, "r", encoding="utf-8") as f:
        probe_content = f.read()
    with open(os.path.join(DST, "game", "zz_rt_keyboard.rpy"), "w", encoding="utf-8") as f:
        f.write(probe_content)
    saves_dir = os.path.join(RT, "saves")
    os.makedirs(saves_dir, exist_ok=True)


def run():
    env = dict(os.environ)
    env["RENPY_PATH_TO_SAVES"] = os.path.join(RT, "saves")
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    try:
        p = subprocess.run([SDK, DST], env=env, cwd=os.path.dirname(SDK), timeout=180,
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
    print("键盘环 / 焦点环真机回归")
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
