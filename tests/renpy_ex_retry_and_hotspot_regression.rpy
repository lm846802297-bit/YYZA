label qa_n4_retry_start:
    $ main_menu = False
    $ set_story_day(7)
    $ week_count = 1
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = ["R08", "R09", "R10"]
    $ set_layer(4)
    scene black
    jump node_n4

label qa_hotspot_repeat_start:
    $ main_menu = False
    $ set_story_day(1)
    $ collected = ["H16"]
    $ clue_meta = {}
    $ clue_order = []
    $ ambient_seen = {}
    $ start_investigation("hellgate")
    "QA 勘验完成。"
    return

testsuite qa_retry_hotspot:
    testcase ex_retry:
        run Start("qa_n4_retry_start")
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        assert eval renpy.can_load("checkpoint-n4")
        run SetVariable("qa_n4_checkpoint_mtime", renpy.slot_mtime("checkpoint-n4"))
        click "「……香月。」"
        advance until screen "ending_screen" timeout 35.0
        click "〔返回选择点〕"
        pause until screen "choice" timeout 6.0
        assert eval renpy.showing("black") and not renpy.showing("bg_exterior_night")
        assert eval renpy.slot_mtime("checkpoint-n4") == qa_n4_checkpoint_mtime
        assert eval current_layer() == 4
        click "〔就这样结束〕"
        advance until screen "ending_screen" timeout 35.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 4
    testcase normal_n4_retry:
        run Start("qa_n4_retry_start")
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        run SetVariable("qa_n4_checkpoint_mtime", renpy.slot_mtime("checkpoint-n4"))
        click "〔就这样结束〕"
        advance until screen "ending_screen" timeout 35.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 4
        click "〔返回选择点〕"
        pause until screen "choice" timeout 6.0
        assert eval renpy.showing("black") and current_layer() == 4
        assert eval renpy.slot_mtime("checkpoint-n4") == qa_n4_checkpoint_mtime
    testcase repeat_hotspot:
        run Start("qa_hotspot_repeat_start")
        pause until screen "investigation" timeout 20.0
        click "断头台"
        assert eval selected_evidence == "H16"
        click pos (1655, 540)
        pause 0.2
        assert eval ("hs_h16", "H16") in evidence_used_log and has("U_GUILLOTINE_ANGLE")
        run Function(renpy.hide_screen, "notify")
        click "断头台"
        click pos (1655, 540)
        pause 0.2
        assert eval renpy.get_screen("notify") is not None
        assert eval renpy.get_screen("notify").scope["message"] == "（……没有新的发现。）"
        assert eval selected_evidence is None
