#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/rt_probe_manor.py —— 密室庄 bg 运行时解析探测（副本；诊断用）

目的：确认 ch03.rpy 引用的 bg_manor_* / bg_world_break 在**当前** YYZA 下
      是否已在引擎内注册（EP03-S08 负责声明）。若未注册，scene 该 bg 会在运行时
      报「image ... not defined」。

手法：复制 YYZA → tests/_rt_probe/YYZA；注入 splashscreen：直接 jump ch3_secret_manor
      （该 label 首条可阻塞语句之前即执行 `scene bg_manor_living_day`），运行至多 20s，
      随后检查是否写入 errors.txt / traceback.txt。
      · 若 bg 未注册 → 立即抛错（errors.txt 出现）
      · 若已注册 → 继续到第一句对白并阻塞（20s 后被终止，无 errors.txt）
"""
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import run_renpy_for, KIND_WINDOW  # noqa: E402  统一定时观察层

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_probe")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

PROBE = r'''# 密室庄 bg 运行时解析探测（副本专用）
init python:
    config.label_overrides = dict(config.label_overrides or {})

label splashscreen:
    jump ch3_secret_manor
'''


from _probe_helpers import (probe_ignore, isolate_probe_saves, link_or_copy,
                            probe_fixture_rpy)


def main():
    if os.path.exists(RT):
        shutil.rmtree(RT)
    os.makedirs(RT, exist_ok=True)
    shutil.copytree(SRC, DST, ignore=probe_ignore, copy_function=link_or_copy)
    isolate_probe_saves(DST, tag="manor")
    with open(os.path.join(DST, "game", "zz_rt_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(probe_fixture_rpy() + "\n" + PROBE)

    watch = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in watch}

    # 定时观察型（旧写法 Popen+sleep+poll+kill）：走统一层——崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=20, attempts=3, verbose=True)
    alive = _rr.kind == KIND_WINDOW

    hit = False
    for f in watch:
        now = os.path.getmtime(f) if os.path.exists(f) else 0
        if now > before[f]:
            hit = True
            print("!!! 写入 %s：" % os.path.basename(f))
            print(open(f, encoding="utf-8", errors="replace").read()[:2000])
    print("进程启动后 %s" % ("仍在运行（20s 未退出）" if alive else "已退出"))
    print("结论：密室庄 bg 运行时%s" % ("未注册（scene 抛错）" if hit else "已注册（无错误报告）"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
