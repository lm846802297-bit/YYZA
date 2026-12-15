# Isolated Ren'Py test; copy with renpy_n2_retry_regression.rpy into the QA game.
# Run manual_save, then cold_manual and checkpoint_from_manual in fresh processes.
label dot_n2_ui_boot:
    $ main_menu = False
    $ week_count = 2
    $ set_story_day(7)
    $ current_chapter = "第七日"
    $ set_layer(1)
    $ add_clue("R05", category="R", silent=True)
    $ add_clue("R26", category="R", silent=True)
    $ add_clue("R27", category="R", silent=True)
    jump node_n2

testsuite dot_n2_ui:
    testcase manual_save:
        run Start("dot_n2_ui_boot")
        advance until screen "notebook_3d_screen" timeout 18.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "2"
        assert eval FileCurrentPage() == "2"
        click "空存档位"
        pause 0.3
        assert eval FileLoadable(1) and not FileLoadable(1, page="1") and renpy.can_load("checkpoint-n2")
        assert eval FileJson(1, "chapter") == "第七日" and FileJson(1, "yyza_week") == "二周目"
        click "1"
        assert eval FileCurrentPage() == "1" and not FileLoadable(1)
        click "2"
        assert eval FileCurrentPage() == "2" and FileLoadable(1)
        click "返回"
        advance until eval dot_has_choice("「我不知道。」") timeout 10.0
        assert eval renpy.can_load("2-1") and week_count == 2
    testcase cold_manual:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        assert eval FileLoadable(1) and FileCurrentPage() == "2"
        click "二周目"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval current_layer() == 1 and saved_story_day == 7 and week_count == 2
        assert eval all(clue_order.count(x) == 1 for x in ("R05","R26","R27"))
    testcase checkpoint_from_manual:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        click "二周目"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        run ShowMenu("load")
        pause until screen "load" timeout 12.0
        click "1"
        assert eval FileCurrentPage() == "1" and not FileLoadable(1)
        click id "yyza_recent_checkpoint"
        assert not screen "confirm"
        advance until screen "notebook_3d_screen" timeout 18.0
        assert eval current_layer() == 1 and saved_story_day == 7 and week_count == 2
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval dot_has_choice("「……想让侦探看见这一切。」")
