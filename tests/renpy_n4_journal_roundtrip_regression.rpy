# F06 · N4 指认点「〔再翻翻手帐〕」往返（2026-12-15）
#   交接文档 F06 要求「从上一个可玩节点进入的连续脚本，核对菜单、可用证据、失败次数、返回位置」。
#   这里从真实 label node_n4 起跑（不是直接跳菜单），走完整强制回顾 → 预断 → 指认菜单，
#   在菜单里点〔再翻翻手帐〕往返一次，再指认——验证：
#     ① 往返不改写答案门（⛔ 只有亲口指认才许写 n4_identified，B02 的核心约束）
#     ② 往返不重置预断标记（⛔ 否则会二次弹 pre_judgment 打断推理）
#     ③ 往返不改层级、不丢菜单选项（返回位置正确）
#   ⛔ 本文件只读剧情状态，不写剧情、不改存档。

label dot_n4_journal_roundtrip:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(4)
    $ week_count = 1
    $ collected = ["R08", "R09", "R10"]
    $ persistent.achieved_endings = []
    $ persistent.l4_variants = None
    $ _n4_prejudged = False
    jump node_n4


testsuite dot_n4_journal_roundtrip_suite:
    # ① 往返本身：回来仍是同一组选项，且没动任何状态
    testcase journal_roundtrip_keeps_state:
        run Start("dot_n4_journal_roundtrip")
        advance until screen "notebook_3d_screen" timeout 25.0
        assert eval store.journal_forced_hint == "……让我再确认一次，在手账里记下的那三把钥匙。"
        click "合上手帐"
        advance until screen "pre_judgment" timeout 30.0
        click "我还看不出来"
        advance until screen "choice" timeout 25.0
        click "〔再翻翻手账〕"
        advance until screen "notebook_3d_screen" timeout 25.0
        # 第二次打开走的是菜单里的强制回看，提示语与首次不同
        assert eval store.journal_forced_hint == "……那三把钥匙，我再看一眼。"
        click "合上手帐"
        advance until screen "choice" timeout 25.0
        # 预断已消费，不许重置（重置会让下一轮到指认点再弹一次）
        assert eval bool(getattr(store, "_n4_prejudged", False))
        # 往返只是翻账，不是指认：层级不动、答案门不开
        assert eval current_layer() == 4
        assert eval not store.n4_identified

    # ② 往返之后真指认：答案门此时才开，且层级按 check_layer_lock 正常结算
    testcase accusation_after_roundtrip_opens_gate:
        run Start("dot_n4_journal_roundtrip")
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "pre_judgment" timeout 30.0
        click "我还看不出来"
        advance until screen "choice" timeout 25.0
        click "〔再翻翻手账〕"
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 25.0
        assert eval not store.n4_identified
        click "「……今镜绢代。」"
        advance until screen "closure_report_screen" timeout 30.0
        # 亲口指认之后：L4 立起，答案卡门开
        assert eval current_layer() == 4
        assert eval bool(store.n4_identified)