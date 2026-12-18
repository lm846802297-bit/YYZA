# QA59 · 共犯矩阵手帐入口的真实揭示门控（2026-12-18）
#   旧实现只判断静态数据表非空，导致最小首日状态也出现“共犯可行性”等入口。
#   本套件只构造隔离内存状态并调用查询/页面构造函数，不推进剧情、不写存档。

init 900 python:
    def qa59_page_by_title(pages, title):
        for page in pages or []:
            if page.get("title") == title:
                return page
        return None


label dot_qa59_matrix_entries:
    $ main_menu = False
    $ preferences.text_size_scale = 1.0
    $ week_count = 1
    $ n4_identified = False
    $ persistent.achieved_endings = []
    $ persistent.max_layer_ever = 1
    $ persistent.week_ever_reached = 1

    $ set_story_day(1)
    $ set_layer(1)

    $ collected = []
    $ clue_order = []
    $ clue_meta = {}
    $ hidden_clue_ids = []
    $ hidden_clue_positions = {}
    $ timeline_marks = {1: {0: True, 1: True}}
    $ notebook_timeline_beats = ()
    $ revealed_units = []

    $ journal_day_filter = -1
    $ journal_status_filter = -1
    $ journal_sel_clue = None
    $ journal_sel_node = None
    $ journal_closed = False
    $ journal_flipping = False
    $ journal_current = 0
    $ _journal_pages_cache = None
    $ _journal_pages_cache_key = None

    python:
        for _qa59_cid in ("H01", "H06", "H20"):
            add_clue(_qa59_cid)

        store._qa59_co_layer0 = co_conspiracy_has_visible_edge(0)
        store._qa59_co_layer1 = co_conspiracy_has_visible_edge(1)
        store._qa59_units_empty = sorted(unit2d_visible_units())

        _qa59_pages_before_unit = get_journal_pages()
        _qa59_co_page_before = qa59_page_by_title(_qa59_pages_before_unit, "共犯潜力")
        _qa59_unit_page_before = qa59_page_by_title(_qa59_pages_before_unit, "共犯可行性")
        store._qa59_co_entry_before = (
            _qa59_co_page_before.get("content", [{}])[0].get("type")
            if _qa59_co_page_before else None
        )
        store._qa59_co_kicker_before = (
            _qa59_co_page_before.get("kicker") if _qa59_co_page_before else None
        )
        store._qa59_unit_absent_before = _qa59_unit_page_before is None

        unit2d_reveal_unit(1)
        store._qa59_units_u1 = sorted(unit2d_visible_units())
        store._journal_pages_cache = None
        store._journal_pages_cache_key = None

        _qa59_pages_after_unit = get_journal_pages()
        _qa59_unit_page_after = qa59_page_by_title(_qa59_pages_after_unit, "共犯可行性")
        store._qa59_unit_entry_after = (
            _qa59_unit_page_after.get("content", [{}])[0].get("type")
            if _qa59_unit_page_after else None
        )
        store._qa59_unit_kicker_after = (
            _qa59_unit_page_after.get("kicker") if _qa59_unit_page_after else None
        )

        # U4 还要等 H10；U6 还要等第六天身份揭示。
        store.revealed_units = [4]
        store._qa59_u4_without_h10 = sorted(unit2d_visible_units())
        add_clue("H10")
        store._qa59_u4_with_h10 = sorted(unit2d_visible_units())

        store.revealed_units = [6]
        store._qa59_u6_before_identity = sorted(unit2d_visible_units())
        store.notebook_timeline_beats = ("d6_identity_revealed",)
        store._qa59_u6_after_identity = sorted(unit2d_visible_units())

    "QA59 matrix gates done"
    return


testsuite dot_qa59_matrix_entry_suite:
    testcase notebook_entries_follow_actual_reveals:
        run Start("dot_qa59_matrix_entries")
        advance until "QA59 matrix gates done" timeout 20.0

        assert eval not _qa59_co_layer0
        assert eval _qa59_co_layer1
        assert eval _qa59_units_empty == []

        assert eval _qa59_co_entry_before == "co_conspiracy_entry"
        assert eval _qa59_co_kicker_before == "卷二 · 共谋"
        assert eval _qa59_unit_absent_before

        assert eval _qa59_units_u1 == [1]
        assert eval _qa59_unit_entry_after == "unit2d_entry"
        assert eval _qa59_unit_kicker_after == "卷二 · 可行性"

        assert eval _qa59_u4_without_h10 == []
        assert eval _qa59_u4_with_h10 == [4]
        assert eval _qa59_u6_before_identity == []
        assert eval _qa59_u6_after_identity == [6]
