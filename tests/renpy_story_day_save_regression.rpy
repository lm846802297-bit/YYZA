# 隔离测试：真实勘验入口设置日期、点热点、离场、存档、读档。
label dot_story_day_boot:
    $ set_story_day(4)
    call play_investigation("hellgate")
    "离开现场，准备保存。"
    return

testsuite dot_story_day:
    testcase save_after_room_keeps_day_and_room_completion:
        run Start("dot_story_day_boot")
        pause until screen "investigation" timeout 10.0
        click pos (1104, 405)
        pause 0.18
        assert eval has("H18")
        click "（离开）"
        advance until "离开现场，准备保存。" timeout 12.0
        assert eval investigation_left["hellgate"] and investigation_required_all("hellgate")
        run Function(save_with_meta, "dot-story-day")
        pause 0.2
        python:
            dot_day_raw = renpy.get_save_data("dot-story-day")
        assert eval dot_day_raw["saved_story_day"] == 4 and "ai_config" not in dot_day_raw
        assert eval dot_day_raw["investigation_left"]["hellgate"] is True
        run Function(set_story_day, 5)
        run Function(renpy.load, "dot-story-day")
        pause 0.5
        assert eval saved_story_day == 4 and ai_config["current_day"] == 4
        assert eval investigation_left["hellgate"] and investigation_required_all("hellgate")
        assert "离开现场，准备保存。"
