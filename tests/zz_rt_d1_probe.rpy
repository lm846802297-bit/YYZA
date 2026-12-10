# -*- coding: utf-8 -*-
# zz_rt_d1_probe.rpy —— MR_L1_001「九点前后」+ RT_d1「九点的发现」真机验证
# 由 tests/rt_d1.py 注入副本（YYZA 一字不改）。store 级断言探针（沿用 rt_week_persistent.py 手法）：
#   在真机 Ren'Py store 内直接调用 mr_*/rt_* 引擎公开 API，结果写 rt_d1_results.txt，然后 renpy.quit()。
# 覆盖（本探针只测 RT_d1/MR_L1_001 的运行时正确性，不碰 d3/d5/d6/L3/U2/U4）：
#   · B1 MR_L1_001 数据完整性（id/name/layer/week_lock/requires/fragments/canonical/奖励）
#   · B2 RT_d1_sequence 数据完整性（id/name/week_lock/requires/evidence_sid/targets/overturn/reconclusion/奖励）
#   · B3 门控行为（周目门 + C_九点的发现 前置齐 → rt_available_ids / rt_has_any）
#   · B4 MR_L1_001 判定路径（mr_try_arrange：书写序失败 / 正确序 exact / 幂等 / 发 C_九点的发现）
#   · B5 RT_d1 判定路径（rt_try_retrial_lines：书写序失败 / 正确序+错击穿 partial / 正确序+对击穿 exact / 幂等 / 发 C_重审_d1）
#   · B6 触发接线（call rt_trigger_dlc → rt_pending_notify=True）
# 说明：B4 用 mr_try_arrange(id 版，探针可触及引擎内部)；B5 用 rt_try_retrial_lines(line 版，UI 同路径)。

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
    _RT_LOG = []

    def _ck(name, cond):
        _RT_LOG.append(("PASS" if cond else "FAIL") + " | " + name)

    def _lines_by_id(sid):
        """id → line 映射（探针内部用；读 MEMORY_SCENARIOS 原始配置）。"""
        _cfg = MEMORY_SCENARIOS.get(sid) or {}
        _out = {}
        for _f in _cfg.get("fragments", []):
            _out[_f.get("id")] = _f.get("line", "")
        return _out

    def _ids_in_order(sid, order_ids):
        """按 canonical id 序取 line 列表（给 rt_try_retrial_lines 用）。"""
        _m = _lines_by_id(sid)
        return [_m.get(_i, "") for _i in order_ids if _m.get(_i)]

