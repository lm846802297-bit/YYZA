# ==========================================================================
# tests_yyza.rpy · 甲9：用引擎自带的 testcase DSL 做「真回归」
# 2026-10-25（RenPy 引擎逆向 甲档第 9 项）
#
# 为什么建这个文件：
#   项目原有 20+ 个手写探针（`_*probe*.rpy`），它们只会「记一行读数」，
#   失败靠人肉看日志，且没有退出码。引擎自带 test DSL 有：
#     · assert / until / repeat（真断言，不是记数）
#     · screenshot（**像素级**比对，带 max_pixel_difference 容差）——项目此前完全没有
#     · 退出码（CI 可直接判红绿）
#     · 汇总报告（--report-detailed）
#   ⇒ 新验证一律写 testcase；老探针不迁移（它们已验收通过，改造无收益）。
#
# ⚠️ 三条实测边界（别踩）：
#   1. 入口是 `renpy.exe <项目目录> test [case]`，⛔ **不是** `run --test`（全引擎零命中）。
#   2. 它**不是**真 headless——会开窗口（testexecution.py 的 uses_display=True）。
#   3. `_test.timeout` 默认 5 秒（renpy/test/testsettings.py:73）⇒ 本项目长转场/长演出
#      必须抬到 20 秒，否则报的是「假超时」而不是真失败。
#
# 安全运行（在项目根目录；自动复制工程并隔离全部存档）：
#   python tools/run_yyza_tests.py yyza_smoke
#   python tools/run_yyza_tests.py yyza_ending_records
#   首次建基线：追加 --overwrite_screenshots
#
# 🔴 像素基线（实测，2026-10-25）：
#   · 落盘位置是 **`<basedir>/tests/screenshots/`**（＝`YYZA/tests/screenshots/`，⛔ 不在 game/ 下）。
#   · 失败时会同目录留下 `<name>.new.png` / `<name>.diff.png` —— **属运行产物**，别入库、要定期清。
#   · 引擎本应在文件名拼 commit 短哈希（`renpy/test/testast.py:1528`），但本机实测**没拼**
#     （文件名就是 main_menu.png），所以基线是稳定的、可入库——但见下条。
#   · ⚠️ 含**逐帧变化**的画面（本项目标题画面有动效、胶片颗粒 shader 靠 u_time 逐帧抖）
#     ⇒ 像素差永远 > 0，必须给 `max_pixel_difference` 容差，或干脆不截图只做功能断言。
# ==========================================================================

init python:
    # 长转场别用默认 5 秒（那条报错会误导人以为是功能坏了）
    _test.timeout = 20.0
    _test.transition_timeout = 20.0

    def _test_snapshot_persistent_fields(names):
        """Keep persistent test fixtures from adding empty progress markers."""
        snapshot = {}
        for name in names:
            present = name in persistent.__dict__
            value = getattr(persistent, name, None)
            if isinstance(value, list):
                value = list(value)
            elif isinstance(value, dict):
                value = dict(value)
            elif isinstance(value, set):
                value = set(value)
            snapshot[name] = (present, value)
        return snapshot

    def _test_restore_persistent_fields(snapshot):
        for name, (present, value) in snapshot.items():
            if present:
                setattr(persistent, name, value)
            else:
                persistent.__dict__.pop(name, None)

    def _test_cleanup_ending_persistent():
        replay_snapshot = getattr(persistent, "_replay_test_saved_endings", None)
        if isinstance(replay_snapshot, dict):
            _test_restore_persistent_fields(replay_snapshot)
        persistent.__dict__.pop("_replay_test_saved_endings", None)
        persistent.__dict__.pop("_replay_test_screen_layer", None)

        bad_end_snapshot = getattr(store, "_persistent_snapshot", None)
        if isinstance(bad_end_snapshot, dict):
            _test_restore_persistent_fields(bad_end_snapshot)
        store.__dict__.pop("_persistent_snapshot", None)

        maid_route_snapshot = getattr(persistent, "_maid_watch_route_snapshot", None)
        if isinstance(maid_route_snapshot, dict):
            _test_restore_persistent_fields(maid_route_snapshot)
        persistent.__dict__.pop("_maid_watch_route_snapshot", None)

        week_progress_snapshot = getattr(persistent, "_week_progress_test_snapshot", None)
        if isinstance(week_progress_snapshot, dict):
            _test_restore_persistent_fields(week_progress_snapshot)
        persistent.__dict__.pop("_week_progress_test_snapshot", None)

        week_start_store_snapshot = getattr(store, "_week_start_test_store_snapshot", None)
        if isinstance(week_start_store_snapshot, dict):
            for name, (present, value) in week_start_store_snapshot.items():
                if present:
                    setattr(store, name, value)
                else:
                    store.__dict__.pop(name, None)
        store.__dict__.pop("_week_start_test_store_snapshot", None)


# These testcases deliberately overwrite persistent fields. Refuse to run tests
# from the source project: --savedir alone still leaves Ren'Py test persistence
# in the source tree. The isolated runner copies the project and changes
# config.save_directory before starting Ren'Py.
init 999 python:
    import os as _yyza_os

    _yyza_args = getattr(getattr(renpy, "game", None), "args", None)
    if (getattr(_yyza_args, "command", None) == "test"
            and getattr(config, "save_directory", None) == "WingedDarkness-1788970333"):
        _yyza_guard_message = (
            "YYZA tests aborted: run python tools/run_yyza_tests.py from the project root.\n"
        ).encode("utf-8")
        try:
            _yyza_os.write(2, _yyza_guard_message)
        except OSError:
            pass
        _yyza_os._exit(2)


