# Native Day 2 morning: seed a clean profile via the real Day 1 route.
testsuite dot_day2_morning:
    testcase eat:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 15.0
        click "回到这一章的开头"
        advance until "（把早饭吃了。）" timeout 35.0
        assert eval saved_story_day == 2 and current_chapter == "第二日" and clue_order.count("U12") == 1 and not has("U58")
        assert eval d2_morning_path is None and not d2_morning_go and dot_has_choice("（开窗看看外面。）") and dot_has_choice("（就这么等着。）")
        click "（把早饭吃了。）"
        advance until "（刚吃过东西，手是暖的。）" timeout 30.0
        assert eval d2_morning_path == "eat" and not d2_morning_go and not has("U58")
        advance until eval has("U58") timeout 45.0
        assert eval saved_story_day == 2 and week_count == 1 and all(clue_order.count(x) == 1 for x in ("H04","R04","U12","U58"))

    testcase window:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 15.0
        click "回到这一章的开头"
        advance until "（把早饭吃了。）" timeout 35.0
        assert eval saved_story_day == 2 and current_chapter == "第二日" and clue_order.count("U12") == 1 and not has("U58")
        assert eval d2_morning_path is None and not d2_morning_go and dot_has_choice("（开窗看看外面。）") and dot_has_choice("（就这么等着。）")
        click "（开窗看看外面。）"
        advance until "（开过窗，屋里还留着一点冷气。）" timeout 30.0
        assert eval d2_morning_path == "window" and not d2_morning_go and not has("U58")
        advance until eval has("U58") timeout 45.0
        assert eval saved_story_day == 2 and week_count == 1 and all(clue_order.count(x) == 1 for x in ("H04","R04","U12","U58"))

    testcase empty_retry:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 15.0
        click "回到这一章的开头"
        advance until "（把早饭吃了。）" timeout 35.0
        assert eval saved_story_day == 2 and current_chapter == "第二日" and clue_order.count("U12") == 1 and not has("U58")
        assert eval d2_morning_path is None and not d2_morning_go and dot_has_choice("（开窗看看外面。）") and dot_has_choice("（就这么等着。）")
        click "（就这么等着。）"
        advance until "（就这么等着。谁也不等。）" timeout 20.0
        click "（就这么等着。谁也不等。）"
        advance until screen "bad_end_screen" timeout 35.0
        assert eval persistent.e_bad_ends.count("d2_morning_empty") == 1 and not persistent.achieved_endings and not renpy.can_load("ending-E1")
        click "〔返回选择点〕"
        advance until "（该起来了。）" timeout 20.0
        assert eval renpy.showing("bg_room") and not renpy.showing("black") and d2_morning_path == "wait"
        assert eval not d2_morning_go and clue_order.count("U12") == 1 and not has("U58")
        run Function(save_with_meta, "dot-d2-after-retry")
        assert eval renpy.can_load("dot-d2-after-retry")
        click "（该起来了。）"
        advance until "（我站起来，把被子抻平。）" timeout 35.0
        assert eval d2_morning_go and d2_morning_path == "wait" and not persistent.achieved_endings
        advance until eval has("U58") timeout 45.0
        assert eval saved_story_day == 2 and week_count == 1 and all(clue_order.count(x) == 1 for x in ("H04","R04","U12","U58"))

    testcase cold_after_retry:
        run Function(renpy.load, "dot-d2-after-retry")
        advance until "（该起来了。）" timeout 20.0
        assert eval saved_story_day == 2 and d2_morning_path == "wait" and not d2_morning_go
        assert eval clue_order.count("U12") == 1 and not has("U58") and persistent.e_bad_ends.count("d2_morning_empty") == 1 and not persistent.achieved_endings
        click "（该起来了。）"
        advance until "（我站起来，把被子抻平。）" timeout 35.0
        advance until eval has("U58") timeout 45.0
        assert eval saved_story_day == 2 and week_count == 1 and all(clue_order.count(x) == 1 for x in ("H04","R04","U12","U58"))

