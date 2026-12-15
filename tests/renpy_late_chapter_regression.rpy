# In a fresh, isolated QA copy only: disable AI and use sandbox-only saves.
# Some cases preseed late-game clues or prior ending history; they test the UI from that point.

# QA: start at chapter-nine reveal, then use the actual dialogue menus.
label dot_late_reveal:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(2)
    $ collected = ["H06", "H34"]
    $ persistent.achieved_endings = []
    jump ch3_truth_reveal

label dot_test_puzzle_reset:
    $ main_menu = False
    $ start_fill_blank_puzzle("L4_main")
    $ current_puzzle.fill_blank("blank_1", "身份")
    $ current_puzzle.select_blank("blank_2")
    "DOT_PUZZLE_TEST"
    return

testsuite dot_puzzle_controls:
    testcase reset:
        run Start("dot_test_puzzle_reset")
        advance until screen "fill_blank_puzzle" timeout 7.0
        assert eval current_puzzle.user_answers == {"blank_1": "身份"}
        click "清空重填"
        assert eval renpy.get_screen("fill_blank_puzzle") is not None
        assert eval not current_puzzle.user_answers
        assert eval current_puzzle.selected_blank is None
        click "放弃"
        assert eval renpy.get_screen("fill_blank_puzzle") is None

testsuite dot_late_flow:
    testcase reveal_to_n3_oppose:
        run Start("dot_late_reveal")
        advance until screen "choice" timeout 25.0
        click "把这一条记进手帐"
        advance until eval has("R08") timeout 10.0
        advance until screen "choice" timeout 25.0
        click "凶手是雾绘。她照着那十部小说杀人，最后连自己也算进了第十个。"
        advance until screen "choice" timeout 25.0
        click "（继续）"
        advance until screen "fill_blank_puzzle" timeout 25.0
        click "放弃"
        advance until screen "choice" timeout 25.0
        click "（我嘴上没作声。这是中道教授背书的，我不好当面驳。）"
        advance until screen "pre_judgment" timeout 22.0
        click "我还看不出来"
        advance until screen "choice" timeout 50.0
        click "（先不驳。听他说完。）"
        advance until screen "closure_report_screen" timeout 50.0
        click "再想想"
        advance until screen "step_monologue_screen" timeout 14.0
        click "一个读不懂日语的人，怎么可能照着日文书名布这么大一个局"
        advance until eval current_q == 1 timeout 14.0
        advance until screen "step_monologue_screen" timeout 14.0
        click "神经再生？这不是推理"
        advance until eval current_q == 2 timeout 14.0
        advance until screen "step_monologue_screen" timeout 14.0
        click "这个对应关系本身是不是就有假"
        advance until screen "dual_opposition_panel" timeout 28.0
        click "×"
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 25.0
        assert eval has("R08") and sm_vote3() == "oppose"
        click "反对。"
        advance until eval current_layer() == 4 timeout 18.0
        assert eval current_layer() == 4

label dot_n4_true_to_e4:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(4)
    $ week_count = 1
    $ collected = ["R08", "R09", "R10"]
    $ persistent.achieved_endings = []
    $ persistent.l4_variants = None
    $ _n4_prejudged = False
    jump node_n4