testsuite yyza_smoke:

    testcase boot_menu:
        description "标题画面起·按钮在"
        pause 0.5
        assert screen "main_menu"
        # 隔离副本无 persistent：首次进标题会先弹「阅读前须知」模态框，
        # 它挡住底层导航按钮。按真实玩家路径先确认，再断标题按钮。
        if eval not getattr(persistent, "content_warning_ack", False):
            assert "我已了解" timeout 5.0
            click "我已了解"
            assert eval persistent.content_warning_ack
        assert "开始游戏" timeout 5.0
        # ⛔ 这里**不截图**：标题画面自带动效（且每次运行相位不同），实测同一基线
        #    两次运行差 53,016 像素、抬到 8% 容差**仍红**——这种基线只会长期假红，
        #    把人训练成「看到红就忽略」，比没有更坏（判据：恒绿不可信 ⇄ 恒红也不可信）。
        #    像素回归交给下面的 pixel_regression_static（静态画面，容差 0）。

    # ⛔ 曾试图建一条「静态画面像素基线」（renpy.scene() + Solid 铺满 → screenshot 容差 0）。
    #    实测**不可用**：同一台机器、同一 commit、同一静态 Solid，两次运行截图仍有
    #    10,916/577,000 采样点不同（最大单通道差 227），全画面微差 + 局部大差。
    #    原因不在业务画面（Solid 无动画无随机）——量到的差异来自窗口合成/光标/缩放这类
    #    引擎外部因素，靠容差堵不住（容差抬到能过就等于什么都没测）。
    #    ⇒ **结论：本机不建像素门槛**。像素回归要做得可信，得先把「窗口尺寸固定 + 光标不渲染
    #      + 缩放 100%」这套环境钉死，属于另一件事，不在本轮范围。
    #    引擎的 screenshot 能力本身是好的（能落盘、能生成 .diff.png 定位），只是本机环境
    #    不稳定，留着这条记录比留一条恒红的假门禁有价值。

    testcase solution_proof_ids_scrubbed:
        description "证明文本不把内部编号送上屏"
        assert eval "U-1" not in solution_proof_player_step("U-1 密室解：钥匙")
        assert eval "R08" not in solution_proof_player_text("译名破绽 R08 于 L4 层")
        assert eval "H7" not in solution_proof_player_text("H7 成立时")
        assert eval "L4" not in solution_proof_player_text("L4 层")
        assert eval "R0" in solution_proof_player_text("S1: S → R0")
        assert eval "H16" not in solution_proof_player_conclusion({"conclusion": "H16 的强版本"})
        assert eval "H1" not in solution_proof_player_conclusion({"conclusion": "H1／H17 无法翻案"})

    testcase cg_role_filter_only_applies_to_portrait_chapter:
        description "角色筛选不得把其他章节的 CG 列表清空"
        $ _cg_all_with_role = len(cg_by_chapter("全部", "kisarazu"))
        $ _cg_all_total = len(cg_by_chapter("全部"))
        $ _cg_day1_with_role = len(cg_by_chapter("第一日", "kisarazu"))
        $ _cg_day1_total = len(cg_by_chapter("第一日"))
        assert eval _cg_all_with_role == _cg_all_total
        assert eval _cg_day1_with_role == _cg_day1_total

    testcase sfx_gallery_catalog_not_empty:
        description "音效分类必须真的入册（本文件 init offset=-1 曾导致整类为空）"
        $ _sfx_cat = music_by_category("音效")
        $ _sfx_ids = [t[0] for t in _sfx_cat]
        assert eval len(_sfx_cat) == len(SFX_GALLERY_NAMES)
        assert eval "musicbox_lullaby" in _sfx_ids
        assert eval "church_bell" in _sfx_ids

    testcase musicbox_alias_unlocks_gallery_entry:
        description "声音错位层 musicbox 走文件名反查，能解锁八音盒·摇篮"
        $ _mb_id = _SFX_FILE2ID.get("sfx_musicbox_lullaby.mp3")
        assert eval _mb_id == "musicbox_lullaby"
        assert eval _mb_id in MUSIC_CATALOG
        $ unlock_sfx_file("sfx_musicbox_lullaby.mp3")
        assert eval is_music_unlocked("musicbox_lullaby")

    testcase music_category_switch_clears_stale_selection:
        description "音乐鉴赏切分类时不保留旧分类的选中项"
        $ unlock_music("heartbeat")
        $ _m_sel = music_category_select("音效", "bgm_journey")
        $ _m_visible = [t[0] for t in music_by_category("音效") if is_music_unlocked(t[0])]
        assert eval _m_sel in _m_visible
        assert eval _m_sel != "bgm_journey"
        assert eval music_category_select("音效", "heartbeat") == "heartbeat"
        assert eval music_category_select("音效", "heartbeat", "heartbeat") == "heartbeat"

    testcase music_active_tab_keeps_category:
        description "点击音乐鉴赏的当前页签不应重置分类"
        run ShowMenu("music_gallery")
        pause until screen "music_gallery" timeout 8.0
        click "BGM"
        pause 0.3
        assert eval renpy.get_screen_variable("category", screen="music_gallery") == "BGM"
        click "音乐鉴赏"
        pause 0.3
        assert eval renpy.get_screen_variable("category", screen="music_gallery") == "BGM"
        click "× 关闭"
        pause until screen "main_menu" timeout 8.0

    testcase sfx_sound_name_aliases_unlock:
        description "听觉谜题三条 sound_name 反查也能解锁音效鉴赏条目"
        $ unlock_sfx_file("ambience_footsteps.wav")
        $ unlock_sfx_file("dialogue_door.wav")
        $ unlock_sfx_file("sfx_glass_break.wav")
        assert eval all(is_music_unlocked(x) for x in ("ambience_footsteps", "dialogue_door", "glass_break"))

    testcase cg_gold_cross_visible_after_wiring:
        description "金十字架已接线，应出现在第七日图鉴列表"
        $ _gc = [cid for cid, _n, _ch, _img in cg_by_chapter("第七日") if cid == "cg_gold_cross"]
        assert eval _gc == ["cg_gold_cross"]
        assert eval "cg_gold_cross" not in CG_GALLERY_HIDDEN

    testcase cg_gallery_hides_unhooked_entries:
        description "无剧本挂点的 CG 不出现在任何图鉴列表"
        $ _cg_hidden_leaks = [cid for cid, _n, _ch, _img in cg_by_chapter("全部") if cid in CG_GALLERY_HIDDEN]
        $ _cg_hidden_valid = [cid for cid in CG_GALLERY_HIDDEN if cid in CG_CATALOG]
        $ _cg_hidden_sel = cg_chapter_select("第三日", "cg_storage_cement_floor")
        assert eval _cg_hidden_leaks == []
        assert eval len(_cg_hidden_valid) == len(CG_GALLERY_HIDDEN)
        assert eval _cg_hidden_sel is None

    testcase cg_fullscreen_remembers_tab_and_role:
        description "全屏返回保留页签与角色筛选"
        $ cg_fullscreen_prepare("cg_test_fullscreen", "第一日", "kisarazu")
        assert eval cg_fullscreen_id == "cg_test_fullscreen"
        assert eval cg_fullscreen_back_chapter == "第一日"
        assert eval cg_fullscreen_back_role == "全部"
        $ cg_fullscreen_prepare("cg_test_fullscreen", "角色特写", "kisarazu")
        assert eval cg_fullscreen_back_chapter == "角色特写"
        assert eval cg_fullscreen_back_role == "kisarazu"
        $ cg_fullscreen_id = None
        $ cg_fullscreen_back_chapter = "全部"
        $ cg_fullscreen_back_role = "全部"

    testcase cg_fullscreen_returns_to_same_tab:
        description "全屏关闭后回到原页签与原选中 CG"
        $ _cg_fs_unlocked_before = dict(persistent.unlocked_cg or {})
        $ persistent.unlocked_cg = dict(_cg_fs_unlocked_before)
        $ persistent.unlocked_cg["cg_ito_unebi_14_argument"] = True
        run ShowMenu("cg_gallery", initial_chapter="第一日", initial_sel="cg_ito_unebi_14_argument")
        pause until screen "cg_gallery" timeout 8.0
        assert eval renpy.get_screen_variable("chapter", screen="cg_gallery") == "第一日"
        assert eval renpy.get_screen_variable("sel", screen="cg_gallery") == "cg_ito_unebi_14_argument"
        click pos (930, 566)
        pause until screen "cg_fullscreen" timeout 8.0
        keysym "K_ESCAPE"
        pause until screen "cg_gallery" timeout 8.0
        assert eval renpy.get_screen_variable("chapter", screen="cg_gallery") == "第一日"
        assert eval renpy.get_screen_variable("sel", screen="cg_gallery") == "cg_ito_unebi_14_argument"
        click "× 关闭"
        pause until screen "main_menu" timeout 8.0
        $ persistent.unlocked_cg = _cg_fs_unlocked_before

    testcase cg_tab_switch_clears_stale_selection:
        description "切页签只保留仍属于新章节的选中项"
        $ _cg_sel_same = cg_chapter_select("第一日", "cg_ito_unebi_14_argument")
        $ _cg_sel_stale = cg_chapter_select("第二日", "cg_ito_unebi_14_argument")
        $ _cg_sel_all = cg_chapter_select("全部", "cg_ito_unebi_14_argument")
        $ _cg_sel_none = cg_chapter_select("第一日", None)
        $ _cg_sel_role = cg_chapter_select("角色特写", "cg_ito_unebi_14_argument", "kisarazu")
        assert eval _cg_sel_same == "cg_ito_unebi_14_argument"
        assert eval _cg_sel_stale is None
        assert eval _cg_sel_all == "cg_ito_unebi_14_argument"
        assert eval _cg_sel_none is None
        assert eval _cg_sel_role is None

    testcase cg_tab_click_clears_stale_selection:
        description "点击新章节页签后旧选中项被清空"
        $ _cg_tab_unlocked_before = dict(persistent.unlocked_cg or {})
        $ persistent.unlocked_cg = dict(_cg_tab_unlocked_before)
        $ persistent.unlocked_cg["cg_ito_unebi_14_argument"] = True
        run ShowMenu("cg_gallery", initial_chapter="第一日", initial_sel="cg_ito_unebi_14_argument")
        pause until screen "cg_gallery" timeout 8.0
        assert eval renpy.get_screen_variable("sel", screen="cg_gallery") == "cg_ito_unebi_14_argument"
        click "第二日"
        pause 0.3
        assert eval renpy.get_screen_variable("chapter", screen="cg_gallery") == "第二日"
        assert eval renpy.get_screen_variable("sel", screen="cg_gallery") is None
        click "× 关闭"
        pause until screen "main_menu" timeout 8.0
        $ persistent.unlocked_cg = _cg_tab_unlocked_before

    testcase cg_active_tab_keeps_chapter:
        description "点击 CG 鉴赏的当前页签不应重置章节"
        run ShowMenu("cg_gallery")
        pause until screen "cg_gallery" timeout 8.0
        click "第二日"
        pause 0.3
        assert eval renpy.get_screen_variable("chapter", screen="cg_gallery") == "第二日"
        click "CG 鉴赏"
        pause 0.3
        assert eval renpy.get_screen_variable("chapter", screen="cg_gallery") == "第二日"
        click "× 关闭"
        pause until screen "main_menu" timeout 8.0

    testcase timeline_clue_ref_never_shown_as_id:
        description "时间线视图挂的线索显示标题，不显示内部编号"
        $ _tt = tl_clue_title("H17")
        $ _tu = tl_clue_title("U07")
        assert eval bool(_tt) and "H17" not in _tt
        assert eval "U07" not in _tu

    testcase clue_graph_labels_never_show_category_codes:
        description "线索图不把 H/R/U 代码或 cid 送上屏"
        $ _gl = clue_graph_label("H24")
        assert eval "H24" not in _gl
        assert eval "【H】" not in _gl and "【R】" not in _gl and "【U】" not in _gl

    testcase player_labels_never_fall_back_to_ids:
        description "缺名数据回退到自然称呼，不回退内部 id"
        $ _rct = retro_case_text("H00")
        $ _scn = scene_index_cast_names(["zzz"])[0]
        $ _rtn = rt_display_name("zzz")
        $ _cl = hs_case_label("ZZZ")
        $ _ev = _format_evidence(["H23"])
        assert eval "H00" not in _rct
        assert eval "zzz" not in _scn
        assert eval "zzz" not in _rtn
        assert eval "ZZZ" not in _cl
        assert eval "H23" not in _ev

    testcase verified_clears_excluded_flag:
        description "验证成立时应清掉旧的 excluded 标记"
        $ _ve_before = dict(store.hs_excluded or {})
        $ store.hs_excluded = dict(store.hs_excluded or {})
        $ store.hs_excluded["U1-A4"] = "excluded"
        $ hs_clear_excluded_on_verified("U1-A4")
        assert eval "U1-A4" not in store.hs_excluded
        $ store.hs_excluded = _ve_before

    testcase trace_verified_after_rejection_shows_as_standing:
        description "先驳回后验证成立的卡应归入站住了的，不得留在被驳倒区"
        $ _trace_before_ex = dict(store.hs_excluded or {})
        $ _trace_before_res = dict(store.hs_results or {})
        $ store.hs_excluded = dict(store.hs_excluded or {})
        $ store.hs_excluded["U1-A4"] = "excluded"
        $ store.hs_results = dict(store.hs_results or {})
        $ store.hs_results["U1-A4"] = "verified"
        $ _trace_groups = sg_trace_groups()
        $ _trace_ex = [sid for name, _sub, items in _trace_groups if name == "被你亲手驳倒的" for sid, _t, _n in items]
        $ _trace_ok = [sid for name, _sub, items in _trace_groups if name == "站住了的" for sid, _t, _n in items]
        assert eval "U1-A4" in _trace_ok
        assert eval "U1-A4" not in _trace_ex
        $ store.hs_excluded = _trace_before_ex
        $ store.hs_results = _trace_before_res

    testcase solution_proof_counts_scrubbed:
        description "证明文本不出现覆盖率/x比x等内部统计口径"
        $ _pc = solution_proof_player_text("A1: 覆盖率不足——仅覆盖 1 案")
        $ _pd = solution_proof_player_conclusion(SOLUTION_PROOFS["H13"])
        $ _ps = solution_proof_player_step("推翻条件：只处理 1/11 案")
        $ _pdate = solution_proof_player_step("推翻条件：2026-10-09 升级为文本裁定：书中明写")
        $ _pdev = solution_proof_player_text("支撑全在作者自述（已隔离附 B，不作判据）")
        assert eval "覆盖率" not in _pc and "1 案" not in _pc
        assert eval "覆盖率" not in _pd
        assert eval "归因" not in _pd and "裁定" not in _pd
        assert eval "1/11" not in _ps
        assert eval "2026-10-09" not in _pdate and "裁定" not in _pdate
        assert eval "判据" not in _pdev and "附 B" not in _pdev

    testcase hs_player_text_counts_scrubbed:
        description "卡库摘要清洗覆盖率/百分比/x比x与markdown"
        $ _hs = hs_player_text("**支点**：H01–H15 全部死者；覆盖率约 57%（§6.2 检验）")
        $ _hs2 = hs_player_text("只处理 1/11 案")
        assert eval "H01" not in _hs and "57%" not in _hs and "**" not in _hs
        assert eval "1/11" not in _hs2

    testcase film_shader_renders:
        description "胶片颗粒 shader 出图"
        # frame_cg_* 是 declare_cg_frame() 在 init 期就构造好的 Composite，
        # 里面已经套了 film_grain() ⇒ 真渲染它 == 真编译 yyza.film。
        $ renpy.show("t_film_cg", what="frame_cg_makkato_lecture")
        pause 0.6
        assert eval renpy.get_renderer_info().get("renderer") == "gl2"
        # ⛔ 这条**不截图**：颗粒靠 u_time 逐帧抖动 ⇒ 任意两帧 100% 像素都不同
        #    （实测 977,604 px 全差）。它要证的是「GLSL 编得过且出图不抛异常」，
        #    assert 到这一行就已经证明了——截图像素基线在这里是纯噪声。
        #    若哪天要验「颗粒真的存在」，正确做法是隔两帧各截一张比**差值幅度**，
        #    而不是比固定基线。
        assert eval renpy.get_renderer_info().get("renderer") == "gl2"
        $ renpy.hide("t_film_cg")

    # ⛔ 曾有一条 start_button_works（click "开始" → assert screen "say"），实测**永远 PENDING**：
    #    summary 记 1 not run、既不算过也不算失败、rc 照旧 0。原因是「点开始」之后正篇开头
    #    有 splash/转场/演出链，test DSL 在这段里推进不到稳定交互态。
    #    ⇒ 一条既不过也不失败的用例比没有更坏（它会让人以为跑过了）。已删除。
    #    要做「进正篇」的自动化，得先在引擎侧解决启动链的等待语义，不在本轮范围。

    testcase extra_bgm_wired_and_cataloged:
        description "三十三首原创 BGM 已接段落、入画廊且文件可加载"
        $ _extra_bgm_ids = ("bgm_yyza_title", "bgm_yyza_arrival", "bgm_yyza_crypt", "bgm_yyza_snow", "bgm_yyza_dusk", "bgm_yyza_salon", "bgm_yyza_questioning", "bgm_yyza_window", "bgm_yyza_dinner", "bgm_yyza_storage", "bgm_yyza_day7_return", "bgm_yyza_day7_night", "bgm_yyza_quiet_requiem", "bgm_yyza_nohu_mirror_river", "bgm_yyza_portraits", "bgm_yyza_nohu_ridge", "bgm_yyza_hidden_in_plain_sight", "bgm_yyza_nohu_slope_shrine", "bgm_yyza_corridor_warning", "bgm_yyza_nohu_heron_pond", "bgm_yyza_study", "bgm_yyza_yugao_wait", "bgm_yyza_nohu_crest", "bgm_yyza_lake_still", "bgm_yyza_nohu_heron_dawn", "bgm_yyza_portrait_memory", "bgm_yyza_nohu_underfloor", "bgm_yyza_arashiyama", "bgm_yyza_nohu_rain_gate", "bgm_yyza_church_steps", "bgm_yyza_nohu_palace_hall", "bgm_yyza_wrong_conclusion", "bgm_yyza_nohu_palace_dusk")
        assert eval all(_bid in MUSIC_CATALOG for _bid in _extra_bgm_ids)
        assert eval config.main_menu_music == "audio/bgm/bgm_yyza_title.ogg"
        assert eval MUSIC.get("ch1_arrive_mansion") == "bgm_yyza_arrival.ogg"
        assert eval MUSIC.get("search_ossuary_crypt") == "bgm_yyza_crypt.ogg"
        assert eval MUSIC.get("d5_corridor_after") == "bgm_yyza_dusk.ogg"
        assert eval MUSIC.get("ch2_d6_dawn_snow") == "bgm_yyza_snow.ogg"
        assert eval MUSIC.get("d1s04_salon") == "bgm_yyza_salon.ogg"
        assert eval MUSIC.get("d3_interview") == "bgm_yyza_questioning.ogg"
        assert eval MUSIC.get("d4_yugao_testimony") == "bgm_yyza_window.ogg"
        assert eval MUSIC.get("d2_dinner") == "bgm_yyza_dinner.ogg"
        assert eval MUSIC.get("d3_storage") == "bgm_yyza_storage.ogg"
        assert eval MUSIC.get("d4_legenova") == "bgm_yyza_study.ogg"
        assert eval MUSIC.get("d7_reunion") == "bgm_yyza_day7_return.ogg"
        assert eval MUSIC.get("d7_night") == "bgm_yyza_day7_night.ogg"
        assert eval MUSIC.get("ch10_l4_motive") == "bgm_yyza_quiet_requiem.ogg"
        assert eval MUSIC.get("nohu_ch26_river_rain") == "bgm_yyza_nohu_mirror_river.ogg"
        assert eval MUSIC.get("d2_portraits") == "bgm_yyza_portraits.ogg"
        assert eval MUSIC.get("nohu_ch0001_mountain_path") == "bgm_yyza_nohu_ridge.ogg"
        assert eval MUSIC.get("d4_lecture") == "bgm_yyza_hidden_in_plain_sight.ogg"
        assert eval MUSIC.get("nohu_ch02_palace_far") == "bgm_yyza_nohu_slope_shrine.ogg"
        assert eval MUSIC.get("d5_corridor_warning") == "bgm_yyza_corridor_warning.ogg"
        assert eval MUSIC_CATALOG["bgm_yyza_corridor_warning"][3] == "bgm_yyza_corridor_warning.ogg"
        assert eval renpy.loadable("audio/bgm/bgm_yyza_corridor_warning.ogg")
        assert eval MUSIC.get("nohu_ch02_heron_pond") == "bgm_yyza_nohu_heron_pond.ogg"
        assert eval MUSIC_CATALOG["bgm_yyza_nohu_heron_pond"][3] == "bgm_yyza_nohu_heron_pond.ogg"
        assert eval renpy.loadable("audio/bgm/bgm_yyza_nohu_heron_pond.ogg")
        assert eval MUSIC.get("d5_yugao_room") == "bgm_yyza_yugao_wait.ogg"
        assert eval MUSIC.get("nohu_ch26_gate_crest") == "bgm_yyza_nohu_crest.ogg"
        assert eval MUSIC.get("ch2_lake_scene") == "bgm_yyza_lake_still.ogg"
        assert eval MUSIC.get("nohu_ch08_heron_pond_dawn") == "bgm_yyza_nohu_heron_dawn.ogg"
        assert eval MUSIC.get("ch2_after_identity") == "bgm_yyza_portrait_memory.ogg"
        assert eval MUSIC.get("nohu_ch12_underfloor_stream") == "bgm_yyza_nohu_underfloor.ogg"
        assert eval MUSIC.get("d7_date") == "bgm_yyza_arashiyama.ogg"
        assert eval MUSIC.get("nohu_ch09_senbon_gate_rain") == MUSIC.get("nohu_ch09_senbon_courtyard_rain") == "bgm_yyza_nohu_rain_gate.ogg"
        assert eval MUSIC.get("nohu_ch09_rain_funeral") == "bgm_nohu_funeral_rain.ogg"
        assert eval MUSIC.get("ch3_church_arrive") == "bgm_yyza_church_steps.ogg"
        assert eval MUSIC.get("nohu_ch12_palace_naiden") == "bgm_yyza_nohu_palace_hall.ogg"
        assert eval MUSIC.get("e_makkato_outro") == "bgm_yyza_wrong_conclusion.ogg"
        assert eval MUSIC.get("nohu_ch26_palace_dusk") == "bgm_yyza_nohu_palace_dusk.ogg"
        assert eval all(renpy.loadable("audio/bgm/" + MUSIC_CATALOG[_bid][3]) for _bid in _extra_bgm_ids)
        $ play_bg("search_ossuary_crypt")
        pause 0.5
        assert eval renpy.music.get_playing("music").endswith("bgm_yyza_crypt.ogg")
        $ play_bg("d1s04_salon")
        pause 0.5
        assert eval renpy.music.get_playing("music").endswith("bgm_yyza_salon.ogg")
        $ play_bg("d3_storage")
        pause 0.5
        assert eval renpy.music.get_playing("music").endswith("bgm_yyza_storage.ogg")
        $ play_bg("d7_reunion")
        pause 0.5
        assert eval renpy.music.get_playing("music").endswith("bgm_yyza_day7_return.ogg")
        $ play_bg("d7_night")
        pause 0.5
        assert eval renpy.music.get_playing("music").endswith("bgm_yyza_day7_night.ogg")
        $ play_bg("ch10_l4_motive")
        pause 0.5
        assert eval renpy.music.get_playing("music").endswith("bgm_yyza_quiet_requiem.ogg")
        $ play_bg("ch1_arrive_mansion")
        pause 0.5
        assert eval renpy.music.get_playing("music").endswith("bgm_yyza_arrival.ogg")
        $ stop_bg()

    testcase scene_replay_knobs_follow_current_day:
        description "场景重看只列当前已达到日、地图可见地点与已出场角色，不提前露出后续天数或房间"
        $ _sr_day_before = store.ai_config.get("current_day", 1)
        $ store.ai_config["current_day"] = 1
        $ _sr_d1_days = scene_index_known_days()
        $ _sr_d1_places = scene_index_known_places()
        $ _sr_d1_casts = scene_index_known_casts()
        assert eval _sr_d1_days == [1]
        assert eval _sr_d1_places == ["hall"]
        assert eval _sr_d1_casts == ["kisarazu", "tsujimura"]
        assert eval scene_index_has_place("hall") is True
        assert eval scene_index_has_place("corridor") is False
        $ store.ai_config["current_day"] = 2
        assert eval scene_index_known_places() == ["hall", "portrait_hall"]
        assert eval "yugao" in scene_index_known_casts() and "makkato" not in scene_index_known_casts()
        $ store.ai_config["current_day"] = 3
        assert eval scene_index_has_place("corridor") is True
        $ store.ai_config["current_day"] = 6
        assert eval "hisae_room" in scene_index_known_places()
        $ store.ai_config["current_day"] = 7
        assert eval scene_index_known_days() == [1, 2, 3, 4, 5, 6, 7]
        assert eval "makkato" in scene_index_known_casts()
        $ store.ai_config["current_day"] = _sr_day_before

    testcase archive_search_history_records_current_day_and_layer:
        description "档案库检索历史写入当前日与当前层整数，不写入固定占位值或函数对象"
        $ _ash_day_before = store.ai_config.get("current_day", 1)
        $ _ash_layer_before = getattr(store, "layer", 0)
        $ _ash_hist_before = list(store.archive_search_history)
        $ store.ai_config["current_day"] = 4
        $ store.layer = 3
        $ archive_log_search("  QA255  ")
        assert eval archive_search_history[-1] == {"query": "QA255", "day": 4, "layer": 3}
        assert eval type(archive_search_history[-1]["day"]) is int
        assert eval type(archive_search_history[-1]["layer"]) is int
        $ store.ai_config["current_day"] = _ash_day_before
        $ store.layer = _ash_layer_before
        $ store.archive_search_history[:] = _ash_hist_before

    testcase archive_blank_search_keeps_prompt:
        description "档案库空检索不进入已检索空态，也不写入历史"
        $ _abs_hist_before = list(store.archive_search_history)
        $ _abs_input_before = getattr(store, "archive_search_input", "")
        $ _abs_searched_before = getattr(store, "archive_has_searched", False)
        $ _abs_results_before = list(getattr(store, "archive_search_results", []))
        $ store.archive_search_input = "   "
        $ store.archive_has_searched = True
        $ store.archive_search_results = [{"cid": "H01"}]
        $ archive_do_search()
        assert eval store.archive_has_searched is False
        assert eval store.archive_search_results == []
        assert eval len(store.archive_search_history) == len(_abs_hist_before)
        $ store.archive_search_input = _abs_input_before
        $ store.archive_has_searched = _abs_searched_before
        $ store.archive_search_results = _abs_results_before

    testcase journal_detail_spread_blocks_background_page_turn:
        description "跨页线索详情打开时，翻页/直达入口不改底页，ESC 先返回列表态"
        $ _jdb_collected_before = list(store.collected)
        $ _jdb_clue_order_before = list(store.clue_order)
        $ _jdb_h01_before = store.clue_meta.get("H01")
        $ _jdb_current_before = store.journal_current
        $ _jdb_sel_before = store.journal_sel_clue
        $ _jdb_closed_before = store.journal_closed
        $ _jdb_flip_before = store.journal_flipping
        $ _jdb_dir_before = store.journal_dir
        $ _jdb_deadline_before = store.journal_flip_deadline
        $ _jdb_day_filter_before = store.journal_day_filter
        $ store.clue_meta["H01"] = {"title": CLUES_H["H01"]["title"], "text": CLUES_H["H01"]["text"], "category": "H"}
        if eval "H01" not in store.collected:
            $ store.collected.append("H01")
        if eval "H01" not in store.clue_order:
            $ store.clue_order.append("H01")
        $ _jdb_pages = get_journal_pages()
        $ _jdb_idx = next(i for i, p in enumerate(_jdb_pages) if any(it.get("type") == "clues" and it.get("cat") == "H" for it in p.get("content", [])))
        $ store.journal_current = _jdb_idx
        $ store.journal_day_filter = -1
        $ store.journal_sel_clue = "H01"
        $ store.journal_closed = False
        $ store.journal_flipping = False
        $ store.journal_flip_deadline = 0.0
        assert eval _journal_spread_open() is True
        $ _jdb_before = store.journal_current
        $ _journal_start_flip(1)
        assert eval store.journal_current == _jdb_before
        assert eval store.journal_flipping is False
        $ _journal_jump_to(0)
        assert eval store.journal_current == _jdb_before
        $ _journal_jump_to_title("封面")
        assert eval store.journal_current == _jdb_before
        $ _journal_jump_to_note_clue("案件线索", "H01")
        assert eval store.journal_current == _jdb_before
        $ store.journal_sel_clue = None
        assert eval _journal_spread_open() is False
        $ store.collected[:] = _jdb_collected_before
        $ store.clue_order[:] = _jdb_clue_order_before
        if eval _jdb_h01_before is None:
            $ store.clue_meta.pop("H01", None)
        else:
            $ store.clue_meta["H01"] = _jdb_h01_before
        $ store.journal_current = _jdb_current_before
        $ store.journal_sel_clue = _jdb_sel_before
        $ store.journal_closed = _jdb_closed_before
        $ store.journal_flipping = _jdb_flip_before
        $ store.journal_dir = _jdb_dir_before
        $ store.journal_flip_deadline = _jdb_deadline_before
        $ store.journal_day_filter = _jdb_day_filter_before


    testcase journal_close_resets_detail_spread_state:
        description "QA263：合上手账（standalone 关闭 / 翻开封面）清掉线索详情选中态，call 模式退出动作同口径"
        $ _jrc_collected_before = list(store.collected)
        $ _jrc_clue_order_before = list(store.clue_order)
        $ _jrc_h01_before = store.clue_meta.get("H01")
        $ _jrc_current_before = store.journal_current
        $ _jrc_sel_before = store.journal_sel_clue
        $ _jrc_hint_before = store.journal_forced_hint
        $ _jrc_closed_before = store.journal_closed
        $ _jrc_flip_before = store.journal_flipping
        $ _jrc_dir_before = store.journal_dir
        $ _jrc_deadline_before = store.journal_flip_deadline
        $ _jrc_day_filter_before = store.journal_day_filter
        $ _jrc_ach_before = list(getattr(persistent, "unlocked_achievements", []))
        $ store.clue_meta["H01"] = {"title": CLUES_H["H01"]["title"], "text": CLUES_H["H01"]["text"], "category": "H"}
        if eval "H01" not in store.collected:
            $ store.collected.append("H01")
        if eval "H01" not in store.clue_order:
            $ store.clue_order.append("H01")
        $ _jrc_pages = get_journal_pages()
        $ _jrc_idx = next(i for i, p in enumerate(_jrc_pages) if any(it.get("type") == "clues" and it.get("cat") == "H" for it in p.get("content", [])))
        $ store.journal_current = _jrc_idx
        $ store.journal_day_filter = -1
        $ store.journal_closed = False
        $ store.journal_sel_clue = "H01"
        $ store.journal_forced_hint = "QA263"
        assert eval _journal_spread_open() is True
        $ _jrc_close_ret = _journal_force_close()
        assert eval _jrc_close_ret is None
        assert eval store.journal_sel_clue is None
        assert eval store.journal_forced_hint == ""
        assert eval _journal_spread_open() is False
        $ store.journal_sel_clue = "H01"
        $ store.journal_closed = True
        $ _journal_open()
        assert eval store.journal_closed is False
        assert eval store.journal_sel_clue is None
        assert eval _journal_spread_open() is False
        $ _jrc_file = renpy.open_file("systems/notebook_3d.rpy")
        $ _jrc_src = _jrc_file.read()
        $ _jrc_src = _jrc_src.decode("utf-8") if isinstance(_jrc_src, bytes) else _jrc_src
        assert eval _jrc_src.count('SetVariable("journal_sel_clue", None), SetVariable("journal_forced_hint", ""), Return()') >= 2
        $ store.collected[:] = _jrc_collected_before
        $ store.clue_order[:] = _jrc_clue_order_before
        if eval _jrc_h01_before is None:
            $ store.clue_meta.pop("H01", None)
        else:
            $ store.clue_meta["H01"] = _jrc_h01_before
        $ store.journal_current = _jrc_current_before
        $ store.journal_sel_clue = _jrc_sel_before
        $ store.journal_forced_hint = _jrc_hint_before
        $ store.journal_closed = _jrc_closed_before
        $ store.journal_flipping = _jrc_flip_before
        $ store.journal_dir = _jrc_dir_before
        $ store.journal_flip_deadline = _jrc_deadline_before
        $ store.journal_day_filter = _jrc_day_filter_before
        $ persistent.unlocked_achievements[:] = _jrc_ach_before

    testcase co_conspiracy_relay_tab_hides_matrix_controls:
        description "QA264：共犯潜力切到「死者接力」页签后不显示矩阵专属反查筛选与格子详情提示"
        run Start("yyza_test_co_conspiracy_relay_tab")
        pause until screen "co_conspiracy_player" timeout 8.0
        pause 0.3
        assert screen "co_conspiracy_player"
        click "死者接力"
        pause 0.3
        assert eval renpy.get_screen_variable("_tab", screen="co_conspiracy_player") == "relay_tab"
        $ _qa264_file = renpy.open_file("screens/co_conspiracy_player.rpy")
        $ _qa264_src = _qa264_file.read()
        $ _qa264_src = _qa264_src.decode("utf-8") if isinstance(_qa264_src, bytes) else _qa264_src
        assert eval _qa264_src.count('        if _tab == "co_tab":') == 2
        assert eval '        if _tab == "co_tab":\n            hbox:\n                xalign 0.5\n                spacing 4\n                text "反查角色：":' in _qa264_src
        assert eval '        if _tab == "co_tab":\n            # ── 选中格详情' in _qa264_src
        $ renpy.hide_screen("co_conspiracy_player")
        pause 0.2

    testcase unit_2d_locked_view_shows_unknown_cells:
        description "QA265：未揭示单元统一显示「?」且点击给遮挡反馈，不把未知格画成 —/❌，详情提示仅已揭示单元出现"
        run Start("yyza_test_unit_2d_locked_view")
        pause until screen "unit_2d_matrices_player" timeout 8.0
        pause 0.3
        assert screen "unit_2d_matrices_player"
        assert "?" timeout 5.0
        click "?"
        pause 0.2
        assert eval renpy.get_screen_variable("_feedback", screen="unit_2d_matrices_player") == "这一格还隔着一层雾"
        assert eval renpy.get_screen_variable("_sel", screen="unit_2d_matrices_player") is None
        assert eval len(renpy.get_screen_variable("_revealed", screen="unit_2d_matrices_player")) == 0
        $ _qa265_locked = unit2d_player_cell(1, 0, 3, set())
        assert eval _qa265_locked == (None, True)
        $ _qa265_visible_known = unit2d_player_cell(1, 0, 3, {1})
        assert eval _qa265_visible_known[1] is False and _qa265_visible_known[0] is not None
        $ _qa265_visible_empty = unit2d_player_cell(1, 0, 1, {1})
        assert eval _qa265_visible_empty == (None, False)
        $ _qa265_file = renpy.open_file("screens/unit_2d_matrices_player.rpy")
        $ _qa265_src = _qa265_file.read()
        $ _qa265_src = _qa265_src.decode("utf-8") if isinstance(_qa265_src, bytes) else _qa265_src
        assert eval _qa265_src.count('elif _locked_cell:') == 2
        assert eval _qa265_src.count('SetScreenVariable("_feedback", "这一格还隔着一层雾")') == 2
        assert eval 'elif _current_unit in _revealed:' in _qa265_src
        $ renpy.hide_screen("unit_2d_matrices_player")
        pause 0.2
        $ store.revealed_units = _u2dl_revealed
        if eval not _u2dl_had_cur:
            $ renpy.store.__dict__.pop("_u2d_current_unit", None)
        else:
            $ store._u2d_current_unit = _u2dl_cur

    testcase co_conspiracy_locked_cells_mask_feedback_and_clear_selection:
        description "QA266：共犯潜力未揭示格统一显示「?」，点击不泄露真实标签并清空旧选中"
        run Start("yyza_test_co_conspiracy_locked_view")
        pause until screen "co_conspiracy_player" timeout 8.0
        pause 0.3
        assert screen "co_conspiracy_player"
        assert "?" timeout 5.0
        click "共谋"
        pause 0.2
        assert eval renpy.get_screen_variable("_sel_key", screen="co_conspiracy_player") is not None
        click "?"
        pause 0.2
        assert eval renpy.get_screen_variable("_sel", screen="co_conspiracy_player") is None
        assert eval renpy.get_screen_variable("_sel_key", screen="co_conspiracy_player") is None
        assert eval renpy.get_screen_variable("_feedback", screen="co_conspiracy_player") == "这两个人之间，眼下还看不清。"
        $ _qa266_locked = co_conspiracy_guess_feedback(1, 1, layer=1)
        $ _qa266_locked_edge = co_conspiracy_guess_feedback(1, 3, layer=1)
        $ _qa266_unknown = co_conspiracy_guess_feedback(1, 2, layer=1)
        $ _qa266_open = co_conspiracy_guess_feedback(2, 2, layer=1)
        assert eval _qa266_locked["kind"] == "unknown" and "香月" not in _qa266_locked["text"]
        assert eval _qa266_locked_edge["kind"] == "unknown" and "麦卡托" not in _qa266_locked_edge["text"]
        assert eval _qa266_unknown["text"] == _qa266_locked["text"]
        assert eval _qa266_open["ok"] is True and "木更津" in _qa266_open["text"]
        $ _qa266_file = renpy.open_file("screens/co_conspiracy_player.rpy")
        $ _qa266_src = _qa266_file.read()
        $ _qa266_src = _qa266_src.decode("utf-8") if isinstance(_qa266_src, bytes) else _qa266_src
        assert eval "_known = " not in _qa266_src
        assert eval '_typ = COCONSPIRACY_TYPE_LABEL.get(_e.get("type", "?"), "?") if _e else "?"' in _qa266_src
        $ renpy.hide_screen("co_conspiracy_player")
        pause 0.2
        $ store.layer = _qa266_layer
        $ store.saved_story_day = _qa266_day

    testcase attribution_locked_cells_mask_feedback_and_clear_selection:
        description "QA267：嫁祸关系图未揭示格统一显示「?」，点击不泄露关系存在性并清空旧选中"
        run Start("yyza_test_attribution_locked_view")
        pause until screen "attribution_matrix_player" timeout 8.0
        pause 0.3
        assert screen "attribution_matrix_player"
        assert "?" timeout 5.0
        click "共"
        pause 0.2
        assert eval renpy.get_screen_variable("_sel_key", screen="attribution_matrix_player") == (1, 3)
        click "?"
        pause 0.2
        assert eval renpy.get_screen_variable("_sel", screen="attribution_matrix_player") is None
        assert eval renpy.get_screen_variable("_sel_key", screen="attribution_matrix_player") is None
        assert eval renpy.get_screen_variable("_feedback", screen="attribution_matrix_player") == "这个方向，眼下还看不清。"
        $ _qa267_unknown = attribution_guess_feedback(1, 2)
        $ _qa267_locked = attribution_guess_feedback(4, 1)
        $ _qa267_locked_typed = attribution_guess_feedback(4, 1, guessed_type="替")
        $ _qa267_open = attribution_guess_feedback(1, 3, guessed_type="共")
        $ _qa267_wrong_type = attribution_guess_feedback(1, 3, guessed_type="替")
        assert eval _qa267_unknown["kind"] == "unknown" and _qa267_locked["kind"] == "unknown"
        assert eval _qa267_unknown["text"] == _qa267_locked["text"] == "这个方向，眼下还看不清。"
        assert eval "存在" not in _qa267_locked["text"] and "不成立" not in _qa267_unknown["text"]
        assert eval _qa267_locked_typed["kind"] == "unknown"
        assert eval _qa267_open["ok"] is True and "香月→麦卡托" in _qa267_open["text"]
        assert eval _qa267_wrong_type["kind"] == "type"
        $ _qa267_file = renpy.open_file("screens/attribution_matrix_player.rpy")
        $ _qa267_src = _qa267_file.read()
        $ _qa267_src = _qa267_src.decode("utf-8") if isinstance(_qa267_src, bytes) else _qa267_src
        assert eval "_known = " not in _qa267_src
        assert eval 'if _known or _unlocked:' not in _qa267_src
        assert eval '_typ = _e.get("type", "?") if _e else "?"' in _qa267_src
        $ renpy.hide_screen("attribution_matrix_player")
        pause 0.2
        $ persistent.attribution_dlc_edges = _qa267_edges_before

    testcase unused_screen_defaults_removed:
        description "QA268：清理 CG 鉴赏与共犯穷举中未被消费的屏幕默认变量"
        $ _qa268_gal_file = renpy.open_file("systems/gallery.rpy")
        $ _qa268_gal = _qa268_gal_file.read()
        $ _qa268_gal = _qa268_gal.decode("utf-8") if isinstance(_qa268_gal, bytes) else _qa268_gal
        assert eval "sel_idx" not in _qa268_gal
        assert eval "default sel = initial_sel" in _qa268_gal
        $ _qa268_uc_file = renpy.open_file("screens/unit_combinations_player.rpy")
        $ _qa268_uc = _qa268_uc_file.read()
        $ _qa268_uc = _qa268_uc.decode("utf-8") if isinstance(_qa268_uc, bytes) else _qa268_uc
        assert eval "_feedback" not in _qa268_uc
        assert eval _qa268_uc.count('SetScreenVariable("_sel", None)') == 3

    testcase archive_library_hides_search_count:
        description "档案库玩家面不再显示检索次数，内部检索历史仍保留供 L6 收据使用"
        $ _alc_hist_before = list(store.archive_search_history)
        $ _alc_file = renpy.open_file("systems/archive_library.rpy")
        $ _alc_src = _alc_file.read()
        $ _alc_src = _alc_src.decode("utf-8") if isinstance(_alc_src, bytes) else _alc_src
        assert eval "已翻检" not in _alc_src
        $ archive_log_search("QA258")
        assert eval archive_search_history[-1]["query"] == "QA258"
        assert eval archive_get_search_count() == len(_alc_hist_before) + 1
        $ store.archive_search_history[:] = _alc_hist_before

    testcase journal_clue_list_has_no_dead_status_filter:
        description "QA259：手帐线索页撤掉无条目可筛的「未收集/已收集」状态筛选条"
        $ _jql_file = renpy.open_file("systems/notebook_3d.rpy")
        $ _jql_src = _jql_file.read()
        $ _jql_src = _jql_src.decode("utf-8") if isinstance(_jql_src, bytes) else _jql_src
        assert eval "journal_status_filter" not in _jql_src
        assert eval "未收集" not in _jql_src
        $ _jql_screen_file = renpy.open_file("screens.rpy")
        $ _jql_screen_src = _jql_screen_file.read()
        $ _jql_screen_src = _jql_screen_src.decode("utf-8") if isinstance(_jql_screen_src, bytes) else _jql_screen_src
        assert eval "journal_status_filter" not in _jql_screen_src
        $ _jql_rows = _journal_filter_clue_rows([{"cid": "H01", "hidden": False}, {"cid": "HX", "hidden": True}], {"filter_days": True}, -1)
        assert eval len(_jql_rows) == 2


    testcase unit_combinations_tab_switch_clears_selection:
        description "QA260：共犯穷举切页签清空旧组合选中，避免详情越界崩溃"
        run Start("yyza_test_unit_combinations_switch")
        pause until screen "unit_combinations_player" timeout 8.0
        click "香月 × 日纱"
        pause 0.3
        assert eval renpy.get_screen_variable("_sel", screen="unit_combinations_player") == (0, 7)
        click "三人组"
        pause 0.3
        assert screen "unit_combinations_player"
        assert eval renpy.get_screen_variable("_sel", screen="unit_combinations_player") is None
        click "夕颜 × 日纱 × 宫古"
        pause 0.3
        assert eval renpy.get_screen_variable("_sel", screen="unit_combinations_player") == (5, 7, 11)
        click "四人组"
        pause 0.3
        assert screen "unit_combinations_player"
        assert eval renpy.get_screen_variable("_sel", screen="unit_combinations_player") is None
        click "关闭"
        pause until eval renpy.get_screen("unit_combinations_player") is None timeout 5.0

    testcase sibling_matrix_switches_clear_stale_selection:
        description "QA260：可行性矩阵切单元、共犯潜力切页签同样清空旧选中与反馈"
        $ _qa260_mat_file = renpy.open_file("screens/unit_2d_matrices_player.rpy")
        $ _qa260_mat = _qa260_mat_file.read()
        $ _qa260_mat = _qa260_mat.decode("utf-8") if isinstance(_qa260_mat, bytes) else _qa260_mat
        $ _qa260_co_file = renpy.open_file("screens/co_conspiracy_player.rpy")
        $ _qa260_co = _qa260_co_file.read()
        $ _qa260_co = _qa260_co.decode("utf-8") if isinstance(_qa260_co, bytes) else _qa260_co
        assert eval 'SetScreenVariable("_current_unit", _u), SetScreenVariable("_sel", None), SetScreenVariable("_feedback", "")' in _qa260_mat
        assert eval 'if _sel and _current_unit in _revealed:' in _qa260_mat
        assert eval _qa260_co.count('SetScreenVariable("_sel", None), SetScreenVariable("_sel_key", None), SetScreenVariable("_feedback", "")') == 2

    testcase reasoning_chain_toggle_clears_stale_result:
        description "QA261：推理链改选/取消线索后清掉上次判定反馈，避免旧结果残留"
        $ _qa261_before = (store.rc_viewing, list(store.rc_sel), store.rc_result)
        $ rc_open("RC_L4_001")
        $ _qa261_req = list(REASONING_CHAINS["RC_L4_001"]["required_clues"])
        $ rc_toggle(_qa261_req[0])
        $ rc_toggle(_qa261_req[1])
        $ rc_submit()
        assert eval store.rc_result is not None
        $ rc_toggle(_qa261_req[0])
        assert eval store.rc_result is None
        $ rc_toggle(_qa261_req[0])
        assert eval store.rc_result is None
        $ store.rc_viewing, store.rc_sel, store.rc_result = _qa261_before

    testcase memory_recon_success_switches_to_done_view:
        description "QA262：记忆重构提交成功后同屏立即切到已完成态，不残留排序界面"
        run Start("yyza_test_mr_done_refresh")
        pause until screen "memory_recon_panel" timeout 8.0
        pause 0.3
        assert eval renpy.get_screen("memory_recon_panel").scope.get("done") is False
        click "提交次序"
        pause until eval store.mr_result is not None timeout 5.0
        pause 0.2
        $ _qa262_mr_done_after = renpy.get_screen("memory_recon_panel").scope.get("done")
        $ _qa262_mr_success = bool(store.mr_result and store.mr_result.get("success"))
        $ store.collected = _qa262_mr_collected
        $ store.completed_memory_scenarios = _qa262_mr_completed
        $ store.mr_attempts = _qa262_mr_attempts
        $ persistent.total_memory_scenarios_completed = _qa262_mr_persist_done
        $ MEMORY_SCENARIOS["MR_L1_001"].clear()
        $ MEMORY_SCENARIOS["MR_L1_001"].update(renpy.store._qa262_mr_cfg_saved)
        $ store.mr_viewing, store.mr_seq, store.mr_result = _qa262_mr_side
        $ store.layer = _qa262_mr_layer
        $ renpy.hide_screen("memory_recon_panel")
        pause 0.2
        assert eval _qa262_mr_success is True
        assert eval _qa262_mr_done_after is True

    testcase retrial_success_switches_to_done_view:
        description "QA262：重审提交成功后同屏立即切到重结视图，不残留排序与提交界面"
        run Start("yyza_test_retrial_done_refresh")
        pause until screen "retrial_panel" timeout 8.0
        pause 0.3
        assert eval renpy.get_screen("retrial_panel").scope.get("done") is False
        click "提交重审"
        pause until eval store.rt_result is not None timeout 5.0
        pause 0.2
        $ _qa262_rt_done_after = renpy.get_screen("retrial_panel").scope.get("done")
        $ _qa262_rt_success = bool(store.rt_result and store.rt_result.get("success"))
        $ store.collected = _qa262_rt_collected
        $ store.completed_retrials = _qa262_rt_completed
        $ store.rt_attempts = _qa262_rt_attempts
        $ persistent.total_retrials_completed = _qa262_rt_persist_done
        $ store.week_count = _qa262_rt_week
        $ RETRIAL_UNITS["RT_d3_sequence"].clear()
        $ RETRIAL_UNITS["RT_d3_sequence"].update(renpy.store._qa262_rt_cfg_saved)
        $ store.rt_viewing, store.rt_seq, store.rt_overturn_pick, store.rt_result = _qa262_rt_side
        $ renpy.hide_screen("retrial_panel")
        pause 0.2
        assert eval _qa262_rt_success is True
        assert eval _qa262_rt_done_after is True

    testcase quant_panel_lists_only_available_constraints:
        description "QA269：定量反证只列出有当前线索支撑的条目，无相关物证时不显示入口与旧条目"
        $ _qa269_collected = list(store.collected)
        $ _qa269_order = list(store.clue_order)
        $ _qa269_side = (store.qr_sel, store.qr_input, store.qr_reply)
        $ store.collected = []
        $ store.clue_order = []
        assert eval quant_available_cids() == []
        assert eval quant_has_available() is False
        $ store.collected = ["H34"]
        $ store.clue_order = ["H34"]
        assert eval quant_available_cids() == ["QC_ITTO_CUT_DELAY"]
        assert eval quant_has_available() is True
        run Start("yyza_test_quant_panel_view")
        pause until screen "quant_panel" timeout 8.0
        pause 0.3
        assert screen "quant_panel"
        click "伊都双脚被切下的时点"
        pause 0.2
        assert eval store.qr_sel == "QC_ITTO_CUT_DELAY"
        $ _qa269_panel_file = renpy.open_file("screens/quant_panel.rpy")
        $ _qa269_panel_src = _qa269_panel_file.read()
        $ _qa269_panel_src = _qa269_panel_src.decode("utf-8") if isinstance(_qa269_panel_src, bytes) else _qa269_panel_src
        assert eval "for _cid in quant_available_cids():" in _qa269_panel_src
        assert eval "for _cid in quant_sorted_cids():" not in _qa269_panel_src
        $ _qa269_hyp_file = renpy.open_file("screens/hypothesis_ui.rpy")
        $ _qa269_hyp_src = _qa269_hyp_file.read()
        $ _qa269_hyp_src = _qa269_hyp_src.decode("utf-8") if isinstance(_qa269_hyp_src, bytes) else _qa269_hyp_src
        assert eval "quant_has_available()" in _qa269_hyp_src
        assert eval "quant_has_any()" not in _qa269_hyp_src
        $ renpy.hide_screen("quant_panel")
        pause 0.2
        $ store.collected[:] = _qa269_collected
        $ store.clue_order[:] = _qa269_order
        $ store.qr_sel, store.qr_input, store.qr_reply = _qa269_side

    testcase quant_panel_empty_state_closes_cleanly:
        description "QA269：没有可作答的量时定量反证面板可正常打开并关闭，不残留旧选中"
        run Start("yyza_test_quant_panel_empty_view")
        pause until screen "quant_panel" timeout 8.0
        pause 0.3
        assert screen "quant_panel"
        click "关闭"
        pause until eval renpy.get_screen("quant_panel") is None timeout 5.0
        assert eval store.qr_sel == ""

    testcase testimony_locked_objection_is_inert:
        description "QA270/QA283：证据不足时法庭证言屏的「异议！」按钮应真正禁用（sensitive=False），不提前关闭也不落入追问分支"
        $ store._qa270_result = None
        run Start("yyza_test_testimony_locked_view")
        pause until screen "testimony_church" timeout 8.0
        pause 0.3
        assert screen "testimony_church"
        assert eval renpy.get_screen("testimony_church").widgets["tst_objection_btn"].is_sensitive() is False
        assert eval store._qa270_result is None
        click "追问"
        pause until eval store._qa270_result is not None timeout 5.0
        assert eval store._qa270_result == ("press",)
        $ _qa270_src = renpy.open_file("screens/courtroom_testimony.rpy").read()
        $ _qa270_src = _qa270_src.decode("utf-8") if isinstance(_qa270_src, bytes) else _qa270_src
        assert eval 'Return(("noop",))' not in _qa270_src
        assert eval "sensitive allow_objection" in _qa270_src
        assert eval "action NullAction()" not in _qa270_src
        assert eval 'Return(("objection",))' in _qa270_src

    testcase testimony_unlocked_objection_clickable:
        description "QA283：允许异议时法庭证言屏的「异议！」按钮仍可点击并返回 objection"
        $ store._qa283_result = None
        run Start("yyza_test_testimony_unlocked_view")
        pause until screen "testimony_church" timeout 8.0
        pause 0.3
        assert screen "testimony_church"
        assert eval renpy.get_screen("testimony_church").widgets["tst_objection_btn"].is_sensitive() is True
        click "异议！"
        pause until eval store._qa283_result is not None timeout 5.0
        assert eval store._qa283_result == ("objection",)

    testcase link_editor_clear_persists_and_duplicate_feedback:
        description "QA271/QA277：手帐关联编辑器清空须二次确认并同步写入 persistent，重复关联不再谎报已创建"
        $ _qa271_links = [dict(_x) for _x in store.player_links]
        $ _qa271_saved = list(persistent.saved_player_links or [])
        $ _qa271_order = list(store.clue_order)
        $ _qa271_collected = list(store.collected)
        run Start("yyza_test_link_editor_view")
        pause until screen "notebook_link_editor" timeout 8.0
        pause 0.3
        assert screen "notebook_link_editor"
        assert eval len(store.player_links) == 1 and len(persistent.saved_player_links) == 1
        assert eval player_link_add_feedback("H34", "H34", "support") == "没能建立关联"
        assert eval player_link_add_feedback("H34", "H35", "support") == "这两条线索已经连过了"
        click "清空"
        pause 0.3
        assert eval len(store.player_links) == 1 and len(persistent.saved_player_links) == 1
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_confirm_clear") is True
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_msg_is_ok") is False
        click "确认清空？"
        pause 0.3
        assert eval store.player_links == []
        assert eval persistent.saved_player_links == []
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_confirm_clear") is False
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_msg") == "已清空关联"
        assert eval player_link_add_feedback("H34", "H35", "support") == "关联已创建"
        $ _restore_player_links()
        assert eval store.player_links == []
        $ _qa271_src = renpy.open_file("screens/notebook_link_editor.rpy").read()
        $ _qa271_src = _qa271_src.decode("utf-8") if isinstance(_qa271_src, bytes) else _qa271_src
        assert eval "Function(clear_player_links)" in _qa271_src
        assert eval "player_link_add_feedback(_sel_a, _sel_b, _sel_type)" in _qa271_src
        assert eval "nl_clear_label(_confirm_clear)" in _qa271_src
        assert eval "sensitive bool(player_links)" in _qa271_src
        assert eval 'setattr(store, "player_links", [])' not in _qa271_src
        $ renpy.hide_screen("notebook_link_editor")
        pause 0.2
        $ store.player_links[:] = _qa271_links
        $ persistent.saved_player_links = _qa271_saved
        $ store.clue_order[:] = _qa271_order
        $ store.collected[:] = _qa271_collected

    testcase link_editor_row_delete_requires_second_click:
        description "QA277：手帐关联编辑器点击已有行先待确认，第二次点击才删除；错误与待确认提示不再用成功绿"
        $ _qa277_links = [dict(_x) for _x in store.player_links]
        $ _qa277_saved = list(persistent.saved_player_links or [])
        $ _qa277_order = list(store.clue_order)
        $ _qa277_collected = list(store.collected)
        run Start("yyza_test_link_editor_view")
        pause until screen "notebook_link_editor" timeout 8.0
        pause 0.3
        assert screen "notebook_link_editor"
        assert eval len(store.player_links) == 1 and len(persistent.saved_player_links) == 1
        click "地毯上的血"
        pause 0.3
        assert eval len(store.player_links) == 1 and len(persistent.saved_player_links) == 1
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_confirm_del") == "H34|H35"
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_msg") == "再点一次这条关联即可删除"
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_msg_is_ok") is False
        click "再点确认删除"
        pause 0.3
        assert eval store.player_links == []
        assert eval persistent.saved_player_links == []
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_confirm_del") == ""
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_msg") == "已删除关联"
        assert eval renpy.get_screen("notebook_link_editor").scope.get("_msg_is_ok") is True
        $ _qa277_src = renpy.open_file("screens/notebook_link_editor.rpy").read()
        $ _qa277_src = _qa277_src.decode("utf-8") if isinstance(_qa277_src, bytes) else _qa277_src
        assert eval "再点确认删除" in _qa277_src
        assert eval "nl_msg_color(_msg_is_ok)" in _qa277_src
        $ renpy.hide_screen("notebook_link_editor")
        pause 0.2
        $ store.player_links[:] = _qa277_links
        $ persistent.saved_player_links = _qa277_saved
        $ store.clue_order[:] = _qa277_order
        $ store.collected[:] = _qa277_collected

    testcase quant_solved_state_locks_resubmission:
        description "QA274：已算对的定量条目收起输入与提交，重复提交不改回执也不追加尝试记录"
        $ _qa274_collected = list(store.collected)
        $ _qa274_order = list(store.clue_order)
        $ _qa274_side = (store.qr_sel, store.qr_input, store.qr_reply)
        $ _qa274_solved = dict(store.qr_solved)
        $ _qa274_log = list(getattr(store, "qr_attempts_log", None) or [])
        run Start("yyza_test_quant_panel_view")
        pause until screen "quant_panel" timeout 8.0
        pause 0.3
        assert screen "quant_panel"
        $ store.qr_solved.clear()
        $ store.qr_attempts_log = []
        click "伊都双脚被切下的时点"
        pause 0.2
        assert eval store.qr_sel == "QC_ITTO_CUT_DELAY"
        assert eval renpy.get_screen("quant_panel").scope.get("_qp_solved") is False
        $ store.qr_input = "20"
        click "提交"
        pause until eval store.qr_reply == "consistent" timeout 5.0
        pause 0.3
        assert eval quant_solved("QC_ITTO_CUT_DELAY") is True
        assert eval renpy.get_screen("quant_panel").scope.get("_qp_solved") is True
        assert eval len(store.qr_attempts_log) == 1
        $ _qa274_reply = store.qr_reply
        $ store.qr_input = "90"
        $ qr_submit()
        assert eval store.qr_reply == _qa274_reply
        assert eval len(store.qr_attempts_log) == 1
        assert eval quant_solved("QC_ITTO_CUT_DELAY") is True
        $ _qa274_src = renpy.open_file("screens/quant_panel.rpy").read()
        $ _qa274_src = _qa274_src.decode("utf-8") if isinstance(_qa274_src, bytes) else _qa274_src
        assert eval "if not _qp_solved:" in _qa274_src
        assert eval "action Function(qr_submit)" in _qa274_src
        $ renpy.hide_screen("quant_panel")
        pause 0.2
        $ store.collected[:] = _qa274_collected
        $ store.clue_order[:] = _qa274_order
        $ store.qr_sel, store.qr_input, store.qr_reply = _qa274_side
        $ store.qr_solved.clear()
        $ store.qr_solved.update(_qa274_solved)
        $ store.qr_attempts_log = _qa274_log

    testcase unit_2d_tabs_list_only_revealed_units:
        description "QA275：共犯可行性矩阵的单元选择器只列已揭示单元，未揭示单元不露名、不占位"
        run Start("yyza_test_unit_2d_day1_view")
        pause until screen "unit_2d_matrices_player" timeout 8.0
        pause 0.3
        assert screen "unit_2d_matrices_player"
        $ _qa275_tabs = list(renpy.get_screen_variable("_tab_units", screen="unit_2d_matrices_player") or [])
        assert eval _qa275_tabs == [1]
        assert eval renpy.get_screen_variable("_current_unit", screen="unit_2d_matrices_player") == 1
        assert "伊都·有马" timeout 3.0
        assert not "畝傍"
        assert not "多侍摩开棺"
        $ _qa275_tab_helper = unit2d_player_tab_units([1, 2, 99])
        assert eval _qa275_tab_helper == [1, 2]
        $ _qa275_pick_hidden = unit2d_player_default_unit(4, {1, 2})
        assert eval _qa275_pick_hidden == 1
        $ _qa275_pick_ok = unit2d_player_default_unit(2, {1, 2})
        assert eval _qa275_pick_ok == 2
        $ _qa275_pick_empty = unit2d_player_default_unit(1, set())
        assert eval _qa275_pick_empty == 1
        $ _qa275_file = renpy.open_file("screens/unit_2d_matrices_player.rpy")
        $ _qa275_src = _qa275_file.read()
        $ _qa275_src = _qa275_src.decode("utf-8") if isinstance(_qa275_src, bytes) else _qa275_src
        assert eval "for _u in [1, 2, 3, 4, 5, 6, 7]:" not in _qa275_src
        assert eval "for _u in _tab_units:" in _qa275_src
        assert eval "if _tab_units:" in _qa275_src
        assert eval "def unit2d_player_default_unit(" in _qa275_src
        assert eval "def unit2d_player_tab_units(" in _qa275_src
        $ renpy.hide_screen("unit_2d_matrices_player")
        pause 0.2
        $ store.revealed_units = _u2dd1_revealed
        if eval not _u2dd1_had_cur:
            $ renpy.store.__dict__.pop("_u2d_current_unit", None)
        else:
            $ store._u2d_current_unit = _u2dd1_cur

    testcase unit_2d_tabs_fallback_and_switch_revealed:
        description "QA275：store 残留选中项指向未揭示组时回落到首个已揭示组；点已揭示页签可正常切换"
        run Start("yyza_test_unit_2d_day3_view")
        pause until screen "unit_2d_matrices_player" timeout 8.0
        pause 0.3
        assert screen "unit_2d_matrices_player"
        $ _qa275_tabs2 = list(renpy.get_screen_variable("_tab_units", screen="unit_2d_matrices_player") or [])
        assert eval _qa275_tabs2 == [1, 2]
        assert eval renpy.get_screen_variable("_current_unit", screen="unit_2d_matrices_player") == 1
        assert "畝傍" timeout 3.0
        assert not "多侍摩开棺"
        click "畝傍"
        pause 0.3
        assert eval renpy.get_screen_variable("_current_unit", screen="unit_2d_matrices_player") == 2
        assert eval renpy.get_screen_variable("_sel", screen="unit_2d_matrices_player") is None
        assert eval renpy.get_screen_variable("_feedback", screen="unit_2d_matrices_player") == ""
        $ renpy.hide_screen("unit_2d_matrices_player")
        pause 0.2
        $ store.revealed_units = _u2dd3_revealed
        if eval not _u2dd3_had_cur:
            $ renpy.store.__dict__.pop("_u2d_current_unit", None)
        else:
            $ store._u2d_current_unit = _u2dd3_cur

    testcase matrix_cast_gate_hides_unmet_characters:
        description "QA276：矩阵家族角色名按剧情揭示门控；日纱位统一显为日纱；欣子随 L4 末卡/尾声揭示"
        $ _qa276_day_before = store.saved_story_day
        $ _qa276_collected_before = list(store.collected)
        $ _qa276_order_before = list(store.clue_order)
        $ _qa276_meta_before = store.clue_meta.get("U95")
        $ store.collected[:] = [c for c in _qa276_collected_before if c != "U95"]
        $ store.clue_order[:] = [c for c in _qa276_order_before if c != "U95"]
        $ store.saved_story_day = 1
        assert eval matrix_cast_is_revealed(5, day=1) is False
        assert eval matrix_cast_is_revealed(5, day=2) is True
        assert eval matrix_cast_is_revealed(9, day=2) is False
        assert eval matrix_cast_is_revealed(9, day=3) is True
        assert eval matrix_cast_is_revealed(12, day=2) is False
        assert eval matrix_cast_is_revealed(12, day=3) is True
        assert eval matrix_cast_is_revealed(10, day=7) is False
        assert eval matrix_cast_name(8) == "日纱"
        assert eval matrix_cast_player_label("香月×日纱位（平等共谋）") == "香月×日纱（平等共谋）"
        assert eval co_conspiracy_player_label("香月×日纱位（平等共谋）") == "香月×日纱（平等共谋）"
        assert eval matrix_cast_revealed_ids(co_conspiracy_ids(), day=1) == [1, 2, 3, 4, 6, 7, 8, 11]
        assert eval matrix_cast_revealed_ids(co_conspiracy_ids(), day=3) == [1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12]
        assert eval 10 not in presence_absent(1) and 5 not in presence_absent(1) and 9 not in presence_absent(1)
        assert eval 12 not in presence_actionable(1, "ok_warn")
        $ _qa276_coc = co_conspiracy_kg_context("香月和麦卡托能共犯吗", current_layer=1)
        $ _qa276_u2d = unit2d_kg_context("共犯", revealed_units=[1])
        $ _qa276_pres = presence_kg_context("谁在场", current_day=1)
        assert eval "香月 × 麦卡托" in _qa276_coc
        assert eval "欣子" not in _qa276_coc and "御诸" not in _qa276_coc and "日纱位" not in _qa276_coc
        assert eval "欣子" not in _qa276_u2d and "椎月" not in _qa276_u2d and "宫古" not in _qa276_u2d
        assert eval "御诸" not in _qa276_u2d and "日纱位" not in _qa276_u2d
        assert eval "欣子" not in _qa276_pres and "椎月" not in _qa276_pres and "宫古" not in _qa276_pres
        assert eval "御诸" not in _qa276_pres and "日纱位" not in _qa276_pres
        $ add_clue("U95", silent=True)
        assert eval matrix_cast_is_revealed(10, day=1) is True
        assert eval matrix_cast_revealed_ids(co_conspiracy_ids(), day=3) == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
        $ store.collected[:] = _qa276_collected_before
        $ store.clue_order[:] = _qa276_order_before
        if eval _qa276_meta_before is None:
            $ store.clue_meta.pop("U95", None)
        else:
            $ store.clue_meta["U95"] = _qa276_meta_before
        $ store.saved_story_day = _qa276_day_before

    testcase matrix_cast_day1_unit_2d_hides_unmet_names:
        description "QA276：首日共犯可行性矩阵只列已知人物，不出现御诸/椎月/欣子/宫古/日纱位"
        run Start("yyza_test_matrix_cast_day1_view")
        pause until screen "unit_2d_matrices_player" timeout 8.0
        pause 0.3
        assert screen "unit_2d_matrices_player"
        assert "日纱" timeout 3.0
        assert not "日纱位"
        assert not "御诸"
        assert not "椎月"
        assert not "欣子"
        assert not "宫古"
        $ _qa276_u2d_ids = list(renpy.get_screen_variable("_ids", screen="unit_2d_matrices_player") or [])
        assert eval _qa276_u2d_ids == [0, 1, 2, 3, 5, 6, 7, 10]
        $ renpy.hide_screen("unit_2d_matrices_player")
        pause 0.2
        $ store.revealed_units = _qa276_u2d_revealed
        $ store.saved_story_day = _qa276_u2d_day
        if eval not _qa276_u2d_had_cur:
            $ renpy.store.__dict__.pop("_u2d_current_unit", None)
        else:
            $ store._u2d_current_unit = _qa276_u2d_cur

    testcase matrix_cast_day1_co_conspiracy_hides_unmet_names:
        description "QA276：首日共犯潜力只列已知人物，不出现御诸/椎月/欣子/宫古/日纱位"
        run Start("yyza_test_co_conspiracy_cast_view")
        pause until screen "co_conspiracy_player" timeout 8.0
        pause 0.3
        assert screen "co_conspiracy_player"
        assert "日纱" timeout 3.0
        assert not "日纱位"
        assert not "御诸"
        assert not "椎月"
        assert not "欣子"
        assert not "宫古"
        $ _qa276_coc_ids = list(renpy.get_screen_variable("_ids", screen="co_conspiracy_player") or [])
        assert eval _qa276_coc_ids == [1, 2, 3, 4, 6, 7, 8, 11]
        $ renpy.hide_screen("co_conspiracy_player")
        pause 0.2
        $ store.layer = _qa276_coc_layer
        $ store.saved_story_day = _qa276_coc_day

    testcase matrix_cast_day1_attribution_uses_only_edge_cast:
        description "QA276：首日嫁祸关系图只列已解锁关系边两端人物，不显示未登场人物与未登记占位"
        run Start("yyza_test_attribution_cast_view")
        pause until screen "attribution_matrix_player" timeout 8.0
        pause 0.3
        assert screen "attribution_matrix_player"
        assert "香月" timeout 3.0
        assert "麦卡托" timeout 3.0
        assert not "椎月"
        assert not "未登记"
        assert not "日纱位"
        $ _qa276_attr_ids = list(renpy.get_screen_variable("_ids", screen="attribution_matrix_player") or [])
        assert eval _qa276_attr_ids == [1, 3]
        $ renpy.hide_screen("attribution_matrix_player")
        pause 0.2
        $ persistent.attribution_dlc_edges = _qa276_attr_edges
        $ store.saved_story_day = _qa276_attr_day


    testcase qa278_player_facing_hiasa_slot_normalized:
        description "QA278：共犯穷举与解答/证明显示层不再出现研发称位「日纱位」，统一显示为「日纱」"
        assert eval COMBO_NAMES.get(7) == "日纱"
        assert eval "日纱位" not in "".join(str(_v) for _v in COMBO_NAMES.values())
        assert eval "日纱位" not in hs_player_text("第一发现人（日纱位）的证言")
        assert eval "日纱" in hs_player_text("第一发现人（日纱位）的证言")
        assert eval "日纱位" not in hs_player_title('两人联手："日纱位 ＋ 某人"')
        assert eval "日纱位" not in solution_proof_player_text("日纱位＝绢代执行全部七案")
        assert eval "日纱位" not in solution_proof_player_step("日纱位＋X 共犯")
        python:
            _qa278_hits = []
            for _cid, _card in SOLUTION_CARDS.items():
                for _fld in ("title", "summary"):
                    _raw = str(_card.get(_fld, "") or "")
                    _out = hs_player_title(_raw) if _fld == "title" else hs_player_text(_raw)
                    if "日纱位" in _out:
                        _qa278_hits.append((_cid, _fld))
                for _i, _rb in enumerate(_card.get("rebuttals", []) or []):
                    if "日纱位" in hs_player_text(str(_rb)):
                        _qa278_hits.append((_cid, "rebuttal%d" % _i))
            for _pfid, _pf in SOLUTION_PROOFS.items():
                _outs = [solution_proof_player_conclusion(_pf),
                         solution_proof_player_text(_pf.get("conclusion", ""))]
                for _v in (_pf.get("symbols", {}) or {}).values():
                    _outs.append(solution_proof_player_text(_v))
                for _a in (_pf.get("axioms", []) or []):
                    _outs.append(solution_proof_player_text(_a))
                for _d in (_pf.get("derivation", []) or []):
                    _outs.append(solution_proof_player_text(_d))
                for _s in (_pf.get("steps", []) or []):
                    _outs.append(solution_proof_player_step(_s))
                if any("日纱位" in _o for _o in _outs):
                    _qa278_hits.append((_pfid, "proof"))
            for _it in B_FAMILY_ITEMS:
                if "日纱位" in hs_player_title(_it.get("name", "")):
                    _qa278_hits.append((_it.get("id"), "b_name"))
        assert eval len(_qa278_hits) == 0


    testcase reasoning_chain_submit_requires_two_clues:
        description "QA279：推理链未选满两条线索时「开始推理」与空选「清空」禁用，不产生失败回执"
        $ _qa279_src_file = renpy.open_file("screens/reasoning_chain_ui.rpy")
        $ _qa279_src = _qa279_src_file.read()
        $ _qa279_src = _qa279_src.decode("utf-8") if isinstance(_qa279_src, bytes) else _qa279_src
        assert eval "sensitive _submit_ok" in _qa279_src
        assert eval "sensitive bool(_sel)" in _qa279_src
        $ _qa279_before = (store.rc_viewing, list(store.rc_sel), store.rc_result)
        run Start("yyza_test_reasoning_chain_view")
        pause until screen "reasoning_chain_panel" timeout 8.0
        pause 0.3
        assert eval renpy.get_screen("reasoning_chain_panel").scope.get("_submit_ok") is False
        $ _qa279_req = list(REASONING_CHAINS["RC_L4_001"]["required_clues"])
        $ store.rc_sel = [_qa279_req[0]]
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("reasoning_chain_panel").scope.get("_submit_ok") is False
        $ store.rc_sel = list(_qa279_req[:2])
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("reasoning_chain_panel").scope.get("_submit_ok") is True
        $ renpy.hide_screen("reasoning_chain_panel")
        pause 0.2
        $ store.rc_viewing, store.rc_sel, store.rc_result = _qa279_before



    testcase memory_recon_submit_requires_all_fragments:
        description "QA280：记忆重构未排齐全部碎片时「提交次序」与空序「清空」禁用，灰底按钮不产生无效判定回执"
        $ _qa280_src_file = renpy.open_file("screens/memory_reconstruction_ui.rpy")
        $ _qa280_src = _qa280_src_file.read()
        $ _qa280_src = _qa280_src.decode("utf-8") if isinstance(_qa280_src, bytes) else _qa280_src
        assert eval "sensitive _full" in _qa280_src
        assert eval "sensitive bool(_seq) or (_res is not None)" in _qa280_src
        $ _qa280_before = (store.mr_viewing, list(store.mr_seq), store.mr_result,
            set(store.completed_memory_scenarios), dict(store.mr_attempts),
            getattr(persistent, "total_memory_scenarios_completed", 0))
        $ store.completed_memory_scenarios = set(store.completed_memory_scenarios) - {"MR_L1_001"}
        run Start("yyza_test_memory_recon_partial_view")
        pause until screen "memory_recon_panel" timeout 8.0
        pause 0.3
        assert eval renpy.get_screen("memory_recon_panel").scope.get("_full") is False
        $ _qa280_lines = list(mr_all_lines())
        $ store.mr_seq = [_qa280_lines[0]]
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("memory_recon_panel").scope.get("_full") is False
        $ store.mr_seq = list(_qa280_lines)
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("memory_recon_panel").scope.get("_full") is True
        $ renpy.hide_screen("memory_recon_panel")
        pause 0.2
        $ (store.mr_viewing, store.mr_seq, store.mr_result,
           store.completed_memory_scenarios, store.mr_attempts,
           persistent.total_memory_scenarios_completed) = _qa280_before



    testcase retrial_submit_requires_full_sequence_and_pick:
        description "QA281：重审未排齐碎片或未指认击穿点时「提交重审」与空态「清空」禁用，不再用 NullAction 兜底"
        $ _qa281_src_file = renpy.open_file("screens/retrial_ui.rpy")
        $ _qa281_src = _qa281_src_file.read()
        $ _qa281_src = _qa281_src.decode("utf-8") if isinstance(_qa281_src, bytes) else _qa281_src
        assert eval "sensitive _can_submit" in _qa281_src
        assert eval "sensitive bool(_seq) or (_pick is not None) or (_res is not None)" in _qa281_src
        assert eval "action Function(rt_submit_ui)" in _qa281_src
        $ _qa281_before = (store.rt_viewing, list(store.rt_seq), store.rt_overturn_pick,
            store.rt_result, set(store.completed_retrials), dict(store.rt_attempts),
            getattr(persistent, "total_retrials_completed", 0))
        $ store.completed_retrials = set(store.completed_retrials) - {"RT_d3_sequence"}
        run Start("yyza_test_retrial_partial_view")
        pause until screen "retrial_panel" timeout 8.0
        pause 0.3
        assert eval renpy.get_screen("retrial_panel").scope.get("_can_submit") is False
        $ _qa281_lines = list(rt_all_lines())
        $ store.rt_seq = list(_qa281_lines)
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("retrial_panel").scope.get("_full") is True
        assert eval renpy.get_screen("retrial_panel").scope.get("_can_submit") is False
        $ store.rt_overturn_pick = rt_overturn_options("RT_d3_sequence")[0][0]
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("retrial_panel").scope.get("_can_submit") is True
        $ store.rt_seq = []
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("retrial_panel").scope.get("_can_submit") is False
        $ renpy.hide_screen("retrial_panel")
        pause 0.2
        $ (store.rt_viewing, store.rt_seq, store.rt_overturn_pick, store.rt_result,
           store.completed_retrials, store.rt_attempts,
           persistent.total_retrials_completed) = _qa281_before



    testcase dead_controls_sensitive_in_sort_and_retrial_list:
        description "QA282：重审列表已完成条目不可再悬停点击；记忆重构／重审排序的首尾箭头禁用空操作"
        $ _qa282_rtc_file = renpy.open_file("screens/retrial_consume.rpy")
        $ _qa282_rtc = _qa282_rtc_file.read()
        $ _qa282_rtc = _qa282_rtc.decode("utf-8") if isinstance(_qa282_rtc, bytes) else _qa282_rtc
        $ _qa282_mr_file = renpy.open_file("screens/memory_reconstruction_ui.rpy")
        $ _qa282_mr = _qa282_mr_file.read()
        $ _qa282_mr = _qa282_mr.decode("utf-8") if isinstance(_qa282_mr, bytes) else _qa282_mr
        $ _qa282_rt_file = renpy.open_file("screens/retrial_ui.rpy")
        $ _qa282_rt = _qa282_rt_file.read()
        $ _qa282_rt = _qa282_rt.decode("utf-8") if isinstance(_qa282_rt, bytes) else _qa282_rt
        assert eval "sensitive not _done" in _qa282_rtc
        assert eval 'action [Function(rt_open_panel, _uid), Show("retrial_panel")]' in _qa282_rtc
        assert eval "NullAction() if _done" not in _qa282_rtc
        assert eval "sensitive mr_can_move(_i, -1)" in _qa282_mr
        assert eval "sensitive mr_can_move(_i, 1)" in _qa282_mr
        assert eval "sensitive rt_can_move(_i, -1)" in _qa282_rt
        assert eval "sensitive rt_can_move(_i, 1)" in _qa282_rt
        $ _qa282_mr_before = list(store.mr_seq or [])
        $ _qa282_rt_before = list(store.rt_seq or [])
        $ store.mr_seq = ["__qa282_a__", "__qa282_b__"]
        assert eval mr_can_move(0, -1) is False
        assert eval mr_can_move(0, 1) is True
        assert eval mr_can_move(1, -1) is True
        assert eval mr_can_move(1, 1) is False
        $ store.mr_seq = ["__qa282_a__"]
        assert eval mr_can_move(0, -1) is False
        assert eval mr_can_move(0, 1) is False
        $ store.rt_seq = ["__qa282_a__", "__qa282_b__"]
        assert eval rt_can_move(0, -1) is False
        assert eval rt_can_move(0, 1) is True
        assert eval rt_can_move(1, -1) is True
        assert eval rt_can_move(1, 1) is False
        $ store.rt_seq = ["__qa282_a__"]
        assert eval rt_can_move(0, -1) is False
        assert eval rt_can_move(0, 1) is False
        $ store.mr_seq = _qa282_mr_before
        $ store.rt_seq = _qa282_rt_before


    testcase logic_lesson_quiz_options_disable_after_answer:
        description "QA284：逻辑课堂练习揭晓答案后选项按钮应禁用（sensitive=False），答错重试时仍可再选"
        $ _qa284_ll_viewing = store.ll_viewing
        $ _qa284_ll_show = store.ll_show_answer
        $ _qa284_ll_result = store.ll_result
        run Start("yyza_test_logic_lesson_view")
        pause until screen "logic_lesson_panel" timeout 8.0
        pause 0.3
        assert screen "logic_lesson_panel"
        $ _qa284_ll_src = renpy.open_file("screens/logic_lesson_ui.rpy").read()
        $ _qa284_ll_src = _qa284_ll_src.decode("utf-8") if isinstance(_qa284_ll_src, bytes) else _qa284_ll_src
        assert eval _qa284_ll_src.count("sensitive not store.ll_show_answer") == 2
        assert eval renpy.get_screen("logic_lesson_panel").widgets["ll_quiz_opt_1"].is_sensitive() is True
        click "1　学过高中逻辑"
        pause 0.3
        assert eval store.ll_result == "retry" and store.ll_show_answer is False
        assert eval renpy.get_screen("logic_lesson_panel").widgets["ll_quiz_opt_1"].is_sensitive() is True
        click "2　没学过逻辑学，从零开始"
        pause 0.3
        assert eval store.ll_show_answer is True and store.ll_result == "ok"
        assert eval renpy.get_screen("logic_lesson_panel").widgets["ll_quiz_opt_1"].is_sensitive() is False
        assert eval renpy.get_screen("logic_lesson_panel").widgets["ll_quiz_opt_2"].is_sensitive() is False
        assert eval renpy.get_screen("logic_lesson_panel").widgets["ll_quiz_opt_3"].is_sensitive() is False
        assert eval renpy.get_screen("logic_lesson_panel").widgets["ll_quiz_opt_4"].is_sensitive() is False
        $ store.ll_viewing = _qa284_ll_viewing
        $ store.ll_show_answer = _qa284_ll_show
        $ store.ll_result = _qa284_ll_result


    testcase hypothesis_combo_clear_disabled_when_empty:
        description "QA285：组合推理未选任何卡时「清空」按钮应禁用（sensitive=False），选了卡后仍可用"
        $ _qa285_mode = store.hs_combo_mode
        $ _qa285_sel = list(store.hs_combo_sel)
        $ _qa285_res = store.hs_combo_result
        run Start("yyza_test_hypothesis_combo_view")
        pause until screen "hypothesis_panel" timeout 8.0
        pause 0.3
        assert screen "hypothesis_panel"
        $ _qa285_src = renpy.open_file("screens/hypothesis_ui.rpy").read()
        $ _qa285_src = _qa285_src.decode("utf-8") if isinstance(_qa285_src, bytes) else _qa285_src
        assert eval _qa285_src.count("sensitive bool(_combo_sel)") == 1
        assert eval renpy.get_screen("hypothesis_panel").widgets["hs_combo_clear_btn"].is_sensitive() is False
        $ _qa285_vis = [_s for _s, _c in store.SOLUTION_CARDS.items() if hs_visible(_s)]
        $ _qa285_sid = _qa285_vis[0] if _qa285_vis else ""
        $ store.hs_combo_sel = [_qa285_sid]
        $ renpy.restart_interaction()
        pause 0.3
        assert eval renpy.get_screen("hypothesis_panel").widgets["hs_combo_clear_btn"].is_sensitive() is True
        $ store.hs_combo_mode = _qa285_mode
        $ store.hs_combo_sel = _qa285_sel
        $ store.hs_combo_result = _qa285_res


    testcase matrix_filter_clear_disabled_when_no_filter:
        description "QA286：嫁祸关系图反查对象为空时「清除」按钮应禁用（sensitive=False），选中后可点并清除"
        run Start("yyza_test_matrix_filter_view")
        pause until screen "attribution_matrix_player" timeout 8.0
        pause 0.3
        assert screen "attribution_matrix_player"
        $ _qa286_attr_src = renpy.open_file("screens/attribution_matrix_player.rpy").read()
        $ _qa286_attr_src = _qa286_attr_src.decode("utf-8") if isinstance(_qa286_attr_src, bytes) else _qa286_attr_src
        assert eval 'sensitive _target_filter is not None' in _qa286_attr_src
        assert eval renpy.get_screen("attribution_matrix_player").widgets["attr_filter_clear_btn"].is_sensitive() is False
        $ renpy.set_screen_variable("_target_filter", 1, screen="attribution_matrix_player")
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("attribution_matrix_player").widgets["attr_filter_clear_btn"].is_sensitive() is True
        click "清除"
        pause 0.2
        assert eval renpy.get_screen_variable("_target_filter", screen="attribution_matrix_player") is None
        assert eval renpy.get_screen("attribution_matrix_player").widgets["attr_filter_clear_btn"].is_sensitive() is False

    testcase coconspiracy_filter_clear_disabled_when_no_filter:
        description "QA286：共犯潜力反查角色为空时「清除」按钮应禁用（sensitive=False），选中后可点并清除"
        run Start("yyza_test_coc_filter_view")
        pause until screen "co_conspiracy_player" timeout 8.0
        pause 0.3
        assert screen "co_conspiracy_player"
        $ _qa286_coc_src = renpy.open_file("screens/co_conspiracy_player.rpy").read()
        $ _qa286_coc_src = _qa286_coc_src.decode("utf-8") if isinstance(_qa286_coc_src, bytes) else _qa286_coc_src
        assert eval 'sensitive _subject_filter is not None' in _qa286_coc_src
        assert eval renpy.get_screen("co_conspiracy_player").widgets["coc_filter_clear_btn"].is_sensitive() is False
        $ renpy.set_screen_variable("_subject_filter", 1, screen="co_conspiracy_player")
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("co_conspiracy_player").widgets["coc_filter_clear_btn"].is_sensitive() is True
        click "清除"
        pause 0.2
        assert eval renpy.get_screen_variable("_subject_filter", screen="co_conspiracy_player") is None
        assert eval renpy.get_screen("co_conspiracy_player").widgets["coc_filter_clear_btn"].is_sensitive() is False


    testcase clue_combination_clear_disabled_when_empty:
        description "QA287：线索组合台未选线索且无结果时「清空」按钮应禁用（sensitive=False），选中后可点并清空"
        run Start("yyza_test_clue_combination_view")
        pause until screen "clue_combination_screen" timeout 8.0
        pause 0.3
        assert screen "clue_combination_screen"
        $ _qa287_cc_src = renpy.open_file("systems/clue_combination.rpy").read()
        $ _qa287_cc_src = _qa287_cc_src.decode("utf-8") if isinstance(_qa287_cc_src, bytes) else _qa287_cc_src
        assert eval "sensitive bool(combo_selected_a or combo_selected_b or combo_result_title)" in _qa287_cc_src
        assert eval renpy.get_screen("clue_combination_screen").widgets["cc_clear_btn"].is_sensitive() is False
        $ _qa287_cc_ids = list(clues_by_cat("H"))
        $ store.combo_selected_a = (_qa287_cc_ids[0] if _qa287_cc_ids else "H01")
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("clue_combination_screen").widgets["cc_clear_btn"].is_sensitive() is True
        click "清空"
        pause 0.2
        assert eval store.combo_selected_a is None and store.combo_selected_b is None and store.combo_result_title == ""
        assert eval renpy.get_screen("clue_combination_screen").widgets["cc_clear_btn"].is_sensitive() is False
        $ renpy.hide_screen("clue_combination_screen")
        pause 0.2
        $ store.combo_selected_a = _qa287_cc_a
        $ store.combo_selected_b = _qa287_cc_b
        $ store.combo_result_title = _qa287_cc_r

    testcase chessboard_clear_disabled_when_empty:
        description "QA287：棋盘推理未摆线索且未选格时「清空重填」按钮应禁用（sensitive=False），选中格后可点并清空"
        run Start("yyza_test_chessboard_view")
        pause until screen "chessboard_screen" timeout 8.0
        pause 0.3
        assert screen "chessboard_screen"
        $ _qa287_cb_src = renpy.open_file("systems/chessboard_reasoning.rpy").read()
        $ _qa287_cb_src = _qa287_cb_src.decode("utf-8") if isinstance(_qa287_cb_src, bytes) else _qa287_cb_src
        assert eval "sensitive bool(current_board_selections) or (board_target is not None)" in _qa287_cb_src
        assert eval renpy.get_screen("chessboard_screen").widgets["cb_clear_btn"].is_sensitive() is False
        $ renpy.set_screen_variable("board_target", "concealment", screen="chessboard_screen")
        $ renpy.restart_interaction()
        pause 0.2
        assert eval renpy.get_screen("chessboard_screen").widgets["cb_clear_btn"].is_sensitive() is True
        click "清空重填"
        pause 0.2
        assert eval renpy.get_screen_variable("board_target", screen="chessboard_screen") is None
        assert eval not store.current_board_selections
        assert eval renpy.get_screen("chessboard_screen").widgets["cb_clear_btn"].is_sensitive() is False
        $ renpy.hide_screen("chessboard_screen")
        pause 0.2
        $ store.current_board_level = _qa287_cb_level
        $ store.current_board_slots = _qa287_cb_slots
        $ store.current_board_selections = _qa287_cb_sel


