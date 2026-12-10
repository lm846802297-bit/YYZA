#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/rt_week_inherit.py —— 三周目存档继承真机实测（待办 13① 补跑，2026-09-19）

背景：13①「三周目存档继承真机实测」此前被并行会话 `game/_ui_shot_probe.rpy`
      语法错误阻塞（Ren'Py 无法启动，连副本跑都进不去）。探针修复确认后，
      本脚本在**真实 Ren'Py 引擎**内验证「persistent 跨档继承 / run state 存档隔离」
      这条 ADR-007 §3.4 核心路径。

手法（沿用 tests/rt_week_persistent.py 的 copy-and-run 副本取证，零污染正式项目）：
  1. 复制 YYZA/ → tests/_rt_inherit/YYZA（排除 saves/cache）
  2. 注入 game/zz_rt_inherit.rpy：定义 label splashscreen，在真机 store 内按
     YYZA_RTI_STAGE 执行两阶段断言，结果追加写 tests/_rt_inherit/YYZA/rt_inherit_results.txt，
     然后 renpy.quit()
  3. 两阶段均用 RENPY_PATH_TO_SAVES=tests/_rt_inherit/saves 隔离 —— persistent 文件
     只在隔离目录读写，正式 %APPDATA%\\RenPy\\WingedDarkness-1788970333/persistent 零接触

阶段（=两轮独立真机启动）：
  A (w3)    ：模拟三周目达成 E6 → record_ending_reached("E6", 3)：
              断言 week_ever_reached=3 / locked_features 两键 True / achieved_endings 含 E6
              / 幂等（不重复入列）/ 只升不降
  B (verify)：全新进程重启（模拟新存档/新周目，persistent 文件由 A 落盘）：
              断言 persistent 三键继承（=3 / 全 True / 含 E6）+ week_count 重置=1
              （run state 不跨档）+ check_week3_unlocked()=True（继承解锁）

用法：python tests/rt_week_inherit.py      # 退出码 0 = 全 PASS；证据 tests/_rt_inherit/YYZA/rt_inherit_results.txt
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_inherit")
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

RESULTS_NAME = "rt_inherit_results.txt"
SAVEBASE = os.path.join(RT, "saves")

PROBE = r'''# 三周目存档继承真机探针（副本专用，非交付剧本；由 tests/rt_week_inherit.py 生成）
init python:
    import os as _os

label splashscreen:
    python:
        import os as _os
        _stage = _os.environ.get("YYZA_RTI_STAGE", "")
        _out = _os.path.join(config.basedir, "rt_inherit_results.txt")

        def _ck(name, cond):
            with open(_out, "a", encoding="utf-8") as _f:
                _f.write(("PASS" if cond else "FAIL") + " | " + name + "\n")

        if _stage == "w3":
            # ---- A：模拟三周目达成 E6（先归零到已知状态，保证可重复）----
            persistent.week_ever_reached = 1
            persistent.locked_features = {"week_2_dual_memory": False, "week_3_true_ending": False}
            persistent.achieved_endings = []
            record_ending_reached("E6", 3)
            _ck("A 三周目 E6@3 week_ever_reached=3", persistent.week_ever_reached == 3)
            _ck("A 三周目 locked_features 两键 True",
                persistent.locked_features.get("week_2_dual_memory") is True and
                persistent.locked_features.get("week_3_true_ending") is True)
            _ck("A 三周目 achieved_endings 含 E6", "E6" in persistent.achieved_endings)
            _n = len(persistent.achieved_endings)
            record_ending_reached("E6", 3)
            _ck("A 幂等（E6 不重复入列）", len(persistent.achieved_endings) == _n)
            record_ending_reached("E1", 1)
            _ck("A 只升不降（仍=3）", persistent.week_ever_reached == 3)
        else:
            # ---- B：全新进程重启 = 新存档/新周目，验证 persistent 跨档继承 ----
            _lf = getattr(persistent, "locked_features", {}) or {}
            _ck("B persistent 继承 week_ever_reached=3", persistent.week_ever_reached == 3)
            _ck("B persistent 继承 locked_features 全 True",
                _lf.get("week_2_dual_memory") is True and _lf.get("week_3_true_ending") is True)
            _ck("B persistent 继承 achieved_endings 含 E6", "E6" in getattr(persistent, "achieved_endings", []))
            _ck("B week_count 重置=1（run state 不跨档）", week_count == 1)
            _ck("B 新档 check_week3_unlocked=True（继承解锁）", check_week3_unlocked() is True)

    $ renpy.quit()
'''


from _probe_helpers import probe_ignore, isolate_probe_saves


def build():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)
    # 排除 _voice_probe.rpy/.rpyc：其 label splashscreen 与注入探针撞名
    # 排除 *.bak/*.rpyc：防止重复标签定义（2026-09-23 修复）
    shutil.copytree(
        SRC, DST,
        ignore=probe_ignore)
    isolate_probe_saves(DST, tag="week-inherit")
    with open(os.path.join(DST, "game", "zz_rt_inherit.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)
    rfile = os.path.join(DST, RESULTS_NAME)
    if os.path.exists(rfile):
        os.remove(rfile)


def run_stage(stage):
    env = dict(os.environ)
    env["YYZA_RTI_STAGE"] = stage
    env["RENPY_PATH_TO_SAVES"] = SAVEBASE   # 注意：8.5.3 认 RENPY_PATH_TO_SAVES，RENPY_SAVE_BASE 会被静默忽略
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    try:
        p = subprocess.run([SDK, DST], env=env, cwd=os.path.dirname(SDK), timeout=120,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode("utf-8", "replace")
        out += "\n[timeout]"
    # 检查副本内是否出现 Ren'Py 错误文件
    for f in ("errors.txt", "traceback.txt"):
        for base in (DST, os.path.join(DST, "game")):
            p = os.path.join(base, f)
            if os.path.exists(p):
                content = open(p, encoding="utf-8").read()
                if content.strip():
                    out += "\n--- {}/{} ---\n{}".format(base, f, content[:1200])
    return out


def main():
    build()
    rfile = os.path.join(DST, RESULTS_NAME)
    all_lines = []
    failed = False
    for stage in ("w3", "verify"):
        out = run_stage(stage)
        if not os.path.exists(rfile):
            print("✗ stage {} 未生成结果文件，splashscreen 可能未执行。Ren'Py 输出尾部：".format(stage))
            print("\n".join(out.splitlines()[-25:]))
            failed = True
            break
        lines = [l for l in open(rfile, encoding="utf-8").read().splitlines() if l.strip()]
        np_ = sum(1 for l in lines if l.startswith("PASS"))
        nf = sum(1 for l in lines if l.startswith("FAIL"))
        print("stage {}: PASS={} FAIL={}".format(stage, np_, nf))
        for l in lines:
            print("   ", l)
        all_lines = lines
        if nf:
            failed = True
        if "timeout" in out or "errors.txt" in out:
            print("⚠ stage {} 存在错误痕迹，见上".format(stage))
            failed = True
    print("=" * 60)
    if failed:
        print("结论：失败")
        return 1
    print("结论：三周目存档继承真机实测全部通过（{} 断言）".format(len(all_lines)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