testsuite dot_e4_main:
    testcase e4:
        run Start("dot_n4_true_to_e4")
        advance until screen "notebook_3d_screen" timeout 15.0
        click "合上手帐"
        advance until screen "pre_judgment" timeout 25.0
        click "我还看不出来"
        advance until screen "choice" timeout 15.0
        click "「……今镜绢代。」"
        advance until screen "closure_report_screen" timeout 20.0
        click "我不完全认同，先记下"
        advance until screen "perjury_detection_screen" timeout 30.0
        click "关闭"
        advance until screen "step_monologue_screen" timeout 14.0
        click "就是那个人干的"
        advance until eval current_q == 1 timeout 14.0
        advance until screen "step_monologue_screen" timeout 14.0
        click "她最奇怪了"
        advance until eval current_q == 2 timeout 14.0
        advance until screen "step_monologue_screen" timeout 14.0
        click "灰是撒的"
        advance until screen "statement_flip" timeout 40.0
        click "翻回手帐"
        click "合上手帐"
        advance until screen "statement_flip" timeout 40.0
        click "（不翻）"
        advance until screen "choice" timeout 50.0
        click "（继续）"
        advance until screen "choice" timeout 40.0
        click "（继续）"
        advance until screen "choice" timeout 40.0
        click "（继续）"
        advance until screen "identity_deduction_screen" timeout 40.0
        click "关闭"
        advance until screen "choice" timeout 40.0
        click "（直接去二楼。）"
        advance until screen "choice" timeout 40.0
        click "〔不再追问动机。〕"
        advance until screen "choice" timeout 40.0
        click "（继续）"
        advance until screen "choice" timeout 40.0
        click "（继续）"
        advance until eval 4 in persistent.achieved_endings timeout 40.0
        assert eval "truth" in persistent.l4_variants
        assert eval check_week2_unlocked()
        advance until screen "ending_screen" timeout 70.0
        assert eval persistent.first_week_l4_complete and week_count == 1
        assert eval not has("R11")
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 50.0
        assert eval main_menu

label dot_test_identity_reset:
    $ main_menu = False
    $ start_identity_deduction("hiyosa")
    $ current_identity.select_trait(current_identity.collected_traits[0])
    $ current_identity.selected_identity = current_identity.candidate_identities[0]
    "DOT_IDENTITY_TEST"
    return

label dot_test_contradiction_reset:
    $ main_menu = False
    $ start_contradiction_match("L3H3_my_alibi")
    $ current_contradiction.select_left(1)
    $ current_contradiction.select_right(0)
    "DOT_CONTRADICTION_TEST"
    return

testsuite dot_reset_other:
    testcase identity:
        run Start("dot_test_identity_reset")
        advance until screen "identity_deduction_screen" timeout 7.0
        click "清空重选"
        assert eval renpy.get_screen("identity_deduction_screen") is not None
        assert eval not current_identity.selected_traits
        assert eval current_identity.selected_identity is None
        click "关闭"
        assert eval renpy.get_screen("identity_deduction_screen") is None
    testcase contradiction:
        run Start("dot_test_contradiction_reset")
        advance until screen "contradiction_match" timeout 7.0
        assert eval current_contradiction.is_ready()
        click "清空重选"
        assert eval renpy.get_screen("contradiction_match") is not None
        assert eval (current_contradiction.selected_left, current_contradiction.selected_right) == (-1, -1)
        click "放弃"
        assert eval renpy.get_screen("contradiction_match") is None

label dot_e57(open_e7=False):
    $ main_menu = False
    $ set_story_day(8)
    $ set_layer(4)
    $ week_count = 2
    $ persistent.achieved_endings = []
    $ persistent.ending_variant_seen = {}
    $ collected = ["R11", "R12"] + (["H31", "R20", "R18"] if open_e7 else [])
    $ completed_reasoning_chains = {"RC_L5_001", "RC_L5_002", "RC_L5_003"}
    jump ch3_final_scene

label dot_e7():
    call dot_e57(True) from _dot_qa_e7_return
    return

