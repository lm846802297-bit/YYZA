# -*- coding: utf-8 -*-
## _ending_reach_probe.rpy —— 「走向独立结局的独立分支」12 结局·真机可达性探针
## ⛔ 只在 ProbeSandbox 临时副本里运行（真实项目不加此文件，additive-only；被 .gitignore:74 排除）。
## 回答主人的问题：「这 8（=12，含 D0/D7 已计）个独立结局真能从主线撞上吗？」
##   静态门禁（check_branch_expand2）只证 label 在盘／接线唯一，证不了：
##   ① label 被引擎编译进 namemap（拼写错/声明缺失 → has_label=False）
##   ② 真能跳进去、走到 bad_end_screen（收束屏真弹出）
##   ③ register_bad_end 真把 id 写进 persistent.e_bad_ends
## 三判据：registered（has_label）／jumped+screen（进入 label 并弹出收束屏）／recorded（e_bad_ends 含该 id）。
##
## 🔴 驱动范式（2026-11-12 三次返工实证）：
##   收束屏后剧本走 renpy.full_restart()（restartexports.py:29 → label _main_menu），⛔ 不重走 splashscreen
##   ⇒ 「一次 boot 循环验 12 个」不可行。改「单次 boot 验 1 个（env YYZA_ERP_IDX 指定）＋外层 bash 跑 12 次」。
##   每次跑完（收束屏 dismissed → full_restart → 主菜单）由 periodic callback 检测主菜单态 renpy.quit()。
##   外层 12 次结果**追加**进同一 log ⇒ 最后一次 grep SUMMARY 汇总。

