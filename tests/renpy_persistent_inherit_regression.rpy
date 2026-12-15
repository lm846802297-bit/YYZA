# QA only. Use an isolated Ren'Py profile. Run seed case before cold case.
# 2026-12-16：守护回归——seed 进程写进 persistent 的字段，冷进程（全新进程）必须原样继承。
# 背景：runner 的 compile 子进程曾把陈旧 persistent 写进克隆的 game/saves/；test 进程
# main.py:466 update() 早于 register_persistent ⇒ default_merge（按 _changed 较新者胜）
# 把 seed 的 achieved_endings=[3] 覆盖成 []。修在 tools/run_yyza_tests.py
# （compile --savedir compile-saves ＋ compile 后删克隆 game/saves/）；本套件若红 ⇒ 该修复被回退。

testsuite dot_persistent_inherit:
    testcase seed:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        run SetField(persistent, "achieved_endings", [3])
        run Function(renpy.save_persistent)
        assert eval persistent.achieved_endings == [3]

    testcase cold:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval persistent.achieved_endings == [3]