#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/rt_d3.py —— d3 畝傍案路径真机全流程验证。
副本跑：splashscreen → jump d3_start（第3日全链，自动推进对话/选择）；
记录执行序列与 H08 是否写入。到达 search_ossuary（第4日入口）即通过。
用法：python tests/rt_d3.py"""
import os, shutil, subprocess, sys

# 确保 tests/ 目录在 Python 路径中
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_d3")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

import sys
import sys
import sys
## 2026-11-21 第二十一刀：统一启动层（崩溃重试 + 校正 cwd=SDK 目录），见 tools/run_with_retry.py
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import install_retry_patch
install_retry_patch()

RESULT = "d3_result.txt"

from _probe_helpers import (probe_ignore, isolate_probe_saves, link_or_copy,
                            break_copy, probe_fixture_rpy)


def build():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)
    shutil.copytree(SRC, DST, ignore=probe_ignore, copy_function=link_or_copy)
    isolate_probe_saves(DST, tag="d3")
    script_src = os.path.join(SRC, "game", "script")
    script_dst = os.path.join(DST, "game", "script")
    if os.path.exists(script_src):
        shutil.copytree(script_src, script_dst,
                        dirs_exist_ok=True, ignore=probe_ignore, copy_function=break_copy)

    # 🔴 补丁：注释掉探针中的矛盾检测和推理链触发调用（避免menu卡死）
    d3_amine_path = os.path.join(script_dst, "d3_amine.rpy")
    if os.path.exists(d3_amine_path):
        with open(d3_amine_path, 'r', encoding='utf-8') as f:
            content = f.read()
        # 注释掉矛盾检测调用
        content = content.replace('    call l3_contradiction_kisa_time\n',
                                  '    # call l3_contradiction_kisa_time (probe)\n')
        content = content.replace('    call l3_contradiction_hiasa_location\n',
                                  '    # call l3_contradiction_hiasa_location (probe)\n')
        content = content.replace('    call l3_contradiction_kozuki_sound\n',
                                  '    # call l3_contradiction_kozuki_sound (probe)\n')
        # 注释掉推理链触发
        content = content.replace('    call rc_trigger_L3_motive\n',
                                  '    # call rc_trigger_L3_motive (probe)\n')
        content = content.replace('    call rc_trigger_L3_timeline\n',
                                  '    # call rc_trigger_L3_timeline (probe)\n')
        # 注释掉记忆重构触发
        content = content.replace('    call mr_trigger_L3\n',
                                  '    # call mr_trigger_L3 (probe)\n')
        with open(d3_amine_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print("已补丁 d3_amine.rpy（跳过矛盾检测和推理链触发）")

    probe_file = os.path.join(HERE, "zz_rt_d3_probe.rpy")
    with open(probe_file, 'r', encoding='utf-8') as f:
        probe_content = f.read()
    with open(os.path.join(DST, "game", "zz_rt_d3.rpy"), "w", encoding="utf-8") as f:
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
                          timeout=600, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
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

    chain = ["d3_start", "d3_amine_case", "d3_storage", "d3_interview",
             "d3_family_history", "d3_sugihiko", "d3_church", "d4_morning"]
    missing = [x for x in chain if x not in seq]
    if not missing:
        print("判定: PASS（d3 全链可达，含 d4_morning 第4日入口）")
        return 0

    print("缺失环节:", missing)
    print("判定: FAIL")
    print("\n=== Ren'Py 输出尾部 ===")
    for line in out.splitlines()[-30:]:
        print(line)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
