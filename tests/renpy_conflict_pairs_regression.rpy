# O01 · 并读配对的「一次计算、多处共用」等价性与性能护栏（2026-12-15）
#   交接文档 O01 的验收点：合并计算后，列表/详情的 ⚡ 标记与逐卡自算必须完全一致；
#   O02 的按案计数也必须与逐案重算一致。另加一条宽松耗时上限，防未来退回三重循环。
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