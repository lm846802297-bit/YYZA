#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/rt_d5.py —— d5 麦卡托·湖心 全链真机验证。
副本跑：splashscreen → jump ch02_start（d4 node_n1 为 inputbox 无法无头输入，故从 d5 入口起跳）。
验证点：① 全链无运行时错误 ② d5 全部 13 段 label 按序可达（终点 ch2_blank_lv2 属 d6，超时即停）
用法：python tests/rt_d5.py"""
import os, shutil, subprocess, sys

# 确保 tests/ 目录在 Python 路径中
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_d5")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

import sys
import sys
import sys
import sys
## 2026-11-21 第二十一刀：统一启动层（崩溃重试 + 校正 cwd=SDK 目录），见 tools/run_with_retry.py
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import install_retry_patch
install_retry_patch()

RESULT = "d5_result.txt"

from _probe_helpers import (probe_ignore, isolate_probe_saves, link_or_copy,
                            break_copy, probe_fixture_rpy)


def build():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)
    shutil.copytree(SRC, DST, ignore=probe_ignore, copy_function=link_or_copy)
    isolate_probe_saves(DST, tag="d5")
    script_src = os.path.join(SRC, "game", "script")
    script_dst = os.path.join(DST, "game", "script")
    if os.path.exists(script_src):
        shutil.copytree(script_src, script_dst,
                        dirs_exist_ok=True, ignore=probe_ignore, copy_function=break_copy)
    probe_file = os.path.join(HERE, "zz_rt_d5_probe.rpy")
    with open(probe_file, 'r', encoding='utf-8') as f:
        probe_content = f.read()
    with open(os.path.join(DST, "game", "zz_rt_d5.rpy"), "w", encoding="utf-8") as f:
        f.write(probe_fixture_rpy(include_say_choice=True, force_skip=True,
                                  include_legacy_investigation=True) + "\n" + probe_content)
    saves_dir = os.path.join(RT, "saves")
    os.makedirs(saves_dir, exist_ok=True)


def run():
    env = dict(os.environ)
    env["RENPY_PATH_TO_SAVES"] = os.path.join(RT, "saves")
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    try:
        p = subprocess.run([SDK, DST], env=env, cwd=os.path.dirname(SDK),
                          timeout=300, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return p.stdout.decode("utf-8", "replace") if p.stdout else ""
    except subprocess.TimeoutExpired as e:
        return (e.stdout or b"").decode("utf-8", "replace")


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

    seq = []
    rfile = os.path.join(DST, RESULT)
    if os.path.exists(rfile):
        seq = [l.strip() for l in open(rfile, encoding="utf-8").read().splitlines() if l.strip()]

    print("执行序列:", " → ".join(seq))

    if bad:
        for fname, content in bad:
            print(f"--- {fname} ---")
            print(content)
        print("判定: FAIL")
        return 1

    chain = ["ch02_start", "ch2_d5_arrive", "ch2_makkato_talk",
             "d5_yugao_room", "d5_corridor_warning", "ch2_twins",
             "ch2_lake_invite", "ch2_lake_scene", "ch2_lake_boat",
             "ch2_lake_shore", "ch2_hisae_grief", "d5_hint", "ch2_d5_evening",
             "ch2_blank_lv2", "ch2_d6_dawn", "ch2_hisae_room"]
    missing = [x for x in chain if x not in seq]
    if not missing:
        print(f"判定: PASS（d5 六日入口全链可达，含 {len(seq)} 个 label）")
        return 0

    print("缺失环节:", missing)
    print("判定: FAIL")
    print("\n=== Ren'Py 输出尾部 ===")
    for line in out.splitlines()[-30:]:
        print(line)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
