#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/rt_s04_ch03judge.py —— EP-03 S04 · ch03 判据对齐 真机路由验证（半自动）

目的（验收 S04-1/2/3）：
  在真机 Ren'Py store 内验证「ch3_dual_memory 依历史判据 _is_w2_or_more / _is_w3_or_more 路由」：
    · week_ever_reached=1（新存档）→ 两标志均 False → 落 ch3_final_scene（无回归）
    · week_ever_reached=2            → _is_w2_or_more=True → 落 ch3_dual_memory_play
    · week_ever_reached=3（三周目）  → _is_w3_or_more=True → 落 ch3_final_scene（N6′ 表决内置于此）

手法（沿用 tools/_verify_pipeline.py 的「副本取证」）：
  1. 复制 YYZA/ → tests/_rt_s04/YYZA/
  2. 注入 game/zz_rt_s04.rpy：用 config.label_overrides 把 ch3_final_scene /
     ch3_dual_memory_play 重定向到探针 label，逐一跳 ch3_dual_memory 并记录落点，
     结果写 tests/_rt_s04/YYZA/rt_s04_results.txt，然后 renpy.quit()
  3. 真实 YYZA/ 一字不改
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_s04")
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

RESULTS_NAME = "rt_s04_results.txt"

PROBE = r'''# EP-03 S04 · ch03 判据路由真机验证（副本专用，非交付剧本）
init python:
    _S4WEEKS = [1, 2, 3]
    _S4IDX = 0
    _S4HIT = []
    _S4LOG = []

    def _s4_apply():
        persistent.week_ever_reached = _S4WEEKS[_S4IDX]
        store._is_w2_or_more = (persistent.week_ever_reached >= 2)
        store._is_w3_or_more = (persistent.week_ever_reached >= 3)

    config.label_overrides = dict(config.label_overrides or {})
    config.label_overrides["ch3_final_scene"] = "_s4_final"
    config.label_overrides["ch3_dual_memory_play"] = "_s4_dualplay"

label splashscreen:
    $ _s4_apply()
    jump ch3_dual_memory

label _s4_final:
    $ _S4HIT.append("final")
    jump _s4_after

label _s4_dualplay:
    $ _S4HIT.append("dualplay")
    jump _s4_after

label _s4_after:
    python:
        import os
        _week = _S4WEEKS[_S4IDX]
        _hit = _S4HIT[-1] if _S4HIT else "?"
        _expect = {1: "final", 2: "dualplay", 3: "final"}[_week]
        _ok = (_hit == _expect)
        if _week == 1:
            _ok = _ok and (store._is_w2_or_more is False) and (store._is_w3_or_more is False)
        elif _week == 2:
            _ok = _ok and (store._is_w2_or_more is True) and (store._is_w3_or_more is False)
        elif _week == 3:
            _ok = _ok and (store._is_w2_or_more is True) and (store._is_w3_or_more is True)
        _S4LOG.append(("PASS" if _ok else "FAIL")
                      + " | week=%d route=%s (expect %s) flags=%s/%s"
                      % (_week, _hit, _expect,
                         store._is_w2_or_more, store._is_w3_or_more))
        if _S4IDX < len(_S4WEEKS) - 1:
            _S4IDX += 1
            _S4HIT = []
            _s4_apply()
            renpy.jump("ch3_dual_memory")
        else:
            _out = os.path.join(config.basedir, "rt_s04_results.txt")
            with open(_out, "w", encoding="utf-8") as _f:
                _f.write("\n".join(_S4LOG) + "\n")
            renpy.quit()
'''


from _probe_helpers import probe_ignore, isolate_probe_saves


def build():
    # 复用已存在的副本（避免 rmtree 触发宿主批量删除保护）；仅首次做整树拷贝。
    # 如需强制刷新：先手动删除 tests/_rt_s04 再运行。
    os.makedirs(RT, exist_ok=True)
    if not os.path.exists(DST):
        shutil.copytree(
            SRC, DST,
            ignore=probe_ignore)
        isolate_probe_saves(DST, tag="s04-ch03judge")
    # 始终用最新剧本刷新副本的 script/（保证测的是当前源码）
    shutil.copytree(os.path.join(SRC, "game", "script"),
                    os.path.join(DST, "game", "script"),
                    dirs_exist_ok=True,
                    ignore=probe_ignore)
    with open(os.path.join(DST, "game", "zz_rt_s04.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)


def run():
    env = dict(os.environ)
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    try:
        p = subprocess.run([SDK, DST], env=env, cwd=os.path.dirname(SDK), timeout=120,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        return (e.stdout or b"").decode("utf-8", "replace")


def main():
    build()
    out = run()
    rfile = os.path.join(DST, RESULTS_NAME)
    if not os.path.exists(rfile):
        print("X 未生成结果文件，splashscreen 可能未执行。Ren'Py 尾部输出：")
        print("\n".join(out.splitlines()[-25:]))
        return 1
    lines = [l for l in open(rfile, encoding="utf-8").read().splitlines() if l.strip()]
    npass = sum(1 for l in lines if l.startswith("PASS"))
    nfail = sum(1 for l in lines if l.startswith("FAIL"))
    print("=" * 62)
    print("EP-03 S04 · ch03 判据路由 真机验证")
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
