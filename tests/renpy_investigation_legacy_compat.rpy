# 仅用于隔离的真机 QA：不复制到正式游戏，不读取用户存档。
# 在旧脚本（调查调用尚为单条 Python 语句）的测试副本运行 dot_legacy_make，
# 换为当前脚本但保留同一项目副本的编译缓存和隔离存档，运行 dot_legacy_boundaries。
# 两个套件均依赖 renpy_investigation_save_regression.rpy 的 dot_map_save_start。
# 旧档中途回到现场起点是已知兼容边界；下面只要求可继续，不锁死此行为。

testsuite dot_legacy_make:
    testcase three_slots:
        run Start("dot_map_save_start")
        pause 0.5
        advance until screen "investigation_map" timeout 12.0
        run Function(save_with_meta, "dot-legacy-before")
        pause 0.2
        click "地狱之门"
        pause 0.2
        advance until screen "investigation" timeout 14.0
        click pos (1104, 405)
        pause 0.2
        assert eval investigation_collected["hellgate"] == {"H18"} and hellgate_ritual_step == 1
        run Function(save_with_meta, "dot-legacy-middle")
        pause 0.2
        click "（离开）"
        pause until screen "ai_character_select" timeout 10.0
        click "取消，继续搜查"
        pause 0.2
        advance until screen "investigation_map" timeout 12.0
        assert eval investigation_left["hellgate"] and investigation_required_all("hellgate")
        run Function(save_with_meta, "dot-legacy-after")
        pause 0.2


testsuite dot_legacy_boundaries:
    testcase before_investigation:
        run Function(renpy.load, "dot-legacy-before")
        pause 0.6
        assert screen "investigation_map"
        assert eval not has("H18") and not investigation_left.get("hellgate", False)
        click "地狱之门"
        pause 0.15
        advance until screen "investigation" timeout 14.0
        assert eval investigation_collected["hellgate"] == set() and in_investigation_window()

    testcase after_investigation:
        run Function(renpy.load, "dot-legacy-after")
        pause 0.65
        assert screen "investigation_map"
        assert eval investigation_left["hellgate"] and investigation_required_all("hellgate")
        assert eval get_window_visits(2) == ["hellgate"]
        assert "✓ 已调查"

    testcase old_midquest_can_continue:
        run Function(renpy.load, "dot-legacy-middle")
        pause 0.65
        assert screen "investigation"
        assert eval not investigation_left["hellgate"] and in_investigation_window()
        if eval not has("H18"):
            click pos (1104, 405)
            pause 0.18
        assert eval has("H18") and not has("H16") and not has("H19")
        click pos (1655, 540)
        pause 0.18
        assert eval has("H16") and not has("H19")
        click "（离开）"
        pause until screen "ai_character_select" timeout 10.0
        assert eval investigation_left["hellgate"] and investigation_required_all("hellgate")
        click "取消，继续搜查"
        pause 0.2
        advance until screen "investigation_map" timeout 12.0
        assert eval get_window_visits(2) == ["hellgate"]
