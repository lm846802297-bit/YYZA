# 仅供隔离的 Ren'Py 副本测试，不放进发行包。

label dot_d4_snow_seed:
    $ main_menu = False
    $ ai_config["current_day"] = 4
    $ investigation_window_active = False
    $ persistent.week_ever_reached = dot_snow_week
    $ week_count = dot_snow_week
    $ persistent.e_bad_ends = []
    $ persistent.e_rejoin_traces = []
    $ persistent.achieved_endings = []
    $ persistent.max_layer_ever = 1
    $ dot_snow_clues = set(collected)
    call d4_branch_point
    $ dot_snow_clues_unchanged = set(collected) == dot_snow_clues
    call ff_d4
    jump ch02_start

default dot_snow_week = 1
default dot_snow_clues = None
default dot_snow_clues_unchanged = False

testsuite dot_snow_tell:
    testcase tell:
        python:
            dot_snow_week = 1
        run Start("dot_d4_snow_seed")
        pause 0.4
        advance until screen "choice" timeout 25.0
        click "（追出去。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（跟着脚印走。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（停下来，听一听。）"
        pause 0.15
        advance until "（他没有回头。）" timeout 25.0
        assert eval not renpy.showing("spr_kisarazu")
        advance until screen "choice" timeout 25.0
        click "（我把那件事说了。）"
        pause 0.15
        advance until "（他很久没有说话。）" timeout 15.0
        assert eval not renpy.showing("spr_kisarazu")
        advance until "第五天上午，木更津入山的翌日，一个男人站在荒凉的今镜家门前。" timeout 48.0
        assert eval ai_config["current_day"] == 5 and has("U96")
        assert eval d4_snow_path == "follow"
        assert eval not persistent.achieved_endings and persistent.max_layer_ever == 1
        assert eval dot_snow_clues_unchanged and persistent.e_rejoin_traces == ["d4_snow_found"]

testsuite dot_snow_keep:
    testcase keep:
        python:
            dot_snow_week = 1
        run Start("dot_d4_snow_seed")
        pause 0.4
        advance until screen "choice" timeout 25.0
        click "（追出去。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（跟着脚印走。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（脚印走到这里就没了。）"
        pause 0.15
        advance until "（他没有回头。）" timeout 25.0
        assert eval not renpy.showing("spr_kisarazu")
        advance until screen "choice" timeout 25.0
        click "（我什么都没说。）"
        pause 0.15
        advance until "第五天上午，木更津入山的翌日，一个男人站在荒凉的今镜家门前。" timeout 48.0
        assert eval ai_config["current_day"] == 5 and has("U96")
        assert eval d4_snow_path == "follow"
        assert eval not persistent.achieved_endings and persistent.max_layer_ever == 1
        assert eval dot_snow_clues_unchanged and persistent.e_rejoin_traces == ["d4_snow_found"]

testsuite dot_snow_cabinback:
    testcase cabinback:
        python:
            dot_snow_week = 1
        run Start("dot_d4_snow_seed")
        pause 0.4
        advance until screen "choice" timeout 25.0
        click "（追出去。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（跟着脚印走。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（那边好像有灯光。）"
        pause 0.15
        advance until "（我从门缝里往里看。）" timeout 18.0
        advance until screen "choice" timeout 25.0
        click "（在门口坐到天亮，然后回去。）"
        pause 0.15
        advance until "第五天上午，木更津入山的翌日，一个男人站在荒凉的今镜家门前。" timeout 48.0
        assert eval ai_config["current_day"] == 5 and has("U96")
        assert eval d4_snow_path == "follow"
        assert eval not persistent.achieved_endings and persistent.max_layer_ever == 1
        assert eval dot_snow_clues_unchanged and persistent.e_rejoin_traces == ["d4_snow_newplace"]

testsuite dot_snow_killcabin:
    testcase killcabin:
        python:
            dot_snow_week = 1
        run Start("dot_d4_snow_seed")
        pause 0.4
        advance until screen "choice" timeout 25.0
        click "（追出去。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（跟着脚印走。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（我总觉得，后面有人。）"
        pause 0.15
        advance until screen "bad_end_screen" timeout 38.0
        assert eval persistent.e_bad_ends[-1:] == ["d4_snow_killed"]
        assert eval not persistent.achieved_endings and persistent.week_ever_reached == 1 and persistent.max_layer_ever == 1 and not persistent.e_rejoin_traces
        click "〔返回选择点〕"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（那边好像有灯光。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（推门进去。）"
        pause 0.15
        advance until "（门后头不是那间小屋。）" timeout 28.0
        assert eval not persistent.e_rejoin_traces and not has("U96")

