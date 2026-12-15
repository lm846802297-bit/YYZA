# QA only. Use a clean isolated save profile; run fresh_title, seed, then cold_resume.
# 2026-12-15：种子 label 自带 d2 前置，不再 jump 到 renpy_checkpoint_fallback_regression.rpy
# 的 dot_cp_actual_n2_start（跨文件依赖 ⇒ 单文件注入时 LabelNotFound 假红）。
label dot_title_checkpoint_seed:
    $ persistent.week_ever_reached = 2
    $ main_menu = False
    $ week_count = 2
    $ set_story_day(7)
    $ current_chapter = "第七日"
    $ set_layer(1)
    $ add_clue("R05", category="R", silent=True)
    $ add_clue("R26", category="R", silent=True)
    $ add_clue("R27", category="R", silent=True)
    jump node_n2

testsuite dot_title_checkpoint:
    testcase fresh_title:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval main_menu and week_count == 1 and persistent.week_ever_reached == 1
        click "读取游戏"
        pause until screen "load" timeout 12.0
        assert eval renpy.get_displayable("load", "yyza_recent_checkpoint") is None
        click button 3 pos (20, 20)
        pause until eval not renpy.get_screen("load") timeout 8.0

    testcase seed:
        run Start("dot_title_checkpoint_seed")
        advance until screen "notebook_3d_screen" timeout 18.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval persistent.week_ever_reached == 2 and week_count == 2 and renpy.can_load("checkpoint-n2")
        assert eval "n2" in persistent.checkpoint_unlocked and not renpy.can_load("1-1")
        run Function(renpy.save_persistent)

    testcase cold_resume:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval main_menu and week_count == 1 and persistent.week_ever_reached == 2
        assert eval renpy.can_load("checkpoint-n2") and not renpy.can_load("1-1")
        click "读取游戏"
        pause until screen "load" timeout 12.0
        assert eval renpy.get_displayable("load", "yyza_recent_checkpoint") is not None
        click "回到上次选择点"
        advance until screen "notebook_3d_screen" timeout 18.0
        assert eval current_layer() == 1 and saved_story_day == 7 and week_count == 2
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval dot_has_choice("「……想让侦探看见这一切。」")

    testcase first_title_with_file:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval main_menu and week_count == 1 and renpy.can_load("checkpoint-n2")
        run SetField(persistent, "week_ever_reached", 1)
        click "读取游戏"
        pause until screen "load" timeout 12.0
        assert eval renpy.get_displayable("load", "yyza_recent_checkpoint") is None
        click button 3 pos (20, 20)
        pause until eval not renpy.get_screen("load") timeout 8.0
        run SetField(persistent, "week_ever_reached", 2)
        run Function(renpy.save_persistent)
