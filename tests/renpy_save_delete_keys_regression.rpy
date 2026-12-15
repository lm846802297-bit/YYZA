# QA only. Run companion dot_save_delete::seed first, then hover_confirm last.
testsuite dot_save_delete_keys:
    testcase hover_cancel:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        move "第四日"
        pause 0.35
        keysym "K_DELETE" "第四日"
        pause until screen "confirm" timeout 8.0
        click "取消"
        assert eval not renpy.get_screen("confirm") and FileLoadable(1, page="2")
        click button 3 pos (20, 20)
        pause until eval not renpy.get_screen("load") timeout 8.0

    testcase outside_noop:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        move "第四日"
        pause 0.15
        move pos (20, 20)
        pause 0.15
        keysym "K_DELETE" pos (20, 20)
        pause 0.15
        assert eval not renpy.get_screen("confirm") and FileLoadable(1, page="2")
        click button 3 pos (20, 20)
        pause until eval not renpy.get_screen("load") timeout 8.0

    testcase hover_confirm:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "2"
        move "第四日"
        pause 0.35
        keysym "K_DELETE" "第四日"
        pause until screen "confirm" timeout 8.0
        click "确定"
        pause 0.35
        assert eval not renpy.get_screen("confirm") and not FileLoadable(1, page="2")
        assert eval FileJson(1, "chapter", page="1") == "第三日" and FileJson(2, "chapter", page="2") == "第五日" and renpy.can_load("1")
        click button 3 pos (20, 20)
        pause until eval not renpy.get_screen("load") timeout 8.0

    testcase in_game_cancel:
        run Start("dot_delete_fixture_start")
        advance until "旧档专用回读标记。" timeout 16.0
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "2"
        move "第五日"
        pause 0.25
        keysym "K_DELETE" "第五日"
        pause until screen "confirm" timeout 8.0
        click "取消"
        assert eval not renpy.get_screen("confirm") and FileLoadable(2, page="2")
        click "返回"
        advance until "第二页覆盖后的剧情标记。" timeout 12.0
