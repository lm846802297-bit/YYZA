# -*- coding: utf-8 -*-
# ============================================================================
# tests_player_text.rpy —— 玩家面文本清洗回归（2026-12-14 · F03 补漏）
# ----------------------------------------------------------------------------
# 卡库（solution_cards.rpy）里同时存着研发口径，显示层由 hs_player_text 洗。
# 本轮实证仍有几类不漏：U2-W3「未裁定」／U2-W9「标注待定（下一批查证）」／
# U3-W3「标注待查」／U5-S6「上游判定为弱」。这里把「输入→上屏」的行为钉死，
# 防止以后改清洗规则时又把研发词放出去。
# ============================================================================

testsuite yyza_player_text:

    # ---- ① 上游口径 + 未裁定 ---------------------------------------------
    testcase upstream_and_verdict_words_stripped:
        assert eval "上游" not in hs_player_text("——上游多解并存，未裁定。")
        assert eval "裁定" not in hs_player_text("——上游多解并存，未裁定。")
        assert eval "尚无定论" in hs_player_text("——上游多解并存，未裁定。")

    # ---- ② 待定/待查 及其括注 ---------------------------------------------
    testcase pending_notes_removed:
        assert eval "下一批" not in hs_player_text("标注待定（下一批查证）。")
        assert eval "待定" not in hs_player_text("标注待定（下一批查证）。")
        assert eval "待查" not in hs_player_text("标注待查。")
        assert eval "尚无定论" in hs_player_text("标注待查。")

    # ---- ③ 「判定为弱」改成可读说法 ---------------------------------------
    testcase weak_judgement_readable:
        assert eval "判定为弱" not in hs_player_text("菅彦有作案机会，但上游判定为弱。")
        assert eval "未必充分" in hs_player_text("菅彦有作案机会，但上游判定为弱。")

    # ---- ④ 列表短标：研发分类不进 UI --------------------------------------
    testcase nature_short_label_is_neutral:
        assert eval "待补" not in hs_short_nature("⭕ 伪解答（孤儿待补）")
        # 括注不改变短标（⛔ 不锁死具体措辞，改词表时这行仍有效）
        assert eval hs_short_nature("⭕ 伪解答（孤儿待补）") == hs_short_nature("⭕ 伪解答")
        assert eval hs_short_nature("⭕ 伪解答") != ""