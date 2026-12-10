#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/_screen_sweep_probe.py —— 全 screen 渲染扫描（NameError 类缺陷兜底 · 2026-10-10）

背景：Bug#56（`investigation` 屏内 `text "✓": xpos _hx - 10`，而 `_hx/_hy` 只在
      `inv_hotspot_button`（`use` 内，Ren'Py `use` 为独立作用域）定义）——**编译期不报错**、
      静态 grep 难以判定（同名局部变量在不同 screen 里各自定义完全合法）、headless 探针
      也不保证触达每个 screen → 一类"屏渲染时才炸"的 NameError 长期潜伏。

方法：运行时**逐个渲染所有已注册 screen**（`renpy.get_screen` 不可用时改用
      `renpy.show_screen` + 立即 hide + 走一帧），捕获任何 `NameError`／属性错误，
      写入结果文件。参数化的 screen 用"探针已知默认值"兜底（render 前 try 设为 None/0）。

覆盖：screens.rpy 全部 screen ＋ systems/*.rpy ＋ data/*.rpy 里的 screen。
局限：① 需要参数的 screen 用默认/None 试渲，可能有 None 相关噪声（单独归类）；
      ② 模态屏会拦截后续渲染——渲染前统一 `renpy.hide_screen(name, immediately=True)`。
结果：把「NameError 类」与「参数缺失类」分开报告，只有前者视为缺陷。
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
RT = os.path.join(HERE, "_screen_sweep")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

PROBE = r'''# 全 screen 渲染扫描（副本专用 · 2026-10-10）
init python:
    import os as _ss_os
    store._ss_log = _ss_os.path.join(_ss_os.path.dirname(_ss_os.path.dirname(config.gamedir)),
                                     "_screen_sweep_result.txt")

    # 需参数的 screen：给一个"能渲染"的最小参数集（None/0/""/[]）
    _SS_ARGS = {
        "investigation": ["storage"],
        "investigation_map": ["d2"],
        "ai_chat_screen": ["kisarazu"],
        "ai_character_select": [],
        "evidence_pick_screen": ["d3", "yamabe"],
        "evidence_present_screen": ["d3", ["yamabe"]],
        "notebook_screen": [],
        "notebook_3d_screen": [],
        "notebook_timeline": [],
        "journal_page_content": [],
        "clue_graph_screen": [],
        "replay_screen": [],
        "analysis_screen": [],
        "genealogy_screen": [],
        "characters_screen": [],
        "idea_popup_screen": [],
        "ending_gallery": [],
        "ending_review": [],
        "achievement_gallery": [],
        "cg_gallery": [],
        "cg_fullscreen": [],
        "music_gallery": [],
        "archive_library": [],
        "archive_detail": [],
        "family_tree_screen": [],
        "chapter_title_display": [],
        "silhouette_gallery_screen": [],
        "turtle_soup_screen": [],
        "logic_lesson_panel": [],
        "rc_toast": [],
        "mr_toast": [],
        "rt_toast": [],
        "ll_toast": [],
        "acquired_toast": ["图鉴"],
        "ff_text": [],
        "p_achievement_toast": [],
        "vote_choice": [],
        "yyza_f7_choice": [],
        "monologue_overlay": [],
        "layer_visual_overlay": [],
        "tracing_overlay": [],
        "blurb": [],
        "story_flowchart_screen": [],
        "dual_opposition_panel": [],
        "coverage_matrix_player": [],
        "unit_2d_matrices_player": [],
        "unit_combinations_player": [],
        "clue_combination_screen": [],
        "color_coded_clues_screen": [],
        "cross_line_pollution_screen": [],
        "diagram_viewer": [],
        "co_conspiracy_player": [],
        "quant_panel": [],
        "mem_chamber_screen": [],
        "memory_chamber_screen": [],
        "memory_recon_list": [],
        "memory_recon_panel": [],
        "watch_abilities_screen": [],
        "perjury_detection_screen": [],
        "personality_interrogation_screen": [],
        "identity_deduction_screen": [],
        "identity_reveal_screen": [],
        "objective_logs_screen": [],
        "permanent_mysteries_screen": [],
        "private_notebook_screen": [],
        "retrial_panel": [],
        "retro_rebuild_screen": [],
        "retro_reconstruct_screen": [],
        "retro_falsify_screen": [],
        "rules_graduation_screen": [],
        "sigil_reasoning_screen": [],
        "statement_flip": [],
        "statement_flip_screen": [],
        "stepwise_quiz_screen": [],
        "step_monologue_screen": [],
        "tiger_tutorial_screen": [],
        "timeline_reconstruction_screen": [],
        "time_windows_jump_screen": [],
        "tips_archive_screen": [],
        "torture_breakdown_screen": [],
        "vigil_log_screen": [],
        "wall_panel": [],
        "wav_reader_screen": [],
        "witness_abilities_screen": [],
        "ch3_wall_materials_panel": [],
        "ch3_no_answer_screen": [],
        "break_corridor_plates": [],
        "testimony_church": [],
        "objection_popup": [],
        "descriptive_panel": [],
        "describe_panel": [],
        "solve_ledger_screen": [],
        "style_unlocked_screen": [],
        "stuck_helper_screen": [],
        "hidden_contradiction_catch": [],
        "mephisto_map_viewer": [],
        "mephisto_map_button": [],
        "theater_banner": [],
        "theater_catch": [],
        "theater_scroll_text": [],
        "theater_tri_overlay": [],
        "trivia_theater_screen": [],
        "rss_screen": [],
        "chessboard_screen": [],
        "audio_reasoning_screen": [],
        "notebook_link_editor": [],
        "notebook_timeline_view_b": [],
        "hidden_contradiction_badge": [],
        "floating_note_screen": [],
        "overlay_annotation_note": [],
        "media_picker_screen": [],
        "retrospective_notes": [],
        "save_load_version_list": [],
        "preference_rollback": [],
        "ch3_dual_memory_play": [],
        "crossover_welcome": [],
        "f7_marker_button": [],
        "f7_marker_panel": [],
        "hypothesis_panel": [],
        "lock_riddle_screen": [],
        "logic_lesson_ui": [],
        "think_again": [],
        "kv_stores": [],
        "layer_trace_overlay": [],
        "case_closure_screen": [],
        "closure_report_screen": [],
        "lost_memories_panel": [],
        "masked_evidence_panel": [],
        "meta_chat_room_screen": [],
        "mm_cast_layer": [],
        "msp_photo_viewer": [],
        "must_asset_panel": [],
        "n_memory_marker": [],
        "n_day_chapter_card": [],
        "notebook_link_editor_panel": [],
        "note_erase_confirm": [],
        "notes_link_editor": [],
        "orphan_note_detail": [],
        "profile_card": [],
        "real_msp_viewer": [],
        "retcon_hint": [],
        "retro_rebuild_panel": [],
        "room_memory_panel": [],
        "sandbox_tray": [],
        "sigil_gate_panel": [],
        "sound_lab": [],
        "sp_entry_panel": [],
        "story_graph_screen": [],
        "story_web_screen": [],
        "subtitle_editor": [],
        "suspect_grid": [],
        "suspect_profile": [],
        "symbol_parser_screen": [],
        "tape_deck_screen": [],
        "teaching_point_panel": [],
        "theme_picker": [],
        "think_chain_panel": [],
        "timeline_link_panel": [],
        "trash_bin_panel": [],
        "trophy_case": [],
        "voice_room": [],
        "web_archive_screen": [],
        "workbench_screen": [],
        "workshop_panel": [],
        "xl_unlock_panel": [],
        "adler32_panel": [],
        "ai_inspect_panel": [],
        "alibi_board_screen": [],
        "album_screen": [],
        "announce_bar": [],
        "asymmetric_panel": [],
        "aura_lore_panel": [],
        "autosave_chip": [],
        "caseboard_panel": [],
        "chain_evidence_panel": [],
        "chapter_gallery": [],
        "choice_button_bar": [],
        "clue_board_panel": [],
        "codex_panel": [],
        "collector_screen": [],
        "cross_link_panel": [],
        "day_index_panel": [],
        "deduction_ring": [],
        "evidence_link_panel": [],
        "faint_memory_panel": [],
        "fingerprint_panel": [],
        "floor_plan_panel": [],
        "hint_coin_panel": [],
        "identity_panel": [],
        "impact_mark_panel": [],
        "inference_chain_screen": [],
        "injury_panel": [],
        "insight_panel": [],
        "interrogation_panel": [],
        "interlude_panel": [],
        "layer_seal_panel": [],
        "lobby_panel": [],
        "locus_panel": [],
        "memory_thread_panel": [],
        "method_note_panel": [],
        "micro_clue_panel": [],
        "mobile_hud": [],
        "motive_board": [],
        "narrative_ribbon": [],
        "notebook_star_panel": [],
        "notation_panel": [],
        "observation_log_panel": [],
        "old_photo_panel": [],
        "pace_meter_panel": [],
        "photograph_panel": [],
        "profile_card_panel": [],
        "proof_chain_panel": [],
        "question_bank_panel": [],
        "red_string_panel": [],
        "reminder_panel": [],
        "report_board_panel": [],
        "scene_replay_panel": [],
        "screen_shake_toggle": [],
        "search_filter_panel": [],
        "seating_panel": [],
        "serial_case_panel": [],
        "signal_panel": [],
        "silhouette_panel": [],
        "suspect_card_panel": [],
        "tactic_panel": [],
        "theme_bar": [],
        "timeline_panel": [],
        "trace_panel": [],
        "verdict_panel": [],
        "voice_print_panel": [],
        "window_layout_panel": [],
        "witness_panel": [],
        "zoom_panel": [],
    }

    def _ss_sweep():
        import traceback
        _rows = []
        _seen = set()
        for _name in sorted(_ss_all_screens()):
            if _name in _seen:
                continue
            _seen.add(_name)
            _args = _SS_ARGS.get(_name, [])
            try:
                renpy.hide_screen(_name, immediately=True)
            except Exception:
                pass
            try:
                renpy.show_screen(_name, *_args)
                renpy.hide_screen(_name, immediately=True)
                _rows.append("OK|%s" % _name)
            except Exception as _e:
                _t = type(_e).__name__
                if _t == "NameError":
                    _rows.append("NAMEERROR|%s|%s" % (_name, _e))
                elif "argument" in str(_e).lower() or "positional" in str(_e).lower():
                    _rows.append("ARGFAIL|%s|%s" % (_name, str(_e)[:80]))
                else:
                    _rows.append("OTHER|%s|%s|%s" % (_name, _t, str(_e)[:120]))
        with open(store._ss_log, "w", encoding="utf-8") as _f:
            _f.write("\n".join(_rows))

    def _ss_all_screens():
        """收集全部 screen 名（多路兜底）。"""
        _out = []
        # ① Ren'Py 运行期索引（不同版本命名不同，逐个试）
        for _path in ("screen_names", "screens", "screens_list"):
            try:
                _v = getattr(renpy.ui, _path, None)
                if _v:
                    _out.extend(list(_v.keys()) if isinstance(_v, dict) else list(_v))
            except Exception:
                pass
            try:
                _v = getattr(store, _path, None)
                if _v:
                    _out.extend(list(_v.keys()) if isinstance(_v, dict) else list(_v))
            except Exception:
                pass
        # ② 从源码 AST 兜底（解析所有 .rpy 的 screen 名）
        if not _out:
            import re as _ss_re
            _root = config.gamedir
            for _dp, _ds, _fs in __import__("os").walk(_root):
                for _fn in _fs:
                    if not _fn.endswith(".rpy"):
                        continue
                    try:
                        _txt = __import__("io").open(__import__("os").path.join(_dp, _fn),
                                                  encoding="utf-8").read()
                    except Exception:
                        continue
                    for _m in _ss_re.finditer(r'^\s*screen\s+([A-Za-z_][A-Za-z0-9_]*)', _txt, _ss_re.M):
                        _out.append(_m.group(1))
        _seen = set()
        return [x for x in _out if not (x in _seen or _seen.add(x))]

label splashscreen:
    $ _ss_sweep()
    jump ch1_arrive
'''


def main():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)

    from _probe_helpers import probe_ignore, isolate_probe_saves
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    isolate_probe_saves(DST, tag="screen-sweep")

    with open(os.path.join(DST, "game", "zz_ss_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)

    watch = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in watch}

    # 定时观察型（旧写法 Popen+sleep+poll+kill）→ 统一层：崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=25, attempts=3, verbose=True)

    result = None
    for cand in (os.path.join(RT, "_screen_sweep_result.txt"),
                 os.path.join(DST, "_screen_sweep_result.txt")):
        if os.path.exists(cand):
            result = cand
            break
    if not result:
        print("!! 未生成结果（探针未执行到 sweep）")
        for f in watch:
            if os.path.exists(f) and os.path.getmtime(f) > before[f]:
                print(open(f, encoding="utf-8", errors="replace").read()[:1500])
        return 1

    rows = open(result, encoding="utf-8").read().splitlines()
    by_kind = {}
    for r in rows:
        kind = r.split("|")[0]
        by_kind.setdefault(kind, []).append(r)

    ok = len(by_kind.get("OK", []))
    print("渲染 OK：%d 个 screen" % ok)
    for kind in ("NAMEERROR", "ARGFAIL", "OTHER"):
        items = by_kind.get(kind, [])
        if not items:
            continue
        print("\n%s：%d" % (kind, len(items)))
        for it in items[:25]:
            print("   %s" % it[:170])

    ne = by_kind.get("NAMEERROR", [])
    if ne:
        print("\n❌ 存在 NameError（screen 渲染即崩）——见上")
        return 1
    print("\n✅ 无 NameError（其余 ARGFAIL/OTHER 为参数/模态类噪声，不计缺陷）")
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