testsuite dot_snow_lostdeath:
    testcase lostdeath:
        python:
            dot_snow_week = 1
        run Start("dot_d4_snow_seed")
        pause 0.4
        advance until screen "choice" timeout 25.0
        click "（追出去。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（抄山脊那条近路。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（找个地方避一避。）"
        pause 0.15
        advance until screen "bad_end_screen" timeout 38.0
        assert eval persistent.e_bad_ends[-1:] == ["d4_snow_lost"]
        assert eval not persistent.achieved_endings and persistent.week_ever_reached == 1 and persistent.max_layer_ever == 1 and not persistent.e_rejoin_traces
        click "〔返回选择点〕"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（不管了，继续往前。）"
        pause 0.15
        advance until screen "bad_end_screen" timeout 38.0
        assert eval persistent.e_bad_ends[-1:] == ["d4_snow_death"]
        assert eval not persistent.achieved_endings and persistent.week_ever_reached == 1 and persistent.max_layer_ever == 1 and not persistent.e_rejoin_traces
        click "〔返回选择点〕"
        pause 0.15
        advance until screen "choice" timeout 25.0
        assert eval len(persistent.e_bad_ends) == 2 and d4_snow_step == 2

testsuite dot_snow_turn:
    testcase turn:
        python:
            dot_snow_week = 1
        run Start("dot_d4_snow_seed")
        pause 0.4
        advance until screen "choice" timeout 25.0
        click "（追出去。）"
        pause 0.15
        advance until screen "choice" timeout 25.0
        click "（回头看。也许该回去。）"
        pause 0.15
        advance until "第五天上午，木更津入山的翌日，一个男人站在荒凉的今镜家门前。" timeout 48.0
        assert eval ai_config["current_day"] == 5 and has("U96")
        assert eval d4_snow_path == "follow"
        assert eval not persistent.achieved_endings and persistent.max_layer_ever == 1
        assert eval dot_snow_clues_unchanged and not persistent.e_rejoin_traces

testsuite dot_snow_meta:
    testcase meta:
        python:
            dot_snow_week = 2
        run Start("dot_d4_snow_seed")
        pause 0.4
        advance until screen "choice" timeout 25.0
        click "（追出去。）"
        pause 0.15
        advance until "第五天上午，木更津入山的翌日，一个男人站在荒凉的今镜家门前。" timeout 48.0
        assert eval ai_config["current_day"] == 5 and has("U96")
        assert eval d4_snow_path == "follow"
        assert eval not persistent.achieved_endings and persistent.max_layer_ever == 1
        assert eval dot_snow_clues_unchanged and persistent.e_rejoin_traces == ["d4_snow_meta"]


testsuite dot_snow_accept:
    testcase accepting_failure_returns_to_title:
        python:
            dot_snow_week = 1
        run Start("dot_d4_snow_seed")
        pause 0.4
        advance until screen "choice" timeout 18.0
        click "（追出去。）"
        pause 0.15
        advance until screen "choice" timeout 18.0
        click "（抄山脊那条近路。）"
        pause 0.15
        advance until screen "choice" timeout 18.0
        click "（找个地方避一避。）"
        pause 0.15
        advance until screen "bad_end_screen" timeout 24.0
        click "〔就这样结束〕"
        pause 0.3
        pause until screen "main_menu" timeout 16.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval persistent.e_bad_ends == ["d4_snow_lost"]
        assert eval not persistent.achieved_endings and not persistent.e_rejoin_traces

label dot_nohu_expose_seed:
    $ main_menu = False
    jump nohu_ch24_expose

label dot_nohu_semiko_seed:
    $ main_menu = False
    $ nohu_ch24_semiko = None
    jump nohu_ch24_semiko

testsuite dot_nohu_cancel_silent:
    testcase choose_again_after_silent:
        run Start("dot_nohu_expose_seed")
        pause 0.4
        click "（把真相压在心底，转身往村外走。）"
        pause 0.15
        advance until screen "choice" timeout 15.0
        click "（再想想。也许还来得及。）"
        pause 0.15
        advance until screen "choice" timeout 9.0
        click "（把知道的都说出来，让村人住手。）"
        pause 0.15
        advance until "（白茫茫的雨水遮住了视线，泥沼绊住我的脚步。）" timeout 15.0
        assert eval renpy.showing("bg_nohu_senbon_rain")

