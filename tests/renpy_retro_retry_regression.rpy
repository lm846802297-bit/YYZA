# Run only in an isolated Ren'Py test profile: fixture resets persistent retro state.
label dot_retro_retry_fixture:
    $ persistent.ending_seen_e1 = True
    $ persistent.week_ever_reached = 2
    $ persistent.retro_cleared = []
    $ week_count = 2
    $ truth_layer = 1.0
    $ collected = ["R09", "R02", "H05", "R03", "H26", "R17"]
    call retro_review_cases
    call screen dot_retro_fixture_done

label dot_retro_finish_fixture:
    $ persistent.ending_seen_e1 = True
    $ persistent.week_ever_reached = 2
    $ persistent.retro_cleared = ["RF1", "RF2", "RF3"]
    $ week_count = 2
    $ truth_layer = 1.0
    $ collected = ["R17", "R10"]
    call retro_review_cases
    call screen dot_retro_fixture_done

label dot_retro_epilogue_fixture:
    $ persistent.ending_seen_e1 = True
    $ persistent.week_ever_reached = 2
    $ persistent.retro_cleared = []
    $ week_count = 2
    $ collected = ["R17", "R10"]
    jump ch3_epilogue

screen dot_retro_fixture_done():
    text "dot fixture done"

testsuite dot_retro_retry:
    testcase exit_and_hide_unearned_answer:
        run Start("dot_retro_retry_fixture")
        advance until screen "retro_falsify_screen" timeout 14.0
        assert eval can_enter_retro() and retro_has_pending_cases()
        assert eval [c["id"] for c in retro_ready_cases()] == ["RF1", "RF2", "RF3"]
        pause 0.55
        click "离开这里"
        assert screen "dot_retro_fixture_done"
        assert eval truth_layer == 1.0 and not persistent.retro_cleared

    testcase fourth_case_reaches_layer_once:
        run Start("dot_retro_finish_fixture")
        advance until screen "retro_falsify_screen" timeout 14.0
        assert eval not all_retro_cleared()
        pause 0.55
        click expression ("回头看看：「" + retro_case_text("H30") + "」")
        advance until screen "choice" timeout 16.0
        pause 0.55
        click expression retro_case_text("R10")
        advance until screen "retro_falsify_screen" timeout 16.0
        assert eval all_retro_cleared() and persistent.retro_cleared.count("RF4") == 1
        assert eval truth_layer == 1.0 and not retro_has_pending_cases()
        pause 0.55
        click "离开这里"
        advance until screen "dot_retro_fixture_done" timeout 15.0
        assert eval truth_layer == 2.0

    testcase epilogue_late_case_can_be_skipped:
        run Start("dot_retro_epilogue_fixture")
        advance until "（回头看看当初的推论。）" timeout 30.0
        assert eval [c["id"] for c in retro_ready_cases()] == ["RF4"]
        pause 0.6
        click "（回头看看当初的推论。）"
        advance until screen "retro_falsify_screen" timeout 12.0
        pause 0.6
        click "离开这里"
        advance until "案子结束了。" timeout 25.0
        assert eval not persistent.retro_cleared
