# QA only. Use an isolated Ren'Py profile. Run seed cases before cold cases.
label dot_ending_replay_fixture:
    $ main_menu = False
    "QA fourth ending fixture."
    return

testsuite dot_ending_replay:
    testcase cold_missing_higher:
        pause until screen "main_menu" timeout 15.0
        assert eval 3 in persistent.achieved_endings and renpy.can_load("ending-E3") and not renpy.can_load("ending-E4")
        run SetField(persistent, "achieved_endings", [3, 4])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到结局"
        advance until screen "ending_screen" timeout 25.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3
        assert eval 4 in persistent.achieved_endings and not renpy.can_load("ending-E4")

    testcase seed_higher:
        run Start("dot_ending_replay_fixture")
        advance until "QA fourth ending fixture." timeout 12.0
        run Function(renpy.save, "ending-E4")
        assert eval renpy.can_load("ending-E4") and renpy.can_load("ending-E3")

    testcase cold_priority:
        pause until screen "main_menu" timeout 15.0
        assert eval renpy.can_load("ending-E3") and renpy.can_load("ending-E4")
        run SetField(persistent, "achieved_endings", [4, 3])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到结局"
        advance until "QA fourth ending fixture." timeout 15.0

    testcase cold_higher_not_unlocked:
        pause until screen "main_menu" timeout 15.0
        assert eval renpy.can_load("ending-E4")
        run SetField(persistent, "achieved_endings", [3])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到结局"
        advance until screen "ending_screen" timeout 25.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3 and 4 not in persistent.achieved_endings

    testcase cold_none_available:
        pause until screen "main_menu" timeout 15.0
        assert eval renpy.can_load("ending-E3") and not renpy.can_load("ending-E7")
        run SetField(persistent, "achieved_endings", [7])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        assert eval renpy.get_displayable("load", "yyza_replay_ending") is None and 7 in persistent.achieved_endings
        click "返回"
        pause until eval not renpy.get_screen("load") timeout 12.0