testsuite dot_e57_main:
    testcase e5_no_e7:
        run Start("dot_e57")
        advance until screen "vote_choice" timeout 20.0
        assert eval renpy.get_screen("vote_choice").scope["items"][1][1] is None
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 25.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "我信。他就是接手者，结案陈词成立"
        advance until screen "choice" timeout 30.0
        click "（继续查看本周目的其他记录。）"
        advance until screen "main_menu" timeout 60.0
        assert eval 5 in persistent.achieved_endings and 7 not in persistent.achieved_endings
    testcase e7_vote:
        run Start("dot_e7")
        advance until screen "vote_choice" timeout 20.0
        assert eval renpy.get_screen("vote_choice").scope["items"][1][1] is None
        click "「……我认同。」"
        advance until screen "pre_judgment" timeout 25.0
        click "我还看不出来"
        advance until screen "triple_verify_screen" timeout 45.0
        click "关闭"
        advance until screen "choice" timeout 30.0
        click "我信。他就是接手者，结案陈词成立"
        advance until screen "choice" timeout 30.0
        click "（继续查看本周目的其他记录。）"
        advance until screen "choice" timeout 30.0
        click "（选择：夕颜独谋。）"
        advance until screen "main_menu" timeout 70.0
        assert eval 5 in persistent.achieved_endings and 7 in persistent.achieved_endings
        assert eval l5_variant_seen("e7_yugao_mastermind", 7)

label dot_e6():
    $ main_menu = False
    $ set_story_day(8)
    $ set_layer(5)
    $ week_count = 3
    $ persistent.week_ever_reached = 3
    $ collected = ["R11", "R12"]
    $ persistent.achieved_endings = [4, 5, 7]
    $ persistent.ending_variant_seen = {5: {"l5_narrator": 2, "l5_kiyohara": 2, "l5_p1_twin": 2, "l5_p2_yugao_superseded": 2, "l5_p11_innocent": 2}, 6: {"l6_p17_complicit": 3}, 7: {"e7_yugao_mastermind": 2}}
    $ rejected_count = 0
    jump ch3_final_scene

testsuite dot_e6_gate:
    testcase reject_to_receipt:
        run Start("dot_e6")
        advance until screen "rules_graduation_screen" timeout 20.0
        click "先不答，离开"
        advance until screen "vote_choice" timeout 20.0
        assert eval renpy.get_screen("vote_choice").scope["items"][1][1] == "reject"
        click "「……我不接受任何一种解答。」"
        advance until screen "manuscript_rewrite" timeout 14.0
        assert eval has("R23") and rejected_count == 1
        keysym "K_RETURN"
        advance until screen "choice" timeout 42.0
        click "（后退一步）"
        advance until screen "choice" timeout 90.0
        click "（尽头那块牌子，不见了。）"
        advance until screen "choice" timeout 35.0
        click "（不碰）"
        advance until screen "choice" timeout 28.0
        click "（试着认出其中一个人）"
        advance until screen "e6_receipt" timeout 28.0
        assert eval truth_layer == 6.0
        click "把这份控诉清单，折起来"
        advance until screen "reasoning_receipt" timeout 25.0
        assert eval _manor_inspected and rejected_count == 1

label dot_manor_last():
    $ main_menu = False
    $ set_story_day(8)
    $ week_count = 3
    $ set_layer(5)
    $ reach_truth_layer(6.0)
    $ persistent.achieved_endings = [4, 5, 7]
    $ _manor_inspected = []
    $ _manor_counter = []
    jump ch3_secret_manor_choice2