testsuite yyza_evidence_present:
    testcase d7_kisarazu_after_investigation:
        run Start("ch2_makkato_dead")
        advance until screen "rewind_screen" timeout 18.0
        $ set_story_day(7)
        $ add_clue("R05", silent=True)
        assert eval has("H50") and not has("H13")
        click "离开"
        advance until screen "investigation" timeout 18.0
        assert eval has("H13") and has("H50")
        click "（离开）"
        advance until "（把物证给木更津看。）" timeout 10.0
        click "（把物证给木更津看。）"
        advance until screen "evidence_present_screen" timeout 10.0
        click "木更津悠也"
        click "请君入瓮"
        pause until eval evidence_reaction_pending timeout 10.0
        click "继续"
        assert eval ("person", "kisarazu", "R05") in evidence_present_used_log
        click "木更津悠也"
        click "麦卡托的大礼帽"
        pause until eval evidence_reaction_pending timeout 10.0
        click "继续"
        assert eval ("person", "kisarazu", "H13") in evidence_present_used_log
        click "木更津悠也"
        click "无尾晚礼服"
        pause until eval evidence_reaction_pending timeout 10.0
        click "继续"
        assert eval ("person", "kisarazu", "H50") in evidence_present_used_log
        assert eval not persons_with_evidence_to_offer("d7", ["kisarazu"])
        click "（收起来）"
        advance until "木更津沉静地答道。随后，他默默地迈开了步子。" timeout 10.0


