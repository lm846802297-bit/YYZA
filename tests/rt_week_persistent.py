#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/rt_week_persistent.py —— EP-03 S05 · 周目 persistent 真机功能测试（半自动）

思路（沿用 tools/_verify_pipeline.py 的「副本取证」手法，真实 YYZA/ 一字不改）：
  1. 复制 YYZA/ → tests/_rt/YYZA/
  2. 注入 game/zz_rt_week.rpy：定义 label splashscreen，在**真机 Ren'Py store** 内
     执行 S01/S02/S03 的断言，结果写入 tests/_rt/YYZA/rt_week_results.txt，然后 renpy.quit()
  3. 启动 renpy.exe（SDL dummy 驱动优先），读取结果文件，聚合 PASS/FAIL
  4. 把结果复制到 tests/rt_week_results.txt（证据留档），PASS 时退出码 0

覆盖（对 EP-03 验收）：
  · S01 persistent 键默认值（week_ever_reached=1 / locked_features 两键 False）
  · S02 check_week2/3_unlocked、record_ending_reached（含：E6@3 全 True、幂等、只升不降）
  · S03 flags.record_ending(layer, week) 包装（含：max_layer_ever / achieved_endings 无回归、缺省取 store.week_count）

说明：RT-3/4/5（跨存档、读档回退）需真机存/读档交互，见 tests/roundtrip_week.md 的
      半自动步骤；本脚本覆盖其中可由函数级真机断言的部分。
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt")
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

RESULTS_NAME = "rt_week_results.txt"

SPLASH = r'''# EP-03 S05 · 真机功能测试注入（副本专用，非交付剧本；由 tests/rt_week_persistent.py 生成）
init python:
    _RT_LOG = []

label splashscreen:
    python:
        import os as _os

        # ---- 归零到已知状态（不依赖磁盘 persistent 残留，保证可重复）----
        persistent.week_ever_reached = 1
        persistent.locked_features = {"week_2_dual_memory": False, "week_3_true_ending": False}
        persistent.achieved_endings = []
        persistent.max_layer_ever = 0

        def _ck(name, cond):
            _RT_LOG.append(("PASS" if cond else "FAIL") + " | " + name)

        # ===== S01 默认值 =====
        _ck("S01 week_ever_reached 默认=1", persistent.week_ever_reached == 1)
        _ck("S01 locked_features 两键存在且 False",
            persistent.locked_features.get("week_2_dual_memory") is False and
            persistent.locked_features.get("week_3_true_ending") is False)

        # ===== S02 check_* 基线（w1）=====
        _ck("S02 w1 check_week2=False", check_week2_unlocked() is False)
        _ck("S02 w1 check_week3=False", check_week3_unlocked() is False)

        # ===== S02 record_ending_reached("E6", 3) =====
        record_ending_reached("E6", 3)
        _ck("S02 E6@3 week_ever_reached=3", persistent.week_ever_reached == 3)
        _ck("S02 E6@3 achieved_endings 含 E6", "E6" in persistent.achieved_endings)
        _ck("S02 E6@3 both locked True",
            persistent.locked_features["week_2_dual_memory"] is True and
            persistent.locked_features["week_3_true_ending"] is True)
        _ck("S02 w3 check_week2=True", check_week2_unlocked() is True)
        _ck("S02 w3 check_week3=True", check_week3_unlocked() is True)

        # S02 幂等：重复调用不产生重复 ending
        _n = len(persistent.achieved_endings)
        record_ending_reached("E6", 3)
        _ck("S02 幂等（ending 不重复）", len(persistent.achieved_endings) == _n)

        # S02 只升不降：低周目结局不拉低历史最高
        record_ending_reached("E1", 1)
        _ck("S02 week_ever_reached 只升不降(=3)", persistent.week_ever_reached == 3)

        # ===== S03 flags.record_ending(layer, week) 包装（无回归）=====
        persistent.achieved_endings = []
        persistent.max_layer_ever = 0
        record_ending(2, 2)
        _ck("S03 record_ending(2,2) max_layer_ever=2", persistent.max_layer_ever == 2)
        _ck("S03 record_ending(2,2) achieved 含 2", 2 in persistent.achieved_endings)
        _ck("S03 record_ending(2,2) dual=True", persistent.locked_features["week_2_dual_memory"] is True)
        record_ending(5, 2)
        _ck("S03 record_ending(5,2) max_layer_ever=5", persistent.max_layer_ever == 5)
        record_ending(2, 2)
        _ck("S03 record_ending 幂等（无重复）", persistent.achieved_endings.count(2) == 1)

        # S03 缺省 week -> 取 run state store.week_count
        week_count = 3
        persistent.week_ever_reached = 1
        record_ending(5)   # 不传 week
        _ck("S03 缺省 week=store.week_count(3)", persistent.week_ever_reached == 3)

        # ---- 写结果 ----
        _out = _os.path.join(config.basedir, "rt_week_results.txt")
        with open(_out, "w", encoding="utf-8") as _f:
            _f.write("\n".join(_RT_LOG) + "\n")

    $ renpy.quit()
'''


from _probe_helpers import probe_ignore, isolate_probe_saves


def build():
    if os.path.exists(RT):
        shutil.rmtree(RT)
    os.makedirs(RT, exist_ok=True)
    # 2026-09-19 清障：排除 _voice_probe.rpy —— 该并行会话探针（09-17）定义了
    # `label splashscreen:`，与注入的 zz_rt_week.rpy 撞名，报
    # "The label splashscreen is defined twice"（曾阻塞全部 copy-and-run 真机探针）。
    # 它是 flag 惰性探针（YYZA_VOICE_PROBE 未设时 0 副作用），排除后副本行为零影响。
    # 2026-09-23 扩展：同步排除 .bak/.rpyc 防止标签重复定义
    shutil.copytree(
        SRC, DST,
        ignore=probe_ignore)
    isolate_probe_saves(DST, tag="week-persistent")
    with open(os.path.join(DST, "game", "zz_rt_week.rpy"), "w", encoding="utf-8") as f:
        f.write(SPLASH)


def run():
    # 注意：不要强制 SDL_VIDEODRIVER=dummy —— Ren'Py 的 gl 渲染器在 dummy 驱动下会静默退出；
    # dev 运行会短暂开窗，splashscreen 会立即 renpy.quit()。cwd 必须为 SDK 目录（依赖 lib/）。
    env = dict(os.environ)
    # 2026-09-19：隔离 saves/persistent。注意 Ren'Py 8.5.3 认 RENPY_PATH_TO_SAVES（非 RENPY_SAVE_BASE，
    # 后者会被静默忽略→persistent 落到 %APPDATA%/RenPy/WingedDarkness-1788970333 污染正式存档）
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
    print("=" * 60)
    print("EP-03 S05 · 周目 persistent 真机功能测试")
    print("  PASS=%d  FAIL=%d" % (npass, nfail))
    for l in lines:
        print("   ", l)
    print("=" * 60)
    if nfail or npass == 0:
        print("结论：失败")
        return 1
    print("结论：全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