testsuite dot_manor_last_four:
    testcase seal:
        run Start("dot_manor_last")
        advance until screen "choice" timeout 40.0
        click "（环顾四周——想找出「在看的东西」）"
        advance until screen "choice" timeout 20.0
        click "（不问了）"
        advance until screen "choice" timeout 20.0
        click "（站着不动）"
        advance until screen "choice" timeout 20.0
        click "「……那就封起来吧。」"
        advance until eval _manor_seal_choice == "seal" timeout 10.0
        advance until screen "choice" timeout 30.0
        click "（不看了）"
        advance until screen "choice" timeout 30.0
        click "「那是因为我在不断推翻错误的假说。」"
        advance until screen "choice" timeout 30.0
        click "（不看了）"
        advance until screen "ch3_no_answer_screen" timeout 30.0
        assert eval renpy.get_screen("ch3_no_answer_screen").scope["branch"] == "seal"
        click "再想想"
        advance until eval _manor_reconsidered timeout 10.0
        click "接受"
        advance until screen "main_menu" timeout 30.0
        assert eval 6 in persistent.achieved_endings
    testcase struggle:
        run Start("dot_manor_last")
        advance until screen "choice" timeout 40.0
        click "（环顾四周——想找出「在看的东西」）"
        advance until screen "choice" timeout 20.0
        click "（不问了）"
        advance until screen "choice" timeout 20.0
        click "（站着不动）"
        advance until screen "choice" timeout 20.0
        click "「我不接受——但我也不知该怎么办。」"
        advance until eval _manor_seal_choice == "struggle" timeout 10.0
        advance until screen "choice" timeout 30.0
        click "（不拦）"
        advance until screen "choice" timeout 30.0
        click "「那是因为我在不断推翻错误的假说。」"
        advance until screen "choice" timeout 30.0
        click "（不看了）"
        advance until screen "ch3_no_answer_screen" timeout 30.0
        assert eval renpy.get_screen("ch3_no_answer_screen").scope["branch"] == "struggle"
        click "再想想"
        advance until eval _manor_reconsidered timeout 10.0
        click "接受"
        advance until screen "main_menu" timeout 30.0
        assert eval 6 in persistent.achieved_endings
    testcase truth:
        run Start("dot_manor_last")
        advance until screen "choice" timeout 40.0
        click "（环顾四周——想找出「在看的东西」）"
        advance until screen "choice" timeout 20.0
        click "（不问了）"
        advance until screen "choice" timeout 20.0
        click "（站着不动）"
        advance until screen "choice" timeout 20.0
        click "「不封。我要先自己找一遍真相。」"
        advance until eval _manor_seal_choice == "truth" timeout 10.0
        advance until screen "choice" timeout 30.0
        click "（不问）"
        advance until screen "choice" timeout 30.0
        click "「那是因为我在不断推翻错误的假说。」"
        advance until screen "choice" timeout 30.0
        click "（不看了）"
        advance until screen "ch3_no_answer_screen" timeout 30.0
        assert eval renpy.get_screen("ch3_no_answer_screen").scope["branch"] == "truth"
        click "再想想"
        advance until eval _manor_reconsidered timeout 10.0
        click "接受"
        advance until screen "main_menu" timeout 30.0
        assert eval 6 in persistent.achieved_endings
    testcase silent:
        run Start("dot_manor_last")
        advance until screen "choice" timeout 40.0
        click "（环顾四周——想找出「在看的东西」）"
        advance until screen "choice" timeout 20.0
        click "（不问了）"
        advance until screen "choice" timeout 20.0
        click "（站着不动）"
        advance until screen "choice" timeout 20.0
        click "（不答。）"
        advance until eval _manor_seal_choice == "struggle" timeout 10.0
        advance until screen "choice" timeout 30.0
        click "（——冲上去，抱住那桶水泥）"
        advance until screen "choice" timeout 30.0
        click "「那是因为我在不断推翻错误的假说。」"
        advance until screen "choice" timeout 30.0
        click "（不看了）"
        advance until screen "ch3_no_answer_screen" timeout 30.0
        assert eval renpy.get_screen("ch3_no_answer_screen").scope["branch"] == "struggle"
        click "再想想"
        advance until eval _manor_reconsidered timeout 10.0
        click "接受"
        advance until screen "main_menu" timeout 30.0
        assert eval 6 in persistent.achieved_endings


label dot_pattern_semi:
    $ main_menu = False
    $ pattern_theatre_interactivity = "semi"
    $ hs_reflect_fired = {"sample": True}
    $ hs_ai_reflect_fired = {"sample": True}
    $ pattern_theatre_start("awakening")
    call pattern_theatre_act3 from _dot_qa_pattern_semi_return
    return

label dot_pattern_full:
    $ main_menu = False
    $ pattern_theatre_interactivity = "full"
    $ hs_reflect_fired = {"sample": True}
    $ hs_ai_reflect_fired = {"sample": True}
    $ pattern_theatre_start("awakening")
    call pattern_theatre_act3 from _dot_qa_pattern_full_return
    return

