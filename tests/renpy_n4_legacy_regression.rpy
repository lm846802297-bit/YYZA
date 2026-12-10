# 隔离版 Ren'Py 回归，不复制进正式游戏，不读玩家存档。
# 同时载入 renpy_late_chapter_regression.rpy。保留测试副本的编译缓存。
# 生成：先换用上一轮 N4 修复前的 d8_l4_reveal.rpy。
# 在各自独立的存档根运行 dot_n4_legacy_make_full / dot_n4_legacy_make_partial。
# 验证：换回当前剧本，分别从隔离根的副本运行下方 dot_load_n4_legacy_*。
# 每次启动前也隔离 game/saves（Ren'Py 会同时扫描它）；不要复用上一次的 persistent。
# 只有此文件生成的测试档可用于下方的载入确认，不对外部存档自动确认。

testcase dot_n4_legacy_make_full:
    run Start("dot_gate_boot")
    advance until screen "dual_opposition_panel" timeout 28.0
    click "×"
    advance until screen "notebook_3d_screen" timeout 25.0
    click "合上手帐"
    advance until screen "choice" timeout 25.0
    click "反对。"
    advance until screen "choice" timeout 40.0
    click "（不再停，直接走。）"
    advance until screen "notebook_3d_screen" timeout 40.0
    click "合上手帐"
    advance until screen "choice" timeout 40.0
    click "有人故意让我们以为雾绘是凶手"
    advance until screen "choice" timeout 24.0
    click "楼梯平台上的那幅肖像画"
    advance until screen "pre_judgment" timeout 25.0
    click "我还看不出来"
    advance until screen "notebook_3d_screen" timeout 45.0
    assert eval has("H30")
    assert eval has("R08") and not has("R10") and not has("R09")
    click "合上手帐"
    advance until screen "pre_judgment" timeout 40.0
    click "我还看不出来"
    advance until screen "choice" timeout 25.0
    assert eval _n4["kind"] != "choice"
    assert eval has("H21")
    run Function(save_with_meta, "n4-legacy-full-fixture")

testcase dot_n4_legacy_make_partial:
    run Start("dot_gate_missing")
    advance until screen "dual_opposition_panel" timeout 28.0
    click "×"
    advance until screen "notebook_3d_screen" timeout 25.0
    click "合上手帐"
    advance until screen "choice" timeout 25.0
    click "反对。"
    advance until screen "choice" timeout 40.0
    click "（不再停，直接走。）"
    advance until screen "notebook_3d_screen" timeout 40.0
    click "合上手帐"
    advance until screen "choice" timeout 40.0
    click "有人故意让我们以为雾绘是凶手"
    advance until screen "choice" timeout 24.0
    click "楼梯平台上的那幅肖像画"
    advance until screen "pre_judgment" timeout 25.0
    click "我还看不出来"
    advance until screen "notebook_3d_screen" timeout 45.0
    assert eval has("H30")
    assert eval has("R08") and not has("R10") and not has("R09")
    click "合上手帐"
    advance until screen "pre_judgment" timeout 40.0
    click "我还看不出来"
    advance until screen "choice" timeout 25.0
    assert eval _n4["kind"] != "choice"
    assert eval not has("H21")
    run Function(save_with_meta, "n4-legacy-partial-fixture")

