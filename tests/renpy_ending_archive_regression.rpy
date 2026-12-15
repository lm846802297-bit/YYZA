# QA only. Run in an isolated copy with a new Ren'Py profile.
label dot_archive_start(mode):
    $ main_menu = False
    $ set_story_day(8)
    $ set_layer(4)
    $ week_count = 2
    $ persistent.week_ever_reached = 2
    $ persistent.achieved_endings = [4]
    $ persistent.ending_variant_seen = {}
    $ persistent.ending_weeks = {}
    $ persistent.l5_p13_seen = False
    $ persistent.p13_mastermind_seen = False
    $ collected = ["R11", "R12"]
    $ completed_reasoning_chains = {"RC_L5_001", "RC_L5_002", "RC_L5_003"}
    $ act_record("d1s06_speak_up", "speech", "d1", "ch01_start")
    if mode == "diligent":
        python:
            for _spot in ACT_EXPLORE_IDS:
                act_record(_spot, "explore", _spot[:2], "ch3_final_scene")
                act_note_visit(_spot)
    elif mode == "reader":
        $ collected += ["H18", "H19", "H20", "H21", "H23", "H05", "H33", "H16", "H34"]
        python:
            for _sid in ("U1-A4", "U1-A5", "U1-A6", "U1-A7", "U1-A8", "U1-A9", "U1-A11", "U1-A12", "U1-B2", "U1-B4"):
                hs_submit(_sid)
    jump ch3_final_scene

label dot_archive_spectator:
    call dot_archive_start("spectator") from _dot_archive_spectator_back
    return

label dot_archive_diligent:
    call dot_archive_start("diligent") from _dot_archive_diligent_back
    return

label dot_archive_reader:
    call dot_archive_start("reader") from _dot_archive_reader_back
    return

testsuite dot_archive_routes:
    testcase spectator:
        run Start("dot_archive_spectator")
        advance until screen "action_review" timeout 30.0
        click "（抬起头。）"
        advance until screen "vote_choice" timeout 30.0
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 30.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "我信。他就是接手者，结案陈词成立"
        advance until screen "choice" timeout 30.0
        assert eval _act_explore_count() == 0
        click "（选择：看客。）"
        advance until screen "credits_roll" timeout 60.0
        keysym "K_ESCAPE"
        advance until screen "main_menu" timeout 25.0
        assert eval 5 in persistent.achieved_endings
        assert eval l5_collection_index() == [("看客", True)]
        assert eval ("看客", 2) in ending_variant_seen_list(5)
        assert eval ENDING_VARIANTS[5]["p18"][1] in ending_review_annotations(5)
        assert eval ENDING_VARIANTS[5]["p19"][1] not in ending_review_annotations(5)
    testcase diligent:
        run Start("dot_archive_diligent")
        advance until screen "action_review" timeout 30.0
        click "（抬起头。）"
        advance until screen "vote_choice" timeout 30.0
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 30.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "我信。他就是接手者，结案陈词成立"
        advance until screen "choice" timeout 30.0
        assert eval _act_explore_count() == 5
        click "（选择：勤勉者。）"
        advance until screen "credits_roll" timeout 60.0
        keysym "K_ESCAPE"
        advance until screen "main_menu" timeout 25.0
        assert eval l5_collection_index() == [("勤勉者", True)]
        assert eval ("勤勉者", 2) in ending_variant_seen_list(5)
        assert eval ENDING_VARIANTS[5]["p19"][1] in ending_review_annotations(5)
        assert eval ENDING_VARIANTS[5]["p18"][1] not in ending_review_annotations(5)
    testcase reader:
        run Start("dot_archive_reader")
        advance until screen "action_review" timeout 30.0
        click "（抬起头。）"
        advance until screen "vote_choice" timeout 30.0
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 30.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "料及者：读到最后一页的人"
        advance until screen "credits_roll" timeout 60.0
        keysym "K_ESCAPE"
        advance until screen "main_menu" timeout 25.0
        assert eval 5 in persistent.achieved_endings
        assert eval l5_collection_index() == [("料及者", True)]
        assert eval not l5_variant_seen("l5_narrator")
        assert eval persistent.l5_p13_seen and not persistent.p13_mastermind_seen
        assert eval ("料及者", 2) in ending_variant_seen_list(5)
        assert eval ("料及者·追记", 2) in ending_variant_seen_list(5)
        assert eval ENDING_VARIANTS[5]["p13"][1] in ending_review_annotations(5)

label dot_archive_states:
    $ main_menu = False
    $ week_count = 3
    $ persistent.ending_variant_seen = {5: {"l5_narrator": 2, "l5_kiyohara": 2, "l5_p1_twin": 2, "l5_p2_yugao_superseded": 2, "l5_p11_innocent": 2}, 7: {"e7_yugao_mastermind": 2}}
    $ persistent.l5_p13_seen = True
    $ persistent.p13_mastermind_seen = False
    $ hs_reflect_fired = {str(i): True for i in range(14)}
    "QA legacy reader"
    call p13_mastermind_ending from _dot_archive_master_after_old
    "QA old reader then master"
    $ persistent.ending_variant_seen = {}
    $ persistent.l5_p13_seen = False
    $ persistent.p13_mastermind_seen = False
    $ week_count = 1
    call p13_mastermind_ending from _dot_archive_master_first
    "QA master only"
    $ week_count = 2
    call p13_reader_ending from _dot_archive_reader_second
    $ week_count = 3
    call p13_reader_ending from _dot_archive_reader_repeat
    "QA master then reader"
    $ persistent.ending_variant_seen = {5: {"l5_e7_yugao_mastermind": 2, "unknown_record": 1, "pd1": 2}}
    "QA legacy review"
    $ persistent.ending_variant_seen = {5: {"l5_narrator": 2}}
    $ persistent.l5_p13_seen = True
    $ persistent.p13_mastermind_seen = True
    $ record_l5_variant("l5_p18_spectator", 5)
    "QA legacy shared date"
    return

