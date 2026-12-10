# Run only in an isolated Ren'Py project and save directory.
label yyza_test_n3_retry_state:
    $ set_story_day(7)
    $ set_layer(2)
    $ collected = ["R06", "R07", "R25"]
    $ pb_record_stance("d7_kisarazu_L3", "kisarazu", 2, "silence", "doubt")
    jump node_n3

testsuite yyza_n3_retry_state:
    testcase can_retry_twice_without_counting_abandoned_votes:
        run Start("yyza_test_n3_retry_state")
        advance until screen "dual_opposition_panel" timeout 20.0
        click "×"
        advance until screen "notebook_3d_screen" timeout 20.0
        click "合上手帐"
        advance until "附和。" timeout 20.0
        click "附和。"
        advance until screen "ending_screen" timeout 20.0
        assert eval current_layer() == 3
        assert eval [s["theater_id"] for s in stance_records] == ["d7_kisarazu_L3", "N3"]
        click "〔返回选择点〕"
        advance until screen "dual_opposition_panel" timeout 20.0
        assert eval current_layer() == 2
        assert eval [s["theater_id"] for s in stance_records] == ["d7_kisarazu_L3"]
        assert eval 3 in persistent.achieved_endings
        click "×"
        advance until screen "notebook_3d_screen" timeout 20.0
        click "合上手帐"
        advance until "附和。" timeout 20.0
        click "附和。"
        advance until screen "ending_screen" timeout 20.0
        assert eval [s["theater_id"] for s in stance_records] == ["d7_kisarazu_L3", "N3"]
        click "〔返回选择点〕"
        advance until screen "dual_opposition_panel" timeout 20.0
        run Function(renpy.load, "checkpoint-n3")
        advance until screen "dual_opposition_panel" timeout 20.0
        assert eval current_layer() == 2 and [s["theater_id"] for s in stance_records] == ["d7_kisarazu_L3"]
