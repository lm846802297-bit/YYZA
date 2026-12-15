# Use isolated saves only. Seed the N2/N3 fixture and actual third ending first.
testsuite dot_damaged_shortcuts:
    testcase checkpoint_fallback:
        run Function(renpy.load, "1-1")
        pause until "QA checkpoint menu anchor." timeout 12.0
        assert eval renpy.can_load("checkpoint-n3") and renpy.slot_json("checkpoint-n3") is None and renpy.slot_json("checkpoint-n2") is not None
        run SetField(persistent, "checkpoint_unlocked", {"n2", "n3"})
        run ShowMenu("load")
        pause until screen "load" timeout 12.0
        click "回到上次选择点"
        pause until screen "confirm" timeout 8.0
        click "确定"
        pause until "QA checkpoint two." timeout 16.0
        assert eval dot_cp_fallback_token == 2 and "n3" in persistent.checkpoint_unlocked

    testcase checkpoint_no_fallback:
        run Function(renpy.load, "1-1")
        pause until "QA checkpoint menu anchor." timeout 12.0
        run SetField(persistent, "checkpoint_unlocked", {"n3"})
        run ShowMenu("load")
        pause until screen "load" timeout 12.0
        assert eval renpy.get_displayable("load", "yyza_recent_checkpoint") is not None
        assert eval not renpy.get_displayable("load", "yyza_recent_checkpoint").focusable
        click "返回"
        pause until "QA checkpoint menu anchor." timeout 12.0

    testcase ending_fallback:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval renpy.can_load("ending-E4") and renpy.slot_json("ending-E4") is None and renpy.slot_json("ending-E3") is not None
        run SetField(persistent, "achieved_endings", [3, 4])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到结局"
        advance until screen "ending_screen" timeout 25.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3 and 4 in persistent.achieved_endings

    testcase ending_no_fallback:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        run SetField(persistent, "achieved_endings", [4])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        assert eval renpy.get_displayable("load", "yyza_replay_ending") is None and 4 in persistent.achieved_endings
        click "返回"
        pause until eval not renpy.get_screen("load") timeout 12.0

