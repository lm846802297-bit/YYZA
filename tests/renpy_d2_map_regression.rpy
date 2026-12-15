# Native Day 2 route; use the normal Day 1 chapter save.
testsuite dot_day2_map:
    testcase optional_rooms:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 15.0
        click "回到这一章的开头"
        advance until "（把早饭吃了。）" timeout 35.0
        click "（把早饭吃了。）"
        advance until "（对两个孩子挥了挥手。）" timeout 60.0
        click "（对两个孩子挥了挥手。）"
        advance until "（随口补了一句：不过，我也在帮着看看这桩案子。）" timeout 45.0
        click "（随口补了一句：不过，我也在帮着看看这桩案子。）"
        advance until screen "investigation_map" timeout 42.0
        assert eval in_investigation_window() and clue_order.count("U58") == 1
        assert eval clue_order.count("H29") == 1 and not has("R03")
        click "有马房间"
        advance until screen "investigation" timeout 18.0
        click pos (1363, 648)
        pause 0.3
        click "（离开）"
        advance until screen "ai_character_select" timeout 18.0
        click "取消，继续搜查"
        advance until screen "investigation_map" timeout 18.0
        assert eval get_window_visits(2) == ["arima_room"] and clue_order.count("H04") == 1
        click "地狱之门"
        advance until screen "investigation" timeout 18.0
        click pos (1104, 405)
        pause 0.3
        assert eval clue_order.count("H18") == 1
        click "（离开）"
        advance until screen "ai_character_select" timeout 18.0
        click "取消，继续搜查"
        advance until screen "investigation_map" timeout 18.0
        assert eval get_window_visits(2) == ["arima_room", "hellgate"] and in_investigation_window()
        click "伊都房间"
        advance until screen "investigation" timeout 18.0
        click "（离开）"
        advance until screen "rewind_screen" timeout 18.0
        assert eval clue_order.count("H29") == 1 and current_rewind_scene == "ito_room"
        assert eval current_rewind_step == 0 and REWIND_SCENES[current_rewind_scene]["timeline"][0]["text"] == "伊都的尸身没有头。颈根流出的血沾染了红色地毯。"
        click "⏩ 前进"
        pause 0.2
        assert eval current_rewind_step == 1 and "踝" in REWIND_SCENES[current_rewind_scene]["timeline"][1]["text"]
        run Function(save_with_meta, "dot-d2-ito-rewind")
        assert eval renpy.can_load("dot-d2-ito-rewind")
        click "⏩ 前进"
        pause 0.2
        assert eval current_rewind_step == 2
        run Function(renpy.load, "dot-d2-ito-rewind")
        advance until screen "rewind_screen" timeout 18.0
        assert eval current_rewind_step == 1 and current_rewind_scene == "ito_room" and clue_order.count("H29") == 1
        click "⏩ 前进"
        pause 0.2
        click "离开"
        advance until screen "ai_character_select" timeout 18.0
        assert eval clue_order.count("H29") == 1 and clue_order.count("R03") == 1 and current_rewind_scene is None
        click "取消，继续搜查"
        advance until screen "investigation_map" timeout 18.0
        assert eval get_window_visits(2) == ["arima_room", "hellgate", "ito_room"] and in_investigation_window()
        assert eval all(clue_order.count(x) == 1 for x in ("H01","H04","H16","H18","H19","H29","R03"))
        click "（结束搜查）"
        advance until "（今日就到此为止。）" timeout 20.0
        click "（今日就到此为止。）"
        advance until "雾绘坐在中庭的长凳上。" timeout 25.0
        assert eval not in_investigation_window() and saved_story_day == 2

    testcase cold_rewind:
        run Function(renpy.load, "dot-d2-ito-rewind")
        advance until screen "rewind_screen" timeout 18.0
        assert eval saved_story_day == 2 and current_rewind_scene == "ito_room" and current_rewind_step == 1 and in_investigation_window()
        assert eval clue_order.count("H29") == 1 and not has("R03")
        click "⏩ 前进"
        pause 0.2
        click "离开"
        advance until screen "ai_character_select" timeout 18.0
        assert eval current_rewind_scene is None and all(clue_order.count(x) == 1 for x in ("H01","H29","R03"))
        click "取消，继续搜查"
        advance until screen "investigation_map" timeout 18.0
        assert eval get_window_visits(2) == ["arima_room", "hellgate", "ito_room"] and in_investigation_window()

