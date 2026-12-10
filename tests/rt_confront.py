#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/rt_confront.py —— 终极对质段（ch3_ultimate_confront）真机全流程验证。
副本跑：splashscreen → jump ch3_ultimate_confront；choice 屏自动选第一项；
记录到达 ch3_final_scene 即通过。"""
import os, shutil, subprocess, sys, time

# 确保 tests/ 目录在 Python 路径中
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_confront")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

import sys
## 2026-11-21 第二十一刀：统一启动层（崩溃重试 + 校正 cwd=SDK 目录），见 tools/run_with_retry.py
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import install_retry_patch
install_retry_patch()

RESULT = "confront_result.txt"

# 🔴 注入探针：覆盖默认 splashscreen，直接 jump 到对质段
PROBE = open(os.path.join(HERE, "zz_rt_confront_probe.rpy"), encoding="utf-8").read()

from _probe_helpers import (probe_ignore, isolate_probe_saves, link_or_copy,
                            break_copy, probe_fixture_rpy)


def build():
    # 1. 完全删除旧副本
    if os.path.exists(RT):
        ps_command = f'Remove-Item -Recurse -Force "{RT}" -ErrorAction SilentlyContinue'
        subprocess.run(["powershell", "-Command", ps_command], capture_output=True)
        time.sleep(0.5)

    # 2. 创建根目录
    os.makedirs(RT, exist_ok=True)

    # 3. 拷贝主目录
    shutil.copytree(SRC, DST, ignore=probe_ignore, dirs_exist_ok=True, copy_function=link_or_copy)
    isolate_probe_saves(DST, tag="confront")

    # 4. 单独刷新 script/ 子目录
    script_src = os.path.join(SRC, "game", "script")
    script_dst = os.path.join(DST, "game", "script")
    if os.path.exists(script_src):
        shutil.copytree(script_src, script_dst,
                        dirs_exist_ok=True, ignore=probe_ignore, copy_function=break_copy)

    # 5. 注入探针脚本
    with open(os.path.join(DST, "game", "zz_rt_confront.rpy"), "w", encoding="utf-8") as f:
        f.write(probe_fixture_rpy() + "\n" + PROBE)

    # 6. 强制删除所有 persistent 文件和 .rpyc 缓存
    def delete_all_persistent_and_cache():
        deleted_count = 0
        for root, dirs, files in os.walk(RT):
            if "saves" in dirs:
                saves_path = os.path.join(root, "saves")
                try:
                    shutil.rmtree(saves_path, ignore_errors=True)
                    deleted_count += 1
                except Exception as e:
                    print(f"Failed to delete {saves_path}: {e}")
                continue
            for f in files:
                if f.startswith("persistent") or f.endswith(".rpyc"):
                    fp = os.path.join(root, f)
                    try:
                        os.remove(fp)
                        deleted_count += 1
                    except Exception as e:
                        print(f"Failed to delete {fp}: {e}")
        print(f"Total deleted: {deleted_count} files/dirs")

    delete_all_persistent_and_cache()

    # 7. 验证删除结果
    remaining = []
    for root, dirs, files in os.walk(RT):
        for f in files:
            if f.startswith("persistent") or f.endswith(".rpyc"):
                remaining.append(os.path.join(root, f))
    if remaining:
        print(f"WARNING: {len(remaining)} files still exist:")
        for rf in remaining[:5]:
            print(f"  {rf}")

    # 8. 创建空的 saves 目录
    saves_dir = os.path.join(RT, "saves")
    os.makedirs(saves_dir, exist_ok=True)


def run():
    env = dict(os.environ)
    env["RENPY_PATH_TO_SAVES"] = os.path.join(RT, "saves")
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    try:
        p = subprocess.run([SDK, DST], env=env, cwd=os.path.dirname(SDK),
                          timeout=180, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return p.stdout.decode("utf-8", "replace") if p.stdout else ""
    except subprocess.TimeoutExpired as e:
        return (e.stdout or b"").decode("utf-8", "replace")


def main():
    build()
    out = run()

    # 检查运行时错误
    bad = []
    for fname in ("errors.txt", "traceback.txt"):
        p = os.path.join(DST, "game", fname)
        if os.path.exists(p):
            content = open(p, encoding="utf-8").read()
            if content.strip():
                bad.append((fname, content[:1200]))

    # 读取执行序列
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

    # 验证关键节点
    chain = ["ch3_ultimate_confront", "ch3_final_scene"]
    missing = [x for x in chain if x not in seq]
    if not missing:
        print("判定: PASS（对质段全链可达）")
        return 0

    print("缺失环节:", missing)
    print("判定: FAIL")
    print("\n=== Ren'Py 输出尾部 ===")
    for line in out.splitlines()[-30:]:
        print(line)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
