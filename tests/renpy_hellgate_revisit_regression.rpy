# Load this suite in an isolated Ren'Py project with separate saves.
label dot_hellgate_revisit_start:
    $ set_story_day(3)
    $ record_window_visit(2, "hellgate")
    $ add_clue("H18", title="小孔的旧笔记", text="先前的现场笔记。")
    $ add_clue("H20", silent=True)
    $ dot_hellgate_h18_before = dict(clue_meta["H18"])
    call play_investigation("hellgate")
    "测试：已离开地狱之门。"
    return

testsuite dot_hellgate_revisit:
    testcase revisit_completes_ritual_and_investigation:
        run Start("dot_hellgate_revisit_start")
        pause until screen "investigation" timeout 9.0
        assert eval investigation_collected["hellgate"] == set() and hellgate_ritual_step == 0
        click pos (1104, 405)
        assert eval "hs_h18" in ambient_seen["hellgate"]
        assert eval investigation_collected["hellgate"] == {"H18"} and hellgate_ritual_step == 1
        assert eval clue_meta["H18"] == dot_hellgate_h18_before and clue_order.count("H18") == 1
        click pos (1655, 540)
        assert eval hellgate_ritual_step == 2
        click "左手的钥匙"
        assert eval get_selected_evidence() == "H20"
        click pos (1110, 635)
        assert eval hellgate_ritual_done
        click pos (422, 281)
        assert eval investigation_complete("hellgate") and investigation_finishing["hellgate"]
        pause until "测试：已离开地狱之门。" timeout 9.0
        assert eval investigation_left["hellgate"]

    testcase revisit_peephole_as_last_hotspot:
        run Start("dot_hellgate_revisit_start")
        pause until screen "investigation" timeout 9.0
        click pos (1655, 540)
        click pos (422, 281)
        assert eval not investigation_finishing["hellgate"]
        click pos (1104, 405)
        assert eval "hs_h18" in ambient_seen["hellgate"]
        assert eval investigation_complete("hellgate") and investigation_finishing["hellgate"]
        pause until "测试：已离开地狱之门。" timeout 9.0
