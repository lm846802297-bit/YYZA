# -*- coding: utf-8 -*-
# ============================================================================
# tests_flow_continuity.rpy —— F06 连续流程回归（2026-12-14）
# ----------------------------------------------------------------------------
# 交接文档 F06 的要求：单标签测试会跳过前面的状态积累，必须补「从上一个可玩
# 节点进入的连续脚本」，核对菜单、可用证据、失败次数、返回位置和实际归档；
# 先复现再认定卡关，⛔ 不能用探针超时单独证明游戏死锁。
#
# 本套件分两层：
#   ① 真机 UI 连续性：地图开→进地点→回地图→再进同一地点→结束搜查→回到宿主
#      菜单（验证「返回位置」不是跳飞，顺序记录不重复）。
#   ② 状态层连续性：现场重进不重复记线索、章节推进保留线索与剧情日、章首存档
#      真的落盘并可读、两道自由输入题的否定/撤回判负与自然表达判对、N4 指认
#      失败一次后仍能再次指认（不锁死）、多结局归档与回看选层。
#
# 说明：② 直接调用剧本同源函数（不是 mock），因为 UI 点击层已由其它套件覆盖；
#       F06 关心的是「跨步骤累积状态」，函数层能给出可断言的确定结果。
# ============================================================================

init python:
    def _fc_collect_site(site_id):
        """按现场热点表逐项触发（与 testcases_inv.global 同法，独立定义避免耦合）。"""
        reset_investigation(site_id)
        for _hs in INVESTIGATION_SITES[site_id].get("hotspots", []):
            _t = _hs.get("type", "H")
            if _t in ("H", "R"):
                if _hs.get("revisit_only"):
                    continue
                investigation_hotspot_action(site_id, _hs)
            elif _t == "ambient":
                if _hs.get("locked") or _hs.get("revisit_only"):
                    continue
                investigation_hotspot_action(site_id, _hs)
        return True

    _FC_PERSIST_FIELDS = ("achieved_endings", "l4_variants", "first_week_l4_complete")

    def _fc_persist_snapshot():
        snap = {}
        for _k in _FC_PERSIST_FIELDS:
            _present = _k in persistent.__dict__
            _v = getattr(persistent, _k, None)
            if isinstance(_v, list):
                _v = list(_v)
            snap[_k] = (_present, _v)
        return snap

    def _fc_persist_restore(snap):
        for _k, (_present, _v) in snap.items():
            if _present:
                setattr(persistent, _k, _v)
            else:
                persistent.__dict__.pop(_k, None)


# ---------------------------------------------------------------------------
# 入口标签：模拟「上一个可玩节点」——把剧情日与章节摆到该节点应有的位置
# ---------------------------------------------------------------------------
label yyza_test_flow_map_entry:
    $ set_story_day(1)
    $ current_chapter = "第一日"
    $ week_count = 1
    jump search_hub


label yyza_test_flow_save_entry:
    $ _fc_ready = False
    $ set_story_day(2)
    $ current_chapter = "第二日"
    $ week_count = 1
    # ⛔ 不放占位旁白：文案门禁会把「存档」判成出戏词。用 store 标记 + 保活等待。
    $ _fc_ready = True
    $ renpy.pause(10.0)
    return


label yyza_test_flow_logic_entry:
    $ _fc_ready = False
    $ set_story_day(2)
    $ current_chapter = "第二日"
    $ week_count = 1
    $ _fc_ready = True
    $ renpy.pause(10.0)
    return