label dot_pattern_echo_story:
    $ main_menu = False
    $ pattern_theatre_interactivity = "full"
    $ hs_reflect_fired = {str(i): True for i in range(10)}
    $ hs_echo_mode = True
    call dot_pattern_echo_interruption from _dot_qa_echo_resume
    "DOT_OUTER_STORY"
    return

label dot_pattern_echo_interruption:
    show screen hypothesis_panel
    "DOT_ORIGINAL_STORY"
    $ dot_qa_echo_story_resumed = True
    "DOT_NEXT_STORY_LINE"
    return

testsuite dot_pattern_echo_route:
    testcase preserve_story:
        run Start("dot_pattern_echo_story")
        advance until screen "hypothesis_panel" timeout 7.0
        click "⟳ 重演这段演出"
        advance until screen "pattern_theatre_act1_screen" timeout 7.0
        advance until screen "pattern_theatre_act3_full_screen" timeout 45.0
        click id "pattern_card_0"
        click id "pattern_card_1"
        click id "pattern_card_0"
        assert eval _pattern_full_selected == 0 and len(_pattern_revealed) == 2
        assert eval renpy.get_displayable("pattern_theatre_act3_full_screen", "pattern_finish") is None
        click id "pattern_card_2"
        click id "pattern_card_3"
        click id "pattern_card_4"
        click id "pattern_card_5"
        click id "pattern_card_6"
        click id "pattern_card_7"
        click id "pattern_card_8"
        click id "pattern_card_9"
        pause 0.8
        assert eval _pattern_act == 3 and _pattern_full_selected == len(PATTERN_LINES) - 1
        assert eval pattern_theatre_full_check_done()
        click "合上这一页"
        advance until eval getattr(store, "dot_qa_echo_story_resumed", False) timeout 10.0
        assert eval _pattern_act == 99

    testcase leave_before_last_card:
        run Start("dot_pattern_echo_story")
        advance until screen "hypothesis_panel" timeout 7.0
        click "⟳ 重演这段演出"
        advance until screen "pattern_theatre_act3_full_screen" timeout 45.0
        click id "pattern_card_1"
        assert eval len(_pattern_revealed) == 1 and not pattern_theatre_full_check_done()
        click "退出重演"
        advance until "DOT_NEXT_STORY_LINE" timeout 10.0
        assert eval _pattern_act == 99 and _pattern_final_card is None
        assert not screen "pattern_theatre_act3_full_screen"
        assert not screen "pattern_theatre_echo_exit"
        advance until "DOT_OUTER_STORY" timeout 8.0

label dot_pattern_chain_start:
    $ main_menu = False
    $ set_layer(5)
    $ timeline_marks = {}
    $ add_timeline_mark(1, 0, True)
    $ add_timeline_mark(3, 0, True)
    $ w_series_reset()
    $ pattern_theatre_interactivity = "full"
    $ pattern_theatre_start("awakening", "p16")
    call pattern_theatre_act3 from _dot_qa_pattern_chain_return
    return

testsuite dot_pattern_chain:
    testcase seven_rings:
        run Start("dot_pattern_chain_start")
        advance until screen "pattern_theatre_act3_full_screen" timeout 8.0
        assert eval not w_series_p7b_gate()
        $ add_timeline_mark(4, 0, True)
        assert eval w_series_p7b_gate() and len(w_series_chain()) == 7
        assert eval len(W1_CHAIN_VIZ) == len(CHAIN_LAYOUT) == len(w_series_chain())
        assert eval {code for _letter, _angle, codes in PATTERN_LETTER_LAYOUT for code in codes} == {entry[0] for entry in PATTERN_LINES}
        $ _pattern_revealed = set(range(len(PATTERN_LINES) - 1))
        click id "pattern_card_9"
        click id "pattern_finish"
        pause until screen "pattern_theatre_chain_screen" timeout 5.0
        pause until screen "pattern_theatre_act4_screen" timeout 12.0
        assert eval _pattern_final_card == list(PATTERN_FINAL_BY_VARIANT["p16"])
    testcase broken_ring:
        run Start("dot_pattern_chain_start")
        advance until screen "pattern_theatre_act3_full_screen" timeout 8.0
        $ add_timeline_mark(4, 0, True)
        $ w_series_falsify_ring(3)
        assert eval not w_series_p7b_gate()
        $ _pattern_revealed = set(range(len(PATTERN_LINES) - 1))
        click id "pattern_card_9"
        click id "pattern_finish"
        pause until screen "pattern_theatre_act4_screen" timeout 4.0
        assert not screen "pattern_theatre_chain_screen"

