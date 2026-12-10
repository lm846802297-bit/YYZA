# Dialog rendering contract regression for the isolated Ren'Py test project.
label dot_glitch_test_route:
    $ persistent.week_ever_reached = 2
    $ week_count = 2
    $ start_text_glitch("████████", 1.0)
    makkato "测试：这句暂时被遮住。"
    $ end_text_glitch()
    menu:
        "测试：这道选择题必须正常显示。"
        "继续测试":
            pass
    "测试：进入下一句。"
    return

testsuite dot_glitch:
    testcase normal_unmasks_and_keeps_engine_text:
        run Start("dot_glitch_test_route")
        advance until eval renpy.get_screen("say") and "暂时被遮住" in renpy.get_screen("say").scope.get("what", "") timeout 15.0
        assert eval text_glitch_text == "████████"
        assert eval renpy.get_widget("say", "what").text[0] == renpy.get_screen("say").scope["what"]
        pause 1.25
        assert eval text_glitch_text is None
        advance until screen "choice" timeout 12.0
        assert eval text_glitch_text is None
        pause 0.55
        click "继续测试"
        advance until "测试：进入下一句。" timeout 12.0

    testcase fast_skip_does_not_carry_overlay_into_menu:
        run Start("dot_glitch_test_route")
        skip fast until screen "choice" timeout 15.0
        assert eval text_glitch_text is None
        pause 0.55
        click "继续测试"
        advance until "测试：进入下一句。" timeout 12.0
