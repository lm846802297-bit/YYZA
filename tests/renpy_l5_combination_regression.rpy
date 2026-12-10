# Ren'Py QA: play the final vote with controlled clue/action state; use isolated saves.
label dot_l5_route(case):
    $ main_menu = False
    $ set_story_day(8)
    $ set_layer(4)
    $ week_count = 2
    $ persistent.week_ever_reached = 2
    $ persistent.achieved_endings = [4]
    $ persistent.ending_variant_seen = {}
    $ collected = ["R11", "R12", "H31"] + (["R16", "R14"] if case.startswith("p1") else ["R19"]) + (["R18", "R20"] if case.endswith("e7") else [])
    $ completed_reasoning_chains = {"RC_L5_001", "RC_L5_002", "RC_L5_003"}
    $ act_record("d1s06_speak_up", "speech", "d1", "ch01_start")
    jump ch3_final_scene

label dot_l5_p1_plain:
    call dot_l5_route("p1_plain") from _dot_l5_return_p1_plain
    return

label dot_l5_p1_e7:
    call dot_l5_route("p1_e7") from _dot_l5_return_p1_e7
    return

label dot_l5_p2_plain:
    call dot_l5_route("p2_plain") from _dot_l5_return_p2_plain
    return

label dot_l5_p2_e7:
    call dot_l5_route("p2_e7") from _dot_l5_return_p2_e7
    return

testsuite dot_l5_combinations:
    testcase p1_plain:
        run Start("dot_l5_p1_plain")
        advance until screen "action_review" timeout 28.0
        click "（抬起头。）"
        advance until screen "vote_choice" timeout 28.0
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 28.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "我信。他就是接手者，结案陈词成立"
        advance until screen "choice" timeout 30.0
        click "（选择：香月与麦卡托共谋。）"
        advance until screen "main_menu" timeout 85.0
        assert eval 5 in persistent.achieved_endings and ((7 in persistent.achieved_endings) == False)
        assert eval l5_variant_seen("l5_p1_twin", 5)
        assert eval check_week3_unlocked()
        run Start("ch1_arrive")
        advance until eval week_count == 3 timeout 15.0
    testcase p1_e7:
        run Start("dot_l5_p1_e7")
        advance until screen "action_review" timeout 28.0
        click "（抬起头。）"
        advance until screen "vote_choice" timeout 28.0
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 28.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "我信。他就是接手者，结案陈词成立"
        advance until screen "choice" timeout 30.0
        click "（选择：香月与麦卡托共谋。）"
        advance until screen "main_menu" timeout 85.0
        assert eval 5 in persistent.achieved_endings and ((7 in persistent.achieved_endings) == True)
        assert eval l5_variant_seen("l5_p1_twin", 5)
        assert eval check_week3_unlocked()
    testcase p2_plain:
        run Start("dot_l5_p2_plain")
        advance until screen "action_review" timeout 28.0
        click "（抬起头。）"
        advance until screen "vote_choice" timeout 28.0
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 28.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "我信。他就是接手者，结案陈词成立"
        advance until screen "choice" timeout 30.0
        click "（选择：香月与夕颜共谋。）"
        advance until screen "main_menu" timeout 85.0
        assert eval 5 in persistent.achieved_endings and ((7 in persistent.achieved_endings) == False)
        assert eval l5_variant_seen("l5_p2_yugao", 5)
        assert eval check_week3_unlocked()
    testcase p2_e7:
        run Start("dot_l5_p2_e7")
        advance until screen "action_review" timeout 28.0
        click "（抬起头。）"
        advance until screen "vote_choice" timeout 28.0
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 28.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "我信。他就是接手者，结案陈词成立"
        advance until screen "choice" timeout 30.0
        click "（选择：香月与夕颜共谋。）"
        advance until screen "main_menu" timeout 85.0
        assert eval 5 in persistent.achieved_endings and ((7 in persistent.achieved_endings) == True)
        assert eval l5_variant_seen("l5_p2_yugao_superseded", 5)
        assert eval check_week3_unlocked()
        assert eval not l5_variant_seen("l5_p2_yugao", 5)

label dot_l5_long_review:
    $ main_menu = False
    $ week_count = 2
    python:
        for _stage in ("d1", "d2", "d3", "d4", "d5", "d6", "d7", "ch2", "ch3"):
            for _i in range(3):
                act_record("dot_review_" + _stage + str(_i), "talk", _stage, "ch3_final_scene", text="我记得那扇门。")
    call open_action_review from _dot_l5_review_return
    "DOT_LONG_REVIEW_EXIT"
    return

testcase dot_l5_long_review_exit:
    run Start("dot_l5_long_review")
    advance until screen "action_review" timeout 20.0
    pause 0.5
    assert eval len(action_review_rows_refined()) == 27
    click "（抬起头。）"
    advance until "DOT_LONG_REVIEW_EXIT" timeout 6.0
