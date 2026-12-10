# Ren'Py QA fixtures. Test in a fresh save directory only.

label dot_test_d7_cost_point:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.e_bad_ends = []
    $ persistent.e_rejoin_traces = []
    $ dot_before = set(collected)
    call d7_cost_point from dot_test_return_d7_cost_point
    "DOT_SIDE_FINISHED"
    return

label dot_test_d7_branch_point:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.e_bad_ends = []
    $ persistent.e_rejoin_traces = []
    $ dot_before = set(collected)
    call d7_branch_point from dot_test_return_d7_branch_point
    "DOT_SIDE_FINISHED"
    return

label dot_test_d7_night_point:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.e_bad_ends = []
    $ persistent.e_rejoin_traces = []
    $ dot_before = set(collected)
    call d7_night_point from dot_test_return_d7_night_point
    "DOT_SIDE_FINISHED"
    return

label dot_test_d8_pause_point:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.e_bad_ends = []
    $ persistent.e_rejoin_traces = []
    $ dot_before = set(collected)
    call d8_pause_point from dot_test_return_d8_pause_point
    "DOT_SIDE_FINISHED"
    return

label dot_test_n3_errand_point:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.e_bad_ends = []
    $ persistent.e_rejoin_traces = []
    $ dot_before = set(collected)
    call n3_errand_point from dot_test_return_n3_errand_point
    "DOT_SIDE_FINISHED"
    return

