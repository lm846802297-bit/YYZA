# 只在隔离副本投递文字事件。测试必须同时覆盖正确答案、只说出容器与否定句。
init 999 python:
    def dot_type_answer(value):
        import pygame_sdl2 as pg
        pg.event.post(pg.event.Event(pg.TEXTINPUT, text=value, test=True))

# F06：从上一个可玩节点 node_n1 真入口连续走，而不是直接跳输入框 label。
label dot_n1_flow_boot:
    $ main_menu = False
    $ set_story_day(4)
    $ set_layer(0)
    $ week_count = 1
    $ desc_fail_count = 0
    jump node_n1

# F06：N3 同样从上一可玩节点 ch3_makkato_conclusion 进入，覆盖两段连续流程。
label dot_n3_flow_boot:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(3)
    $ week_count = 1
    $ conclusion_fail_count = 0
    jump ch3_makkato_conclusion

testsuite dot_description_answers:
    testcase n1_locations:
        assert eval all(n1_matches_body_location(s) for s in ("藏在尸体当中", "把头藏于遗体之中", "藏尸于尸", "凶手把第三颗头藏在了尸体里", "藏在多侍摩的遗体里", "在棺木里的那具无头尸体中", "入殓所的棺材里那具尸体的肚子里", "在多侍摩体内", "尸体本身", "不是在门外，而是在尸体里面", "我认为，是在尸体里。", "藏在屍體裏面", "藏到了尸体里", "我想，藏在尸体里"))
        assert eval all(not n1_matches_body_location(s) for s in ("", "尸体旁边", "棺内", "多侍摩的棺木里", "尸体上", "我不认为是尸体里", "在尸体里吗？", "不是在尸体里，而是在棺材里", "他没有藏在遗体中", "棺材里还是尸体里", "不是藏在尸体里，是藏在门后"))
        assert eval all(n1_matches_container_location(s) for s in ("棺材里", "棺木之中", "凶手把第三颗头藏在了棺材里", "入殓所的棺材里", "多侍摩的棺材里", "棺內", "我觉得，是在棺材里", "应该是在棺材里"))
        assert eval all(not n1_matches_container_location(s) for s in ("棺材旁边", "不是在棺材里", "尸体里面", "在棺材里的尸体中"))
    testcase n1_followup:
        run Start("node_n1_desc_prompt")
        pause until screen "describe_panel" timeout 12.0
        run Function(dot_type_answer, "在多侍摩的棺木里。")
        pause 0.2
        keysym "K_RETURN"
        advance until "棺材，没错" timeout 8.0
        assert eval not has("R01") and desc_fail_count == 0
        advance until screen "describe_panel" timeout 12.0
        run Function(dot_type_answer, "凶手把第三颗头藏在了棺木里的那具尸体中。")
        pause 0.2
        keysym "K_RETURN"
        advance until eval has("R01") and has("R02") timeout 12.0
        assert eval clue_order.count("R01") == clue_order.count("R02") == 1
    testcase n3_language:
        assert eval all(n3_matches_language_gap(s) for s in ("她不认识日文", "日文她根本看不懂", "雾绘看不懂信上的日文", "她不是不想拆信，而是不识日文", "她不是日本人", "她是外国人", "她完全不懂日语", "她讀不懂這封信上的日文", "她连平假名都不认识", "外国", "外语"))
        assert eval all(not n3_matches_language_gap(s) for s in ("她懂日文", "她并不是外国人", "她精通外语", "外国小说", "我不认为她不懂日语。", "雾绘怎么可能不懂日语？", "她不懂日文吗？", "她不懂日语的说法不成立", "我没说过她不懂日文", "这不能说明她是外国人", "这不能说明雾绘看不懂日文", "她并非看不懂日文", "她知道日文怎么写", "她在读外国人的小说", "她不懂日文的说法不成立"))
    testcase n3_correction:
        run Start("ch3_conclusion_desc")
        advance until screen "describe_panel" timeout 12.0
        run Function(dot_type_answer, "我不认为她不懂日语。")
        pause 0.2
        keysym "K_RETURN"
        advance until screen "choice" timeout 12.0
        assert eval conclusion_fail_count == 1 and not has("R08")
        click "「……我再想想。」"
        advance until screen "describe_panel" timeout 12.0
        run Function(dot_type_answer, "她看不懂这封信上的日文。")
        pause 0.2
        keysym "K_RETURN"
        advance until "（把这一条记进手帐。）" timeout 15.0
        click "（把这一条记进手帐。）"
        advance until eval has("R08") timeout 12.0
        assert eval clue_order.count("R08") == 1
    testcase n1_full_retry_from_node_entry:
        run Start("dot_n1_flow_boot")
        advance until screen "notebook_3d_screen" timeout 30.0
        assert eval store.journal_forced_hint == "我翻开手账，重新检视白天记下的现场。"
        click "合上手帐"
        advance until screen "describe_panel" timeout 30.0
        # 先只说出容器：给追问、不计失败、不给钥匙
        run Function(dot_type_answer, "在多侍摩的棺木里。")
        pause 0.2
        keysym "K_RETURN"
        advance until "棺材，没错" timeout 8.0
        assert eval desc_fail_count == 0 and not has("R01")
        advance until screen "describe_panel" timeout 12.0
        # 否定句：计一次失败，回到重试菜单，不给钥匙
        run Function(dot_type_answer, "我不认为是尸体里。")
        pause 0.2
        keysym "K_RETURN"
        advance until screen "choice" timeout 12.0
        assert eval desc_fail_count == 1 and not has("R01")
        click "「……我再想想。」"
        advance until screen "describe_panel" timeout 12.0
        # 第二次未命中：失败数到 2，菜单才放开「看手帐」，关闭后回到输入框
        run Function(dot_type_answer, "藏在尸体旁边。")
        pause 0.2
        keysym "K_RETURN"
        advance until screen "choice" timeout 12.0
        assert eval desc_fail_count == 2 and not has("R01")
        assert "「我想想看手帐。」"
        click "「我想想看手帐。」"
        advance until screen "notebook_3d_screen" timeout 12.0
        assert eval store.journal_forced_hint == "我重新翻看案件线索。"
        click "合上手帐"
        advance until screen "describe_panel" timeout 12.0
        # 自然表达答对：同一连续流程里才发钥匙，且只记一次
        run Function(dot_type_answer, "藏在死者的腹中。")
        pause 0.2
        keysym "K_RETURN"
        advance until eval has("R01") and has("R02") timeout 12.0
        assert eval clue_order.count("R01") == clue_order.count("R02") == 1 and desc_fail_count == 2
    testcase n3_full_retry_from_node_entry:
        run Start("dot_n3_flow_boot")
        # 上一可玩节点含四段过场；测试驱动器跳过演出，仍从真正的前置 label 进入。
        skip fast until screen "describe_panel" timeout 90.0
        run Function(dot_type_answer, "她并不是不懂日语，而是不想拆信。")
        pause 0.2
        keysym "K_RETURN"
        advance until screen "choice" timeout 12.0
        assert eval conclusion_fail_count == 1 and not has("R08")
        assert "「……我再想想。」"
        click "「……我再想想。」"
        advance until screen "describe_panel" timeout 12.0
        # 第 2 次失败：才开始提示可翻手帐，菜单出现「翻翻手帐。」
        run Function(dot_type_answer, "这不能说明她是外国人。")
        pause 0.2
        keysym "K_RETURN"
        advance until screen "choice" timeout 12.0
        assert eval conclusion_fail_count == 2 and not has("R08")
        assert "「翻翻手帐。」"
        click "「翻翻手帐。」"
        advance until screen "notebook_3d_screen" timeout 12.0
        assert eval store.journal_forced_hint == "我翻开手帐，重新看那些信。"
        click "合上手帐"
        advance until screen "describe_panel" timeout 12.0
        # 同一连续流程里答对：才入账 R08，且只记一次
        run Function(dot_type_answer, "她看不懂这封信上的日文。")
        pause 0.2
        keysym "K_RETURN"
        advance until "（把这一条记进手帐。）" timeout 15.0
        click "（把这一条记进手帐。）"
        advance until eval has("R08") timeout 12.0
        assert eval clue_order.count("R08") == 1 and conclusion_fail_count == 2
