# 仅供隔离的 Ren'Py 测试副本，不放进正式游戏。
label dot_map_save_start:
    $ main_menu = False
    $ preferences.skip_unseen = False
    $ config.skipping = None
    $ week_count = 1
    $ ai_config["current_day"] = 2
    $ investigation_window_active = False
    $ investigation_left = {}
    $ investigation_collected = {}
    $ collected = []
    $ clue_order = []
    $ clue_meta = {}
    $ day_window_order = {}
    jump search_hub

testsuite dot_map_save:
    testcase save_inside_gate_and_restore_partial_clues:
        run Start("dot_map_save_start")
        pause 0.5
        advance until screen "investigation_map" timeout 12.0
        assert eval in_investigation_window()
        click "地狱之门"
        pause 0.2
        advance until screen "investigation" timeout 14.0
        click pos (1104, 405)
        pause 0.15
        assert eval investigation_collected["hellgate"] == {"H18"}
        assert eval not investigation_left["hellgate"] and in_investigation_window()
        run Function(save_with_meta, "dot-map-partial")
        pause 0.25
        assert eval renpy.can_load("dot-map-partial")
        click pos (1655, 540)
        pause 0.12
        assert eval investigation_collected["hellgate"] == {"H18", "H16"}
        run Function(renpy.load, "dot-map-partial")
        pause 0.45
        assert screen "investigation"
        assert eval has("H18") and not has("H16") and not has("H19")
        assert eval investigation_collected["hellgate"] == {"H18"} and not investigation_left["hellgate"]
        assert eval hellgate_ritual_step == 1
        assert eval in_investigation_window()
        click pos (1655, 540)
        pause 0.14
        assert eval has("H16") and not has("H19")
        click "（离开）"
        pause 0.15
        pause until screen "ai_character_select" timeout 10.0
        assert eval investigation_left["hellgate"] and investigation_required_all("hellgate")
        click "取消，继续搜查"
        pause 0.2
        advance until screen "investigation_map" timeout 12.0
        assert eval in_investigation_window() and get_window_visits(2) == ["hellgate"]
        assert "✓ 已调查"


label dot_map_closeup_start:
    $ main_menu = False
    $ preferences.skip_unseen = False
    $ config.skipping = None
    $ investigation_left = {}
    $ investigation_collected = {}
    $ collected = []
    $ clue_order = []
    $ clue_meta = {}
    call play_investigation("hisae_room")
    "读档回归：已退出现场。"
    return

testsuite dot_map_closeup_save:
    testcase save_from_last_evidence_closeup:
        run Start("dot_map_closeup_start")
        pause 0.5
        assert screen "investigation"
        click pos (998, 670)
        pause 0.15
        click pos (1152, 378)
        pause 0.15
        click pos (538, 842)
        pause 0.15
        click pos (806, 702)
        pause 0.15
        assert eval investigation_closeup["image"] == "cg_lp_schubert_closeup"
        run Function(save_with_meta, "dot-closeup")
        pause 0.2
        assert eval renpy.can_load("dot-closeup")
        click pos (960, 500)
        pause until "读档回归：已退出现场。" timeout 8.0
        run Function(renpy.load, "dot-closeup")
        pause 0.5
        assert screen "investigation"
        assert eval investigation_closeup["image"] == "cg_lp_schubert_closeup"
        assert eval investigation_required_all("hisae_room") and not investigation_left["hisae_room"]
        pause 3.4
        assert eval not investigation_finishing["hisae_room"] and investigation_closeup is not None
        click pos (960, 500)
        pause until "读档回归：已退出现场。" timeout 8.0
        assert eval investigation_left["hisae_room"]

