#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/_fin_jump_probe.py —— Ren'Py Jump 是否穿过 call_screen 的 try/finally（2026-10-10）

背景：A′ 自由窗的"窗内点卡回 hub"依赖 `start_investigation_phase` 里
      `try: call_screen(...) finally: investigation_window_active = False` 的 active
      标志。点卡 action 是 `Jump(label)`——若 Jump **穿过** finally（active 被提前清成
      False），段尾 `if in_investigation_window()` 恒 False → **窗内点卡误走主线兜底
      （如 d3 点储藏室卡 → 重放问讯段 d3_interview）**＝严重 bug。
      若 Jump **不穿过** finally（active 保持 True），则设计正确（点卡回 hub）。

方法：不依赖点击——用屏 `on "show" action Jump(...)` 在显示瞬间自动 Jump，
      复现"call_screen 内部触发 Jump"的精确路径；用 try/finally 包裹 call_screen，
      finally 里改 store 标志；Jump 目标 label 把标志值写入结果文件。
结果：
      fin_flag=CLEANED  → finally 执行了 → Jump 穿过 → 疑点成立（设计有 bug）
      fin_flag=SET       → finally 未执行 → active 保持 → 设计正确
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
RT = os.path.join(HERE, "_fin_jump_probe")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

PROBE = r'''# Jump-穿过-finally 语义探针（副本专用 · 2026-10-10）
init python:
    import os as _fj_os
    store._fj_log = _fj_os.path.join(_fj_os.path.dirname(_fj_os.path.dirname(config.gamedir)),
                                     "_fin_jump_result.txt")

    def _fj_probe():
        """try/except 包 call_screen——检测 Jump 异常，并**用 flags.rpy 同款双保险判定**
        验证「是 Jump → 不清 active」；else 分支 = 正常 Return 才执行（＝修复模式）。"""
        store._fj_flag = "SET"
        store._fj_exc = ""
        store._fj_verdict = ""
        try:
            renpy.call_screen("_fj_auto_jump_screen")
        except BaseException as _e:
            _chain, _c = [], _e
            while _c is not None and len(_chain) < 6:
                _chain.append(type(_c).__name__)
                _c = getattr(_c, "__cause__", None) or getattr(_c, "__context__", None)
            store._fj_exc = ">".join(_chain) or type(_e).__name__
            # ⛔ 与 flags.rpy start_investigation_phase 完全同款双保险判定
            _is_jump = (getattr(_e, "name", None) == "JumpException"
                        or type(_e).__name__ == "JumpException"
                        or type(_e).__name__.endswith("JumpException"))
            store._fj_verdict = "JUMP_CLEARED_ACTIVE" if not _is_jump else "JUMP_KEPT_ACTIVE"
            raise
        else:
            store._fj_flag = "CLEANED"  # 仅正常 Return 走这里

screen _fj_auto_jump_screen():
    # 不需要点击：显示即 Jump（复现 call_screen 内部触发 Jump 的路径）
    on "show" action Jump("_fj_target")
    add Solid("#101010")
    timer 8.0 action Jump("_fj_timeout")  # 兜底：8s 未跳则记 timeout

label splashscreen:
    $ _fj_probe()
    # 若 Jump 从 call_screen 内部抛出，下面这行不会执行（或 finally 未执行时会执行）
    $ store._fj_flag = "NO_JUMP(" + str(store._fj_flag) + ")"
    jump _fj_report

label _fj_timeout:
    jump _fj_report

label _fj_target:
    # 走到这里说明 Jump 成功从 call_screen 内部触发
    $ store._fj_flag = "JUMPED_" + str(store._fj_flag)
    jump _fj_report

label _fj_report:
    python:
        with open(store._fj_log, "w", encoding="utf-8") as _f:
            _f.write("%s|%s|%s" % (store._fj_flag,
                                  getattr(store, "_fj_exc", ""),
                                  getattr(store, "_fj_verdict", "")))
    jump ch1_arrive
'''


def main():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)

    from _probe_helpers import probe_ignore, isolate_probe_saves
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    isolate_probe_saves(DST, tag="fin-jump")

    with open(os.path.join(DST, "game", "zz_fj_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)

    watch = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in watch}

    # 定时观察型（旧写法 Popen+sleep+poll+kill）→ 统一层：崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=15, attempts=3, verbose=True)

    crashed = False
    for f in watch:
        now = os.path.getmtime(f) if os.path.exists(f) else 0
        if now > before[f]:
            crashed = True
            print("!!! 崩溃写入 %s：" % os.path.basename(f))
            print(open(f, encoding="utf-8", errors="replace").read()[:2000])

    result_file = None
    for cand in (os.path.join(RT, "_fin_jump_result.txt"), os.path.join(DST, "_fin_jump_result.txt")):
        if os.path.exists(cand):
            result_file = cand
            break

    if crashed:
        print("Jump-finally 探针：崩溃（探针自身错误，结果无效）")
        return 1
    if not result_file:
        print("Jump-finally 探针：未生成结果（探针未执行到 report）")
        return 1

    val = open(result_file, encoding="utf-8").read().strip()
    print("结果值：%s" % val)
    _parts = val.split("|")
    _flag = _parts[0] if _parts else ""
    _exc = _parts[1] if len(_parts) > 1 else ""
    _verdict = _parts[2] if len(_parts) > 2 else ""
    if _flag == "JUMPED_SET" and _verdict == "JUMP_KEPT_ACTIVE":
        print("✅ 判定：try/except 双保险修复模式有效——Jump 被识别为「不清 active」，")
        print("   正常 Return 才清 False（＝A′ 窗内点卡回 hub 设计正确）。")
        print("   Jump 异常链：%s" % (_exc or "(无)"))
        return 0
    if _flag == "JUMPED_SET" and _verdict == "JUMP_CLEARED_ACTIVE":
        print("🔴 判定：双保险判定**误判**——真 Jump 被当成普通异常清了 active")
        print("   （Ren'Py 异常类型已变／判定失效）→ Bug#55 复发，须改判定")
        return 1
    if _flag == "CLEANED":
        print("🔴 判定：flag 被清（走了 else＝正常 Return 语义）——Jump 未穿透，探针路径可能未走到")
        return 1
    print("⚠ 判定：未触发 Jump（flag=%s）——探针路径未走到，结果无效" % _flag)
    return 1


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