testsuite yyza_flow_continuity:

    # ---- ① 真机 UI：地图往返与返回位置 -------------------------------------
    testcase map_roundtrip_returns_to_host_menu:
        run Start("yyza_test_flow_map_entry")
        # search_hub 先有一句「（接下来，从哪里看起？）」才开窗 ⇒ 必须 advance 推进
        # （⛔ pause 只等、不点，实测 25s 超时）。
        advance until screen "investigation_map" timeout 40.0
        assert eval investigation_window_active is True
        assert eval len(get_investigation_locations("d1")) >= 3
        click "木更津侦探社"
        advance until "一切始于昨日。" timeout 25.0
        assert eval get_window_visits(1) == ["agency"]
        advance until screen "investigation_map" timeout 40.0
        # 回到地图屏＝返回位置正确（不是跳飞回主线），窗仍处于打开态
        assert eval investigation_window_active is True
        # 二次进同一地点：顺序史去重、不追加重复项
        click "木更津侦探社"
        advance until "一切始于昨日。" timeout 25.0
        assert eval get_window_visits(1) == ["agency"]
        advance until screen "investigation_map" timeout 40.0
        click "（结束搜查）"
        pause until screen "choice" timeout 25.0
        # 出窗后回到宿主 menu，窗口标记必须已复位
        assert eval investigation_window_active is False

    # ---- ② 章首存档：真的落盘、可读、meta 正确 ----------------------------
    testcase chapter_autosave_writes_readable_slot:
        run Start("yyza_test_flow_save_entry")
        pause until eval _fc_ready timeout 20.0
        $ chapter_autosave("第二日")
        assert eval renpy.can_load("chapter-d2") is True
        assert eval get_slot_meta("chapter-d2") == "第二日"
        assert eval recent_chapter_slot() == "chapter-d2"

    # ---- ③ 现场重进：手帐不重复、离开/再进状态正确 ------------------------
    testcase site_reentry_keeps_journal_once:
        run Start("yyza_test_flow_logic_entry")
        pause until eval _fc_ready timeout 20.0
        $ _fc_collect_site("hellgate")
        assert eval has("H16") and has("H18") and has("H19")
        $ finish_investigation("hellgate")
        assert eval investigation_left["hellgate"] is True
        # 二次进场：现场收集面板重置，但环境记录保留、手帐条目不得翻倍
        $ reset_investigation("hellgate")
        assert eval investigation_left["hellgate"] is False
        assert eval investigation_collected["hellgate"] == set()
        $ _fc_collect_site("hellgate")
        assert eval clue_order.count("H16") == 1
        assert eval clue_order.count("H18") == 1
        assert eval clue_order.count("H19") == 1
        assert eval investigation_left["hellgate"] is False

    # ---- ④ 跨章节：剧情日推进后线索与章节不丢 ------------------------------
    testcase chapter_advance_keeps_clues:
        run Start("yyza_test_flow_logic_entry")
        pause until eval _fc_ready timeout 20.0
        $ set_story_day(1)
        $ current_chapter = "第一日"
        $ add_clue("H16", silent=True)
        $ sync_story_day_to_chapter("第二日")
        $ current_chapter = "第二日"
        assert eval saved_story_day == 2 and ai_config["current_day"] == 2
        assert eval has("H16") and clue_order.count("H16") == 1
        $ restore_story_day()
        assert eval saved_story_day == 2 and ai_config["current_day"] == 2

    # ---- ⑤ 自由输入：答错后可重试，否定/撤回不得判对 ----------------------
    testcase free_input_retry_accepts_correct:
        run Start("yyza_test_flow_logic_entry")
        pause until eval _fc_ready timeout 20.0
        # 第七日题：否定跨标点、撤回、提问都不算答对
        assert eval not n3_matches_language_gap("我不认为，她不懂日语")
        assert eval not n3_matches_language_gap("她不懂日文，这个说法不成立")
        assert eval not n3_matches_language_gap("她懂日语吗")
        # 自然表达必须识别（B05 修复面）
        assert eval n3_matches_language_gap("她不识日文")
        assert eval n3_matches_language_gap("她是外国人")
        # 第四日题：只中容器＝继续追问，不判错也不判对；说中遗体才算对
        assert eval n1_matches_container_location("棺材")
        assert eval not n1_matches_body_location("棺材")
        assert eval n1_matches_body_location("藏在多侍摩的遗体里")
        assert eval n1_matches_body_location("藏在死者的腹中")
        assert eval n1_matches_body_location("塞到那具尸体的腹内")
        assert eval not n1_matches_body_location("不在死者的腹中")
        assert eval not n1_matches_body_location("藏在尸体腹旁")

    # ---- ⑥ 连续指认：失败一次后不锁死，钥匙齐了仍可指认 ------------------
    testcase accusation_can_retry_after_fallback:
        run Start("yyza_test_flow_logic_entry")
        pause until eval _fc_ready timeout 20.0
        assert eval sm_route("N4_ACCUSE", {"collected": ["R08"], "layer": 4})["kind"] == "fallback"
        # 缺钥匙时不是「提交失败」而是**选项根本不出现**（state_machine.json 的
        # N4_ACCUSE 只有 choice 边、fallback 字段挂在边内；sm_fallback() 查的是
        # type=fallback 的独立边 ⇒ 恒 None，⛔ 不能拿它当契约）。
        assert eval sm_choices("N4_ACCUSE", {"collected": ["R08"], "layer": 4}) == []
        assert eval any(c["to"] == "E4" for c in sm_choices("N4_ACCUSE", {"collected": ["R08", "R09", "R10"], "layer": 4}))
        # 同一判定连查两次结果一致（不消耗状态、不锁）
        assert eval any(c["to"] == "E4" for c in sm_choices("N4_ACCUSE", {"collected": ["R08", "R09", "R10"], "layer": 4}))

    # ---- ⑦ 多结局：归档并回看最高层，E4 分支标题正确 ----------------------
    testcase ending_archive_and_replay:
        run Start("yyza_test_flow_logic_entry")
        pause until eval _fc_ready timeout 20.0
        $ _fc_snap = _fc_persist_snapshot()
        $ persistent.achieved_endings = [4]
        $ persistent.l4_variants = ["killed"]
        $ persistent.first_week_l4_complete = False
        assert eval ending_title_text(4) == "灭口"
        $ persistent.achieved_endings = [4, 7]
        assert eval 4 in persistent.achieved_endings and 7 in persistent.achieved_endings
        assert eval ending_title_text(7) == "真结局"
        assert eval select_resumable_ending({4, 7}, lambda s: True) == (7, "ending-E7")
        $ _fc_persist_restore(_fc_snap)