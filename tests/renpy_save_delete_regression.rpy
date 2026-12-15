# QA only. Install this script in an isolated RenPy fixture, not the production game.
# Run seed, context_cancel, context_confirm, cold_survivors_and_back, in_game_save_cancel
# in separate processes sharing only the isolated save directory.
default dot_delete_token = 0

label dot_delete_fixture_start:
    $ main_menu = False
    $ week_count = 2
    $ current_chapter = "第一日"
    $ dot_delete_token = 93
    "旧档专用回读标记。"
    $ current_chapter = "第三日"
    $ dot_delete_token = 31
    "第一页独立剧情标记。"
    $ current_chapter = "第四日"
    $ dot_delete_token = 42
    "第二页初次保存标记。"
    $ current_chapter = "第五日"
    $ dot_delete_token = 52
    "第二页覆盖后的剧情标记。"
    return

testsuite dot_save_delete:
    testcase seed:
        run Start("dot_delete_fixture_start")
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
        click "返回"
        advance until "第二页覆盖后的剧情标记。" timeout 16.0
        run Function(renpy.save, "2-2")
        assert eval FileJson(2, "chapter", page="2") == "第五日"
    testcase context_cancel:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        move "第四日"
        pause 0.35
        click button 3 "第四日"
        pause until screen "slot_context_menu" timeout 8.0
        click "删除存档"
        pause until screen "confirm" timeout 8.0
        click "取消"
        assert eval not renpy.get_screen("confirm") and FileLoadable(1, page="2") and FileLoadable(1, page="1") and renpy.can_load("1")
    testcase context_confirm:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        move "第四日"
        pause 0.35
        click button 3 "第四日"
        pause until screen "slot_context_menu" timeout 8.0
        click "删除存档"
        pause until screen "confirm" timeout 8.0
        click "确定"
        pause 0.4
        assert eval not renpy.get_screen("confirm")
        assert eval not FileLoadable(1, page="2") and FileLoadable(1, page="1") and renpy.can_load("1")
        assert eval FileJson(2, "chapter", page="2") == "第五日"

    testcase cold_survivors_and_back:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        assert eval not FileLoadable(1, page="2") and FileJson(2, "chapter", page="2") == "第五日"
        assert eval FileJson(1, "chapter", page="1") == "第三日" and renpy.can_load("1")
        click button 3 pos (20, 20)
        pause until eval not renpy.get_screen("load") timeout 8.0
        assert eval not renpy.get_screen("slot_context_menu")
        click "读取游戏"
        pause until screen "load" timeout 8.0
        click "1"
        click "第三日"
        # 2026-12-16：跨进程冷读（多进程夹具）时从夹具 label 头重放，用 advance 点掉重放行；
        # 同进程套件里也会正常命中，语义不变（仍断言落在第一页标记、token==31）。
        advance until "第一页独立剧情标记。" timeout 12.0
        assert eval dot_delete_token == 31

    testcase in_game_save_cancel:
        run Start("dot_delete_fixture_start")
        advance until "旧档专用回读标记。" timeout 16.0
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "2"
        move "第五日"
        pause 0.35
        click button 3 "第五日"
        pause until screen "slot_context_menu" timeout 8.0
        click "删除存档"
        pause until screen "confirm" timeout 8.0
        click "取消"
        assert eval not renpy.get_screen("confirm") and FileLoadable(2, page="2")
        click "返回"
        advance until "第二页覆盖后的剧情标记。" timeout 12.0
