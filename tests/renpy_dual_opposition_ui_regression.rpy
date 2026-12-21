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

label dot_dual_no_evidence_boot:
    $ add_clue("H22", silent=True)
    $ store.collected[:] = [c for c in store.collected if c != "H23"]
    $ do_open("DO_PILOT_HELL_GATE")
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
        assert eval do_display_snap() is not None and do_display_snap()["index"] == 1
        assert eval do_display_snap()["text"].startswith("地狱之门的密室")
        assert eval do_current_opponent_role() == "麦卡托鲇"
        click "继续下一拍"
        pause 0.60
        assert eval do_beat_current == 2
        assert eval do_display_snap() is not None and do_display_snap()["index"] == 2
        assert eval do_display_snap()["text"].startswith("不对。门内把手")
        assert eval do_current_opponent_role() == "木更津悠也"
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
        assert eval do_display_snap()["index"] == 1
        click "继续下一拍"
        pause 0.60
        assert eval do_beat_current == 2
        assert eval do_display_snap()["index"] == 2
        click "储藏室不上锁"
        pause 0.60
        assert eval do_beat_current == 3
        assert eval do_display_snap()["index"] == 3
        click "继续下一拍"
        pause 0.60
        assert eval do_beat_current == 4 and do_is_completed(do_current_pid)
        assert eval not getattr(store, "do_curtain", False)
        assert eval do_display_snap()["index"] == 4
        click "落幕"
        pause 0.60
        assert eval getattr(store, "do_curtain", False)
        assert screen "dual_opposition_panel"
        click "散场"
        pause 0.2
        assert eval do_closed and renpy.get_screen("dual_opposition_panel") is None
        advance until "主线恢复。" timeout 8.0

    testcase no_h23_concede_to_beat4:
        run Start("dot_dual_no_evidence_boot")
        pause 0.4
        click "拉开帷幕"
        pause 0.60
        assert eval do_beat_current == 1 and do_display_snap()["index"] == 1
        click "继续下一拍"
        pause 0.60
        assert eval do_beat_current == 2 and do_is_at_rebuttal(do_current_pid)
        assert eval do_display_snap()["index"] == 2
        assert eval len(do_rebuttal_candidates(do_current_pid)) == 2
        assert eval any(o.get("id") == "__no_evidence__"
                        for o in do_rebuttal_candidates(do_current_pid))
        click "没有足够的证据反驳"
        pause 0.60
        assert eval do_beat_current == 4 and do_is_completed(do_current_pid)
        assert eval do_display_snap() is not None and do_display_snap()["index"] == 4
        assert eval not getattr(store, "do_curtain", False)
        click "落幕"
        pause 0.60
        assert eval getattr(store, "do_curtain", False)
        click "散场"
        pause 0.2
        assert eval do_closed and renpy.get_screen("dual_opposition_panel") is None
        advance until "主线恢复。" timeout 8.0