label yyza_test_nohu_explore_after_ch02:
    $ nohu_enter()
    $ nohu_chapter_close("ch02")
    $ nohu_time = "昼"
    jump nohu_loop

label yyza_test_nohu_explore_ruin_morning:
    $ nohu_enter()
    $ nohu_chapter = len(NOHU_CHAPTERS)
    $ nohu_day = 14
    $ nohu_sync_act()
    $ nohu_cur_place = "ruin"
    jump nohu_loop

label yyza_test_nohu_explore_without_event:
    $ nohu_enter()
    $ nohu_chapter_close("ch03")
    jump nohu_loop

testsuite yyza_nohu_hotspot_timing:
    testcase hotspot_starts_ready_story_chapter:
        run Start("yyza_test_nohu_explore_after_ch02")
        pause until screen "nohu_map_screen" timeout 8.0
        click "（在这里看看。）"
        pause until screen "nohu_scene_screen" timeout 8.0
        click pos (653, 481)
        advance until "橘花像平常一样迎接早晨的到来。" timeout 6.0
        assert eval nohu_time == "黄昏" and nohu_pending_chapter is None and not _nohu_cam_pushed

    testcase closeup_finishes_then_dispatches_event:
        run Start("yyza_test_nohu_explore_ruin_morning")
        pause until screen "nohu_map_screen" timeout 8.0
        click "（在这里看看。）"
        pause until screen "nohu_scene_screen" timeout 8.0
        click pos (576, 369)
        pause until screen "nohu_closeup_overlay" timeout 8.0
        assert eval nohu_pending == "ruin_found" and nohu_time == "昼"
        click pos (960, 540)
        advance until "（沿着河走到头，有一间单独的屋子。）" timeout 6.0
        assert eval nohu_time == "昼" and "ruin_found" in nohu_seen_events and not _nohu_cam_pushed
        advance until screen "nohu_map_screen" timeout 8.0
        assert eval nohu_time == "昼"

    testcase stays_in_site_without_story_event:
        run Start("yyza_test_nohu_explore_without_event")
        pause until screen "nohu_map_screen" timeout 8.0
        click "（在这里看看。）"
        pause until screen "nohu_scene_screen" timeout 8.0
        click pos (653, 481)
        advance until "（稻草屋顶挨着稻草屋顶。田里的水亮得刺眼。）" timeout 6.0
        advance until screen "nohu_scene_screen" timeout 6.0
        assert eval nohu_time == "昼" and not nohu_pending and not nohu_pending_chapter and _nohu_cam_pushed

    testcase first_wait_starts_ready_story_chapter:
        run Start("yyza_test_nohu_explore_after_ch02")
        pause until screen "nohu_map_screen" timeout 8.0
        click "（在这里等一会儿。）"
        advance until "橘花像平常一样迎接早晨的到来。" timeout 6.0
        assert eval nohu_time == "黄昏" and nohu_pending_chapter is None


