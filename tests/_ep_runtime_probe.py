#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/_ep_runtime_probe.py —— 轻井泽出示物证问询 运行时探针（2026-10-10）

背景：Bug #2 修复（evidence_present_screen 按钮 action 从 Function(renpy.call_screen,…)
改 Show("evidence_pick_screen",…)）——此类"screen 内嵌套 call_screen"错误**静态抓不到**，
headless 点不了屏内按钮，但启动到屏会抛 ui.interact 栈错误。本探针直接：
  splashscreen → call start_evidence_present("d3", ["yamabe","hisae"])
  → 渲染 evidence_present_screen（选人）→ 应不崩（无 traceback）。
  若仍有嵌套 call_screen 残留，进程会在 15s 内写 errors/traceback。
第二阶段在隔离副本中进入 week1_intro，确认首句居中旁白真实显示 say screen，
覆盖 screen sweep 不会触发的 TextSegment 样式解析路径。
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
RT = os.path.join(HERE, "_ep_probe")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

PROBE = r'''# 轻井泽出示问询运行时探针（副本专用 · 2026-10-10）
init python:
    # 探针哨兵：验证 Hide("evidence_pick_screen") 后 present 屏仍在交互
    store._ep_probe_steps = []

init -100 python:
    # 🔴 2026-10-16（判据 35ks）：此前本探针只证明「没写 errors/traceback」＝「不崩」，
    #    屏是否真的被渲染**无证据**。此处加两条证据：
    #    ① label 轨迹（config.label_callbacks）② 每个 interaction 起点查 present 屏是否在屏上。
    import os as _os
    _ep_proof_path = _os.path.join(config.basedir, "_ep_proof.txt")
    def _ep_w(_msg):
        try:
            with open(_ep_proof_path, "a", encoding="utf-8") as _f:
                _f.write(str(_msg) + "\n")
        except Exception:
            pass
    def _ep_label_trace(_name, _abnormal):
        _ep_w("label|%s" % _name)
    config.label_callbacks.append(_ep_label_trace)
    def _ep_interact_trace():
        try:
            _shown = renpy.get_screen("evidence_present_screen") is not None
        except Exception as _e:
            _shown = "ERR:%r" % (_e,)
        _ep_w("interact|present_shown=%s" % _shown)
    config.interact_callbacks.append(_ep_interact_trace)

label splashscreen:
    # 直接进出示屏（选人层）——若 action 仍含 renpy.call_screen 嵌套，此处渲染即崩
    $ ai_config["current_day"] = 3
    $ renpy.call_screen("evidence_present_screen", "d3", ["yamabe", "hisae"])
    # 若玩家点"收起来"（Return）落回此处——但 headless 无法点击；
    # 改用纯渲染验证：直接 Show pick 屏再 Hide，确认 present 屏 interaction 未被穿透
    $ store._ep_probe_steps.append("call_screen_returned")
    jump ch1_arrive

# 独立 label：验证 Show/Hide 语义（Bug #5 修复后防线）
label ep_show_hide_test:
    $ ai_config["current_day"] = 3
    $ renpy.call_screen("evidence_present_screen", "d3", ["yamabe", "hisae"])
    $ store._ep_probe_steps.append("present_still_open_after_test")
    jump ch1_arrive
'''

# P0 首屏回归：真实进入 week1_intro，让 centered 对话通过 say screen 渲染。
# 单纯 screen sweep 不会执行 say screen，因此抓不到 TextSegment 样式解析崩溃。
CENTERED_PROBE = r'''# 居中旁白运行时探针（副本专用）
init -100 python:
    import os as _os
    _centered_proof = _os.path.join(config.basedir, "_centered_proof.txt")
    def _centered_write(_msg):
        with open(_centered_proof, "a", encoding="utf-8") as _f:
            _f.write(str(_msg) + "\n")
    def _centered_label(_name, _abnormal):
        if _name == "week1_intro":
            _centered_write("entered_week1_intro")
    config.label_callbacks.append(_centered_label)
    def _centered_interact():
        if renpy.get_screen("say") is not None:
            _centered_write("say_screen=True")
    config.interact_callbacks.append(_centered_interact)

label splashscreen:
    call week1_intro
    $ renpy.quit()
'''


