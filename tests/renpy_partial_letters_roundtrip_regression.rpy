# Isolated native title/new-game route, then restart and use the real Load menu.
# 2026-12-15：拆成白信／牛皮纸信两组（各自需**全新存档根**）——原单套件里
# 第三段断言「1-1 不存在」，而同进程第一段刚存过 ⇒ 永远不可能同时成立。
testsuite dot_partial_letters_white:
    testcase save_after_white_letter:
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
        assert eval letter_seen == {"H24"} and not has("H26")
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "1"
        click "空存档位"
        assert eval FileJson(1, "chapter", page="1") == "序章"
        click "返回"
        pause until "看那封牛皮纸的信。" timeout 10.0
        assert eval has("H24") and not has("H25")

    testcase cold_finish_letters:
        pause until screen "main_menu" timeout 15.0
        assert eval main_menu and renpy.can_load("1-1") and not renpy.can_load("chapter-d1")
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "1"
        click "序章"
        pause until "看那封牛皮纸的信。" timeout 16.0
        assert eval not main_menu and current_chapter == "序章" and letter_seen == {"H24"}
        assert eval has("H24") and not has("H25") and not has("H26")
        click "把信放下，听木更津讲今镜家的事。"
        pause until "（还没读那封牛皮纸里的警告。）" timeout 12.0
        advance until "看那封牛皮纸的信。" timeout 12.0
        assert eval not renpy.can_load("chapter-d1") and letter_seen == {"H24"}
        click "看那封牛皮纸的信。"
        advance until "把两封信并在一起看。" timeout 25.0
        click "把两封信并在一起看。"
        advance until "把信放下，听木更津讲今镜家的事。" timeout 25.0
        assert eval all(has(x) and clue_order.count(x) == 1 for x in ("H24","H25","H26"))
        click "把信放下，听木更津讲今镜家的事。"
        advance until "翌日，我们向今镜家赶去。" timeout 55.0
        assert eval current_chapter == "第一日" and saved_story_day == ai_config["current_day"] == 1 and renpy.can_load("chapter-d1")

    # 牛皮纸信先读：独立套件＋独立存档根（见文件头 2026-12-15 注）
testsuite dot_partial_letters_brown:
    testcase save_after_brown_letter:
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
        advance until "看那封牛皮纸的信。" timeout 18.0
        click "看那封牛皮纸的信。"
        advance until "看那封白色的信。" timeout 25.0
        assert eval has("H25") and not has("H24")
        assert eval letter_seen == {"H25"} and not has("H26")
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "1"
        click "空存档位"
        assert eval FileJson(1, "chapter", page="1") == "序章"
        click "返回"
        pause until "看那封白色的信。" timeout 10.0
        assert eval has("H25") and not has("H24")

    testcase cold_finish_brown_first:
        pause until screen "main_menu" timeout 15.0
        assert eval main_menu and renpy.can_load("1-1") and not renpy.can_load("chapter-d1")
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "1"
        click "序章"
        pause until "看那封白色的信。" timeout 16.0
        assert eval not main_menu and current_chapter == "序章" and letter_seen == {"H25"}
        assert eval has("H25") and not has("H24") and not has("H26")
        click "把信放下，听木更津讲今镜家的事。"
        pause until "（还不知道白信请我们做什么。）" timeout 12.0
        advance until "看那封白色的信。" timeout 12.0
        assert eval not renpy.can_load("chapter-d1") and letter_seen == {"H25"}
        click "看那封白色的信。"
        advance until "把两封信并在一起看。" timeout 25.0
        click "把两封信并在一起看。"
        advance until "把信放下，听木更津讲今镜家的事。" timeout 25.0
        assert eval all(has(x) and clue_order.count(x) == 1 for x in ("H25","H24","H26"))
        click "把信放下，听木更津讲今镜家的事。"
        advance until "翌日，我们向今镜家赶去。" timeout 55.0
        assert eval current_chapter == "第一日" and saved_story_day == ai_config["current_day"] == 1 and renpy.can_load("chapter-d1")

