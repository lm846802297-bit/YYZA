label qa_ex_slot_start:
    $ main_menu = False
    $ set_story_day(7)
    $ week_count = 1
    $ persistent.week_ever_reached = 1
    $ persistent.locked_features = {"week_2_dual_memory": False, "week_3_true_ending": False}
    $ persistent.achieved_endings = []
    $ persistent.ending_weeks = {}
    $ persistent.ending_variant_seen = {}
    $ persistent.max_layer_ever = 0
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = ["R08", "R09", "R10"]
    $ set_layer(4)
    $ renpy.save("ending-E0", extra_info="原有测试存档")
    $ qa_old_slot = renpy.slot_json("ending-E0")
    jump node_n4

label qa_ex_legacy_start:
    $ persistent.achieved_endings = [0, 1, 2, 3, 4, 5, 6]
    $ persistent.week_ever_reached = 2
    $ qa_ach = {a[0]: a[3] for a in get_achievements()}
    $ qa_profile = get_player_profile()
    call screen qa_ex_ready
    return

screen qa_ex_ready():
    textbutton "完成" action Return()

testsuite qa_ex_slot:
    testcase ex_record:
        run Start("qa_ex_slot_start")
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "「……香月。」"
        advance until screen "ending_screen" timeout 35.0
        assert eval 0 not in persistent.achieved_endings
        assert eval 0 not in persistent.ending_weeks
        assert eval 0 not in persistent.ending_variant_seen
        assert eval renpy.slot_json("ending-E0") == qa_old_slot
        assert eval persistent.week_ever_reached == 2
        assert eval persistent.locked_features["week_2_dual_memory"]
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
    testcase legacy_count:
        run Start("qa_ex_legacy_start")
        advance until screen "qa_ex_ready" timeout 15.0
        assert eval not qa_ach["all_endings"]
        assert eval all(n[0] != "note4" for n in qa_profile[2])
        $ persistent.achieved_endings.append(7)
        assert eval {a[0]: a[3] for a in get_achievements()}["all_endings"]
        assert eval any(n[0] == "note4" for n in get_player_profile()[2])
        $ persistent.achieved_endings = [1, 0]
        assert eval replay_layer() == 1
        $ persistent.achieved_endings = [0]
        assert eval not replay_available() and replay_layer() is None
        assert eval not {a[0]: a[3] for a in get_achievements()}["first_ending"]
    testcase week_progression:
        run Start("qa_ex_legacy_start")
        advance until screen "qa_ex_ready" timeout 15.0
        $ persistent.achieved_endings = []
        $ persistent.week_ever_reached = 1
        $ persistent.locked_features = {"week_2_dual_memory": False, "week_3_true_ending": False}
        $ record_ending_reached(1, 1)
        assert eval persistent.achieved_endings == [1] and persistent.week_ever_reached == 1
        $ record_ending_reached(4, 1)
        assert eval persistent.achieved_endings == [1, 4] and persistent.week_ever_reached == 2 and persistent.locked_features["week_2_dual_memory"]
        $ record_ending_reached(5, 2)
        assert eval persistent.achieved_endings == [1, 4, 5] and persistent.week_ever_reached == 3 and persistent.locked_features["week_3_true_ending"]
        $ record_ending_reached(1, 1)
        assert eval persistent.achieved_endings == [1, 4, 5] and persistent.week_ever_reached == 3