testsuite yyza_knowledge_context:
    testcase conspiracy_enumeration_stays_hidden_until_week_two:
        $ _old_week_ever = getattr(persistent, "week_ever_reached", 1)
        $ persistent.week_ever_reached = 1
        $ _first_week = combo_kg_context("共犯")
        $ _ai_first_week = ai_gate_inject("kisarazu", "几人")
        $ persistent.week_ever_reached = 2
        $ _second_week = combo_kg_context("共犯")
        $ _ai_second_week = ai_gate_inject("kisarazu", "几人")
        $ persistent.week_ever_reached = _old_week_ever
        assert eval _first_week == ""
        assert eval "旧手记·共犯" not in _ai_first_week
        assert eval "二人组" in _second_week
        assert eval "45" not in _second_week
        assert eval "旧手记·共犯" in _ai_second_week
        assert eval "45" not in _ai_second_week

    testcase conspiracy_context_stays_qualitative:
        $ _old_week_ever = getattr(persistent, "week_ever_reached", 1)
        $ persistent.week_ever_reached = 2
        $ _context = combo_kg_context("共犯")
        $ persistent.week_ever_reached = _old_week_ever
        assert eval "二人组" in _context
        assert eval "三人组" in _context
        assert eval "四人组" in _context
        assert eval "全对上" in _context
        assert eval "45" not in _context
        assert eval "120" not in _context
        assert eval "210" not in _context

    testcase conspiracy_context_has_no_internal_ids:
        $ _coc = co_conspiracy_kg_context("香月和麦卡托能共犯吗", current_layer=5)
        assert eval "香月 × 麦卡托" in _coc
        assert eval "互为不在场证明" in _coc
        assert eval "L5" not in _coc
        assert eval "P1" not in _coc
        assert eval "R08" not in _coc

    testcase coverage_context_respects_topic_and_truth_unlock:
        $ _old_max_layer = getattr(persistent, "max_layer_ever", 0) or 0
        $ persistent.max_layer_ever = 4
        $ _locked = coverage_kg_context("覆盖率", "L4")
        $ _ai_locked = ai_gate_inject("kisarazu", "覆盖率")
        $ persistent.max_layer_ever = 5
        $ _off_topic = coverage_kg_context("今天天气如何", "L5")
        $ _unlocked = coverage_kg_context("覆盖率", "L5")
        $ _ai_off_topic = ai_gate_inject("kisarazu", "今天天气如何")
        $ _ai_unlocked = ai_gate_inject("kisarazu", "覆盖率")
        $ persistent.max_layer_ever = _old_max_layer
        assert eval _locked == ""
        assert eval _off_topic == ""
        assert eval "没有全能解" in _unlocked
        assert eval "你此刻的读法" in _unlocked
        assert eval "L5" not in _unlocked
        assert eval "P4" not in _unlocked
        assert eval "64%" not in _unlocked
        assert eval "旧手记·读法" not in _ai_locked
        assert eval "旧手记·读法" not in _ai_off_topic
        assert eval "旧手记·读法" in _ai_unlocked
        assert eval "L5" not in _ai_unlocked
        assert eval "U-7" not in _ai_unlocked
        assert eval "64%" not in _ai_unlocked


    testcase w_series_context_has_no_internal_ids:
        $ _old_layer = getattr(store, "layer", 1)
        $ _old_marks = getattr(store, "timeline_marks", {})
        $ _old_falsified = getattr(store, "w_series_falsified_rings", [])
        $ store.layer = 5
        $ store.timeline_marks = {1: {0: True}, 3: {0: True}, 4: {0: True}}
        $ store.w_series_falsified_rings = []
        $ _w = w_series_kg_context("连环清算")
        $ store.layer = _old_layer
        $ store.timeline_marks = _old_marks
        $ store.w_series_falsified_rings = _old_falsified
        assert eval "U-1" not in _w
        assert eval "U-7" not in _w
        assert eval "可证伪" not in _w
        assert eval "旧手记的边角" in _w

    testcase player_text_strips_internal_case_ids:
        $ _pt1 = hs_player_text("白粉是 U-2 特有的道具（H27）")
        $ _pt2 = hs_player_title("（U-1 信封）白色粉末")
        $ _pt3 = hs_player_text("结论：多侍摩的头被跨单元复用（U-2 柜子→U-3 头顶）")
        assert eval "U-2" not in _pt1
        assert eval "H27" not in _pt1
        assert eval "U-1" not in _pt2
        assert eval "U-2" not in _pt3
        assert eval "U-3" not in _pt3

    testcase relay_display_names_stay_plain:
        $ _dr_names = " ".join(list(DEAD_RELAY_LATER_NAMES.values()) + list(DEAD_RELAY_EARLIER_NAMES.values()))
        assert eval "U-" not in _dr_names
        assert eval "＝" not in _dr_names

    testcase dead_relay_later_dead_only_after_known:
        description "QA272：死者接力只显示前案已揭示且后案死者已揭晓的行；首日不泄露畝傍/静马/最后一人"
        $ _dr_old_marks = getattr(store, "timeline_marks", {})
        $ _dr_old_collected = list(store.collected)
        $ store.timeline_marks = {1: {0: True}}
        $ _dr_day1_none = dead_relay_player_cells({1}, set())
        $ _dr_day1_early = dead_relay_player_cells({1}, {"H01", "H02"})
        $ _dr_day1_h08 = dead_relay_player_cells({1}, {"H08"})
        $ _dr_day3_h08 = dead_relay_player_cells({1, 3}, {"H08"})
        $ _dr_day3_h09 = dead_relay_player_cells({1, 3}, {"H08", "H09"})
        $ _dr_day4_h10 = dead_relay_player_cells({1, 3, 4}, {"H08", "H09", "H10"})
        $ _dr_day7 = dead_relay_player_cells({1, 3, 4, 5, 6}, {"H08", "H09", "H10", "H15"})
        $ store.collected = []
        $ _dr_kg_day1 = dead_relay_kg_context("死者接力", {1})
        $ store.collected = ["H08"]
        $ _dr_kg_day1_h08 = dead_relay_kg_context("死者接力", {1})
        $ store.timeline_marks = _dr_old_marks
        $ store.collected = _dr_old_collected
        assert eval _dr_day1_none == []
        assert eval _dr_day1_early == []
        assert eval [(r["later_case"], r["earlier_day"]) for r in _dr_day1_h08] == [(2, 1)]
        assert eval [(r["later_case"], r["earlier_day"]) for r in _dr_day3_h08] == [(2, 1)]
        assert eval sorted((r["later_case"], r["earlier_day"]) for r in _dr_day3_h09) == [(2, 1), (3, 1), (3, 3)]
        assert eval (4, 4) in [(r["later_case"], r["earlier_day"]) for r in _dr_day4_h10]
        assert eval all(r["later_case"] != 7 for r in _dr_day4_h10)
        assert eval any(r["later_case"] == 7 for r in _dr_day7)
        assert eval _dr_kg_day1 == ""
        assert eval "畝傍" in _dr_kg_day1_h08 and "静马" not in _dr_kg_day1_h08 and "最后一人" not in _dr_kg_day1_h08
        $ _qa272_relay_src = renpy.open_file("screens/co_conspiracy_player.rpy").read()
        $ _qa272_relay_src = _qa272_relay_src.decode("utf-8") if isinstance(_qa272_relay_src, bytes) else _qa272_relay_src
        assert eval "if _relay_rows:" in _qa272_relay_src
        assert eval "dead_relay_player_cells(" in _qa272_relay_src

    testcase ai_unit2d_context_uses_revealed_units:
        description "QA272：AI 共犯矩阵知识门按 revealed_units 注入，不把 timeline_marks 日历日当单元号"
        $ _au_old_marks = getattr(store, "timeline_marks", {})
        $ _au_old_revealed = list(getattr(store, "revealed_units", []))
        $ _au_old_collected = list(store.collected)
        $ store.timeline_marks = {1: {0: True}, 3: {0: True}}
        $ store.revealed_units = [1, 2]
        $ store.collected = []
        $ _au_ctx = ai_gate_inject("kisarazu", "共犯")
        $ store.timeline_marks = _au_old_marks
        $ store.revealed_units = _au_old_revealed
        $ store.collected = _au_old_collected
        assert eval "香月×木更津（平等共谋" in _au_ctx
        assert eval "香月×木更津（主谋与执行" not in _au_ctx
        $ _qa272_brain_src = renpy.open_file("systems/ai_brain/brain_core.rpy").read()
        $ _qa272_brain_src = _qa272_brain_src.decode("utf-8") if isinstance(_qa272_brain_src, bytes) else _qa272_brain_src
        assert eval "_revealed_units = set(unit2d_visible_units())" in _qa272_brain_src

    testcase dead_relay_footer_respects_designer_gate:
        description "QA273：仅 ok 行时页脚不出现「生前布置」定性；designer 行可见时才保留"
        $ _drf_ok_only = dead_relay_footer_text([{"status": "ok"}])
        $ _drf_designer_only = dead_relay_footer_text([{"status": "designer"}])
        $ _drf_mixed = dead_relay_footer_text([{"status": "ok"}, {"status": "designer"}])
        $ _drf_none = dead_relay_footer_text([])
        $ _drf_h08_rows = dead_relay_player_cells({1}, {"H08"})
        $ _drf_h08_footer = dead_relay_footer_text(_drf_h08_rows)
        $ _drf_h10_rows = dead_relay_player_cells({1, 3, 4}, {"H08", "H09", "H10"})
        $ _drf_h10_footer = dead_relay_footer_text(_drf_h10_rows)
        $ _qa273_src = renpy.open_file("screens/co_conspiracy_player.rpy").read()
        $ _qa273_src = _qa273_src.decode("utf-8") if isinstance(_qa273_src, bytes) else _qa273_src
        assert eval all(r["status"] == "ok" for r in _drf_h08_rows)
        assert eval "布置" not in _drf_h08_footer
        assert eval "不在场" in _drf_h08_footer
        assert eval any(r["status"] == "designer" for r in _drf_h10_rows)
        assert eval "只能看着别人布置" in _drf_h10_footer
        assert eval "布置" not in _drf_ok_only and "不在场" in _drf_ok_only
        assert eval "只能看着别人布置" in _drf_designer_only
        assert eval "其他后面死的人" not in _drf_designer_only
        assert eval "只能看着别人布置" in _drf_mixed and "其他后面死的人" in _drf_mixed
        assert eval _drf_none == ""
        assert eval "dead_relay_footer_text(_relay_rows)" in _qa273_src
        assert eval 'text "多侍摩一个月前就死了' not in _qa273_src


