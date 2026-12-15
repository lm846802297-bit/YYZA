# 交接文档第 5 节底线：两种灭口 + 周目＝认知深度（2026-12-15）
#   ① `maid_kill` → 独立失败结局 `maid_watched`：留痕、登记，但 ⛔ 不调 record_ending(4)，不得解锁 L4；
#   ② 触发画像＝反复只盯日纱（maid_attention>=3）且几乎不亲近别人（others_warmed<=1）；
#   ③ 周目映射：L1–L3→1／L4→2／L5+→3，非法或缺失→1（`week_for_layer`）。
#   ⛔ 屏蔽 persistent 落盘：只断言内存态，不写玩家持久化。

label dot_maid_watch_probe:
    $ main_menu = False
    $ set_story_day(3)
    $ _qa_noop = lambda *a, **k: None
    $ unlock_music = _qa_noop
    $ renpy.save_persistent = _qa_noop
    $ import renpy.persistent as _qa_rp
    $ _qa_rp.save = _qa_noop
    python:
        # 测试开始时的玩家持久化快照（用于区分「原本就有」与「本轮写入」）
        _qa_persist_before = {
            "killed": getattr(persistent, "maid_killed_before", None),
            "l4": sorted(getattr(persistent, "l4_variants", None) or []),
            "bad": sorted(getattr(persistent, "e_bad_ends", None) or []),
        }
        print(">>>MAID_PERSIST_BEFORE " + repr(_qa_persist_before))
    python:
        def _qa_maid_case(att, k, t, w, y):
            store.maid_attention = att
            store.walked_with_kisarazu = k
            store.greeted_tsujimura = t
            store.waved_at_twins = w
            store.talked_to_yugao = y
            return bool(maid_watched())
        _qa_maid = [
            _qa_maid_case(3, False, False, False, False),   # 只盯她 → 触发
            _qa_maid_case(3, True, False, False, False),    # 只亲近一人 → 仍触发
            _qa_maid_case(3, True, True, False, False),     # 亲近两人 → 不触发
            _qa_maid_case(2, False, False, False, False),   # 少看一眼 → 不触发
            _qa_maid_case(4, False, False, False, False),   # 看得更多 → 触发
            _qa_maid_case(3, True, True, True, True),       # 谁都要好 → 不触发
        ]
    "QA maid profile"
    jump maid_kill


label dot_week_for_layer_probe:
    $ main_menu = False
    python:
        _qa_week = [week_for_layer(x) for x in (
            1, 2, 3, 4, 5, 6, 7,       # 合法 1–7
            0, 8, None, True,           # 越界／缺失／布尔
            "4.9", "+5", " 5 ",         # 脏字符串
        )]
    "QA week mapping"
    return


testsuite dot_maid_watch:
    testcase profile_matrix:
        run Start("dot_maid_watch_probe")
        advance until "QA maid profile" timeout 15.0
        assert eval _qa_maid == [True, True, False, False, True, False]

    testcase kill_leaves_trace_without_l4:
        run Start("dot_maid_watch_probe")
        advance until screen "bad_end_screen" timeout 40.0
        assert eval persistent.maid_killed_before is True
        assert eval "maid_watched" in (persistent.l4_variants or [])
        assert eval "maid_watched" in (persistent.e_bad_ends or [])
        assert eval achieved_ending_layers() == set()


testsuite dot_week_for_layer:
    testcase mapping_is_cognitive_depth:
        run Start("dot_week_for_layer_probe")
        advance until "QA week mapping" timeout 10.0
        assert eval _qa_week == [1, 1, 1, 2, 3, 3, 3, 1, 1, 1, 1, 1, 1, 3]