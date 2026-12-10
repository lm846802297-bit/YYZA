#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/rt_diagnostic.py —— 诊断探针：测试 persistent 初始化状态"""
import os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_diagnostic")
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


from _probe_helpers import probe_ignore, isolate_probe_saves


def build():
    if os.path.exists(RT):
        subprocess.run(["powershell", "-Command", f'Remove-Item -Recurse -Force "{RT}" -ErrorAction SilentlyContinue'], capture_output=True)
        time.sleep(0.5)

    os.makedirs(RT, exist_ok=True)
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    isolate_probe_saves(DST, tag="diagnostic")

    # 注入诊断探针
    probe = open(os.path.join(HERE, "zz_rt_diagnostic_probe.rpy"), encoding="utf-8").read()
    with open(os.path.join(DST, "game", "zz_rt_diagnostic.rpy"), "w", encoding="utf-8") as f:
        f.write(probe)

    # 删除 persistent 文件和缓存
    for root, dirs, files in os.walk(RT):
        for f in files:
            if f.startswith("persistent") or f.endswith(".rpyc"):
                try:
                    os.remove(os.path.join(root, f))
                except Exception:
                    pass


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

    # 读取诊断日志
    log_path = os.path.join(DST, "persistent_debug.log")
    if os.path.exists(log_path):
        print("=== persistent_debug.log ===")
        print(open(log_path, encoding="utf-8").read())
    else:
        print("诊断日志未生成")

    # 检查运行时错误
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
        return 1

    print("\n=== Ren'Py 输出尾部 ===")
    for line in out.splitlines()[-20:]:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
