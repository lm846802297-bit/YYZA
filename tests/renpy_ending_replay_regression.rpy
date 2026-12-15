# QA only. Use an isolated Ren'Py profile. Run seed cases before cold cases.
label dot_ending_replay_fixture:
    $ main_menu = False
    "QA fourth ending fixture."
    return

# 2026-12-16：多进程夹具基座——走**真的** record_ending(3) 写 ending-E3 槽（不是空 save），
# 读回后照常落到 ending_screen(layer=3)，供冷进程用例（cold_missing_higher 等）回放。
label dot_ending_replay_ending3:
    $ main_menu = False
    $ record_ending(3)
    call show_ending_screen(3)
    return

testsuite dot_ending_replay:
    # 2026-12-16：多进程夹具第一步（全新存档目录）——建 ending-E3 槽 ＋ achieved_endings=[3]。
    testcase seed_base:
        run Start("dot_ending_replay_ending3")
        pause until screen "ending_screen" timeout 20.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3 and renpy.can_load("ending-E3") and 3 in persistent.achieved_endings

    testcase cold_missing_higher:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        # 2026-12-16：冷进程 persistent 继承曾因 runner 的 compile 子进程污染 game/saves 而失效
        # （根因已修，守护见 dot_persistent_inherit）；本用例仍自注入 achieved_endings，
        # 专测「只解锁 3 时最高层仍取 3」的分支。ending-E3 槽真实来自 seed_base 的 record_ending(3)。
        run SetField(persistent, "achieved_endings", [3, 4])
        assert eval 3 in persistent.achieved_endings and renpy.can_load("ending-E3") and not renpy.can_load("ending-E4")
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到结局"
        advance until screen "ending_screen" timeout 25.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3
        assert eval 4 in persistent.achieved_endings and not renpy.can_load("ending-E4")

    testcase seed_higher:
        run Start("dot_ending_replay_fixture")
        advance until "QA fourth ending fixture." timeout 12.0
        run Function(renpy.save, "ending-E4")
        assert eval renpy.can_load("ending-E4") and renpy.can_load("ending-E3")

    testcase cold_priority:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval renpy.can_load("ending-E3") and renpy.can_load("ending-E4")
        run SetField(persistent, "achieved_endings", [4, 3])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到结局"
        advance until "QA fourth ending fixture." timeout 15.0

    testcase cold_higher_not_unlocked:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval renpy.can_load("ending-E4")
        run SetField(persistent, "achieved_endings", [3])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到结局"
        advance until screen "ending_screen" timeout 25.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3 and 4 not in persistent.achieved_endings

    testcase cold_none_available:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval renpy.can_load("ending-E3") and not renpy.can_load("ending-E7")
        run SetField(persistent, "achieved_endings", [7])
        click "读取游戏"
        pause until screen "load" timeout 12.0
        assert eval renpy.get_displayable("load", "yyza_replay_ending") is None and 7 in persistent.achieved_endings
        click "返回"
        pause until eval not renpy.get_screen("load") timeout 12.0

    # B07（2026-12-14）：异常编号在「正式结局」与「周目恢复」两侧必须同口径。
    #   ⛔ 不许 int() 宽松转换：4.9／"+5"／True 都是非法记录，不得抬高周目。
    testcase layer_legality:
        assert eval _formal_layer(" 4 ") == 4 and _formal_layer(4) == 4 and _formal_layer("5") == 5
        assert eval _formal_layer(4.9) is None and _formal_layer("+5") is None and _formal_layer(True) is None
        assert eval _formal_layer("") is None and _formal_layer(0) is None and _formal_layer(8) is None
        assert eval week_for_layer("+5") == 1 and week_for_layer(4.9) == 1
        assert eval week_for_layer(4) == 2 and week_for_layer(5) == 3

    # F04（2026-12-14）：「回到结局」选槽口径。
    #   ① 先 E7 后 E2：仍取最高层 E7（⛔ 未经裁定不按时间排序）；
    #   ② 仅 E4：返回 E4 槽（分支标记只在这一层显示，含 unspoken）；
    #   ③ 最高达成层 E7 无可用槽：向下跳到有槽的 E2；
    #   ④ 全部无槽：(None, None)，UI 不出按钮。
    testcase resume_selection:
        assert eval select_resumable_ending({2, 7}, lambda s: s in {"ending-E2", "ending-E7"}) == (7, "ending-E7")
        assert eval select_resumable_ending({4}, lambda s: s == "ending-E4") == (4, "ending-E4")
        assert eval select_resumable_ending({7, 2}, lambda s: s == "ending-E2") == (2, "ending-E2")
        assert eval select_resumable_ending({7}, lambda s: False) == (None, None)
        assert eval ending_slot_name(4) == "ending-E4"