testsuite dot_nohu_cancel_refuse:
    testcase choose_again_after_refuse:
        run Start("dot_nohu_semiko_seed")
        pause 0.4
        click "（我握不住这个。）"
        pause 0.15
        advance until screen "choice" timeout 15.0
        assert eval nohu_ch24_semiko is None
        click "（再想想。也许还有别的回答。）"
        pause 0.15
        advance until screen "choice" timeout 9.0
        click "握住她的手。"
        pause 0.15
        advance until "（不久后，她停住了手指，使出最后的力气从袖口掏出一把钥匙。）" timeout 15.0
        assert eval nohu_ch24_semiko == "hand"

testsuite dot_nohu_confirm_silent:
    testcase confirm_silent_takes_branch:
        run Start("dot_nohu_expose_seed")
        pause 0.4
        click "（把真相压在心底，转身往村外走。）"
        pause 0.15
        advance until screen "choice" timeout 15.0
        click "（就这么做。转身往村外走。）"
        pause 0.15
        advance until "（可知道，和说出来，是两回事。）" timeout 18.0
        assert eval renpy.get_screen("choice") is None

testsuite dot_nohu_confirm_refuse:
    testcase confirm_refusal_takes_branch:
        run Start("dot_nohu_semiko_seed")
        pause 0.4
        click "（我握不住这个。）"
        pause 0.15
        advance until screen "choice" timeout 15.0
        click "（松开手。就这么回答她。）"
        pause 0.15
        advance until "（我把钥匙轻轻放回她的手边。）" timeout 18.0
        assert eval nohu_ch24_semiko == "refuse"

label dot_skip_pref_seed:
    $ main_menu = False
    $ ai_config["current_day"] = 4
    $ preferences.skip_unseen = True
    $ config.skipping = None
    $ add_clue("H10", silent=True)
    $ chapter_reflect_done = {}
    $ start_investigation("ossuary")
    $ dot_mode_stage = "after_ossuary"
    $ chapter_reflect("d4")
    $ dot_mode_stage = "after_reflect"
    $ start_investigation_phase(4)
    $ dot_mode_stage = "after_map"
    call start_evidence_present("d4", ["yugao"])
    $ dot_mode_stage = "done"
    "检查结束。"
    return

label dot_skip_active_seed:
    $ main_menu = False
    $ ai_config["current_day"] = 4
    $ preferences.skip_unseen = False
    $ chapter_reflect_done = {}
    $ config.skipping = "fast"
    $ start_investigation("hellgate")
    $ chapter_reflect("d4")
    $ start_investigation_phase(4)
    call start_evidence_present("d4", ["yugao"])
    $ config.skipping = None
    $ dot_mode_stage = "done"
    "检查结束。"
    return

default dot_mode_stage = None

testsuite dot_skip_pref:
    testcase no_skip_when_preference_merely_enabled:
        run Start("dot_skip_pref_seed")
        pause 0.4
        assert screen "investigation"
        assert eval not renpy.is_skipping() and preferences.skip_unseen
        click "（离开）"
        pause 0.15
        advance until screen "choice" timeout 10.0
        click "棺——揭开棺盖时，多侍摩的头已经和身体分离。"
        pause 0.15
        advance until screen "investigation_map" timeout 10.0
        assert eval chapter_reflect_done["d4"] and in_investigation_window()
        click "（结束搜查）"
        pause 0.15
        pause until screen "evidence_present_screen" timeout 10.0
        assert eval not in_investigation_window()

testsuite dot_skip_act:
    testcase active_skip_still_bypasses_interactive_screens:
        run Start("dot_skip_active_seed")
        pause 0.4
        pause until "检查结束。" timeout 10.0
        assert eval dot_mode_stage == "done"
        assert eval not chapter_reflect_done and not in_investigation_window()
        assert eval investigation_left["hellgate"] and investigation_complete("hellgate")


label dot_ff_all_seed:
    $ main_menu = False
    $ preferences.transitions = 2
    call ff_d1
    call ff_d2
    call ff_d4
    call ff_d7
    call ff_l4_pre
    "转场检查结束。"
    return

testsuite dot_ff_all:
    testcase transitioning_across_all_chapter_hooks:
        run Start("dot_ff_all_seed")
        pause 0.4
        advance until "转场检查结束。" timeout 30.0
        assert eval renpy.get_screen("ff_text") is None

