default dot_backdrop_label = ""
default dot_backdrop_id = ""
default dot_backdrop_visits = 0
label dot_backdrop_start:
    $ main_menu = False
    $ persistent.week_ever_reached = 2
    $ week_count = 2
    $ preferences.skip_unseen = False
    $ config.skipping = None
    $ bg_visit_count[dot_backdrop_id] = dot_backdrop_visits
    $ ambient_seen = {}
    jump expression dot_backdrop_label

testsuite dot_backdrop_raven_tower_early:
    testcase read_click_against_actual_backdrop:
        python:
            dot_backdrop_label = "search_raven_tower"
            dot_backdrop_id = "bg_raven_tower"
            dot_backdrop_visits = 0
        run Start("dot_backdrop_start")
        pause 0.5
        advance until screen "investigation" timeout 15.0
        assert eval investigation_backdrop == "bg_raven_tower_63b" and bg_visit_count[dot_backdrop_id] == 1
        click pos (979, 454)
        pause 0.1
        assert eval "rt_empty" in ambient_seen["raven_tower"]
        assert eval "黑影穿过" in renpy.get_screen("notify").scope["message"]

testsuite dot_backdrop_raven_tower_late:
    testcase read_click_against_actual_backdrop:
        python:
            dot_backdrop_label = "search_raven_tower"
            dot_backdrop_id = "bg_raven_tower"
            dot_backdrop_visits = 2
        run Start("dot_backdrop_start")
        pause 0.5
        advance until screen "investigation" timeout 15.0
        assert eval investigation_backdrop == "bg_raven_tower_63c" and bg_visit_count[dot_backdrop_id] == 3
        click pos (979, 454)
        pause 0.1
        assert eval "rt_empty" in ambient_seen["raven_tower"]
        assert eval "空空荡荡" in renpy.get_screen("notify").scope["message"]

testsuite dot_backdrop_greenhouse_early:
    testcase read_click_against_actual_backdrop:
        python:
            dot_backdrop_label = "search_greenhouse"
            dot_backdrop_id = "bg_greenhouse"
            dot_backdrop_visits = 0
        run Start("dot_backdrop_start")
        pause 0.5
        advance until screen "investigation" timeout 15.0
        assert eval investigation_backdrop == "bg_greenhouse_81b" and bg_visit_count[dot_backdrop_id] == 1
        click pos (806, 886)
        pause 0.1
        assert eval "gh_glass" in ambient_seen["greenhouse"]
        assert eval "地砖还湿着" in renpy.get_screen("notify").scope["message"]

testsuite dot_backdrop_greenhouse_late:
    testcase read_click_against_actual_backdrop:
        python:
            dot_backdrop_label = "search_greenhouse"
            dot_backdrop_id = "bg_greenhouse"
            dot_backdrop_visits = 2
        run Start("dot_backdrop_start")
        pause 0.5
        advance until screen "investigation" timeout 15.0
        assert eval investigation_backdrop == "bg_greenhouse_ruins" and bg_visit_count[dot_backdrop_id] == 3
        click pos (806, 886)
        pause 0.1
        assert eval "gh_glass" in ambient_seen["greenhouse"]
        assert eval "玻璃碎了一地" in renpy.get_screen("notify").scope["message"]

testsuite dot_backdrop_rose_pergola_early:
    testcase read_click_against_actual_backdrop:
        python:
            dot_backdrop_label = "search_rose_pergola"
            dot_backdrop_id = "bg_rose_pergola"
            dot_backdrop_visits = 0
        run Start("dot_backdrop_start")
        pause 0.5
        advance until screen "investigation" timeout 15.0
        assert eval investigation_backdrop == "bg_rose_pergola_withered_v1" and bg_visit_count[dot_backdrop_id] == 1
        click pos (1094, 659)
        pause 0.1
        assert eval "rp_fountain" in ambient_seen["rose_pergola"]
        assert eval "水从石雕旁落下" in renpy.get_screen("notify").scope["message"]

testsuite dot_backdrop_rose_pergola_late:
    testcase read_click_against_actual_backdrop:
        python:
            dot_backdrop_label = "search_rose_pergola"
            dot_backdrop_id = "bg_rose_pergola"
            dot_backdrop_visits = 2
        run Start("dot_backdrop_start")
        pause 0.5
        advance until screen "investigation" timeout 15.0
        assert eval investigation_backdrop == "bg_rose_pergola_drought" and bg_visit_count[dot_backdrop_id] == 3
        click pos (1094, 659)
        pause 0.1
        assert eval "rp_fountain" in ambient_seen["rose_pergola"]
        assert eval "听不见落水" in renpy.get_screen("notify").scope["message"]

default dot_backdrop_plain = "estate_chapel"
label dot_backdrop_plain_start:
    $ main_menu = False
    $ preferences.skip_unseen = False
    $ config.skipping = None
    $ ambient_seen = {}
    $ start_investigation(dot_backdrop_plain)
    return

testsuite dot_backdrop_chapel:
    testcase click_pipes_and_colored_window:
        python:
            dot_backdrop_plain = "estate_chapel"
        run Start("dot_backdrop_plain_start")
        pause 0.5
        assert screen "investigation"
        click pos (1233, 378)
        pause 0.1
        assert eval "amb_chap_organ" in ambient_seen["estate_chapel"]
        assert eval "音管" in renpy.get_screen("notify").scope["message"]
        click pos (286, 259)
        pause 0.12
        assert eval "amb_chap_window" in ambient_seen["estate_chapel"]
        assert eval "彩窗" in renpy.get_screen("notify").scope["message"]

testsuite dot_backdrop_arima:
    testcase looking_at_horse_frame_no_phone_object_required:
        python:
            dot_backdrop_plain = "arima_room"
        run Start("dot_backdrop_plain_start")
        pause 0.5
        assert screen "investigation"
        click pos (1344, 486)
        pause 0.1
        assert eval "amb_hyp_call" in ambient_seen["arima_room"]
        assert eval "相框里的马" in renpy.get_screen("notify").scope["message"]

