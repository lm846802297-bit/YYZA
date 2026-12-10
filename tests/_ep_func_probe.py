#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/_ep_func_probe.py —— 轻井泽出示问询 函数级运行时探针（2026-10-10）

前五轮静态/语义排查，这轮补**函数逻辑运行时验证**（headless 直接调函数，不走屏）：
  1) use_evidence_on_person 命中（requires 满足）→ success=True＋U120 入 collected
  2) use_evidence_on_person 防重复 → 第二次 "没有新的发现"
  3) use_evidence_on_person requires 未满足 → False（静默，不写防重复）
  4) use_evidence_on_person 未命中（无关证物）→ False（静默零提示）
  5) _should_show_person_revisit 无前日访问 → 空 list
  6) collect_person_revisits 合并（无 gate 满足 → 空）
  7) EVIDENCE_PRESENT_REACTIONS 结构完整性（运行时读取）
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
RT = os.path.join(HERE, "_ep_func_probe")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

PROBE = r'''# 出示问询函数级运行时探针（副本专用 · 2026-10-10）
init python:
    import os as _ef_os
    store._ep_func_fails = []
    # 🔴 用 config.gamedir（标准 API，指向当前副本 game 目录）；renpy.game 是 module 不可 dirname
    store._EF_LOG = _ef_os.path.join(_ef_os.path.dirname(config.gamedir),
                                     "_ep_func_result.txt")

    def _ef_check(cond, msg):
        if not cond:
            store._ep_func_fails.append(msg)

    def _ef_flush():
        try:
            with open(store._EF_LOG, "w", encoding="utf-8") as _f:
                _f.write("\n".join(store._ep_func_fails) if store._ep_func_fails else "ALL PASS\n")
        except Exception as _e:
            store._ep_func_fails.append("flush err: %r" % (_e,))
            try:
                with open(store._EF_LOG, "w", encoding="utf-8") as _f:
                    _f.write("FLUSH ERR\n")
            except Exception:
                pass

    def _uev(scene, person, ev):
        # use_evidence_on_person 自 2026-10-07 起为纯副作用函数（return None，
        # 避免 screen button Function 返回非 None 导致 modal 卡死）——成功判据改看 collected 副作用。
        _before = len(store.collected)
        use_evidence_on_person(scene, person, ev)
        return len(store.collected) > _before

    def run_ep_func_probe():
        try:
            _f = store._ep_func_fails
            # ---- 0) 结构完整性 ----
            _ef_check("d3" in EVIDENCE_PRESENT_REACTIONS, "缺 d3 反应表")
            _ef_check("yamabe" in EVIDENCE_PRESENT_REACTIONS["d3"], "缺 d3.yamabe")
            _ef_check("hisae" in EVIDENCE_PRESENT_REACTIONS["d3"], "缺 d3.hisae")
            _ef_check("U120" in CLUES, "U120 未注册")
            _ef_check("U126" in CLUES, "U126 未注册")
            # ---- 1) 命中（requires 满足）----
            add_clue("H08", silent=True); add_clue("H18", silent=True)
            _s = _uev("d3", "yamabe", "H08")
            _ef_check(_s, "命中应解锁线索")
            _ef_check("U120" in store.collected, "U120 应入 collected")
            # ---- 2) 防重复（新 API 静默：第二次不应新增线索）----
            _s2 = _uev("d3", "yamabe", "H08")
            _ef_check(not _s2, "防重复：第二次不应新增线索")
            # ---- 3) requires 未满足（缺 H12 → 静默 False）----
            _s3 = _uev("d3", "hisae", "H08")
            _ef_check(not _s3, "requires 未满足应不解锁")
            add_clue("H12", silent=True)
            _s3b = _uev("d3", "hisae", "H08")
            _ef_check(_s3b, "requires 满足后重试应解锁")
            # ---- 4) 未命中（无关证物）----
            add_clue("H04", silent=True)
            _s4 = _uev("d3", "yamabe", "H04")
            _ef_check(not _s4, "未命中应不解锁")
            # ---- 5) P2 追问门控 ----
            _rl = _should_show_person_revisit("d3", "yamabe")
            _ef_check(_rl == [], "无前日访问应空: %r" % (_rl,))
            store.day_window_order["2"] = ["storage_room"]
            store._ef_cfg_backup = dict(ai_config)
            ai_config["current_day"] = 3
            _rl2 = _should_show_person_revisit("d3", "yamabe")  # gate=H38 未持
            _ef_check(_rl2 == [], "gate H38 未持应空")
            add_clue("H38", silent=True)
            _rl3 = _should_show_person_revisit("d3", "yamabe")
            _ef_check(len(_rl3) > 0, "gate 满足+前日访问应非空")
            ai_config.clear(); ai_config.update(store._ef_cfg_backup)
            # 🔴 Bug#28 验证：隔日触发（d2 有记录 → current_day=4，跳过 d3）追问仍应触发；
            #   同日不触发（current_day=3 但无任何前日记录 → 空）。
            store.day_window_order["2"] = ["storage_room"]  # d2 查过储藏室（仍在）
            ai_config["current_day"] = 4
            _rl4 = _should_show_person_revisit("d3", "yamabe")
            _ef_check(len(_rl4) > 0, "Bug#28：隔日（d2→d4）追问应触发（任何前日）")
            ai_config["current_day"] = 3
            store.day_window_order.pop("2", None)  # 清掉前日记录
            _rl5 = _should_show_person_revisit("d3", "yamabe")
            _ef_check(_rl5 == [], "同日（无任何前日记录）应空")
            ai_config.clear(); ai_config.update(store._ef_cfg_backup)
            # ---- 6) collect 合并 ----
            _c = collect_person_revisits("d3", ["yamabe", "hisae"])
            _ef_check(isinstance(_c, list), "collect 应返回 list")
            # ---- 7) J.B. Harold flips 交叉（出示 H18 给山部 → 山部翻版 U127）----
            ai_config["current_day"] = 3
            add_clue("H12", silent=True)  # 日纱 requires [H08,H12] 补 H12
            _s5 = _uev("d3", "yamabe", "H18")
            _ef_check(_s5, "出示 H18 给山部应解锁翻版")
            _ef_check("U127" in store.collected, "flips 应解锁 U127（山部翻版）")
            _ef_check("U128" not in store.collected, "不应误触发其它 flips（U128 属 d4）")
            _s6 = _uev("d3", "yamabe", "H18")
            _ef_check(not _s6, "再出示 H18 防重复不应重复解锁")
            _flip_cnt = sum(1 for k in store.evidence_present_used_log if k[0] == "flip" and k[1] == "d3")
            _ef_check(_flip_cnt == 1, "d3 flip 应恰好 1 次（防重复）: %d" % _flip_cnt)
            # 🔴 Bug#26 验证：勘验屏 reset（清空 evidence_used_log）后，出示屏防重复仍有效——
            #   出示屏用独立 evidence_present_used_log，不受 reset 污染。
            store.evidence_used_log = set()  # 模拟 reset_investigation 清空勘验屏 log
            _s6b = _uev("d3", "yamabe", "H18")
            _ef_check(not _s6b, "勘验屏 reset 后再次出示仍应防重复（Bug#26）")
            _flip_cnt2 = sum(1 for k in store.evidence_present_used_log if k[0] == "flip" and k[1] == "d3")
            _ef_check(_flip_cnt2 == 1, "reset 后 flip 仍应恰好 1 次: %d" % _flip_cnt2)
            ai_config.clear(); ai_config.update(store._ef_cfg_backup)
            # ---- 8) flips 全链验证（d4/d5/d6/d7 各触发一次）----
            #   d4: 出示 H41 给夕颜 → 夕颜翻版 U128（需 H31/H41）
            add_clue("H31", silent=True); add_clue("H41", silent=True)
            ai_config["current_day"] = 4
            _s7 = _uev("d4", "yugao", "H41")
            _ef_check(_s7, "d4 出示 H41 给夕颜应命中: %r" % (_s7,))
            _ef_check("U128" in store.collected, "d4 flips 应解锁 U128（夕颜翻版）")
            ai_config.clear(); ai_config.update(store._ef_cfg_backup)
            #   d5: 出示 H11 给麦卡托 → 麦卡托翻版 U129（需 H11/H47）
            add_clue("H11", silent=True); add_clue("H47", silent=True)
            ai_config["current_day"] = 5
            _s8 = _uev("d5", "makkato", "H11")
            _ef_check(_s8, "d5 出示 H11 给麦卡托应命中: %r" % (_s8,))
            _ef_check("U129" in store.collected, "d5 flips 应解锁 U129（麦卡托翻版）")
            ai_config.clear(); ai_config.update(store._ef_cfg_backup)
            #   d6: 出示 H30 给辻村 → 辻村翻版 U130（Bug#9：requires 已改 [H30,H49]，不需 R05）
            add_clue("H30", silent=True); add_clue("H49", silent=True)
            # ⛔ 不补 R05——验证"d6 真实状态（无 R05）也能出示触发 flip"（Bug#9 死链已修）
            ai_config["current_day"] = 6
            _s9 = _uev("d6", "tsujimura", "H30")
            _ef_check(_s9, "d6 出示 H30 给辻村应命中（Bug#9 修复后，无需 R05）: %r" % (_s9,))
            _ef_check("U130" in store.collected, "d6 flips 应解锁 U130（辻村翻版）")
            ai_config.clear(); ai_config.update(store._ef_cfg_backup)
            #   d7: 出示 R26 给菅彦 → 菅彦翻版 U131（需 R26/H04）
            add_clue("R26", silent=True); add_clue("H04", silent=True)
            ai_config["current_day"] = 7
            _s10 = _uev("d7", "sugihiko", "R26")
            _ef_check(_s10, "d7 出示 R26 给菅彦应命中: %r" % (_s10,))
            _ef_check("U131" in store.collected, "d7 flips 应解锁 U131（菅彦翻版）")
            ai_config.clear(); ai_config.update(store._ef_cfg_backup)
            # ---- 9) 御神乐推理 Trigger（P2 · c3+ 版 · 2026-10-10）----
            #   命中：d3 白粉脸 → deepen＋U132 入 collected
            _t1, _t1r = use_trigger_on_line("d3_interview", "t_whiteface")
            _ef_check(_t1, "Trigger 命中（t_whiteface）应 True")
            _ef_check("U132" in store.collected, "Trigger 命中应解锁 U132")
            #   预算：d3 命中数=2（白粉脸/先进去），扣 1 次后仍 True
            _ef_check(trigger_available("d3_interview"), "预算（1/2）未用尽应 True")
            #   fake 扣错：t_who（这个人是谁）→ 静默 False，但消耗预算（_n 数所有句）
            _t2, _t2r = use_trigger_on_line("d3_interview", "t_who")
            _ef_check(not _t2, "Trigger fake（t_who）应 False（静默）")
            _ef_check(not _t2r, "fake 应无 deepen 文本")
            #   🔴 Bug#36：扣 1 命中+1 fake → _n=2 = 预算 2 → 用尽 → 先进去（第 2 命中）扣不了
            _ef_check(not trigger_available("d3_interview"), "预算用尽（1 命中+1 fake 占满 2/2）应 False")
            #   先进去仍可调（防重复逻辑不挡，但 trigger_available 已 False——menu 不会显示"追问"）
            _t4, _ = use_trigger_on_line("d3_interview", "t_first_in")
            _ef_check(_t4, "直接调 t_first_in 仍命中（逻辑层不挡，UI 层 menu 已消失）")
            _ef_check("U133" in store.collected, "t_first_in 应解锁 U133")
            #   防重复：同 id 再扣 → False（不消耗额外预算）
            _t3, _ = use_trigger_on_line("d3_interview", "t_whiteface")
            _ef_check(not _t3, "Trigger 防重复（同 id 再扣）应 False")
            #   预算用尽后扣（防重复静默，不崩）
            _t5, _ = use_trigger_on_line("d3_interview", "t_who")
            _ef_check(not _t5, "预算用尽后扣（防重复）应 False 不崩")
        except Exception as _exc:
            import traceback as _tb
            store._ep_func_fails.append("probe exc:\n" + _tb.format_exc())
        _ef_flush()

    # 🔴 2026-11-21：改由 start_callbacks 触发，⛔ 不再依赖 splashscreen 标签是否被执行。
    #   实证：同一副本里 splashscreen 有时不跑（结果文件从不生成），加一行打点却能跑 ——
    #   与其猜标签调度，不如把「必须执行」这件事挂到引擎自己的启动回调上。
    config.start_callbacks.append(run_ep_func_probe)

label splashscreen:
    jump ch1_arrive
'''


