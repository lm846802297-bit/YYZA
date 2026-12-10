# 仅供隔离副本；通过 Ren'Py test 命令运行，不放进发行包。

default dot_hs_site = "hisae_room"
label dot_hotspot_start:
    $ main_menu = False
    $ preferences.skip_unseen = False
    $ config.skipping = None
    $ week_count = 1
    $ persistent.week_ever_reached = 1
    $ ai_config["current_day"] = 4
    $ collected = []
    $ clue_meta = {}
    $ clue_order = []
    $ ambient_seen = {}
    $ hotspot_ripple = None
    $ start_investigation(dot_hs_site)
    "测试：勘验已退出。"
    return

testsuite dot_hot_hellgate:
    testcase dot_actual_hellgate:
        python:
            dot_hs_site = "hellgate"
        run Jump("dot_hotspot_start")
        pause 0.5
        assert screen "investigation"
        click pos (1110, 221)
        pause 0.09
        assert eval hotspot_ripple_active("hellgate", "amb_lamp")
        assert eval "amb_lamp" in ambient_seen["hellgate"]
        click pos (1104, 405)
        pause 0.09
        assert eval hotspot_ripple_active("hellgate", "hs_h18")
        assert eval has("H18")
        click pos (1655, 540)
        pause 0.09
        assert eval hotspot_ripple_active("hellgate", "hs_h16")
        assert eval has("H16")
        click pos (422, 281)
        pause 0.09
        assert eval hotspot_ripple_active("hellgate", "hs_h19")
        assert eval has("H19")
        assert eval investigation_finishing["hellgate"]
        pause until "测试：勘验已退出。" timeout 7.0
        assert eval investigation_left["hellgate"] and investigation_complete("hellgate")

testsuite dot_hot_ito_room:
    testcase dot_actual_ito_room:
        python:
            dot_hs_site = "ito_room"
        run Jump("dot_hotspot_start")
        pause 0.5
        assert screen "investigation"
        click pos (787, 794)
        pause 0.09
        assert eval hotspot_ripple_active("ito_room", "amb_desk")
        assert eval has("U02")
        click pos (922, 886)
        pause 0.09
        assert eval hotspot_ripple_active("ito_room", "hs_h29")
        assert eval has("H29")
        assert eval investigation_finishing["ito_room"]
        pause until "测试：勘验已退出。" timeout 7.0
        assert eval investigation_left["ito_room"] and investigation_complete("ito_room")

testsuite dot_hot_hisae_room:
    testcase dot_actual_hisae_room:
        python:
            dot_hs_site = "hisae_room"
        run Jump("dot_hotspot_start")
        pause 0.5
        assert screen "investigation"
        click pos (998, 670)
        pause 0.09
        assert eval hotspot_ripple_active("hisae_room", "hs_h12")
        assert eval has("H12")
        click pos (1152, 378)
        pause 0.09
        assert eval hotspot_ripple_active("hisae_room", "hs_h30")
        assert eval has("H30")
        click pos (538, 842)
        pause 0.09
        assert eval hotspot_ripple_active("hisae_room", "hs_h49")
        assert eval has("H49")
        click pos (806, 702)
        pause 0.09
        assert eval hotspot_ripple_active("hisae_room", "hs_h48")
        assert eval has("H48")
        assert eval investigation_closeup and investigation_closeup["image"] == "cg_lp_schubert_closeup"
        pause 4.0
        assert screen "investigation"
        assert eval not investigation_finishing["hisae_room"] and investigation_closeup["image"] == "cg_lp_schubert_closeup"
        click pos (960, 500)
        pause 0.12
        assert eval investigation_closeup is None
        assert eval investigation_finishing["hisae_room"]
        pause until "测试：勘验已退出。" timeout 7.0
        assert eval investigation_left["hisae_room"] and investigation_complete("hisae_room")

testsuite dot_hot_storage:
    testcase dot_actual_storage:
        python:
            dot_hs_site = "storage"
        run Jump("dot_hotspot_start")
        pause 0.5
        assert screen "investigation"
        click pos (1248, 896)
        pause 0.09
        assert eval hotspot_ripple_active("storage", "amb_pool")
        assert eval "amb_pool" in ambient_seen["storage"]
        click pos (960, 864)
        pause 0.09
        assert eval hotspot_ripple_active("storage", "hs_h36")
        assert eval has("H36")
        assert eval investigation_finishing["storage"]
        pause until "测试：勘验已退出。" timeout 7.0
        assert eval investigation_left["storage"] and investigation_complete("storage")

testsuite dot_hot_makkato_room:
    testcase dot_actual_makkato_room:
        python:
            dot_hs_site = "makkato_room"
        run Jump("dot_hotspot_start")
        pause 0.5
        assert screen "investigation"
        click pos (1440, 918)
        pause 0.09
        assert eval hotspot_ripple_active("makkato_room", "mk_jpbook")
        assert eval has("R08")
        assert eval clue_meta["R08"]["category"] == "R"
        assert eval not investigation_finishing["makkato_room"]
        click "（离开）"
        pause 0.15
        assert eval investigation_left["makkato_room"]

testsuite dot_hot_ossuary:
    testcase dot_actual_ossuary:
        python:
            dot_hs_site = "ossuary"
        run Jump("dot_hotspot_start")
        pause 0.5
        assert screen "investigation"
        click pos (914, 235)
        pause 0.09
        assert eval hotspot_ripple_active("ossuary", "obs_head")
        assert eval "obs_head" in ambient_seen["ossuary"]
        assert eval investigation_closeup and investigation_closeup["image"] == "cg_ossuary_head_closeup"
        click pos (960, 500)
        pause 0.12
        assert eval investigation_closeup is None
        click pos (860, 594)
        pause 0.09
        assert eval hotspot_ripple_active("ossuary", "obs_body")
        assert eval "obs_body" in ambient_seen["ossuary"]
        click pos (1069, 694)
        pause 0.09
        assert eval hotspot_ripple_active("ossuary", "obs_hands")
        assert eval "obs_hands" in ambient_seen["ossuary"]
        assert eval investigation_closeup and investigation_closeup["image"] == "cg_ossuary_hands_closeup"
        click pos (960, 500)
        pause 0.12
        assert eval investigation_closeup is None
        assert eval not investigation_finishing["ossuary"]
        click "（离开）"
        pause 0.15
        assert eval investigation_left["ossuary"]

label dot_hot_skip_optional_seed:
    $ main_menu = False
    $ collected = []
    $ clue_order = []
    $ clue_meta = {}
    $ config.skipping = "fast"
    $ start_investigation("makkato_room")
    $ config.skipping = None
    "测试：勘验已退出。"
    return

testsuite dot_hot_skip_optional:
    testcase optional_clue_not_awarded_by_skip:
        run Jump("dot_hot_skip_optional_seed")
        pause until "测试：勘验已退出。" timeout 8.0
        assert eval investigation_left["makkato_room"] and not has("R08")

testsuite dot_hot_repeat:
    testcase two_taps_get_two_full_feedback_windows:
        python:
            dot_hs_site = "ossuary"
        run Jump("dot_hotspot_start")
        pause 0.5
        click pos (860, 594)
        pause 0.20
        assert eval hotspot_ripple_active("ossuary", "obs_body")
        python:
            dot_old_click = hotspot_ripple[2]
        click pos (860, 594)
        pause 0.16
        assert eval hotspot_ripple_active("ossuary", "obs_body") and hotspot_ripple[2] > dot_old_click
        pause 0.30
        assert eval hotspot_ripple is None
        assert screen "investigation"
        click "（离开）"
        pause 0.12
        assert eval investigation_left["ossuary"]

