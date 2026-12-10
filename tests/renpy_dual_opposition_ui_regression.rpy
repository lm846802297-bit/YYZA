# 隔离测试用，不放进游戏包。
label dot_dual_fade_boot:
    $ do_open("DO_PILOT_HELL_GATE")
    show screen dual_opposition_panel
    "辩论关闭后继续。"
    "主线恢复。"
    return

label dot_dual_fade_poison:
    $ add_clue("H38", silent=True)
    $ do_open("DO_PILOT_POISON_CUP")
    show screen dual_opposition_panel
    "辩论关闭后继续。"
    "主线恢复。"
    return

testsuite dot_dual_fade:
    testcase first_day_panel:
        run Start("dot_dual_fade_boot")
        pause 0.4
        click "拉开帷幕"
        pause 0.60
        assert screen "dual_opposition_panel"
        assert eval do_beat_current == 1
        click "继续下一拍"
        pause 0.60
        assert eval do_beat_current == 2
        click "×"
        pause 0.2
        assert eval do_closed and renpy.get_screen("dual_opposition_panel") is None
        advance until "主线恢复。" timeout 8.0

    testcase full_poison_panel_and_curtain_close:
        run Start("dot_dual_fade_poison")
        pause 0.4
        click "拉开帷幕"
        pause 0.60
        assert screen "dual_opposition_panel"
        assert eval do_beat_current == 1
        click "继续下一拍"
        pause 0.60
        assert eval do_beat_current == 2
        click "储藏室不上锁"
        pause 0.60
        assert eval do_beat_current == 3
        click "继续下一拍"
        pause 0.60
        assert eval do_beat_current == 4 and do_is_completed(do_current_pid)
        click "散场"
        pause 0.2
        assert eval do_closed and renpy.get_screen("dual_opposition_panel") is None
        advance until "主线恢复。" timeout 8.0
