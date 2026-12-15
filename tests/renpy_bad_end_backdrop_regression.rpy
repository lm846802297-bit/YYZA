label qa_retry_d0:
    $ main_menu = False
    call d0_prologue_ending_back
    "QA 重选完成。"
    return

label qa_retry_d1b:
    $ main_menu = False
    call d1b_salon_ending_outside
    "QA 重选完成。"
    return

label qa_retry_d3morning:
    $ main_menu = False
    call d3_morning_ending_door
    "QA 重选完成。"
    return

label qa_retry_d3mitsue:
    $ main_menu = False
    call d3_mitsue_ending_silence
    "QA 重选完成。"
    return

label qa_retry_d5hall:
    $ main_menu = False
    call d5_makkato_ending_hall
    "QA 重选完成。"
    return

label qa_retry_d5lake:
    $ main_menu = False
    call d5_sunset_ending_stay
    "QA 重选完成。"
    return

label qa_retry_d6:
    $ main_menu = False
    call d6_branch_ending_stare
    "QA 重选完成。"
    return

label qa_retry_d7gather:
    $ main_menu = False
    call d7_branch_ending_leave
    "QA 重选完成。"
    return

label qa_retry_d7night:
    $ main_menu = False
    call d7_night_ending_dawn
    "QA 重选完成。"
    return

testsuite qa_retry_backdrops:
    testcase d0:
        run Start("qa_retry_d0")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("frame_cg_kisarazu_01")
        click "（什么也不问，直接拆。）"
        advance until "QA 重选完成。" timeout 30.0
    testcase d1b:
        run Start("qa_retry_d1b")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("bg_salon")
        assert eval renpy.showing("spr_sugihiko")
        assert eval renpy.showing("spr_kisarazu")
        click "（他们谈得差不多了，我起身。）"
        advance until "QA 重选完成。" timeout 30.0
    testcase d3morning:
        run Start("qa_retry_d3morning")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("bg_corridor")
        click "（然后我上了楼。）"
        advance until "QA 重选完成。" timeout 30.0
    testcase d3mitsue:
        run Start("qa_retry_d3mitsue")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("bg_chapel_candle_3d")
        assert eval renpy.showing("spr_mitsue")
        click "（总得有人先开口。）"
        advance until "QA 重选完成。" timeout 30.0
    testcase d5hall:
        run Start("qa_retry_d5hall")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("cg_door_ajar_corridor")
        click "（我下了楼。）"
        advance until "QA 重选完成。" timeout 30.0
    testcase d5lake:
        run Start("qa_retry_d5lake")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("bg_lake_dusk_09b")
        click "（趁还有天光，回城里去。）"
        advance until "QA 重选完成。" timeout 30.0
    testcase d6:
        run Start("qa_retry_d6")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("bg_room")
        click "（退到墙边去。）"
        advance until "QA 重选完成。" timeout 30.0
    testcase d7gather:
        run Start("qa_retry_d7gather")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("bg_hall")
        assert eval renpy.showing("spr_tsujimura")
        assert eval renpy.showing("spr_sugihiko")
        click "（就在这儿坐着，等他开口。）"
        advance until "QA 重选完成。" timeout 30.0
    testcase d7night:
        run Start("qa_retry_d7night")
        advance until screen "bad_end_screen" timeout 30.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 30.0
        assert eval renpy.showing("bg_room")
        click "（再看一眼。）"
        advance until "QA 重选完成。" timeout 30.0

label qa_live_d0:
    $ main_menu = False
    scene frame_cg_kisarazu_01
    call d0_prologue_point
    "QA 原路完成。"
    return

label qa_live_d5:
    $ main_menu = False
    call d5_sunset_point
    "QA 原路完成。"
    return

testsuite qa_retry_live:
    testcase d0_rechoose:
        run Start("qa_live_d0")
        advance until screen "choice" timeout 20.0
        click "（不拆。把信放回去。）"
        advance until screen "bad_end_screen" timeout 25.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 20.0
        assert eval renpy.showing("frame_cg_kisarazu_01")
        click "（什么也不问，直接拆。）"
        advance until "QA 原路完成。" timeout 20.0
    testcase d5_rechoose:
        run Start("qa_live_d5")
        advance until screen "choice" timeout 20.0
        click "（不等了。我自己去湖那边。）"
        advance until screen "choice" timeout 20.0
        click "（就坐在岸边等。）"
        advance until screen "choice" timeout 20.0
        click "（就待在这儿。不回去了。）"
        advance until screen "bad_end_screen" timeout 25.0
        click "〔返回选择点〕"
        advance until screen "choice" timeout 20.0
        assert eval renpy.showing("bg_lake_dusk_09b")
        click "（趁还有天光，回城里去。）"
        advance until "QA 原路完成。" timeout 20.0
