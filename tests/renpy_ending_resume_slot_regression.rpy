# F04 · 读档页「回到结局」选槽口径回归（2026-12-15）
#   交接文档 F04 的验收要求：测试「先 E7 后 E2」「仅 E4 各分支」「最高槽缺失」三类存档。
#   选槽函数 `select_resumable_ending(achieved, slot_available)` 的槽可读性由调用方注入，
#   因此可以完全脱离 Ren'Py 存档系统做纯函数回归（不建存档、不写玩家目录）。
#   ⛔ 本文件只读/临时改 store 变量，不改剧本、不写持久化。

label dot_ending_resume_slot:
    $ main_menu = False
    $ store.achieved_endings = []
    $ store.persistent.achieved_endings = []
    python:
        _qa_resume = {}
        # ① 先看 E7、后看 E2：选槽取最高层，而「最近达成」取 2 —— 两套口径本就不同
        _qa_resume["e7_then_e2_slot"] = select_resumable_ending([7, 2], lambda s: True)
        _qa_resume["e7_then_e2_recent"] = replay_layer_from([7, 2])
        # ② 仅 E4：四条变体线共用同一个槽，选槽只看层号
        _qa_resume["only_e4"] = select_resumable_ending([4], lambda s: s == "ending-E4")
        # ③ 最高槽缺失：E7 已达成但槽被删/覆盖 ⇒ 必须向下落到 E2
        _qa_resume["e7_slot_gone"] = select_resumable_ending([7, 2], lambda s: s == "ending-E2")
        _qa_resume["top_two_gone"] = select_resumable_ending([7, 5, 3], lambda s: s == "ending-E3")
        # ④ 边界：全部槽都读不了 / 一个结局都没达成
        _qa_resume["all_slots_gone"] = select_resumable_ending([7, 5, 3], lambda s: False)
        _qa_resume["none_achieved"] = select_resumable_ending([], lambda s: True)
        # ⑤ 旧档脏记录：B07（2026-12-14）改成严格口径——"4.9"／"+5"／bool／越界一律不算层
        #    （交接文档 F04 描述的「4.9 被算成 4 层」是修复前的 bug，不是期望行为）
        store.persistent.achieved_endings = ["4.9", "+5", "坏数据", "7", "2", 4, 8, 0, True, None]
        _qa_resume["normalized"] = sorted(achieved_ending_layers())
        store.persistent.achieved_endings = []
    "QA ending resume done"
    return


testsuite dot_ending_resume_slot_suite:
    # ① 最高可用 ≠ 最近一次：这是交接文档点名的分歧点，必须锁住
    testcase highest_available_beats_recent:
        run Start("dot_ending_resume_slot")
        advance until "QA ending resume done" timeout 20.0
        assert eval _qa_resume["e7_then_e2_slot"] == (7, "ending-E7")
        assert eval _qa_resume["e7_then_e2_recent"] == 2
        # 两个口径不同是设计（⛔ 未经裁定不改成按时间排序），但都要各自正确
        assert eval _qa_resume["e7_then_e2_slot"][0] != _qa_resume["e7_then_e2_recent"]

    # ② 仅 E4：不分变体，一律回 E4 的槽
    testcase only_e4_points_at_e4_slot:
        run Start("dot_ending_resume_slot")
        advance until "QA ending resume done" timeout 20.0
        assert eval _qa_resume["only_e4"] == (4, "ending-E4")

    # ③ 最高槽缺失必须降级，不能把按钮指向读不了的槽
    testcase missing_top_slot_falls_back:
        run Start("dot_ending_resume_slot")
        advance until "QA ending resume done" timeout 20.0
        assert eval _qa_resume["e7_slot_gone"] == (2, "ending-E2")
        assert eval _qa_resume["top_two_gone"] == (3, "ending-E3")
        assert eval _qa_resume["all_slots_gone"] == (None, None)
        assert eval _qa_resume["none_achieved"] == (None, None)

    # ④ 旧档脏记录：只有「单字符 1–7」与范围内整数算层，其余一律不算（B07 严格口径）
    testcase dirty_history_is_rejected_not_rounded:
        run Start("dot_ending_resume_slot")
        advance until "QA ending resume done" timeout 20.0
        # "7"／"2" 字符串与整数 4 有效；"4.9"／"+5"／8／0／True／None 全部不算
        assert eval _qa_resume["normalized"] == [2, 4, 7]