testsuite dot_pattern_modes:
    testcase semi:
        run Start("dot_pattern_semi")
        advance until screen "pattern_theatre_act3_screen" timeout 7.0
        click "继续"
        click "继续"
        click "继续"
        click "继续"
        click "继续"
        click "继续"
        click "继续"
        click "继续"
        click "继续"
        click "继续"
        advance until screen "pattern_theatre_act4_screen" timeout 8.0
        assert eval _pattern_final_card == list(PATTERN_FINAL_BY_VARIANT["p17"])
    testcase full:
        run Start("dot_pattern_full")
        advance until screen "pattern_theatre_act3_full_screen" timeout 7.0
        click id "pattern_card_0"
        click id "pattern_card_1"
        click id "pattern_card_0"
        assert eval _pattern_full_selected == 0 and len(_pattern_revealed) == 2
        assert eval renpy.get_displayable("pattern_theatre_act3_full_screen", "pattern_finish") is None
        click id "pattern_card_2"
        click id "pattern_card_3"
        click id "pattern_card_4"
        click id "pattern_card_5"
        click id "pattern_card_6"
        click id "pattern_card_7"
        click id "pattern_card_8"
        click id "pattern_card_9"
        pause 0.8
        assert eval _pattern_act == 3 and _pattern_full_selected == len(PATTERN_LINES) - 1
        assert eval pattern_theatre_full_check_done()
        click "合上这一页"
        advance until screen "pattern_theatre_act4_screen" timeout 8.0
        assert eval _pattern_final_card == list(PATTERN_FINAL_BY_VARIANT["p17"])

label dot_hypothesis_replay_tab:
    $ main_menu = False
    $ hs_replay_mode = True
    $ hs_echo_mode = False
    show screen hypothesis_panel
    "DOT_REPLAY_TAB"
    return

testsuite dot_hypothesis_replay:
    testcase tab_renders:
        run Start("dot_hypothesis_replay_tab")
        advance until screen "hypothesis_panel" timeout 10.0
        assert eval hs_replay_summary()["overall_title"] == hs_overall_rating()[0]
        assert eval renpy.get_screen("hypothesis_panel") is not None


# N3 to N4: late-chapter bootstrap, without pre-seeding either of the gated clues.
label dot_gate_boot(missing=False):
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(3)
    $ week_count = 1
    $ persistent.achieved_endings = []
    $ persistent.l4_variants = []
    $ add_clue("R08", silent=True)
    $ add_clue("H30", silent=True)
    if not missing:
        $ add_clue("H21", silent=True)
    jump node_n3

label dot_gate_missing:
    call dot_gate_boot(missing=True) from _dot_gate_missing_back

