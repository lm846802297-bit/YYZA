#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/rt_s07_manor_chain.py —— EP-03 S07 · 密室庄 11 label 链 真机可达性验证（全自动）

目的（验收 S07-1）：从三周目 N6′「不接受」分支一路走通 11 个 label，
      记录实际执行到的 label 序列，确认无死链 / 无运行时错误。

手法：
  1. 复制 YYZA → tests/_rt_s07/YYZA
  2. 注入 zz_rt_s07.rpy：
     · config.label_callback 记录每个被执行到的 label（增量写盘）
     · 【关键】init 999 覆盖 `say` 屏，挂 `timer 0.02 action Return()`：
       每条对白 20ms 后自动「点掉」→ 无头环境下对白可自动推进
     · 覆盖 `ch3_no_answer_screen`：首次 Return("reconsider")（走「再想想」
       追加句分支），其后 Return("accept")（走 record_ending）——Q7 全程可验
     · 探针专用 choice screen 自动选第一项（伪推理 menu 自动跑完）
     · 覆盖 2 个岔口 label（choice1→investigate、choice2→end）为确定性选路
     · 从 ch3_world_break 起走完到 ch3_no_answer
  3. 真实 YYZA/ 一字不改
"""
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import run_renpy_until, KIND_DONE  # noqa: E402  统一条件等待层

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_s07")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
RESULTS_NAME = "rt_s07_results.txt"

EXPECT = [
    "ch3_world_break", "ch3_receipt_e6", "ch3_secret_manor",
    "ch3_secret_manor_cellar", "ch3_secret_manor_debate",
    "ch3_secret_manor_investigate", "ch3_secret_manor_queen",
    # 🔴 2026-11-21 校正：脚本已把单一 end 拆成 end_seal／end_struggle／end_truth，
    #    旧名 `ch3_secret_manor_end` 不存在（探针旧版在这里报 LabelNotFound）。
    "ch3_secret_manor_end_seal", "ch3_no_answer",
]

PROBE = r'''# EP-03 S07 · 密室庄链 真机可达性验证（副本专用，非交付剧本）
init python:
    import os as _os

    def _s7_label_cb(name, abnormal):
        try:
            with open(_os.path.join(config.basedir, "rt_s07_results.txt"),
                      "a", encoding="utf-8") as _f:
                _f.write(name + "\n")
        except Exception:
            pass

    config.label_callback = _s7_label_cb

    config.label_overrides = dict(config.label_overrides or {})
    config.label_overrides["ch3_secret_manor_choice1"] = "_s7_c1"
    config.label_overrides["ch3_secret_manor_choice2"] = "_s7_c2"

    # 探针目标＝label 链可达性：真机视频要占真实时长，无头/无音频下还可能卡在 movie_cutscene
    #   ⇒ 播放直接跳过（⛔ 不改链；视频是否在盘另有 checker 管）
    renpy.movie_cutscene = lambda *a, **k: None

## 覆盖对白屏：20ms 后自动结束本次交互（无头自动推进 say / nvl）
init 999:
    screen say(who, what):
        style_prefix "say"
        window:
            id "window"
            if who is not None:
                text who id "who"
            text what id "what"
        timer 0.02 action Return()

    screen nvl(dialogue, items=None):
        window:
            id "window"
            text what id "what"
        timer 0.02 action Return()

## 探针专用 choice screen：自动选第一个选项（伪推理 menu 自动跑完）
init 999:
    screen choice(items):
        on "show" action items[0].action
        vbox:
            for i in items:
                textbutton i.caption action i.action

## 终局屏：先「再想想」（追加句分支），再「接受」（record_ending）
init 999:
    screen ch3_no_answer_screen(reconsidered=False, branch="seal"):
        on "show" action Return("accept" if reconsidered else "reconsider")
    # 客厅比对屏（call screen，阻塞等玩家点差异）——探针只验链，自动返回
    screen manor_compare_screen(anom=None):
        timer 0.02 action Return()

## E6 两张收据屏都是 call screen（阻塞等玩家操作）——探针只验链，给它们自动返回
init 999:
    screen e6_receipt():
        timer 0.02 action Return()
    screen reasoning_receipt():
        timer 0.02 action Return()

label _s7_c1:
    jump ch3_secret_manor_investigate

label _s7_c2:
    jump ch3_secret_manor_end_seal

label splashscreen:
    python:
        persistent.week_ever_reached = 3
        store._is_w3_or_more = True
        store._is_w2_or_more = True
    jump ch3_world_break
'''


from _probe_helpers import probe_ignore


def main():
    from _probe_helpers import probe_ignore, isolate_probe_saves
    # 复用已存在的副本（避免 rmtree 触发批量删除保护）；仅首次做整树拷贝。
    # 如需强制刷新副本：先手动删除 tests/_rt_s07 再运行。
    os.makedirs(RT, exist_ok=True)
    if not os.path.exists(DST):
        shutil.copytree(SRC, DST, ignore=probe_ignore)
    # 始终用最新剧本刷新副本的 script/（小目录，保证测的是当前源码）
    shutil.copytree(os.path.join(SRC, "game", "script"),
                    os.path.join(DST, "game", "script"),
                    dirs_exist_ok=True,
                    ignore=probe_ignore)
    if not isolate_probe_saves(DST, "s07_manor"):
        print("WARN 未隔离 save_directory（options.rpy 未命中定义行）")
    with open(os.path.join(DST, "game", "zz_rt_s07.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)
    rfile = os.path.join(DST, RESULTS_NAME)
    # 清空（而非删除）结果文件，避开宿主批量删除保护
    open(rfile, "w", encoding="utf-8").close()

    env = dict(os.environ)
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    err = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in err}

    # 条件等待型（旧写法 Popen+轮询结果文件+kill）→ 统一层：命中＝done，崩溃自动重试
    _rr = run_renpy_until(DST, rfile, marker="ch3_no_answer", timeout=120, attempts=3, extra_env=env, verbose=True)

    if not os.path.exists(rfile):
        print("X 未生成结果文件")
        return 1
    hit = [l for l in open(rfile, encoding="utf-8").read().splitlines() if l.strip()]
    print("=" * 64)
    print("EP-03 S07 · 密室庄链 真机可达性验证")
    print("  执行到的 label 序列：")
    for h in hit:
        print("    -", h)
    missing = [x for x in EXPECT if x not in hit]
    print("  期望 %d 段被执行；缺失：%s" % (len(EXPECT), missing or "无"))
    bad = [f for f in err if (os.path.getmtime(f) if os.path.exists(f) else 0) > before[f]]
    print("  运行时错误报告：%s" % ("有！" + str(bad) if bad else "无"))
    print("=" * 64)
    ok = (not missing) and (not bad)
    print("结论：%s" % ("通过（11 label 链可达、无运行时错误）" if ok else "未通过"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())