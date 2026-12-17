# F03：卡库源文保留研发编号，但玩家面清洗后不得残留工艺词和删号断句。
label dot_player_copy:
    $ main_menu = False
    python:
        def _qa_card_text(sid, field, index=0):
            _card = SOLUTION_CARDS[sid]
            if field == "title":
                return hs_player_title(_card.get("title", ""))
            if field == "summary":
                return hs_player_text(_card.get("summary", ""))
            return hs_player_text(_card.get("rebuttals", [])[index])

        _qa_u3_f10 = _qa_card_text("U3-F10", "rebuttal")
        _qa_u2_m4 = _qa_card_text("U2-M4", "rebuttal")
        _qa_u4_e7 = _qa_card_text("U4-E7", "rebuttal")
        _qa_u6_e10 = _qa_card_text("U6-E10", "rebuttal")
        _qa_u2_m8_title = _qa_card_text("U2-M8", "title")
        _qa_u3_g12_summary = _qa_card_text("U3-G12", "summary")

        _qa_forbidden = (
            "咬合", "动机侧", "回指", "下一批查", "意象出处",
            "无层采用", "无任何层采用", "不得让答", "原作行号",
            "U3-P", "U2-F", "U4-P", "U6-P",
        )
        _qa_samples = {
            "U3-F10": _qa_u3_f10,
            "U2-M4": _qa_u2_m4,
            "U4-E7": _qa_u4_e7,
            "U6-E10": _qa_u6_e10,
            "U2-M8-title": _qa_u2_m8_title,
            "U3-G12-summary": _qa_u3_g12_summary,
        }
        _qa_bad_terms = []
        for _qa_name, _qa_text in _qa_samples.items():
            for _qa_term in _qa_forbidden:
                if _qa_term in _qa_text:
                    _qa_bad_terms.append((_qa_name, _qa_term, _qa_text))

    "QA player copy"
    return


testsuite dot_player_copy:
    testcase f03_cleaned_card_copy:
        run Start("dot_player_copy")
        advance until "QA player copy" timeout 12.0

        assert eval "香月的独白" in _qa_u3_f10
        assert eval "意象出处" not in _qa_u3_f10
        assert eval "动机侧" not in _qa_u3_f10

        assert eval "不在场证明" in _qa_u2_m4
        assert eval "不得让答" not in _qa_u2_m4
        assert eval "吻合" in _qa_u2_m4

        assert eval "案情用不上" in _qa_u4_e7
        assert eval "吻合" in _qa_u4_e7

        assert eval "书中没有对应事实支撑" in _qa_u6_e10
        assert eval "回指" not in _qa_u6_e10

        assert eval "动机侧" not in _qa_u2_m8_title
        assert eval "动机" in _qa_u2_m8_title
        assert eval "动机上的支点" in _qa_u3_g12_summary

        assert eval _qa_bad_terms == []