testcase n3_n4_clue_route:
    run Start("dot_gate_boot")
    advance until screen "dual_opposition_panel" timeout 28.0
    click "×"
    advance until screen "notebook_3d_screen" timeout 25.0
    click "合上手帐"
    advance until screen "choice" timeout 25.0
    click "反对。"
    advance until screen "choice" timeout 40.0
    click "（不再停，直接走。）"
    advance until screen "notebook_3d_screen" timeout 40.0
    click "合上手帐"
    advance until screen "choice" timeout 40.0
    click "有人故意让我们以为雾绘是凶手"
    advance until screen "choice" timeout 24.0
    click "楼梯平台上的那幅肖像画"
    advance until screen "pre_judgment" timeout 25.0
    click "我还看不出来"
    advance until screen "choice" timeout 35.0
    click "灰可以重新撒上去，不能证明钥匙没动过。"
    advance until screen "notebook_3d_screen" timeout 45.0
    assert eval has("H21") and has("H30")
    assert eval has("R08") and has("R09") and has("R10")


    click "合上手帐"
    advance until screen "pre_judgment" timeout 40.0
    click "我还看不出来"
    advance until screen "choice" timeout 25.0
    assert eval _n4["kind"] == "choice"
    click "「……今镜绢代。」"
    advance until screen "closure_report_screen" timeout 30.0
    click "我不完全认同，先记下"
    advance until screen "perjury_detection_screen" timeout 30.0
    click "关闭"
    advance until screen "step_monologue_screen" timeout 14.0
    click "就是那个人干的"
    advance until eval current_q == 1 timeout 14.0
    advance until screen "step_monologue_screen" timeout 14.0
    click "她最奇怪了"
    advance until eval current_q == 2 timeout 14.0
    advance until screen "step_monologue_screen" timeout 14.0
    click "灰是撒的"
    advance until screen "statement_flip" timeout 40.0
    click "翻回手帐"
    click "合上手帐"
    advance until screen "statement_flip" timeout 40.0
    click "（不翻）"
    advance until screen "choice" timeout 50.0
    click "（继续）"
    advance until screen "choice" timeout 40.0
    click "（继续）"
    advance until screen "choice" timeout 40.0
    click "（继续）"
    advance until screen "identity_deduction_screen" timeout 40.0
    click "关闭"
    advance until screen "choice" timeout 40.0
    click "（直接去二楼。）"
    advance until screen "choice" timeout 40.0
    click "〔不再追问动机。〕"
    advance until screen "choice" timeout 40.0
    click "（继续）"
    advance until screen "choice" timeout 40.0
    click "（继续）"
    advance until eval 4 in persistent.achieved_endings timeout 40.0
    assert eval "truth" in persistent.l4_variants
    assert eval check_week2_unlocked()
    advance until screen "ending_screen" timeout 70.0
    assert eval persistent.first_week_l4_complete and week_count == 1
    assert eval not has("R11")
    click "〔就这样结束〕"
    advance until screen "main_menu" timeout 50.0
    assert eval main_menu

testcase n3_n4_missing_evidence:
    run Start("dot_gate_missing")
    advance until screen "dual_opposition_panel" timeout 28.0
    click "×"
    advance until screen "notebook_3d_screen" timeout 25.0
    click "合上手帐"
    advance until screen "choice" timeout 25.0
    click "反对。"
    advance until screen "choice" timeout 40.0
    click "（不再停，直接走。）"
    advance until screen "notebook_3d_screen" timeout 40.0
    click "合上手帐"
    advance until screen "choice" timeout 40.0
    click "有人故意让我们以为雾绘是凶手"
    advance until screen "choice" timeout 24.0
    click "楼梯平台上的那幅肖像画"
    advance until screen "pre_judgment" timeout 25.0
    click "我还看不出来"
    advance until screen "notebook_3d_screen" timeout 45.0
    assert eval has("H30") and not has("H21")
    assert eval has("R08") and has("R10") and not has("R09")
    click "合上手帐"
    advance until screen "pre_judgment" timeout 40.0
    click "我还看不出来"
    advance until screen "choice" timeout 25.0
    assert eval _n4["kind"] != "choice"
    click "低下头，装作什么都没察觉"
    advance until screen "ending_screen" timeout 50.0
    click "〔就这样结束〕"
    advance until screen "main_menu" timeout 50.0
    assert eval "unresolved" in persistent.l4_variants and "truth" not in persistent.l4_variants
