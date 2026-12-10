# Isolated QA only; run seed, overwrite, cold_page1 and cold_page2 in separate processes.
# For cold_recovery_copy, with the QA engine closed, copy the seeded bare slot 1
# in the isolated game/saves to an unoccupied 9-1 with the same suffix. Never overwrite.
# Compare the three originals by SHA-256 before/after overwrite and before/after reads.
default dot_slot_token = 0

label dot_slot_coexistence_start:
    $ main_menu = False
    $ week_count = 2
    $ current_chapter = "第一日"
    $ dot_slot_token = 93
    "旧档专用回读标记。"
    $ current_chapter = "第三日"
    $ dot_slot_token = 31
    "第一页独立剧情标记。"
    $ current_chapter = "第四日"
    $ dot_slot_token = 42
    "第二页初次保存标记。"
    $ current_chapter = "第五日"
    $ dot_slot_token = 52
    "第二页覆盖后的剧情标记。"
    return

testsuite dot_slot_coexistence:
    testcase seed:
        run Start("dot_slot_coexistence_start")
        advance until "旧档专用回读标记。" timeout 16.0
        run Function(save_with_meta, "1")
        assert eval renpy.can_load("1")
        advance until "第一页独立剧情标记。" timeout 16.0
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "1"
        click "空存档位"
        assert eval FileLoadable(1) and FileJson(1, "chapter") == "第三日"
        click "返回"
        advance until "第二页初次保存标记。" timeout 16.0
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "2"
        click "空存档位"
        assert eval FileLoadable(1) and FileJson(1, "chapter") == "第四日"
        assert eval FileJson(1, "chapter", page="1") == "第三日" and renpy.can_load("1")
    testcase overwrite:
        pause until screen "main_menu" timeout 12.0
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        click "第四日"
        pause until "第二页初次保存标记。" timeout 16.0
        assert eval dot_slot_token == 42
        advance until "第二页覆盖后的剧情标记。" timeout 16.0
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "2"
        click "第四日"
        assert eval FileJson(1, "chapter") == "第五日" and FileJson(1, "chapter", page="1") == "第三日"
    testcase cold_page1:
        pause until screen "main_menu" timeout 12.0
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "1"
        click "第三日"
        pause until "第一页独立剧情标记。" timeout 16.0
        assert eval dot_slot_token == 31
    testcase cold_page2:
        pause until screen "main_menu" timeout 12.0
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        click "第五日"
        pause until "第二页覆盖后的剧情标记。" timeout 16.0
        assert eval dot_slot_token == 52
    testcase cold_recovery_copy:
        pause until screen "main_menu" timeout 12.0
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "9"
        assert eval FileJson(1, "chapter") == "第一日" and renpy.can_load("1")
        click "第一日"
        pause until "旧档专用回读标记。" timeout 16.0
        assert eval dot_slot_token == 93
