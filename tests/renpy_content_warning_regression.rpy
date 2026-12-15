# 首次启动需使用独立且空白的进度。覆盖一次性确认及关于页重新打开。
testsuite qa_first_warning:
    testcase acknowledge:
        assert screen "main_menu"
        pause until "我已了解" timeout 8.0
        click "我已了解"
        pause 0.3
        assert eval persistent.content_warning_ack
        assert eval renpy.get_screen("cw_ovl") is None
        assert not "阅读前须知"
        click "◆ 开始游戏"
        skip fast until screen "choice" timeout 35.0
        assert "（什么也不问，直接拆。）"
    testcase about:
        assert screen "main_menu"
        if "我已了解":
            click "我已了解"
        click "◆ 关于"
        pause until screen "about" timeout 8.0
        pause 0.4
        scroll amount 7 pos (1200, 617)
        pause 0.3
        click "内容警示"
        pause until "我已了解" timeout 5.0
        keysym "K_ESCAPE"
        pause 0.3
        assert screen "about"
        assert not "阅读前须知"