init -1 python:
    import os as _erp_os
    # ⚠️ 路径写死（⛔ 用 config.gamedir/../tools：副本在 Temp 下解析成 Temp/tools/ ⇒ 日志静默丢失）。
    _ERP_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
    _ERP_TOOLS = _erp_os.path.join(_ERP_ROOT, "tools")
    _ERP_FLAG  = _erp_os.path.join(_ERP_TOOLS, "_ending_reach_probe.flag")
    _ERP_LOG   = _erp_os.path.join(_ERP_TOOLS, "_ending_reach_probe_result.txt")
    _ERP_GATE  = _erp_os.path.join(_ERP_TOOLS, "_ending_reach_probe_gate.txt")
    _erp_armed = (_erp_os.environ.get("YYZA_ENDING_REACH_PROBE") == "1") or _erp_os.path.exists(_ERP_FLAG)

    def _erp_write(path, msg):
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(msg.rstrip("\n") + "\n")
        except Exception:
            pass

    # 12 个独立结局：(结局 label, 收束屏 bad_id)。与 check_branch_expand2 同源。
    _ERP_ENDINGS = [
        ("d0_prologue_ending_back",   "d0_letter_back"),
        ("d1_arrive_ending_threshold","d1_arrive_threshold"),
        ("d1b_salon_ending_outside",  "d1b_salon_outside"),
        ("d2_morning_ending_empty",   "d2_morning_empty"),
        ("d3_morning_ending_door",    "d3_morning_door"),
        ("d3_deadlock_ending_stuck",  "d3_deadlock_stuck"),
        ("d3_mitsue_ending_silence",  "d3_mitsue_silence"),
        ("d5_makkato_ending_hall",    "d5_makkato_hall"),
        ("d7_branch_ending_leave",    "d7_gather_leave"),
        ("d7_night_ending_dawn",      "d7_night_dawn"),
        ("d8_pause_ending_leave",     "d8_pause_leave"),
        ("n3_errand_ending_stay",     "n3_errand_stay"),
    ]

    def _erp_target_idx():
        """本次运行要验的结局 index（env YYZA_ERP_IDX 指定；非法/越界 ⇒ 0）。"""
        try:
            _v = int(_erp_os.environ.get("YYZA_ERP_IDX", "0"))
        except Exception:
            _v = 0
        if _v < 0 or _v >= len(_ERP_ENDINGS):
            _v = 0
        return _v

    def _erp_cb():
        """periodic callback（双相）：
        相A：结局 label 跑到 call_screen(bad_end_screen)，收束屏弹出 ⇒ 记 SCREEN_OK+RECORD+RESULT，
             end_interaction(None) ⇒ _bad_ret=None≠"retry" ⇒ 剧本走 full_restart ⇒ 主菜单。
        相B：full_restart 落主菜单态 ⇒ 本轮结束 ⇒ renpy.quit()（外层 bash 跑下一个 index）。
        哨兵 _erp_done 防同一屏被多次 end_interaction。"""
        try:
            if getattr(store, "_erp_done", False):
                # 相B：收束屏已 dismiss、本轮数据已落盘 ⇒ 等落到主菜单再退出
                if renpy.get_screen("main_menu") is not None:
                    _erp_write(_ERP_GATE, "PHASE_B main_menu → quit")
                    renpy.quit()
                return
            tgt = getattr(store, "_erp_target", None)
            if tgt is None:
                return
            if renpy.get_screen("bad_end_screen") is not None:
                bid = getattr(store, "_erp_badid", None)
                _erp_write(_ERP_LOG, "SCREEN_OK %s bad_id=%s" % (tgt, bid))
                try:
                    eb = list(getattr(persistent, "e_bad_ends", []) or [])
                except Exception:
                    eb = []
                _erp_write(_ERP_LOG, "RECORD %s bad_id=%s in_e_bad_ends=%s" % (tgt, bid, (bid in eb)))
                _erp_write(_ERP_LOG, "RESULT %s = %s" % (tgt, ("OK" if (bid in eb) else "SCREEN_NO_RECORD")))
                store._erp_done = True
                renpy.end_interaction(None)
                return
        except Exception as e:
            _erp_write(_ERP_LOG, "CB_ERR %r" % (e,))

    if _erp_armed:
        _erp_write(_ERP_GATE, "INIT armed=True env=%s flag=%s idx=%d" % (
            _erp_os.environ.get("YYZA_ENDING_REACH_PROBE"), _erp_os.path.exists(_ERP_FLAG),
            _erp_target_idx()))
        config.periodic_callbacks.append(_erp_cb)
        # §22 splashscreen 范式：门控入口由 _voice_probe.rpy 的 label splashscreen 负责
        #   （boot 期 start_callbacks context 样式未就绪，progressbar 等控件会崩）。
        store._erp_probe_armed = True
    else:
        _erp_write(_ERP_GATE, "INIT armed=False ⇒ 零副作用（未武装）")

## ============================================================================
## 探针入口：本次运行只验 env YYZA_ERP_IDX 指定的那一个结局。
## ============================================================================
label _erp_probe_entry:
    python:
        _erp_write(_ERP_LOG, "====== ERP_RUN idx=%d armed=True ======" % _erp_target_idx())
        _erp_idx = _erp_target_idx()
        _erp_target, _erp_badid = _ERP_ENDINGS[_erp_idx]
        store._erp_target = _erp_target
        store._erp_badid = _erp_badid
        store._erp_done = False
        _erp_write(_ERP_LOG, "TRY %s" % _erp_target)
        # 判据①：label 是否被引擎编译进 namemap
        try:
            _erp_has = renpy.has_label(_erp_target)
        except Exception as _e:
            _erp_has = False
            _erp_write(_ERP_LOG, "HASLABEL_ERR %s %r" % (_erp_target, _e))
        _erp_write(_ERP_LOG, "HASLABEL %s = %s" % (_erp_target, _erp_has))
    if not _erp_has:
        python:
            _erp_write(_ERP_LOG, "RESULT %s = MISSING_LABEL" % store._erp_target)
            store._erp_done = True   # 无屏可 dismiss ⇒ 相B 检测不到主菜单，直接退
        $ renpy.quit()
    jump _erp_goto_current

label _erp_goto_current:
    # 判据②：真实跳进结局 label（跳转成功 ⇒ 走到 call_screen(bad_end_screen)，cb 相A 接管）
    $ renpy.jump(store._erp_target)
    return