testsuite yyza_ending_records:
    after testcase:
        $ _test_cleanup_ending_persistent()

    testcase maid_watch_gate_requires_repeated_isolated_attention:
        $ _old_attention = getattr(store, "maid_attention", 0)
        $ _old_walked = getattr(store, "walked_with_kisarazu", False)
        $ _old_greeted = getattr(store, "greeted_tsujimura", False)
        $ _old_waved = getattr(store, "waved_at_twins", False)
        $ _old_yugao = getattr(store, "talked_to_yugao", False)
        $ store.walked_with_kisarazu = False
        $ store.greeted_tsujimura = False
        $ store.waved_at_twins = False
        $ store.talked_to_yugao = False
        $ store.maid_attention = 2
        $ _under_threshold = maid_watched()
        $ store.maid_attention = 3
        $ _isolated = maid_watched()
        $ store.walked_with_kisarazu = True
        $ _one_other = maid_watched()
        $ store.waved_at_twins = True
        $ _two_others = maid_watched()
        $ store.maid_attention = _old_attention
        $ store.walked_with_kisarazu = _old_walked
        $ store.greeted_tsujimura = _old_greeted
        $ store.waved_at_twins = _old_waved
        $ store.talked_to_yugao = _old_yugao
        assert eval not _under_threshold
        assert eval _isolated
        assert eval _one_other
        assert eval not _two_others

    testcase maid_watch_failure_is_recorded_without_unlocking_layer_four:
        $ _persistent_snapshot = _test_snapshot_persistent_fields(("e_bad_ends", "l4_variants", "achieved_endings", "max_layer_ever", "maid_killed_before"))
        $ persistent.e_bad_ends = []
        $ persistent.l4_variants = []
        $ persistent.achieved_endings = []
        $ persistent.max_layer_ever = 0
        $ persistent.l4_variants = ["maid_watched"]
        $ persistent.maid_killed_before = True
        $ register_bad_end("maid_watched")
        $ _bad_ends_after = list(persistent.e_bad_ends or [])
        $ _l4_variants_after = list(persistent.l4_variants or [])
        $ _l4_marks_before_unlock = ending_branch_marks(4)
        $ _endings_after = list(persistent.achieved_endings or [])
        $ _max_layer_after = persistent.max_layer_ever
        $ _maid_mark = ending_branch_mark_name("maid_watched")
        $ persistent.achieved_endings = [4]
        $ _l4_marks_after_unlock = ending_branch_marks(4)
        $ _test_restore_persistent_fields(_persistent_snapshot)
        assert eval "maid_watched" in _bad_ends_after
        assert eval _l4_variants_after == ["maid_watched"]
        assert eval _l4_marks_before_unlock == []
        assert eval _maid_mark
        assert eval _l4_marks_after_unlock == [_maid_mark]
        assert eval _endings_after == []
        assert eval _max_layer_after == 0

    testcase legacy_ending_records_restore_week_progress:
        $ persistent._week_progress_test_snapshot = _test_snapshot_persistent_fields(("achieved_endings", "ending_weeks", "week_ever_reached", "max_layer_ever", "locked_features", "unlocked_achievements", "e_bad_ends", "l4_variants", "maid_killed_before"))
        $ persistent.achieved_endings = [1, 4]
        $ persistent.ending_weeks = {1: 1, 4: 1, 5: 1}
        $ persistent.week_ever_reached = 1
        $ persistent.max_layer_ever = 0
        $ persistent.locked_features = {"week_2_dual_memory": False, "week_3_true_ending": False}
        $ persistent.unlocked_achievements = []
        $ persistent.l4_variants = []
        $ persistent.maid_killed_before = False
        $ _ensure_week_persistent()
        assert eval persistent.achieved_endings == [1, 4]
        assert eval persistent.max_layer_ever == 5
        assert eval persistent.week_ever_reached == 3
        assert eval persistent.locked_features["week_2_dual_memory"] and persistent.locked_features["week_3_true_ending"]
        assert eval "first_week2" in persistent.unlocked_achievements and "first_week3" in persistent.unlocked_achievements

    testcase loading_legacy_save_restores_week_progress_before_story_gates:
        $ persistent._week_progress_test_snapshot = _test_snapshot_persistent_fields(("achieved_endings", "ending_weeks", "week_ever_reached", "max_layer_ever", "locked_features", "unlocked_achievements", "e_bad_ends", "l4_variants", "maid_killed_before"))
        $ persistent.achieved_endings = [2, 1, 4]
        $ persistent.ending_weeks = {5: 1, 2: 1, 1: 1, 4: 1}
        $ persistent.week_ever_reached = 1
        $ persistent.max_layer_ever = 0
        $ persistent.locked_features = {"week_2_dual_memory": False, "week_3_true_ending": False}
        $ persistent.unlocked_achievements = []
        $ persistent.e_bad_ends = []
        $ persistent.l4_variants = []
        $ persistent.maid_killed_before = False
        run Start("after_load")
        assert eval persistent.achieved_endings == [2, 1, 4]
        assert eval persistent.max_layer_ever == 5
        assert eval persistent.week_ever_reached == 3
        assert eval persistent.locked_features["week_2_dual_memory"] and persistent.locked_features["week_3_true_ending"]
        assert eval "first_week2" in persistent.unlocked_achievements and "first_week3" in persistent.unlocked_achievements

    testcase maid_failure_markers_do_not_restore_week_progress:
        $ persistent._week_progress_test_snapshot = _test_snapshot_persistent_fields(("achieved_endings", "ending_weeks", "ending_variant_seen", "week_ever_reached", "max_layer_ever", "locked_features", "unlocked_achievements", "e_bad_ends", "l4_variants", "maid_killed_before"))
        # 旧版灭口线曾把失败路线误记为 L4。既要过滤结局记录，也要修复已经
        # 写成 week=2 / max_layer=4 / first_week2 已解锁的旧档元数据。
        $ persistent.achieved_endings = [1, 2, 4]
        $ persistent.ending_weeks = {1: 1, 2: 1, 4: 1}
        $ persistent.ending_variant_seen = {4: {"maid_watched": 1}}
        $ persistent.week_ever_reached = 2
        $ persistent.max_layer_ever = 4
        $ persistent.locked_features = {"week_2_dual_memory": True, "week_3_true_ending": False}
        $ persistent.unlocked_achievements = ["first_week2"]
        $ persistent.e_bad_ends = ["maid_watched"]
        $ persistent.l4_variants = ["maid_watched"]
        $ persistent.maid_killed_before = True
        $ _ensure_week_persistent()
        assert eval persistent.achieved_endings == [1, 2]
        assert eval 4 not in persistent.ending_weeks and 4 not in persistent.ending_variant_seen
        assert eval persistent.week_ever_reached == 1 and persistent.max_layer_ever == 2
        assert eval not persistent.locked_features["week_2_dual_memory"] and not persistent.locked_features["week_3_true_ending"]
        assert eval "first_week2" not in persistent.unlocked_achievements

    testcase genuine_layer_four_survives_maid_failure_marker:
        $ persistent._week_progress_test_snapshot = _test_snapshot_persistent_fields(("achieved_endings", "ending_weeks", "week_ever_reached", "max_layer_ever", "locked_features", "unlocked_achievements", "e_bad_ends", "l4_variants", "maid_killed_before"))
        $ persistent.achieved_endings = [4]
        $ persistent.ending_weeks = {4: 1}
        $ persistent.week_ever_reached = 1
        $ persistent.max_layer_ever = 0
        $ persistent.locked_features = {"week_2_dual_memory": False, "week_3_true_ending": False}
        $ persistent.unlocked_achievements = []
        $ persistent.e_bad_ends = ["maid_watched"]
        $ persistent.l4_variants = ["maid_watched", "truth"]
        $ persistent.maid_killed_before = True
        $ _ensure_week_persistent()
        assert eval persistent.max_layer_ever == 4
        assert eval persistent.week_ever_reached == 2
        assert eval persistent.locked_features["week_2_dual_memory"]
        assert eval not persistent.locked_features["week_3_true_ending"]

    testcase genuine_layer_four_completion_flag_survives_missing_variant_tag:
        $ persistent._week_progress_test_snapshot = _test_snapshot_persistent_fields(("achieved_endings", "ending_weeks", "ending_variant_seen", "week_ever_reached", "max_layer_ever", "locked_features", "unlocked_achievements", "e_bad_ends", "l4_variants", "maid_killed_before", "first_week_l4_complete"))
        # 旧档完成正式 L4 时已有 first_week_l4_complete，但部分版本的分支标签缺失。
        # 该真实完成标记应阻止把同档早前 maid_kill 留下的 L4 误删。
        $ persistent.achieved_endings = [4]
        $ persistent.ending_weeks = {4: 2}
        $ persistent.ending_variant_seen = {}
        $ persistent.week_ever_reached = 2
        $ persistent.max_layer_ever = 4
        $ persistent.locked_features = {"week_2_dual_memory": True, "week_3_true_ending": False}
        $ persistent.unlocked_achievements = ["first_week2"]
        $ persistent.e_bad_ends = ["maid_watched"]
        $ persistent.l4_variants = ["maid_watched"]
        $ persistent.maid_killed_before = True
        $ persistent.first_week_l4_complete = True
        $ _ensure_week_persistent()
        assert eval persistent.achieved_endings == [4]
        assert eval persistent.ending_weeks == {4: 2}
        assert eval persistent.max_layer_ever == 4
        assert eval persistent.week_ever_reached == 2
        assert eval persistent.locked_features["week_2_dual_memory"]
        assert eval persistent.first_week_l4_complete is True

    testcase opening_entry_migrates_legacy_week_progress:
        $ store._week_start_test_store_snapshot = {name: (name in store.__dict__, getattr(store, name, None)) for name in ("week_count", "_is_w2_or_more", "_is_w3_or_more")}
        $ persistent._week_progress_test_snapshot = _test_snapshot_persistent_fields(("achieved_endings", "ending_weeks", "week_ever_reached", "max_layer_ever", "locked_features", "unlocked_achievements", "e_bad_ends", "l4_variants", "maid_killed_before"))
        $ persistent.achieved_endings = [1, 4]
        $ persistent.ending_weeks = {1: 1, 4: 1, 5: 1}
        $ persistent.week_ever_reached = 1
        $ persistent.max_layer_ever = 0
        $ persistent.locked_features = {"week_2_dual_memory": False, "week_3_true_ending": False}
        $ persistent.unlocked_achievements = []
        $ persistent.e_bad_ends = []
        $ persistent.l4_variants = []
        $ persistent.maid_killed_before = False
        run Start("ch1_arrive")
        advance until screen "chapter_title_display" timeout 10.0
        assert eval week_count == 3 and _is_w3_or_more
        assert eval persistent.max_layer_ever == 5 and persistent.week_ever_reached == 3
        assert eval persistent.locked_features["week_2_dual_memory"] and persistent.locked_features["week_3_true_ending"]
        assert eval "first_week2" in persistent.unlocked_achievements and "first_week3" in persistent.unlocked_achievements
        run MainMenu(confirm=False)
        pause until screen "main_menu" timeout 8.0

    testcase maid_watch_route_reaches_independent_failure_without_layer_four:
        $ persistent._maid_watch_route_snapshot = _test_snapshot_persistent_fields(("e_bad_ends", "l4_variants", "achieved_endings", "max_layer_ever", "week_ever_reached", "maid_killed_before"))
        $ store.maid_attention = 3
        $ store.walked_with_kisarazu = False
        $ store.greeted_tsujimura = False
        $ store.waved_at_twins = False
        $ store.talked_to_yugao = False
        $ persistent.e_bad_ends = []
        $ persistent.l4_variants = []
        $ persistent.achieved_endings = [2, 1]
        $ persistent.max_layer_ever = 2
        $ persistent.week_ever_reached = 2
        $ persistent.maid_killed_before = False
        run Start("d3_start")
        advance until screen "bad_end_screen" timeout 35.0
        assert "〔就这样结束〕" timeout 4.0
        assert eval persistent.e_bad_ends == ["maid_watched"]
        assert eval persistent.l4_variants == ["maid_watched"]
        assert eval persistent.maid_killed_before is True
        assert eval persistent.achieved_endings == [2, 1]
        assert eval persistent.max_layer_ever == 2
        assert eval persistent.week_ever_reached == 2
        click "〔就这样结束〕"
        pause until screen "main_menu" timeout 8.0

    testcase ending_replay_uses_the_ending_screen_layer:
        $ _latest_layer = replay_layer_from([1, 3])
        $ _selected_old_layer = replay_layer_from([1, 3], 1)
        $ _invalid_layer_fallback = replay_layer_from([1, 3], 0)
        $ _selected_annotation = replay_annotation("H05", _selected_old_layer)
        $ _latest_annotation = replay_annotation("H05", _latest_layer)
        assert eval _latest_layer == 3
        assert eval _selected_old_layer == 1
        assert eval _invalid_layer_fallback == 3
        assert eval _selected_annotation == ENDING_REPLAY_ANNOTATIONS[(1, "H05")]
        assert eval _selected_annotation != _latest_annotation
        run Start("yyza_test_ending_replay_from_layer_one")
        pause until screen "ending_screen" timeout 8.0
        click "〔证据回放〕"
        pause until screen "replay_screen" timeout 8.0
        assert eval renpy.get_screen_variable("_rl_layer", screen="replay_screen") == 1
        click "合上"
        pause until eval renpy.get_screen("replay_screen") is None timeout 5.0
        click "〔就这样结束〕"
        pause until eval renpy.get_screen("ending_screen") is None timeout 5.0

