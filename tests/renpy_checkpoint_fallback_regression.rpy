# Run the seed case first in an isolated Ren'Py project. The other cases
# exercise real Load UI against that synthetic fixture, not a player profile.
default dot_cp_fallback_token = 0

label dot_cp_fallback_fixture:
    $ main_menu = False
    $ week_count = 2
    $ dot_cp_fallback_token = 2
    "QA checkpoint two."
    $ dot_cp_fallback_token = 3
    "QA checkpoint three."
    $ dot_cp_fallback_token = 9
    "QA checkpoint menu anchor."
    return

testsuite dot_cp_fallback:
    testcase seed:
        run Start("dot_cp_fallback_fixture")
        advance until "QA checkpoint two." timeout 12.0
        run Function(node_autosave, "n2")
        advance until "QA checkpoint three." timeout 12.0
        run Function(node_autosave, "n3")
        advance until "QA checkpoint menu anchor." timeout 12.0
        run Function(renpy.save, "1-1")
        assert eval renpy.can_load("checkpoint-n2") and renpy.can_load("checkpoint-n3") and not renpy.can_load("checkpoint-n4")
        assert eval {"n2", "n3"}.issubset(persistent.checkpoint_unlocked)

    testcase latest_exists:
        run Function(renpy.load, "1-1")
        pause until "QA checkpoint menu anchor." timeout 12.0
        run ShowMenu("load")
        pause until screen "load" timeout 12.0
        click "回到上次选择点"
        pause until screen "confirm" timeout 8.0
        click "确定"
        pause until "QA checkpoint three." timeout 12.0
        assert eval dot_cp_fallback_token == 3

    testcase latest_absent:
        run Function(renpy.load, "1-1")
        pause until "QA checkpoint menu anchor." timeout 12.0
        run Function(persistent.checkpoint_unlocked.add, "n4")
        assert eval "n4" in persistent.checkpoint_unlocked and not renpy.can_load("checkpoint-n4") and renpy.can_load("checkpoint-n3")
        run ShowMenu("load")
        pause until screen "load" timeout 12.0
        click "回到上次选择点"
        pause until screen "confirm" timeout 8.0
        click "确定"
        pause until "QA checkpoint three." timeout 12.0
        assert eval dot_cp_fallback_token == 3 and "n4" in persistent.checkpoint_unlocked

    testcase only_locked_files:
        run Function(renpy.load, "1-1")
        pause until "QA checkpoint menu anchor." timeout 12.0
        run SetField(persistent, "checkpoint_unlocked", {"n4"})
        assert eval renpy.can_load("checkpoint-n3") and not renpy.can_load("checkpoint-n4")
        run ShowMenu("load")
        pause until screen "load" timeout 12.0
        assert eval renpy.get_displayable("load", "yyza_recent_checkpoint") is not None
        assert eval not renpy.get_displayable("load", "yyza_recent_checkpoint").focusable
        click "返回"
        pause until "QA checkpoint menu anchor." timeout 8.0
        assert eval dot_cp_fallback_token == 9

    testcase first_playthrough:
        run Function(renpy.load, "1-1")
        pause until "QA checkpoint menu anchor." timeout 12.0
        run SetField(persistent, "checkpoint_unlocked", {"n2", "n3"})
        run SetVariable("week_count", 1)
        run ShowMenu("load")
        pause until screen "load" timeout 12.0
        assert eval week_count == 1 and renpy.can_load("checkpoint-n3")
        assert eval renpy.get_displayable("load", "yyza_recent_checkpoint") is None
        click "返回"
        pause until "QA checkpoint menu anchor." timeout 8.0

    testcase actual_n2_fallback:
        run Start("dot_cp_actual_n2_start")
        advance until screen "notebook_3d_screen" timeout 18.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval renpy.can_load("checkpoint-n2") and not renpy.can_load("checkpoint-n4")
        run SetField(persistent, "checkpoint_unlocked", {"n2", "n4"})
        run ShowMenu("load")
        pause until screen "load" timeout 12.0
        click "回到上次选择点"
        pause until screen "confirm" timeout 8.0
        click "确定"
        advance until screen "notebook_3d_screen" timeout 18.0
        assert eval current_layer() == 1 and saved_story_day == 7 and week_count == 2
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval all(clue_order.count(k) == 1 for k in ("R05", "R26", "R27"))
        assert eval dot_has_choice("「……想让侦探看见这一切。」")

label dot_cp_actual_n2_start:
    $ main_menu = False
    $ week_count = 2
    $ set_story_day(7)
    $ current_chapter = "第七日"
    $ set_layer(1)
    $ add_clue("R05", category="R", silent=True)
    $ add_clue("R26", category="R", silent=True)
    $ add_clue("R27", category="R", silent=True)
    jump node_n2
