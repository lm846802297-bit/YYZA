# Copy into an isolated Ren'Py project's game directory to run.
label yyza_test_bird_notebook_map:
    $ nohu_enter()
    $ nohu_clues = ["N02"]
    jump nohu_loop

label yyza_test_bird_notebook_selected:
    $ nohu_enter()
    show screen nohu_bird_notebook_screen(initial_sel="C1-A5")
    jump nohu_loop

testsuite yyza_bird_notebook:
    testcase map_to_judgment_and_back:
        run Start("yyza_test_bird_notebook_map")
        pause until screen "nohu_map_screen" timeout 6.0
        click "（鸦手账。）"
        pause until screen "nohu_bird_notebook_screen" timeout 4.0
        click "大镜是真实存在的人"
        assert eval renpy.get_screen("nohu_bird_notebook_screen").scope["_bird_sel"] == "C1-A5"
        click "提交这个判断"
        assert eval hs_bird_last_sid == "C1-A5" and hs_bird_last_result == "thought"
        assert screen "nohu_bird_notebook_screen"
        click "合上手账"
        assert screen "nohu_map_screen"
        assert not screen "nohu_bird_notebook_screen"

    testcase tabs_and_clue_detail:
        run Start("yyza_test_bird_notebook_map")
        pause until screen "nohu_map_screen" timeout 6.0
        click "（鸦手账。）"
        pause until screen "nohu_bird_notebook_screen" timeout 4.0
        click "线索"
        assert eval renpy.get_screen("nohu_bird_notebook_screen").scope["_bird_tab"] == "clues"
        click "村子的名字"
        assert eval renpy.get_screen("nohu_bird_notebook_screen").scope["_bird_clue_sel"] == "N02"
        click "走过的岔路"
        assert eval renpy.get_screen("nohu_bird_notebook_screen").scope["_bird_tab"] == "paths"
        click "判断"
        assert eval renpy.get_screen("nohu_bird_notebook_screen").scope["_bird_tab"] == "cards"

    testcase selected_judgment_submits_from_button:
        run Start("yyza_test_bird_notebook_selected")
        pause until screen "nohu_bird_notebook_screen" timeout 6.0
        click "提交这个判断"
        assert eval hs_bird_last_sid == "C1-A5" and hs_bird_last_result == "thought"
        assert screen "nohu_bird_notebook_screen"