testsuite dot_archive_states_suite:
    testcase independent_attributions:
        run Start("dot_archive_states")
        advance until "QA legacy reader" timeout 15.0
        assert eval l5_variant_seen("l5_p13") and not l5_variant_seen("l5_narrator")
        assert eval ("料及者", 2) in ending_variant_seen_list(5)
        assert eval "l5_p13" not in persistent.ending_variant_seen[5] and "l5_narrator" in persistent.ending_variant_seen[5]
        assert eval not all_l5_required_endings_seen() and not l5_p17_ready()
        assert eval "p17" not in _stackable_variant_keys(5) and "complicit_reader" not in hs_achievements
        advance until "QA old reader then master" timeout 35.0
        assert eval ("料及者", 2) in ending_variant_seen_list(5)
        assert eval ("香月主谋·叙述者", 3) in ending_variant_seen_list(5)
        assert eval all_l5_required_endings_seen() and l5_p17_ready()
        assert eval "p17" in _stackable_variant_keys(5)
        advance until "QA master only" timeout 35.0
        assert eval l5_collection_index() == [("香月主谋·叙述者", True)]
        assert eval not l5_variant_seen("l5_p13")
        advance until "QA master then reader" timeout 35.0
        assert eval ending_variant_seen_list(5) == [("香月主谋·叙述者", 1), ("料及者", 2)]
        advance until "QA legacy review" timeout 12.0
        assert eval l5_e7_seen() and ("夕颜独谋", True) in l5_collection_index()
        assert eval ("夕颜独谋", 2) in ending_variant_seen_list(5)
        assert eval ("雾绘之死的疑点", 2) in ending_variant_seen_list(5)
        assert eval len(ending_variant_seen_list(5)) == 2
        assert eval ending_review_annotations(5) == [ENDING_VARIANTS[7]["pd1"][1]]
        assert eval not ending_review_annotations(7)
        advance until "QA legacy shared date" timeout 12.0
        assert eval ("料及者", None) in ending_variant_seen_list(5) and ("香月主谋·叙述者", None) in ending_variant_seen_list(5)
        assert eval persistent.ending_variant_seen[5]["l5_narrator"] == 2 and "l5_p13" not in persistent.ending_variant_seen[5]
        assert eval l5_variant_seen("l5_narrator") and l5_variant_seen("l5_p13")

label dot_archive_four:
    $ main_menu = False
    $ persistent.first_week_l4_complete = False
    $ persistent.achieved_endings = [4]
    $ persistent.l4_variants = ["killed"]
    "QA killed alone"
    $ persistent.l4_variants = ["killed", "unresolved"]
    "QA missing"
    $ persistent.l4_variants = ["killed", "unresolved", "truth"]
    "QA revealed"
    call screen ending_screen(layer=4, branch="unresolved", allow_retry=False)
    "QA after another week"
    return

label dot_archive_mixed:
    $ main_menu = False
    $ persistent.achieved_endings = [True, 0, " 2 ", "EX", None, 2, "4", 7, "7", 3.9]
    $ persistent.ending_weeks = {"2": "1", 4: 2, "7": "?"}
    $ persistent.ending_variant_seen = {"4": {"trust": "2"}}
    $ persistent.l4_variants = ["truth"]
    "QA mixed layers"
    return

testsuite dot_archive_four_suite:
    testcase review_clues:
        run Start("dot_archive_four")
        advance until "QA killed alone" timeout 12.0
        assert eval ending_achieved_list()[0][1:3] == ("灭口", "礼拜堂的烛光晃了一下。我的话断在了这里。")
        assert eval any(x.item_id == "end4" and "绢代" not in x.name + x.description for x in _mem_collect())
        advance until "QA missing" timeout 12.0
        assert eval ending_branch_marks(4) == ["悬案", "灭口"]
        assert eval "安娜斯塔西亚" not in ending_achieved_list()[0][1] and "绢代" not in ending_line_text(4)
        advance until "QA revealed" timeout 12.0
        assert eval ending_achieved_list()[0][1:3] == (ENDING_TITLES[4], ENDING_LINE[4])
        assert eval any(x.item_id == "end4" and "绢代" in x.description for x in _mem_collect())
        advance until screen "ending_screen" timeout 12.0
        assert eval renpy.get_displayable("ending_screen", "ending_line").get_all_text() == cb_label("warning", "悬案。那扇门，我终究没有推开。")
        click "〔就这样结束〕"
        advance until "QA after another week" timeout 12.0
        assert eval ending_line_text(4) == ENDING_LINE[4]

    testcase mixed_layers:
        run Start("dot_archive_mixed")
        advance until "QA mixed layers" timeout 12.0
        assert eval [x.item_id for x in _mem_collect() if x.section == "endings"] == ["end2", "end4", "end7"]
        assert eval [(r[0], r[3]) for r in ending_achieved_list()] == [(2, 1), (4, 2), (7, None)]
        assert eval ending_variant_seen_list(4) == [("接纳", 2)]
        assert eval ending_branch_marks(4) == ["真"]
        assert eval get_player_profile()[-1] == 3 and replay_layer() == 7
        assert eval persistent.achieved_endings == [True, 0, " 2 ", "EX", None, 2, "4", 7, "7", 3.9]
