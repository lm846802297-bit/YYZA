# O01/O02 · 并读配对、按案计数与玩家文本清洗的等价性和性能护栏
#   交接文档 O01 的验收点：合并计算后，列表/详情的 ⚡ 标记与逐卡自算必须完全一致；
#   O02 的按案计数也必须与逐案重算一致。2026-12-17 引擎内复测发现卡面文本清洗是
#   比聚合函数更大的重复热点，因此固化纯文本缓存命中与宽松耗时上限。
#   ⛔ 本文件只读卡库与统计函数，不写卡库、不改剧情。

label dot_conflict_pairs_equivalence:
    $ main_menu = False
    $ hs_results = {}
    $ hs_retries = {}
    $ store.n4_identified = True
    $ set_layer(5)
    python:
        # 夹具：把全库 drive / 到场 / 单卡门控三类线索一次性给足，让卡真正可见
        #   （hs_main_results 只统计 hs_visible 的卡，不可见就等于没提交）。
        _all_clues = set()
        for _sid, _card in SOLUTION_CARDS.items():
            for _f in (_card.get("drive") or []):
                _all_clues.add(_f)
        for _need in HS_CASE_ARRIVAL.values():
            _all_clues.update(_need)
        for _g in HS_CARD_GATE.values():
            _all_clues.update(_g)
        store.collected = sorted(_all_clues)
        _vis = [s for s in SOLUTION_CARDS if hs_visible(s)]
        _sample = _vis[:204]
        # 全部压成「已驳回」：这是交接文档里最坏的一档（204 张 / 606 对）
        store.hs_results = {s: "rejected" for s in _sample}

    python:
        import time
        _t0 = time.perf_counter()
        _pairs = hs_conflict_pairs()
        _elapsed_ms = (time.perf_counter() - _t0) * 1000.0
        _sids_from_pairs = set()
        for _p in _pairs:
            _sids_from_pairs.update(_p)
        # O01 ① 集合视图 ≡ 逐对遍历（同一份 pairs 上两种写法必须同解）
        _mark_mismatch = []
        for _s in SOLUTION_CARDS:
            _via_pairs = hs_card_conflict_mark(_s, _pairs) == "⚡"
            if _via_pairs != (_s in _sids_from_pairs):
                _mark_mismatch.append(_s)
        # O01 ② 默认路径（每次自算）与缓存视图一致——抽样 3 张，避免 204 次重算拖慢用例
        _mark_default_mismatch = []
        for _s in _sample[:3]:
            if (hs_card_conflict_mark(_s) == "⚡") != (_s in _sids_from_pairs):
                _mark_default_mismatch.append(_s)
        # O01 ③ 同一状态两次计算必须同解（集合是 frozenset，可比）
        _pairs_again = hs_conflict_pairs()
        # O02 按案计数 ≡ 逐案重算
        _counts = hs_conflict_pair_counts(_pairs)
        _count_mismatch = []
        for _c in sorted(set(str(SOLUTION_CARDS[s].get("case")) for s in _sample)):
            if _counts.get(_c, 0) != len(hs_conflict_pairs(_c)):
                _count_mismatch.append(_c)
        _visible_n = len(_vis)
        _sample_n = len(_sample)

        # O02 文本投影：模拟手帐列表对标题与摘要的显示层清洗。先预热，再测稳态。
        def _project_visible_text():
            _chars = 0
            for _sid in _vis:
                _card = SOLUTION_CARDS[_sid]
                _chars += len(hs_player_title(_card.get("title", "")))
                _chars += len(hs_player_text(_card.get("summary", "")))
            return _chars

        for _warm_i in range(3):
            _text_chars = _project_visible_text()
        _text_cache_info_before = _hs_player_text_cached.cache_info()
        _text_t0 = time.perf_counter()
        _text_chars = _project_visible_text()
        _text_elapsed_ms = (time.perf_counter() - _text_t0) * 1000.0
        _text_cache_info_after = _hs_player_text_cached.cache_info()
        _text_cache_hits = _text_cache_info_after.hits - _text_cache_info_before.hits

        # 缓存只是包了一层纯函数；抽样与未缓存实现逐字一致，防止缓存键/类型包装改文案。
        _text_mismatch = []
        for _sid in _sample[:20]:
            _raw_summary = SOLUTION_CARDS[_sid].get("summary", "")
            if hs_player_text(_raw_summary) != _hs_player_text_uncached(str(_raw_summary)):
                _text_mismatch.append(_sid)

    "QA pairs measured"
    python:
        store.hs_results = {}
        store.collected = []
    "QA pairs done"
    return


testsuite dot_conflict_pairs:
    testcase pair_cache_matches_per_card_mark:
        run Start("dot_conflict_pairs_equivalence")
        advance until "QA pairs measured" timeout 40.0
        # 夹具有效性：204 张全部可见才是有意义的压力样本
        assert eval _sample_n == 204
        assert eval _visible_n >= 204
        # 配对非空，否则等价性断言是空转
        #   实测夹具：372 张可见、204 张已驳回、1059 对（比交接文档的 606 对更重）
        assert eval len(_pairs) >= 300
        assert eval not _mark_mismatch
        assert eval not _mark_default_mismatch
        assert eval _pairs == _pairs_again
        advance until "QA pairs done" timeout 20.0

    testcase per_case_counts_match_recompute:
        run Start("dot_conflict_pairs_equivalence")
        advance until "QA pairs measured" timeout 40.0
        assert eval not _count_mismatch
        # 计数总和应等于全量配对数（每对只属于一个案）
        assert eval sum(_counts.values()) == len(_pairs)
        advance until "QA pairs done" timeout 20.0

    testcase pair_lookup_stays_under_budget:
        run Start("dot_conflict_pairs_equivalence")
        advance until "QA pairs measured" timeout 40.0
        # 实测夹具（2026-12-15）：1059 对时单次 0.8 ms。上限给 100 ms（约 125 倍余量），
        #   只拦「退回三重循环」级别的退化，不拦机器差异与正常波动。
        #   真正的收益在界面侧：旧写法 204 行各算一次 = 每帧上百毫秒，现在整屏只算一次。
        assert eval _elapsed_ms < 100.0
        advance until "QA pairs done" timeout 20.0

    testcase player_text_projection_uses_pure_cache:
        run Start("dot_conflict_pairs_equivalence")
        advance until "QA pairs measured" timeout 40.0
        assert eval _text_chars > 0
        assert eval not _text_mismatch
        # 364 张可见卡的标题+摘要在预热后应大量命中缓存；阈值只拦缓存整体失效。
        assert eval _text_cache_hits >= len(_vis)
        # 2026-12-17 实测中位数约 1.4 ms；给慢机器与测试环境留足余量。
        assert eval _text_elapsed_ms < 50.0
        advance until "QA pairs done" timeout 20.0