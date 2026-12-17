# F02：仅记下念头不等于用证据检验；成就与案件进度共用 hs_tested 口径。
label dot_submission_stats:
    $ main_menu = False
    $ set_layer(0)
    python:
        _qa_saved_cards = dict(SOLUTION_CARDS)
        try:
            SOLUTION_CARDS.clear()
            for _qa_sid in ("ZZ-F02-A", "ZZ-F02-B", "ZZ-F02-C"):
                SOLUTION_CARDS[_qa_sid] = dict(
                    case="QAF",
                    fam="QA",
                    title="QA " + _qa_sid,
                    summary="QA fixture",
                    rebuttals=[],
                    drive=[],
                    layer=0,
                    status="QA fixture",
                )

            store.hs_results = {
                "ZZ-F02-A": "thought",
                "ZZ-F02-B": "thought",
                "ZZ-F02-C": "thought",
            }
            store.hs_achievements = {}
            store.hs_timeline = []
            store.hs_speed_records = []

            _qa_thought_stats = hs_stats()
            _qa_thought_progress = {
                _qa_row["case"]: _qa_row for _qa_row in hs_case_progress()
            }
            _qa_thought_new = hs_check_achievements()
            _qa_thought_achievements = set(store.hs_achievements)
            _qa_thought_tested = {
                _qa_sid: hs_tested(_qa_sid)
                for _qa_sid in ("ZZ-F02-A", "ZZ-F02-B", "ZZ-F02-C")
            }

            store.hs_results.update({
                "ZZ-F02-A": "partial",
                "ZZ-F02-B": "rejected",
                "ZZ-F02-C": "verified",
            })
            _qa_tested_stats = hs_stats()
            _qa_tested_progress = {
                _qa_row["case"]: _qa_row for _qa_row in hs_case_progress()
            }
            _qa_tested_new = hs_check_achievements()
            _qa_tested_achievements = set(store.hs_achievements)
            _qa_achievement_copy = {
                _qa_key: _ACHIEVEMENT_DEFS[_qa_key]["desc"]
                for _qa_key in ("first_doubt", "thorough", "cross_case", "perfect_case")
            }
        finally:
            SOLUTION_CARDS.clear()
            SOLUTION_CARDS.update(_qa_saved_cards)
    "QA submission stats"
    return


testsuite dot_submission_stats:
    testcase thought_is_not_evidence_test:
        run Start("dot_submission_stats")
        advance until "QA submission stats" timeout 12.0

        assert eval _qa_thought_stats["noted"] == 3
        assert eval _qa_thought_stats["submitted"] == 0
        assert eval _qa_thought_stats["rejected"] == 0
        assert eval _qa_thought_stats["verified"] == 0
        assert eval _qa_thought_progress["QAF"]["total"] == 3
        assert eval _qa_thought_progress["QAF"]["submitted"] == 0
        assert eval not any(_qa_thought_tested.values())
        assert eval not {
            "first_doubt", "thorough", "perfect_case", "cross_case"
        } & _qa_thought_achievements
        assert eval not {
            "first_doubt", "thorough", "perfect_case", "cross_case"
        } & set(_qa_thought_new)

        assert eval _qa_tested_stats["noted"] == 0
        assert eval _qa_tested_stats["submitted"] == 3
        assert eval _qa_tested_stats["rejected"] == 1
        assert eval _qa_tested_stats["verified"] == 1
        assert eval _qa_tested_progress["QAF"]["submitted"] == 3
        assert eval all(hs_tested(_sid) for _sid in (
            "ZZ-F02-A", "ZZ-F02-B", "ZZ-F02-C"
        ))
        assert eval {
            "first_doubt", "thorough", "perfect_case"
        } <= _qa_tested_achievements
        assert eval {
            "first_doubt", "thorough", "perfect_case"
        } <= set(_qa_tested_new)

        assert eval "证据" in _qa_achievement_copy["first_doubt"]
        assert eval "证据检验" in _qa_achievement_copy["thorough"]
        assert eval "证据检验" in _qa_achievement_copy["cross_case"]
        assert eval "证据检验" in _qa_achievement_copy["perfect_case"]
