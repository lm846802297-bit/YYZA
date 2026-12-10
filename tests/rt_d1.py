#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/rt_d1.py —— RT_d1「九点的发现」+ MR_L1_001「九点前后」真机功能验证。

副本跑：splashscreen → 直接在真机 store 内做 B1-B6 断言（mr_*/rt_* 引擎公开 API），
结果写 rt_d1_results.txt，然后 renpy.quit()。用法：python tests/rt_d1.py

覆盖（对 P1-4 MR_L1_001 验收）：
  · B1 MR_L1_001 数据完整性（fragments 乱序/line 不重复/奖励）
  · B2 RT_d1_sequence 数据完整性（targets/overturn 恰1 correct/reconclusion/奖励）
  · B3 门控（周目门 + C_九点的发现 前置齐 → rt_available_ids/rt_has_any）
  · B4 MR_L1_001 判定路径（书写序 failed / 正确序 exact 发奖 / 幂等）
  · B5 RT_d1 判定路径（书写序 failed / 错击穿 partial / 对击穿 exact 发奖 / 幂等）
  · B6 触发接线（call rt_trigger_dlc → rt_pending_notify）

注意：探针只测 RT_d1/MR_L1_001 运行时正确性；d3/d5/d6/L3/U2/U4 已有各自探针（rt_d3.py/rt_d5.py）。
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
RT = os.path.join(HERE, "_rt_d1")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

import sys
import sys
## 2026-11-21 第二十一刀：统一启动层（崩溃重试 + 校正 cwd=SDK 目录），见 tools/run_with_retry.py
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import install_retry_patch
install_retry_patch()

RESULTS_NAME = "rt_d1_results.txt"

from _probe_helpers import (probe_ignore, isolate_probe_saves, link_or_copy,
                            break_copy, probe_fixture_rpy)


def build():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)
    shutil.copytree(SRC, DST, ignore=probe_ignore, copy_function=link_or_copy)
    isolate_probe_saves(DST, tag="d1")
    # script/ 单独刷新（增量）
    script_src = os.path.join(SRC, "game", "script")
    script_dst = os.path.join(DST, "game", "script")
    if os.path.exists(script_src):
        shutil.copytree(script_src, script_dst,
                        dirs_exist_ok=True, ignore=probe_ignore, copy_function=break_copy)
    # 注入探针
    probe_file = os.path.join(HERE, "zz_rt_d1_probe.rpy")
    with open(probe_file, "r", encoding="utf-8") as f:
        probe_content = f.read()
    with open(os.path.join(DST, "game", "zz_rt_d1.rpy"), "w", encoding="utf-8") as f:
        f.write(probe_fixture_rpy() + "\n" + probe_content)
    # 隔离 saves
    saves_dir = os.path.join(RT, "saves")
    os.makedirs(saves_dir, exist_ok=True)


def run():
    # 注意：不强制 SDL_VIDEODRIVER=dummy（gl 渲染器在 dummy 下会静默退出）；
    # dev 运行会短暂开窗，splashscreen 会立即 renpy.quit()。cwd 必须为 SDK 目录。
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

    # 先查运行时错误（errors.txt / traceback.txt）——有错即 FAIL，不误读结果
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
    # 留档
    shutil.copyfile(rfile, os.path.join(HERE, RESULTS_NAME))
    print("=" * 62)
    print("RT_d1「九点的发现」+ MR_L1_001「九点前后」真机功能验证")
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
