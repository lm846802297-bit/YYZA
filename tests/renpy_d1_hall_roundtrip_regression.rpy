# Native opening route, followed by cold-load tests from the real Day 1 hall menu.
testsuite dot_d1_hall:
    testcase save_after_armor:
        pause until screen "main_menu" timeout 15.0
        assert eval not renpy.can_load("1-1") and not renpy.can_load("chapter-d1")
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "◆ 开始游戏"
        advance until "（什么也不问，直接拆。）" timeout 45.0
        click "（什么也不问，直接拆。）"
        advance until "（继续）" timeout 25.0
        click "（继续）"
        advance until "看那封白色的信。" timeout 18.0
        click "看那封白色的信。"
        advance until "看那封牛皮纸的信。" timeout 25.0
        assert eval has("H24") and not has("H25")
        click "看那封牛皮纸的信。"
        advance until "把两封信并在一起看。" timeout 25.0
        click "把两封信并在一起看。"
        advance until "把信放下，听木更津讲今镜家的事。" timeout 25.0
        assert eval all(has(x) and clue_order.count(x) == 1 for x in ("U02", "H24", "H25", "H26"))
        click "把信放下，听木更津讲今镜家的事。"
        advance until "翌日，我们向今镜家赶去。" timeout 55.0
        assert eval week_count == 1 and saved_story_day == ai_config["current_day"] == 1 and current_chapter == "第一日"
        assert eval renpy.can_load("chapter-prologue") and renpy.can_load("chapter-d1") and not has("U101")
        advance until "（快步跟上他。）" timeout 35.0
        click "（快步跟上他。）"
        advance until "（我站在木更津身后，没出声。）" timeout 25.0
        click "（我站在木更津身后，没出声。）"
        advance until "（只当他是个爽快的警官，没多想。）" timeout 25.0
        click "（只当他是个爽快的警官，没多想。）"
        advance until "（没特别留意，只顾听他和辻村斗嘴。）" timeout 45.0
        click "（没特别留意，只顾听他和辻村斗嘴。）"
        advance until "走近那对甲胄。" timeout 30.0
        assert eval not has("H17") and not has("U07") and not has("H01")
        click "走近那对甲胄。"
        advance until "看那位引路的用人。" timeout 15.0
        assert eval hall_seen == {"H17"} and clue_order.count("H17") == 1 and not has("U07")
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "1"
        click "空存档位"
        assert eval FileJson(1, "chapter", page="1") == "第一日"
        click "返回"
        pause until "看那位引路的用人。" timeout 12.0

    testcase cold_finish_hall:
        pause until screen "main_menu" timeout 15.0
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "1"
        click "第一日"
        pause until "看那位引路的用人。" timeout 18.0
        assert eval saved_story_day == ai_config["current_day"] == 1 and hall_seen == {"H17"} and clue_order.count("H17") == 1
        assert eval not dot_has_choice("走近那对甲胄。") and dot_has_choice("抬头看楼梯平台上的两幅肖像画。") and not has("H01")
        click "看那位引路的用人。"
        advance until "（随口道了声：辛苦您了。）" timeout 18.0
        click "（随口道了声：辛苦您了。）"
        advance until "抬头看楼梯平台上的两幅肖像画。" timeout 20.0
        assert eval hall_seen == {"H17","H30"} and not has("H30") and maid_attention == 1
        click "抬头看楼梯平台上的两幅肖像画。"
        advance until "继续往前。" timeout 18.0
        assert eval hall_seen == {"H17","H30","U07"} and clue_order.count("U07") == 1 and not has("H01")
        click "继续往前。"
        advance until "（跟上去。）" timeout 35.0
        click "（跟上去。）"
        advance until "他面对我，像是在说『正合我意』。" timeout 50.0
        assert eval all(clue_order.count(x) == 1 for x in ("H17","U07","H01")) and maid_attention == 1

    testcase cold_exit_without_optional_checks:
        pause until screen "main_menu" timeout 15.0
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "1"
        click "第一日"
        pause until "继续往前。" timeout 18.0
        assert eval hall_seen == {"H17"} and not has("U07") and getattr(store, "maid_attention", 0) == 0
        click "继续往前。"
        advance until "（跟上去。）" timeout 35.0
        click "（跟上去。）"
        advance until "他面对我，像是在说『正合我意』。" timeout 50.0
        assert eval has("H01") and clue_order.count("H17") == 1 and not has("U07") and getattr(store, "maid_attention", 0) == 0