label yyza_test_ending_replay_from_layer_one:
    $ _ending_return = renpy.call_screen("ending_screen", layer=1)
    return

testsuite yyza_legacy_story_day:
    testcase epilogue_chapter_restores_seventh_day_for_old_save:
        $ _legacy_day_before_test = saved_story_day
        $ _legacy_chapter_before_test = current_chapter
        $ _legacy_ai_day_before_test = ai_config.get("current_day")
        $ saved_story_day = None
        $ current_chapter = "尾声"
        $ restore_story_day()
        assert eval saved_story_day == 7 and ai_config["current_day"] == 7
        $ saved_story_day = _legacy_day_before_test
        $ current_chapter = _legacy_chapter_before_test
        $ ai_config["current_day"] = _legacy_ai_day_before_test
        $ renpy.store.__dict__.pop("_legacy_day_before_test", None)
        $ renpy.store.__dict__.pop("_legacy_chapter_before_test", None)
        $ renpy.store.__dict__.pop("_legacy_ai_day_before_test", None)


label yyza_test_link_editor_view:
    $ store.clue_order = ["H34", "H35"]
    $ store.collected = ["H34", "H35"]
    $ store.player_links[:] = [{"from": "H34", "to": "H35", "type": "support", "note": ""}]
    $ persistent.saved_player_links = list(store.player_links)
    show screen notebook_link_editor
    call screen _qa262_test_host
    return

