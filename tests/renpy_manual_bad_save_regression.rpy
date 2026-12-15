# QA only. Seed dot_save_delete::seed before truncating page 2, slot 1.
testsuite dot_manual_bad_save:
    testcase stay_and_load_neighbor:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval renpy.can_load("2-1") and renpy.slot_json("2-1") is None
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        assert eval FileCurrentPage() == "2" and FileTime(1, format="%Y-%m-%d %H:%M") == "2021-02-03 04:05"
        click "2021-02-03 04:05"
        pause until screen "notify" timeout 5.0
        assert eval renpy.get_screen("load") is not None and FileCurrentPage() == "2"
        assert eval renpy.get_screen("notify").scope["message"] == "此存档无法读取。请尝试其他存档。"
        click "第五日"
        pause until "第二页覆盖后的剧情标记。" timeout 15.0
        assert eval not main_menu and dot_delete_token == 52

    testcase delete_damaged:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        click button 3 "2021-02-03 04:05"
        pause until screen "slot_context_menu" timeout 8.0
        click "删除存档"
        pause until screen "confirm" timeout 8.0
        click "取消"
        assert eval renpy.can_load("2-1") and renpy.slot_json("2-1") is None
        click button 3 "2021-02-03 04:05"
        pause until screen "slot_context_menu" timeout 8.0
        click "删除存档"
        pause until screen "confirm" timeout 8.0
        click "确定"
        assert eval not renpy.can_load("2-1") and renpy.can_load("2-2") and renpy.can_load("1-1") and renpy.can_load("1")
        click "返回"
        pause until eval not renpy.get_screen("load") timeout 12.0

    testcase overwrite_damaged:
        run Start("dot_delete_fixture_start")
        advance until "旧档专用回读标记。" timeout 15.0
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "2"
        click "2021-02-03 04:05"
        assert eval renpy.slot_json("2-1") is not None and FileJson(1, "chapter", page="2") == "第一日"
        assert eval FileJson(1, "chapter", page="1") == "第三日" and FileJson(2, "chapter", page="2") == "第五日"
        click "返回"
        advance until "第一页独立剧情标记。" timeout 15.0

