# Native opening route; run seed then cold_read in separate isolated processes.
testsuite dot_fresh_day1:
    testcase seed:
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
        # B01（2026-12-14）：首日手帐只能看到第一案的卡。⛔ 后续案件／跨案叠加解／
        #   晚期旁支在到达本案现场前不得出现（⛔ 不屏蔽整个手帐，也不改测试期望绕过）。
        assert eval [s for s in SOLUTION_CARDS if hs_visible(s) and SOLUTION_CARDS[s].get("case") in ("U2", "U3", "U4", "U5", "U6", "U7", "P")] == []
        assert eval [s for s in SOLUTION_CARDS if hs_visible(s) and s in ("AP-X1", "AP-X2", "AP-X3", "AP-X4", "AP-X5")] == []
        assert eval any(hs_visible(s) for s in SOLUTION_CARDS if SOLUTION_CARDS[s].get("case") == "U1")
        assert eval renpy.can_load("chapter-prologue") and renpy.can_load("chapter-d1") and not has("U101")
        keysym "K_s"
        pause until eval renpy.get_screen("journal_ovl") is not None timeout 12.0
        click pos (960, 500)
        pause until eval not journal_closed timeout 10.0
        keysym "K_c"
        pause until "白色的委托信" timeout 10.0
        click "合上手帐"
        pause until eval renpy.get_screen("journal_ovl") is None timeout 12.0
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "1"
        click "空存档位"
        assert eval FileJson(1, "chapter", page="1") == "第一日" and renpy.can_load("1-1")
        click "返回"
        advance until "喔喔，是红玫瑰呢……" timeout 35.0
        assert eval has("U101") and clue_order.count("U101") == 1

    testcase cold_read:
        pause until screen "main_menu" timeout 15.0
        assert eval main_menu and renpy.can_load("1-1") and renpy.can_load("chapter-d1")
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "1"
        click "第一日"
        pause until "翌日，我们向今镜家赶去。" timeout 21.0
        assert eval not main_menu and week_count == 1 and current_chapter == "第一日"
        assert eval saved_story_day == ai_config["current_day"] == 1 and not has("U101")
        assert eval all(has(x) and clue_order.count(x) == 1 for x in ("U02", "H24", "H25", "H26"))
        assert eval letter_seen == {"H24", "H25", "H26"} and d0_prologue_path == "open"
        keysym "K_s"
        pause until eval renpy.get_screen("journal_ovl") is not None timeout 12.0
        click pos (960, 500)
        pause until eval not journal_closed timeout 10.0
        keysym "K_c"
        pause until "白色的委托信" timeout 10.0
        click "合上手帐"
        pause until eval renpy.get_screen("journal_ovl") is None timeout 12.0
        advance until "喔喔，是红玫瑰呢……" timeout 35.0
        assert eval clue_order.count("U101") == 1