def main():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)

    from _probe_helpers import probe_ignore, isolate_probe_saves
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    if not isolate_probe_saves(DST, "ep_func"):
        print("WARN 未隔离 save_directory（options.rpy 未命中定义行）")

    with open(os.path.join(DST, "game", "zz_ep_func_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)

    watch = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in watch}

    # 定时观察型（旧写法 Popen+sleep+poll+kill）→ 统一层：崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=30, attempts=3, verbose=True)
    alive = _rr.kind == KIND_WINDOW
    print("  [窗口] kind=%s elapsed=%.1fs" % (_rr.kind, _rr.elapsed))

    hit = False
    for f in watch:
        now = os.path.getmtime(f) if os.path.exists(f) else 0
        if now > before[f]:
            hit = True
            print("!!! 写入 %s：" % os.path.basename(f))
            print(open(f, encoding="utf-8", errors="replace").read()[:3000])

    result_file = os.path.join(RT, "_ep_func_result.txt")
    result_file2 = os.path.join(DST, "_ep_func_result.txt")  # config.gamedir 的 dirname = DST
    ok = False
    for _rf in (result_file, result_file2):
        if os.path.exists(_rf):
            content = open(_rf, encoding="utf-8").read()
            print("函数断言结果（%s）：%s" % (os.path.basename(os.path.dirname(_rf)), content.strip()))
            ok = "ALL PASS" in content
            break
    if not ok:
        print("!! 未生成结果文件（函数探针可能未执行到，或路径不符）")
    print("出示问询函数级运行时：%s" % ("崩溃" if hit else ("断言通过" if ok else "断言失败")))
    return 0 if (not hit and ok) else 1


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