label splashscreen:
    python:
        # ---- 归零到已知状态 ----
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

        # ============================================================
        # B1 · MR_L1_001 数据完整性
        # ============================================================
        _m1 = MEMORY_SCENARIOS.get("MR_L1_001")
        _ck("B1 MR_L1_001 存在", _m1 is not None)
        if _m1:
            _ck("B1 name=九点前后", _m1.get("name") == "九点前后")
            _ck("B1 layer=1", _m1.get("layer") == 1)
            _ck("B1 week_lock=1", _m1.get("week_lock") == 1)
            _ck("B1 requires=[H01,H03]", _m1.get("requires_clues") == ["H01", "H03"])
            _frags = _m1.get("fragments", [])
            _ck("B1 fragments 数量=4", len(_frags) == 4)
            _ids = [f.get("id") for f in _frags]
            _ck("B1 fragments ids=[F1,F2,F3,F4]", set(_ids) == {"F1", "F2", "F3", "F4"})
            _lines = [f.get("line", "") for f in _frags]
            _ck("B1 fragments line 非空", all(_l.strip() for _l in _lines))
            _ck("B1 fragments line 互不重复", len(set(_lines)) == len(_lines))
            _canon = _m1.get("canonical_orders", [])
            _ck("B1 canonical_orders 含 [F1,F2,F3,F4]",
                _canon == [["F1", "F2", "F3", "F4"]])
            # 书写序 vs canonical 保序比（应 0.333，非 exact —— 书写序不可直接过关）
            _frac, _ex = mr_concordance_best(_ids, _canon)
            _ck("B1 书写序 concordance=0.333 非 exact", abs(_frac - 0.333) < 0.01 and not _ex)
            _ck("B1 reward_clue=C_九点的发现", _m1.get("reward_clue") == "C_九点的发现")
            _ck("B1 reward_exp=45", _m1.get("reward_exp") == 45)

        # ============================================================
        # B2 · RT_d1_sequence 数据完整性
        # ============================================================
        _r1 = RETRIAL_UNITS.get("RT_d1_sequence")
        _ck("B2 RT_d1_sequence 存在", _r1 is not None)
        if _r1:
            _ck("B2 name=九点的发现", _r1.get("name") == "九点的发现")
            _ck("B2 week_lock=2", _r1.get("week_lock") == 2)
            _ck("B2 requires=[C_九点的发现]", _r1.get("requires_clues") == ["C_九点的发现"])
            _ck("B2 evidence_sid=MR_d1_retrial", _r1.get("evidence_sid") == "MR_d1_retrial")
            _tg = _r1.get("targets", [])
            _ck("B2 targets 恰1条且含『偶然』",
                len(_tg) == 1 and "偶然" in (_tg[0].get("claim", "") if _tg else ""))
            _ops = _r1.get("overturn_points", [])
            _ck("B2 overturn_points=3", len(_ops) == 3)
            _correct = [op for op in _ops if op.get("correct")]
            _ck("B2 恰1 correct 且为 OP1",
                len(_correct) == 1 and _correct[0].get("id") == "OP1")
            _ck("B2 reconclusion=『不是偶然。』",
                _r1.get("reconclusion") == "伊都的尸体在九点被发现，不是偶然。")
            _ck("B2 reward_clue=C_重审_d1", _r1.get("reward_clue") == "C_重审_d1")
            _ck("B2 reward_exp=60", _r1.get("reward_exp") == 60)
            _ck("B2 rt_is_reserved=False", rt_is_reserved("RT_d1_sequence") is False)
            _ck("B2 rt_display_name=九点的发现", rt_display_name("RT_d1_sequence") == "九点的发现")

        # ============================================================
        # B3 · 门控行为（周目门 + C_九点的发现 前置）
        # ============================================================
        # 一周目：week_lock 2 > 1 → 不满足
        store.week_count = 1
        _ck("B3 一周目 rt_requirements_met=False", rt_requirements_met("RT_d1_sequence") is False)
        # 二周目但无前置 → 仍不满足
        store.week_count = 2
        _ck("B3 二周目无前置 rt_requirements_met=False", rt_requirements_met("RT_d1_sequence") is False)
        _ck("B3 二周目无前置 rt_available_ids 不含 RT_d1_sequence",
            "RT_d1_sequence" not in rt_available_ids())
        # 二周目 + 前置齐 → 满足
        add_clue("C_九点的发现")
        _ck("B3 二周目+前置 rt_requirements_met=True", rt_requirements_met("RT_d1_sequence") is True)
        _ck("B3 rt_is_available=True", rt_is_available("RT_d1_sequence") is True)
        _ck("B3 rt_available_ids 含 RT_d1_sequence",
            "RT_d1_sequence" in rt_available_ids())
        _ck("B3 rt_has_any=True", rt_has_any() is True)
        # 前置线索真的进 collected
        _ck("B3 has(C_九点的发现)=True", has("C_九点的发现") is True)

        # ============================================================
        # B4 · MR_L1_001 判定路径（mr_try_arrange）
        # ============================================================
        # MR_L1_001 门控：layer=1, week_lock=1, requires H01+H03 → 置齐
        store.week_count = 1
        store.layer = 1
        add_clue("H01")
        add_clue("H03")
        _ck("B4 mr_requirements_met=True", mr_requirements_met("MR_L1_001") is True)

        # 书写序 [F2,F4,F3,F1]（=mr_fragment_ids 顺序）→ failed
        _w_order = mr_fragment_ids("MR_L1_001")
        _res = mr_try_arrange("MR_L1_001", _w_order)
        _ck("B4 书写序→failed", _res.get("verdict") == "failed" and not _res.get("success"))

        # 正确序 [F1,F2,F3,F4] → exact + 发奖
        _exp_before = store.investigation_exp
        _res = mr_try_arrange("MR_L1_001", ["F1", "F2", "F3", "F4"])
        _ck("B4 正确序→exact", _res.get("verdict") == "exact" and _res.get("success"))
        _ck("B4 exact 发 C_九点的发现", has("C_九点的发现") is True)
        _ck("B4 exact 发 exp45", store.investigation_exp == _exp_before + 45)
        _ck("B4 completed_memory_scenarios 含 MR_L1_001",
            "MR_L1_001" in completed_memory_scenarios)
        _ck("B4 mr_is_completed=True", mr_is_completed("MR_L1_001") is True)

        # 幂等：再次提交 → invalid（已做过）
        _res = mr_try_arrange("MR_L1_001", ["F1", "F2", "F3", "F4"])
        _ck("B4 幂等→invalid", _res.get("verdict") == "invalid" and not _res.get("success"))

        # ============================================================
        # B5 · RT_d1 判定路径（rt_try_retrial_lines，UI 同路径）
        # ============================================================
        # RT_d1 门控：week_lock=2, requires C_九点的发现（B4 已发）。
        # 证据 MR_d1_retrial 门控：layer=5, week_lock=2, requires R11/R12/R13 → 置齐。
        store.week_count = 2
        store.layer = 5
        add_clue("R11")
        add_clue("R12")
        add_clue("R13")
        _ck("B5 rt_requirements_met=True", rt_requirements_met("RT_d1_sequence") is True)

        # 证据碎片 line（UI 安全视图顺序＝书写序 [E2,E1,E3]）
        _ev_lines = rt_evidence_lines("RT_d1_sequence")
        _ck("B5 证据碎片=3", len(_ev_lines) == 3)
        _ck("B5 evidence_sid=MR_d1_retrial", rt_evidence_sid("RT_d1_sequence") == "MR_d1_retrial")

        # 书写序 + 正确击穿 OP1 → failed（排序未过）
        _res = rt_try_retrial_lines("RT_d1_sequence", _ev_lines, "OP1")
        _ck("B5 书写序→failed", _res.get("verdict") == "failed" and not _res.get("success"))

        # 正确序 [E1,E3,E2] + 错击穿 OP2 → partial（排序过、击穿错）
        _correct_lines = _ids_in_order("MR_d1_retrial", ["E1", "E3", "E2"])
        _res = rt_try_retrial_lines("RT_d1_sequence", _correct_lines, "OP2")
        _ck("B5 正确序+错击穿→partial", _res.get("verdict") == "partial" and not _res.get("success"))

        # 正确序 + 正确击穿 OP1 → exact + 发奖
        _total_before = int(getattr(persistent, "total_retrials_completed", 0) or 0)
        _exp_before = store.investigation_exp
        _res = rt_try_retrial_lines("RT_d1_sequence", _correct_lines, "OP1")
        _ck("B5 正确序+对击穿→exact", _res.get("verdict") == "exact" and _res.get("success"))
        _ck("B5 exact 发 C_重审_d1", has("C_重审_d1") is True)
        _ck("B5 exact 发 exp60", store.investigation_exp == _exp_before + 60)
        _ck("B5 total_retrials_completed+1",
            int(getattr(persistent, "total_retrials_completed", 0) or 0) == _total_before + 1)
        _ck("B5 completed_retrials 含 RT_d1_sequence",
            "RT_d1_sequence" in completed_retrials)
        _ck("B5 rt_is_completed=True", rt_is_completed("RT_d1_sequence") is True)
        _ck("B5 rt_is_available=False", rt_is_available("RT_d1_sequence") is False)
        _ck("B5 重结文本=『不是偶然。』", rt_reconclusion("RT_d1_sequence") == "伊都的尸体在九点被发现，不是偶然。")
        _ck("B5 击穿选项=3", len(rt_overturn_options("RT_d1_sequence")) == 3)

        # 幂等：再次提交 → invalid（已做过）
        _res = rt_try_retrial_lines("RT_d1_sequence", _correct_lines, "OP1")
        _ck("B5 幂等→invalid", _res.get("verdict") == "invalid" and not _res.get("success"))

        # ============================================================
        # B6 · 触发接线（call rt_trigger_dlc → rt_pending_notify=True）
        # ============================================================

    # B6：真机调用入口 label（验证 retrial_triggers.rpy 接线无运行时错误）
    $ store.rt_pending_notify = False
    call rt_trigger_dlc
    python:
        _ck("B6 call rt_trigger_dlc → rt_pending_notify=True", store.rt_pending_notify is True)

        # ---- 写结果 ----
        _out = _os.path.join(config.basedir, "rt_d1_results.txt")
        with open(_out, "w", encoding="utf-8") as _f:
            _f.write("\n".join(_RT_LOG) + "\n")

    $ renpy.quit()