label yyza_test_unit_combinations_switch:
    call screen unit_combinations_player
    return

label yyza_test_co_conspiracy_relay_tab:
    # QA272：死者接力页签须前案已揭示＋后案死者已揭晓才出现
    $ store.timeline_marks = {1: {0: True}}
    $ store.collected = ["H08"]
    show screen co_conspiracy_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_unit_2d_locked_view:
    $ _u2dl_revealed = list(store.revealed_units)
    $ _u2dl_had_cur = "_u2d_current_unit" in renpy.store.__dict__
    $ _u2dl_cur = getattr(store, "_u2d_current_unit", None)
    $ store.revealed_units = []
    $ store._u2d_current_unit = 1
    show screen unit_2d_matrices_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_unit_2d_day1_view:
    # QA275：只揭示了 U-1 的推进态（d1 首获 unit2d_reveal_unit(1) 时）
    $ _u2dd1_revealed = list(store.revealed_units)
    $ _u2dd1_had_cur = "_u2d_current_unit" in renpy.store.__dict__
    $ _u2dd1_cur = getattr(store, "_u2d_current_unit", 1)
    $ store.revealed_units = [1]
    $ store._u2d_current_unit = 1
    show screen unit_2d_matrices_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_unit_2d_day3_view:
    # QA275：揭示了 U-1/U-2，但 store 残留选中项指向未揭示的 U-4（模拟旧存档/别处入口留下的值）
    $ _u2dd3_revealed = list(store.revealed_units)
    $ _u2dd3_had_cur = "_u2d_current_unit" in renpy.store.__dict__
    $ _u2dd3_cur = getattr(store, "_u2d_current_unit", 1)
    $ store.revealed_units = [1, 2]
    $ store._u2d_current_unit = 4
    show screen unit_2d_matrices_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_co_conspiracy_locked_view:
    $ _qa266_layer = store.layer
    $ _qa266_day = saved_story_day
    $ store.layer = 1
    $ store.saved_story_day = 4
    show screen co_conspiracy_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_quant_panel_view:
    $ store.collected = ["H34"]
    $ store.clue_order = ["H34"]
    show screen quant_panel
    call screen _qa262_test_host
    return

label yyza_test_testimony_locked_view:
    $ _qa270_result = renpy.call_screen("testimony_church", line="木更津从一楼的庭院，把人头抛进了二楼房间。", allow_objection=False)
    show screen _qa262_test_host
    call screen _qa262_test_host
    return

label yyza_test_testimony_unlocked_view:
    $ _qa283_result = renpy.call_screen("testimony_church", line="木更津从一楼的庭院，把人头抛进了二楼房间。", allow_objection=True)
    show screen _qa262_test_host
    call screen _qa262_test_host
    return

label yyza_test_quant_panel_empty_view:
    $ store.collected = []
    $ store.clue_order = []
    show screen quant_panel
    call screen _qa262_test_host
    return

label yyza_test_attribution_locked_view:
    $ _qa267_edges_before = dict(persistent.attribution_dlc_edges or {})
    $ persistent.attribution_dlc_edges = {}
    $ attribution_dlc_record_edge(1, 3, week=1, unlocked=True)
    show screen attribution_matrix_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_matrix_cast_day1_view:
    $ _qa276_u2d_day = saved_story_day
    $ _qa276_u2d_revealed = list(store.revealed_units)
    $ _qa276_u2d_had_cur = "_u2d_current_unit" in renpy.store.__dict__
    $ _qa276_u2d_cur = getattr(store, "_u2d_current_unit", 1)
    $ store.saved_story_day = 1
    $ store.revealed_units = [1]
    $ store._u2d_current_unit = 1
    show screen unit_2d_matrices_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_co_conspiracy_cast_view:
    $ _qa276_coc_day = saved_story_day
    $ _qa276_coc_layer = store.layer
    $ store.saved_story_day = 1
    $ store.layer = 1
    show screen co_conspiracy_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_attribution_cast_view:
    $ _qa276_attr_day = saved_story_day
    $ _qa276_attr_edges = dict(persistent.attribution_dlc_edges or {})
    $ persistent.attribution_dlc_edges = {}
    $ attribution_dlc_record_edge(1, 3, week=1, unlocked=True)
    $ attribution_dlc_record_edge(4, 9, week=1, unlocked=True)
    $ store.saved_story_day = 1
    show screen attribution_matrix_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_reasoning_chain_view:
    $ rc_open("RC_L4_001")
    $ renpy.show_screen("reasoning_chain_panel")
    call screen _qa262_test_host
    return


label yyza_test_memory_recon_partial_view:
    $ mr_open_panel("MR_L1_001")
    $ renpy.show_screen("memory_recon_panel")
    call screen _qa262_test_host
    return


label yyza_test_retrial_partial_view:
    $ rt_open_panel("RT_d3_sequence")
    $ renpy.show_screen("retrial_panel")
    call screen _qa262_test_host
    return


label yyza_test_logic_lesson_view:
    $ store.ll_viewing = "LG_00"
    $ store.ll_show_answer = False
    $ store.ll_result = None
    show screen logic_lesson_panel
    call screen _qa262_test_host
    return


label yyza_test_hypothesis_combo_view:
    $ store.hs_combo_mode = True
    $ store.hs_combo_sel = []
    $ store.hs_combo_result = None
    show screen hypothesis_panel
    call screen _qa262_test_host
    return


label yyza_test_matrix_filter_view:
    show screen attribution_matrix_player(_as_overlay=True)
    call screen _qa262_test_host
    return

label yyza_test_coc_filter_view:
    show screen co_conspiracy_player(_as_overlay=True)
    call screen _qa262_test_host
    return


label yyza_test_clue_combination_view:
    $ _qa287_cc_a = store.combo_selected_a
    $ _qa287_cc_b = store.combo_selected_b
    $ _qa287_cc_r = store.combo_result_title
    $ store.combo_selected_a = None
    $ store.combo_selected_b = None
    $ store.combo_result_title = ""
    show screen clue_combination_screen
    call screen _qa262_test_host
    return

label yyza_test_chessboard_view:
    $ _qa287_cb_level = store.current_board_level
    $ _qa287_cb_slots = list(store.current_board_slots)
    $ _qa287_cb_sel = dict(store.current_board_selections)
    $ store.current_board_level = "L1"
    $ store.current_board_slots = CHESSBOARD_LEVELS["L1"]["slots"]
    $ store.current_board_selections = {}
    show screen chessboard_screen
    call screen _qa262_test_host
    return


screen _qa262_test_host():
    zorder -100
    timer 30.0 action Return()


label yyza_test_mr_done_refresh:
    $ _qa262_mr_cfg = MEMORY_SCENARIOS["MR_L1_001"]
    $ _qa262_mr_cfg_saved = dict(_qa262_mr_cfg)
    $ _qa262_mr_cfg["reward_clue"] = None
    $ _qa262_mr_cfg["reward_exp"] = 0
    $ _qa262_mr_collected = list(store.collected)
    $ _qa262_mr_completed = set(store.completed_memory_scenarios)
    $ _qa262_mr_attempts = dict(store.mr_attempts)
    $ _qa262_mr_persist_done = getattr(persistent, "total_memory_scenarios_completed", 0)
    $ _qa262_mr_side = (store.mr_viewing, list(store.mr_seq), store.mr_result)
    $ _qa262_mr_layer = store.layer
    $ store.layer = 1
    $ store.collected = list(store.collected) + [c for c in ("H01", "H03") if c not in store.collected]
    $ store.completed_memory_scenarios = set(store.completed_memory_scenarios) - {"MR_L1_001"}
    $ mr_open_panel("MR_L1_001")
    $ _qa262_mr_lines = {f["id"]: f["line"] for f in _qa262_mr_cfg["fragments"]}
    $ store.mr_seq = [_qa262_mr_lines[i] for i in _qa262_mr_cfg["canonical_orders"][0]]
    $ renpy.show_screen("memory_recon_panel")
    call screen _qa262_test_host
    return

label yyza_test_retrial_done_refresh:
    $ _qa262_rt_cfg = RETRIAL_UNITS["RT_d3_sequence"]
    $ _qa262_rt_cfg_saved = dict(_qa262_rt_cfg)
    $ _qa262_rt_cfg["reward_clue"] = None
    $ _qa262_rt_cfg["reward_exp"] = 0
    $ _qa262_rt_collected = list(store.collected)
    $ _qa262_rt_completed = set(store.completed_retrials)
    $ _qa262_rt_attempts = dict(store.rt_attempts)
    $ _qa262_rt_persist_done = getattr(persistent, "total_retrials_completed", 0)
    $ _qa262_rt_week = getattr(store, "week_count", 1)
    $ _qa262_rt_side = (store.rt_viewing, list(store.rt_seq), store.rt_overturn_pick, store.rt_result)
    $ store.week_count = 2
    $ store.collected = list(store.collected) + ([] if "C_时差七十分钟" in store.collected else ["C_时差七十分钟"])
    $ store.completed_retrials = set(store.completed_retrials) - {"RT_d3_sequence"}
    $ rt_open_panel("RT_d3_sequence")
    $ _qa262_rt_sid = _qa262_rt_cfg["evidence_sid"]
    $ _qa262_rt_lines = {f["id"]: f["line"] for f in MEMORY_SCENARIOS[_qa262_rt_sid]["fragments"]}
    $ store.rt_seq = [_qa262_rt_lines[i] for i in MEMORY_SCENARIOS[_qa262_rt_sid]["canonical_orders"][0]]
    $ rt_set_pick(next(op["id"] for op in _qa262_rt_cfg["overturn_points"] if op.get("correct")))
    $ renpy.show_screen("retrial_panel")
    call screen _qa262_test_host
    return