testsuite dot_side_endings:
    testcase d7_cost_point_attend:
        run Start("dot_test_d7_cost_point")
        advance until screen "choice" timeout 45.0
        click "就在这儿等着"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_cost_path is not None
    testcase d7_cost_point_skip:
        run Start("dot_test_d7_cost_point")
        advance until screen "choice" timeout 45.0
        click "先出去一趟"
        advance until screen "bad_end_screen" timeout 60.0
        assert eval "d7_cost_skip" in persistent.e_bad_ends and not persistent.achieved_endings
        assert eval renpy.get_screen("bad_end_screen").scope["bad_id"] == "d7_cost_skip"
        click "〔返回选择点〕"
        advance until screen "choice" timeout 45.0
        click "就在这儿等着"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_cost_path is not None
    testcase d7_cost_point_skip_accept:
        run Start("dot_test_d7_cost_point")
        advance until screen "choice" timeout 45.0
        click "先出去一趟"
        advance until screen "bad_end_screen" timeout 60.0
        click "〔就这样结束〕"
        pause 0.4
        assert eval main_menu and "d7_cost_skip" in persistent.e_bad_ends and not persistent.achieved_endings
    testcase d7_branch_point_sit:
        run Start("dot_test_d7_branch_point")
        advance until screen "choice" timeout 45.0
        click "就在这儿坐着"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_branch_path is not None
    testcase d7_branch_point_hall:
        run Start("dot_test_d7_branch_point")
        advance until screen "choice" timeout 45.0
        click "出去走走"
        advance until screen "choice" timeout 45.0
        click "就在走廊上站"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_branch_path is not None
    testcase d7_branch_point_hisae:
        run Start("dot_test_d7_branch_point")
        advance until screen "choice" timeout 45.0
        click "出去走走"
        advance until screen "choice" timeout 45.0
        click "去看一眼日纱婆婆"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_branch_path is not None
    testcase d7_branch_point_watch:
        run Start("dot_test_d7_branch_point")
        advance until screen "choice" timeout 45.0
        click "看看周围"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_branch_path is not None
    testcase d7_branch_point_leave:
        run Start("dot_test_d7_branch_point")
        advance until screen "choice" timeout 45.0
        click "趁人没注意"
        advance until screen "bad_end_screen" timeout 60.0
        assert eval "d7_gather_leave" in persistent.e_bad_ends and not persistent.achieved_endings
        assert eval renpy.get_screen("bad_end_screen").scope["bad_id"] == "d7_gather_leave"
        click "〔返回选择点〕"
        advance until screen "choice" timeout 45.0
        click "就在这儿坐着"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_branch_path is not None
    testcase d7_branch_point_leave_accept:
        run Start("dot_test_d7_branch_point")
        advance until screen "choice" timeout 45.0
        click "趁人没注意"
        advance until screen "bad_end_screen" timeout 60.0
        click "〔就这样结束〕"
        pause 0.4
        assert eval main_menu and "d7_gather_leave" in persistent.e_bad_ends and not persistent.achieved_endings
    testcase d7_night_point_think:
        run Start("dot_test_d7_night_point")
        advance until screen "choice" timeout 45.0
        click "先把今天的事"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_night_path is not None
    testcase d7_night_point_again:
        run Start("dot_test_d7_night_point")
        advance until screen "choice" timeout 45.0
        click "把外套脱了"
        advance until screen "choice" timeout 45.0
        click "再看一眼"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_night_path is not None
    testcase d7_night_point_close:
        run Start("dot_test_d7_night_point")
        advance until screen "choice" timeout 45.0
        click "把外套脱了"
        advance until screen "choice" timeout 45.0
        click "关上窗"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_night_path is not None
    testcase d7_night_point_sit:
        run Start("dot_test_d7_night_point")
        advance until screen "choice" timeout 45.0
        click "什么都不做"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_night_path is not None
    testcase d7_night_point_dawn:
        run Start("dot_test_d7_night_point")
        advance until screen "choice" timeout 45.0
        click "把外套脱了"
        advance until screen "choice" timeout 45.0
        click "坐到天明"
        advance until screen "bad_end_screen" timeout 60.0
        assert eval "d7_night_dawn" in persistent.e_bad_ends and not persistent.achieved_endings
        assert eval renpy.get_screen("bad_end_screen").scope["bad_id"] == "d7_night_dawn"
        click "〔返回选择点〕"
        advance until screen "choice" timeout 45.0
        click "关上窗"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d7_night_path is not None
    testcase d7_night_point_dawn_accept:
        run Start("dot_test_d7_night_point")
        advance until screen "choice" timeout 45.0
        click "把外套脱了"
        advance until screen "choice" timeout 45.0
        click "坐到天明"
        advance until screen "bad_end_screen" timeout 60.0
        click "〔就这样结束〕"
        pause 0.4
        assert eval main_menu and "d7_night_dawn" in persistent.e_bad_ends and not persistent.achieved_endings
    testcase d8_pause_point_sit:
        run Start("dot_test_d8_pause_point")
        advance until screen "choice" timeout 45.0
        click "再坐一会儿"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d8_pause_path is not None
    testcase d8_pause_point_walk_back:
        run Start("dot_test_d8_pause_point")
        advance until screen "choice" timeout 45.0
        click "先出去走走"
        advance until screen "choice" timeout 45.0
        click "该回去了"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d8_pause_path is not None
    testcase d8_pause_point_go:
        run Start("dot_test_d8_pause_point")
        advance until screen "choice" timeout 45.0
        click "直接去二楼"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d8_pause_path is not None
    testcase d8_pause_point_leave:
        run Start("dot_test_d8_pause_point")
        advance until screen "choice" timeout 45.0
        click "先出去走走"
        advance until screen "choice" timeout 45.0
        click "不回去了"
        advance until screen "bad_end_screen" timeout 60.0
        assert eval "d8_pause_leave" in persistent.e_bad_ends and not persistent.achieved_endings
        assert eval renpy.get_screen("bad_end_screen").scope["bad_id"] == "d8_pause_leave"
        click "〔返回选择点〕"
        advance until screen "choice" timeout 45.0
        click "该回去了"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval d8_pause_path is not None
    testcase d8_pause_point_leave_accept:
        run Start("dot_test_d8_pause_point")
        advance until screen "choice" timeout 45.0
        click "先出去走走"
        advance until screen "choice" timeout 45.0
        click "不回去了"
        advance until screen "bad_end_screen" timeout 60.0
        click "〔就这样结束〕"
        pause 0.4
        assert eval main_menu and "d8_pause_leave" in persistent.e_bad_ends and not persistent.achieved_endings
    testcase n3_errand_point_look:
        run Start("dot_test_n3_errand_point")
        advance until screen "choice" timeout 45.0
        click "先看一眼这间礼拜堂"
        advance until screen "choice" timeout 45.0
        click "现在还不能停"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval n3_errand_path is not None
    testcase n3_errand_point_police:
        run Start("dot_test_n3_errand_point")
        advance until screen "choice" timeout 45.0
        click "走到警部"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval n3_errand_path is not None
    testcase n3_errand_point_go:
        run Start("dot_test_n3_errand_point")
        advance until screen "choice" timeout 45.0
        click "不再停"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval n3_errand_path is not None
    testcase n3_errand_point_stay:
        run Start("dot_test_n3_errand_point")
        advance until screen "choice" timeout 45.0
        click "先看一眼这间礼拜堂"
        advance until screen "choice" timeout 45.0
        click "就留在这排空椅子里"
        advance until screen "bad_end_screen" timeout 60.0
        assert eval "n3_errand_stay" in persistent.e_bad_ends and not persistent.achieved_endings
        assert eval renpy.get_screen("bad_end_screen").scope["bad_id"] == "n3_errand_stay"
        click "〔返回选择点〕"
        advance until screen "choice" timeout 45.0
        click "现在还不能停"
        advance until "DOT_SIDE_FINISHED" timeout 50.0
        assert eval set(collected) == dot_before and not persistent.achieved_endings
        assert eval n3_errand_path is not None
    testcase n3_errand_point_stay_accept:
        run Start("dot_test_n3_errand_point")
        advance until screen "choice" timeout 45.0
        click "先看一眼这间礼拜堂"
        advance until screen "choice" timeout 45.0
        click "就留在这排空椅子里"
        advance until screen "bad_end_screen" timeout 60.0
        click "〔就这样结束〕"
        pause 0.4
        assert eval main_menu and "n3_errand_stay" in persistent.e_bad_ends and not persistent.achieved_endings