# Old-build fixtures must be created locally in isolated QA only.
testcase dot_load_n4_legacy_recover:
    run Function(renpy.load, "n4-legacy-full-fixture")
    pause 0.5
    if eval renpy.get_screen("confirm") is not None:
        assert eval renpy.get_screen("confirm").scope["message"] == gui.UNKNOWN_TOKEN
        click "确定"
        pause 0.5
        if eval renpy.get_screen("confirm") is not None:
            assert eval renpy.get_screen("confirm").scope["message"] == gui.TRUST_TOKEN
            click "取消"
    advance until screen "choice" timeout 10.0
    assert eval has("R08") and has("H30")
    assert eval not has("R09") and not has("R10")
    assert "低下头，装作什么都没察觉"
    assert eval has("H21") and not _n4_face_reviewed and not _n4_ash_reviewed
    click "（再回想一下那两处。）"
    advance until screen "choice" timeout 15.0
    pause 0.6
    click "楼梯平台上的那幅肖像画"
    advance until screen "choice" timeout 15.0
    pause 0.6
    click "灰可以重新撒上去，不能证明钥匙没动过。"
    advance until screen "notebook_3d_screen" timeout 18.0
    assert eval has("R09") and has("R10")
    click "合上手帐"
    advance until screen "choice" timeout 25.0
    click "「……今镜绢代。」"
    advance until screen "closure_report_screen" timeout 25.0
    click "我不完全认同，先记下"
    advance until screen "perjury_detection_screen" timeout 30.0
    click "关闭"
    advance until screen "step_monologue_screen" timeout 14.0
    click "就是那个人干的"
    advance until eval current_q == 1 timeout 14.0
    advance until screen "step_monologue_screen" timeout 14.0
    click "她最奇怪了"
    advance until eval current_q == 2 timeout 14.0
    advance until screen "step_monologue_screen" timeout 14.0
    click "灰是撒的"
    advance until screen "statement_flip" timeout 40.0
    click "翻回手帐"
    click "合上手帐"
    advance until screen "statement_flip" timeout 40.0
    click "（不翻）"
    advance until screen "choice" timeout 50.0
    click "（继续）"
    advance until screen "choice" timeout 40.0
    click "（继续）"
    advance until screen "choice" timeout 40.0
    click "（继续）"
    advance until screen "identity_deduction_screen" timeout 40.0
    click "关闭"
    advance until screen "choice" timeout 40.0
    click "（直接去二楼。）"
    advance until screen "choice" timeout 40.0
    click "〔不再追问动机。〕"
    advance until screen "choice" timeout 40.0
    click "（继续）"
    advance until screen "choice" timeout 40.0
    click "（继续）"
    advance until eval "truth" in persistent.l4_variants timeout 40.0
    assert eval "truth" in persistent.l4_variants
    assert eval check_week2_unlocked()
    advance until screen "ending_screen" timeout 70.0
    assert eval persistent.first_week_l4_complete and week_count == 1
    assert eval not has("R11")
    click "〔就这样结束〕"
    advance until screen "main_menu" timeout 50.0
    assert eval main_menu

testcase dot_load_n4_legacy_missing:
    run Function(renpy.load, "n4-legacy-partial-fixture")
    pause 0.5
    if eval renpy.get_screen("confirm") is not None:
        assert eval renpy.get_screen("confirm").scope["message"] == gui.UNKNOWN_TOKEN
        click "确定"
        pause 0.5
        if eval renpy.get_screen("confirm") is not None:
            assert eval renpy.get_screen("confirm").scope["message"] == gui.TRUST_TOKEN
            click "取消"
    advance until screen "choice" timeout 10.0
    assert eval has("R08") and has("H30")
    assert eval not has("R09") and not has("R10")
    assert "低下头，装作什么都没察觉"
    assert eval not has("H21")
    assert eval all(item.caption != "（再回想一下那两处。）" for item in renpy.get_screen("choice").scope["items"])
    click "低下头，装作什么都没察觉"
    advance until screen "main_menu" timeout 50.0
    assert eval "unresolved" in persistent.l4_variants and "truth" not in persistent.l4_variants

testcase dot_load_n4_legacy_wrong:
    run Function(renpy.load, "n4-legacy-full-fixture")
    pause 0.5
    if eval renpy.get_screen("confirm") is not None:
        assert eval renpy.get_screen("confirm").scope["message"] == gui.UNKNOWN_TOKEN
        click "确定"
        pause 0.5
        if eval renpy.get_screen("confirm") is not None:
            assert eval renpy.get_screen("confirm").scope["message"] == gui.TRUST_TOKEN
            click "取消"
    advance until screen "choice" timeout 10.0
    assert eval has("R08") and has("H30")
    assert eval not has("R09") and not has("R10")
    assert "低下头，装作什么都没察觉"
    click "（再回想一下那两处。）"
    advance until screen "choice" timeout 15.0
    pause 0.6
    click "走廊里挂着的那幅"
    advance until screen "choice" timeout 15.0
    pause 0.6
    click "灰既然铺得那么均匀，钥匙应当没动过。"
    advance until screen "notebook_3d_screen" timeout 18.0
    assert eval not has("R09") and not has("R10")
    click "合上手帐"
    advance until screen "choice" timeout 25.0
    assert eval all(item.caption != "（再回想一下那两处。）" for item in renpy.get_screen("choice").scope["items"])
    click "低下头，装作什么都没察觉"
    advance until screen "main_menu" timeout 50.0
