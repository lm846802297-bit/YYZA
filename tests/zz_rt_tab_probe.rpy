# -*- coding: utf-8 -*-
# zz_rt_tab_probe.rpy —— notebook_3d「重审」页签真机渲染验证
# 由 tests/rt_tab.py 注入副本（YYZA 一字不改）。store 级断言探针：
#   在真机 Ren'Py store 内直接调 get_journal_pages()（页签构建纯函数）
#   + 渲染 notebook_3d_screen（二周目态）验证重审页签真机无 NameError，
#   结果写 rt_tab_results.txt，然后 renpy.quit()。
# 覆盖（只测「重审」页签——notebook_3d.rpy L561-573 条件页签 + L2764-2810 rt_retrial_list 渲染）：
#   · T1 二周目+前置齐 → rt_has_any()=True，rt_available_ids() 含 RT_d1_sequence
#   · T2 get_journal_pages() 返回 pages 含 title=重审/kicker=RETRIAL/content[0].type=rt_retrial_list
#   · T3 一周目态 → get_journal_pages() 不含重审页签（零吸引/零分母）
#   · T4 渲染 notebook_3d_screen（二周目态）→ 无 NameError（真机渲染，页签被构建）
#   · T5 rt_open_panel(RT_d1_sequence) → store.rt_viewing 设置 → retrial_panel 渲染无 NameError
#   · T6 rt_trigger_dlc → rt_pending_notify=True（toast 接线）

init -50 python:
    import os as _os
    # 清 persistent（不依赖磁盘残留，保证可重复）
    for _candidate in [
        _os.environ.get("RENPY_PATH_TO_SAVES", ""),
        _os.path.join(config.basedir, "saves"),
    ]:
        if _candidate and _os.path.exists(_candidate):
            for _f in _os.listdir(_candidate):
                if _f.startswith("persistent"):
                    try:
                        _os.remove(_os.path.join(_candidate, _f))
                    except Exception:
                        pass
    # 强制修正 persistent 类型（防 RevertableSet/numpy 兼容问题）
    _ps = persistent
    for _key in ("_seen_ever", "_seen_images", "_seen_audio"):
        try:
            _ps.__dict__[_key] = {}
        except Exception:
            setattr(_ps, _key, {})
    try:
        _ps.__dict__["_seen_translates"] = set()
    except Exception:
        setattr(_ps, "_seen_translates", set())

init python:
    import os as _os
    _TAB_LOG = []

    def _ck(name, cond):
        _TAB_LOG.append(("PASS" if cond else "FAIL") + " | " + name)

    def _reset_store():
        """归零到一周目已知态（无 completed_retrials、无 rt 前置线索）。"""
        store.week_count = 1
        store.layer = 0
        store.collected = []
        store.clue_order = []
        store.clue_meta = {}
        store.investigation_exp = 0
        try:
            completed_retrials.clear()
        except Exception:
            completed_retrials = set()
        try:
            completed_memory_scenarios.clear()
        except Exception:
            completed_memory_scenarios = set()
        store.mr_attempts = {}
        store.rt_attempts = {}
        store.rt_pending_notify = False
        store.mr_pending_notify = False
        store._mr_prev_available = set()

    def _find_page(pages, title):
        """在 get_journal_pages() 返回的 pages 里找指定 title 的页。"""
        for _p in pages:
            if _p.get("title") == title:
                return _p
        return None

label splashscreen:
    python:
        # ============================================================
        # T1 · 二周目+前置齐 → rt_has_any/rt_available_ids
        # ============================================================
        _reset_store()
        store.week_count = 2
        # 前置：RT_d1 的 requires = C_九点的发现（直接 add_clue，幂等）
        add_clue("C_九点的发现")
        _ck("T1 rt_has_any=True（二周目+前置齐）", rt_has_any() is True)
        _ck("T1 rt_available_ids 含 RT_d1_sequence",
            "RT_d1_sequence" in rt_available_ids())

        # ============================================================
        # T2 · get_journal_pages() 含重审页签
        # ============================================================
        _pages = get_journal_pages()
        _rt_page = _find_page(_pages, "重审")
        _ck("T2 重审页存在（title=重审）", _rt_page is not None)
        if _rt_page:
            _ck("T2 kicker=RETRIAL", _rt_page.get("kicker") == "RETRIAL")
            _ck("T2 side=front", _rt_page.get("side") == "front")
            _ct = _rt_page.get("content") or []
            _ck("T2 content[0].type=rt_retrial_list",
                bool(_ct) and _ct[0].get("type") == "rt_retrial_list")

        # ============================================================
        # T3 · 一周目态 → 无重审页签（零吸引/零分母）
        # ============================================================
        _reset_store()   # week_count=1，无前置
        _pages_w1 = get_journal_pages()
        _rt_page_w1 = _find_page(_pages_w1, "重审")
        _ck("T3 一周目无重审页签（零吸引）", _rt_page_w1 is None)

        # ============================================================
        # T4 · 渲染 notebook_3d_screen（二周目态）→ 无 NameError
        # ============================================================
        _reset_store()
        store.week_count = 2
        add_clue("C_九点的发现")
        try:
            renpy.show_screen("notebook_3d_screen")
            _ck("T4 notebook_3d_screen 渲染成功（二周目态）", True)
        except Exception as _e:
            _ck("T4 notebook_3d_screen 渲染异常: %s" % _e, False)

        # ============================================================
        # T5 · rt_open_panel → retrial_panel 渲染
        # ============================================================
        try:
            rt_open_panel("RT_d1_sequence")
            _ck("T5 rt_viewing=RT_d1_sequence", store.rt_viewing == "RT_d1_sequence")
            renpy.show_screen("retrial_panel")
            _ck("T5 retrial_panel 渲染成功", True)
        except Exception as _e:
            _ck("T5 retrial_panel 渲染异常: %s" % _e, False)

    # ============================================================
    # T6 · rt_trigger_dlc → rt_pending_notify（label 级 call）
    # ============================================================
    $ _reset_store()
    $ store.week_count = 2
    $ add_clue("C_九点的发现")
    $ store.rt_pending_notify = False
    call rt_trigger_dlc
    $ _ck("T6 call rt_trigger_dlc → rt_pending_notify=True", store.rt_pending_notify is True)

    # ---- 写结果 ----
    python:
        _out = _os.path.join(config.basedir, "rt_tab_results.txt")
        with open(_out, "w", encoding="utf-8") as _f:
            _f.write("\n".join(_TAB_LOG) + "\n")

    $ renpy.quit()