def main():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)

    from _probe_helpers import probe_ignore, isolate_probe_saves
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    isolate_probe_saves(DST, tag="ep-runtime")

    with open(os.path.join(DST, "game", "zz_ep_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)

    watch = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in watch}

    # 定时观察型（旧写法 Popen+sleep+poll+kill）→ 统一层：崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=15, attempts=3, verbose=True)
    alive = _rr.kind == KIND_WINDOW

    hit = False
    for f in watch:
        now = os.path.getmtime(f) if os.path.exists(f) else 0
        if now > before[f]:
            hit = True
            print("!!! 写入 %s：" % os.path.basename(f))
            print(open(f, encoding="utf-8", errors="replace").read()[:3000])

    # 🔴 2026-10-16（判据 35ks）：判定从「不崩」升级为「证明出示屏真的被渲染上屏」。
    proof = os.path.join(DST, "_ep_proof.txt")
    lines = []
    if os.path.exists(proof):
        lines = [l for l in open(proof, encoding="utf-8", errors="replace").read().splitlines() if l.strip()]
    labels = [l.split("|", 1)[1] for l in lines if l.startswith("label|")]
    inter = [l for l in lines if l.startswith("interact|")]
    shown = [l for l in inter if "present_shown=True" in l]

    if hit:
        print("出示问询屏运行时：崩溃（UI 栈错误，Bug#2 未修净）")
        return 1
    if not lines:
        print("出示问询屏运行时：⚠️ 无证据（未生成 _ep_proof.txt）⇒ 只知「没崩」，⛔ 不能判 PASS")
        return 1
    print("  证据：label 轨迹 %d 个（%s）｜interaction %d 次｜present_shown=True %d 次"
          % (len(labels), ",".join(labels[:6]), len(inter), len(shown)))
    if not shown:
        print("出示问询屏运行时：❌ 未证明 evidence_present_screen 上屏（present_shown 全为假）")
        return 1
    print("出示问询屏运行时：✅ 已证明上屏并渲染（present_shown=True 出现 %d 次）" % len(shown))

    # 第二阶段在同一个隔离副本里进入真正的首日开场，覆盖 say screen 渲染路径。
    probe_path = os.path.join(DST, "game", "zz_ep_probe.rpy")
    with open(probe_path, "w", encoding="utf-8") as f:
        f.write(CENTERED_PROBE)
    probe_bytecode = probe_path + "c"
    if os.path.exists(probe_bytecode):
        os.remove(probe_bytecode)
    centered_proof = os.path.join(DST, "_centered_proof.txt")
    before_centered = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in watch}
    _centered_rr = run_renpy_for(DST, seconds=12, attempts=3, verbose=True)

    centered_hit = False
    for f in watch:
        now = os.path.getmtime(f) if os.path.exists(f) else 0
        if now > before_centered[f]:
            centered_hit = True
            print("!!! 首屏旁白阶段写入 %s：" % os.path.basename(f))
            print(open(f, encoding="utf-8", errors="replace").read()[:3000])
    centered_lines = []
    if os.path.exists(centered_proof):
        centered_lines = [l for l in open(centered_proof, encoding="utf-8", errors="replace").read().splitlines()
                          if l.strip()]
    entered_intro = "entered_week1_intro" in centered_lines
    say_rendered = "say_screen=True" in centered_lines
    if centered_hit or _centered_rr.kind != KIND_WINDOW:
        print("首屏居中旁白运行时：❌ 进程异常或写入错误日志")
        return 1
    if not entered_intro or not say_rendered:
        print("首屏居中旁白运行时：❌ 证据不足（进入序章=%s，say 屏上屏=%s）"
              % (entered_intro, say_rendered))
        return 1
    print("首屏居中旁白运行时：✅ 已进入 week1_intro 并实际显示 say screen")
    return 0


if __name__ == "__main__":
    # 🔴 2026-10-15 全族修复：运行**结束**必须清副本。此前六探针只在**开头**清上一次
    #    的副本 ⇒ 每轮 --runtime 必留 6×≈1.4 GB 于 tests/_xxx（未跟踪未忽略）。
    #    --keep（tools/run_probes.py 透传）时保留副本供调试。
    try:
        _rc = main()
    finally:
        from _probe_helpers import cleanup_probe_copy
        cleanup_probe_copy(RT)
    sys.exit(_rc)
