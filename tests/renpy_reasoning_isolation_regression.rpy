# 用独立 Ren'Py 副本运行。跨案统计须与《鸦》的卡片和主线的反思分离。
label dot_bird_isolated:
    $ main_menu = False
    $ set_layer(4)
    $ nohu_enter()
    $ nohu_chapter = next(i for i, chapter in enumerate(NOHU_CHAPTERS) if chapter["key"] == "ch26")
    $ persistent.pb_self_overturns = 0
    $ persistent.unlocked_achievements = []
    $ nohu_clues = []
    $ hs_submit_bird("C1-A5")
    "QA bird thought"
    $ nohu_clues = ["N08"]
    $ hs_submit_bird("C1-A5")
    $ hs_submit_bird("C1-A5")
    $ hs_submit_bird("C1-A2")
    $ prepare_elimination_trace()
    $ hs_check_achievements()
    "QA bird rejected"
    $ collected = []
    $ hs_submit_ui("U1-B4")
    $ collected = list(SOLUTION_CARDS["U1-B4"]["drive"])
    $ hs_submit_ui("U1-B4")
    $ hs_submit_ui("U1-B4")
    $ prepare_elimination_trace()
    "QA main rejected"
    return

label dot_ai_reasoning_isolation:
    $ main_menu = False
    $ set_layer(4)
    $ hs_style_label = ""
    $ hs_achievements = {}
    $ hs_results = {}
    $ _qa_ai_empty = _ai_reasoning_block("mock")
    $ hs_results = {"C1-A1": "rejected"}
    $ _qa_ai_bird_only = _ai_reasoning_block("mock")
    $ hs_results = {"U1-B4": "rejected"}
    $ _qa_ai_main_only = _ai_reasoning_block("mock")
    $ hs_results = {"U1-B4": "rejected", "C1-A1": "rejected"}
    $ _qa_ai_mixed = _ai_reasoning_block("mock")
    "QA AI reasoning isolation"
    return

label dot_case_comparison:
    $ main_menu = False
    $ set_story_day(8)
    $ set_layer(5)
    # P-P2 的现行 drive 为 H31/R19/R20/R21/U06；缺 H31/R19 时只能 partial。
    $ collected = ["H20", "H21", "R09", "R10", "R11", "H05", "H33", "H30", "R20", "R21", "U06", "R31", "H09", "H14", "H31", "R19"]
    $ _qa_match = rc_try_complete("RC_L4_001", ["H21", "H20", "R09"])
    $ hs_submit_ui("U1-C1")
    $ hs_submit_ui("U3-E1")
    "QA unrelated cases"
    $ hs_submit_ui("U7-M7")
    $ hs_submit_ui("U7-M6")
    "QA one comparison"
    $ hs_submit_ui("P-P2")
    # F01 修正真实 drive 后，P-P2 不再与 U1-C1 共享 H20；跨案图阈值改用隔离合成边验证，
    # 不为凑旧测试把已纠正的线索映射改回去。
    python:
        collected.append("QA_CROSS_CLUE")
        SOLUTION_CARDS["ZZ-QA-CROSS-V"] = dict(case="QAV", fam="QA", title="QA verified", summary="QA", rebuttals=[], drive=["QA_CROSS_CLUE"], layer=0, status="QA fixture")
        SOLUTION_CARDS["ZZ-QA-CROSS-R"] = dict(case="QAR", fam="QA", title="QA rejected", summary="QA", rebuttals=[], drive=["QA_CROSS_CLUE"], layer=0, status="QA fixture")
        hs_results["ZZ-QA-CROSS-V"] = "verified"
        hs_results["ZZ-QA-CROSS-R"] = "rejected"
        hs_check_achievements()
    "QA second comparison"
    return

label dot_reject_supports:
    $ main_menu = False
    $ set_story_day(8)
    $ set_layer(5)
    # P-P7 的可见门是动态「未解之物全集」；只并各卡 drive 不能替代该集合。
    $ collected = list({d for c in SOLUTION_CARDS.values() if c.get("case") != "C1" for d in c.get("drive", [])} | {"R10"} | set(unresolved_clue_ids()))
    $ _qa_support_issues = [s for s in sorted(HS_SUPPORT_ONLY) if s not in SOLUTION_CARDS or hs_can_reject(s) or hs_submit(s)["result"] == "rejected"]
    "QA all supporting cards"
    python:
        for _qa_ref in REASON_REFLECTION_MAP:
            hs_submit_ui(_qa_ref)
    "QA all reflections"
    return

testsuite dot_reasoning_isolation:
    testcase bird_records:
        run Start("dot_bird_isolated")
        advance until "QA bird thought" timeout 12.0
        assert eval _bird_chapter() == 26 and hs_results["C1-A5"] == "thought"
        advance until "QA bird rejected" timeout 12.0
        assert eval hs_bird_last_result == "rejected" and hs_results["C1-A5"] == hs_results["C1-A2"] == "rejected"
        assert eval hs_retries["C1-A5"] == 1 and not hs_timeline_get()
        assert eval persistent.pb_self_overturns == 0 and "self_overturn" not in persistent.unlocked_achievements
        assert eval not hs_conflict_pairs() and not hs_retry_total() and not hs_achievements
        assert eval not hs_stats()["submitted"] and not hs_replay_summary()["timeline_count"]
        assert eval not hs_replay_summary()["rejected"] and not hs_case_graph()
        assert eval not any((elim_l1_count, elim_l3_count, elim_l4_count))
        assert eval "村中所见" not in "".join(hs_route_generate())
        advance until "QA main rejected" timeout 12.0
        assert eval persistent.pb_self_overturns == 1 and "self_overturn" in persistent.unlocked_achievements
        assert eval hs_retry_total() == hs_stats()["rejected"] == elim_l1_count == 1
        assert eval hs_replay_summary()["timeline_count"] == 1
    testcase ai_prompt_excludes_bird_records:
        run Start("dot_ai_reasoning_isolation")
        advance until "QA AI reasoning isolation" timeout 12.0
        assert eval _qa_ai_empty == _qa_ai_bird_only == ""
        assert eval _qa_ai_main_only == _qa_ai_mixed
        assert eval "1 个想法" in _qa_ai_main_only and "推翻" in _qa_ai_main_only
    testcase shared_evidence:
        run Start("dot_case_comparison")
        advance until "QA unrelated cases" timeout 12.0
        assert eval _qa_match["success"] and hs_results == {"U1-C1": "verified", "U3-E1": "rejected"}
        assert eval not hs_case_graph()
        advance until "QA one comparison" timeout 12.0
        assert eval hs_results["U7-M7"] == hs_results["U7-M6"] == "rejected"
        assert eval sum(e["type"] == "verified" for e in hs_case_graph()) == 1
        assert eval "contradiction_ender" not in hs_achievements
        advance until "QA second comparison" timeout 12.0
        assert eval hs_results["P-P2"] == "rejected"
        assert eval sum(e["type"] == "verified" for e in hs_case_graph()) == 2
        assert eval "contradiction_ender" in hs_achievements
        assert eval all(token not in "".join(hs_graph_connections_text()) for token in ("U1", "U7", "verified", "chain", "family"))
        assert eval "第一案" in "".join(hs_graph_connections_text()) and "第七案" in "".join(hs_graph_connections_text())
        assert eval "互相排斥" not in hs_combo_analyze(["U1-C1", "U1-C2"])["text"]
    testcase supports_and_reflections:
        run Start("dot_reject_supports")
        advance until "QA all supporting cards" timeout 15.0
        assert eval len(HS_SUPPORT_ONLY) >= 148 and not _qa_support_issues
        assert eval all(_sid in HS_SUPPORT_ONLY and hs_results.get(_sid) != "rejected" for _sid in ("U4-E7", "U4-E9", "U5-E6"))
        assert eval not hs_reveal_count and not hs_excluded
        advance until "QA all reflections" timeout 25.0
        assert eval len(REASON_REFLECTION_MAP) == 14 and set(hs_reflect_fired) == set(REASON_REFLECTION_MAP)
        assert eval all(has(d) for d in REASON_REFLECTION_MAP.values())
        assert eval not hs_reflection_review_pending() and not l5_p17_ready()

label dot_separate_suspects:
    $ main_menu = False
    $ set_story_day(3)
    $ collected = ["H08", "U14", "R20"]
    $ hs_submit_ui("U2-S1")
    "QA witness"
    $ set_story_day(8)
    $ set_layer(4)
    $ collected += ["H40", "H39"]
    $ hs_submit_ui("U2-S1")
    $ hs_submit_ui("U2-S9")
    "QA bag rebuttal"
    $ set_layer(5)
    $ collected += ["R14"]
    $ hs_submit_ui("U2-S2")
    "QA designer"
    return

label dot_kirie_chronology:
    $ main_menu = False
    $ set_story_day(5)
    $ collected = ["H10", "H56"]
    $ hs_submit_ui("U4-S5")
    "QA lakeshore"
    $ collected += ["H43"]
    $ hs_submit_ui("U4-S5")
    "QA coffin"
    return

label dot_hidden_card_copy:
    $ main_menu = False
    $ _qa_p13_summary = hs_player_text(SOLUTION_CARDS["P-P13"]["summary"])
    "QA hidden card copy"
    return

label dot_proof_player_copy:
    $ main_menu = False
    python:
        import re as _qa_re
        _qa_patterns = [
            r"§\s*[\d.]+",
            r"is_step|classified|NeverAdjudicated|falsification_pending|pending_attribution",
            r"(?<![A-Za-z0-9])L\d{3,5}",
            r"Day\s*\d+",
            r"\bF\d{1,2}\b",
            r"\bA-P-[A-Z]+\d+\b",
            r"\b[GT]\s*[-－]?\d{2,}\b",
            r"\bk\s*=",
            r"≥|≤|⇔",
            r"TODO|TBD|pending|unfalsifiable|refuted|boundary",
            r"判据|实装|投放|待补|待核|待审计|覆盖率",
            r"[（(]\s*[：:；;，,、]",
            r"[（(]\s*[）)]",
        ]
        _qa_compiled = [_qa_re.compile(_p) for _p in _qa_patterns]
        _qa_proof_bad = []
        for _qa_pid in sorted(SOLUTION_PROOFS):
            _qa_pf = SOLUTION_PROOFS[_qa_pid]
            _qa_fields = [
                ("title", solution_proof_player_step(_qa_pf.get("title", ""))),
                ("conclusion", solution_proof_player_conclusion(_qa_pf)),
            ]
            for _qa_key in ("axioms", "derivation"):
                for _qa_i, _qa_value in enumerate(_qa_pf.get(_qa_key, []) or []):
                    _qa_fields.append(("%s%d" % (_qa_key, _qa_i), solution_proof_player_text(_qa_value)))
            for _qa_i, _qa_value in enumerate(_qa_pf.get("steps", []) or []):
                _qa_fields.append(("steps%d" % _qa_i, solution_proof_player_step(_qa_value)))
            for _qa_key, _qa_value in (_qa_pf.get("symbols", {}) or {}).items():
                _qa_fields.append(("symbol_" + str(_qa_key), solution_proof_player_text(_qa_value)))
            for _qa_field, _qa_text in _qa_fields:
                if not _qa_text:
                    continue
                if _qa_text.count("■") > 1:
                    _qa_proof_bad.append((_qa_pid, _qa_field, "duplicate qed", _qa_text))
                for _qa_rx in _qa_compiled:
                    if _qa_rx.search(_qa_text):
                        _qa_proof_bad.append((_qa_pid, _qa_field, _qa_rx.pattern, _qa_text))
                        break
        _qa_a1 = solution_proof_player_conclusion(SOLUTION_PROOFS["A-P-A1"])
        _qa_c2 = solution_proof_player_conclusion(SOLUTION_PROOFS["A-P-C2"])
        _qa_f10 = solution_proof_player_conclusion(SOLUTION_PROOFS["A-P-F10"])
        _qa_f13 = solution_proof_player_conclusion(SOLUTION_PROOFS["A-P-F13"])
        _qa_f6 = solution_proof_player_conclusion(SOLUTION_PROOFS["A-P-F6"])
        _qa_x5 = solution_proof_player_text(SOLUTION_PROOFS["A-X5"]["axioms"][0])
        _qa_h17 = solution_proof_player_text(SOLUTION_PROOFS["H17"]["axioms"][1])
        _qa_b5_title = solution_proof_player_step(SOLUTION_PROOFS["A-P-B5"]["title"])
        _qa_g1_step = solution_proof_player_step(SOLUTION_PROOFS["A-P-G1"]["steps"][0])
    "QA proof player copy"
    return

label dot_card_copy_audit:
    $ main_menu = False
    python:
        import re as _qa_re_card
        _qa_card_patterns = [
            r"[：:＝是与同和为把将被对在从向及或]\s*（",
            r"它把的|它是的|为什么的|把的|[（(]\s*的",
            r"（\s*）|（\s+[^）]*）",
            r"与-[a-zA-Z]|与关系是竞争",
            r"不得入库|P 家族|M-\d+",
        ]
        _qa_card_rx = [_qa_re_card.compile(_p) for _p in _qa_card_patterns]
        _qa_card_bad = []
        for _qa_sid in sorted(SOLUTION_CARDS):
            _qa_c = SOLUTION_CARDS[_qa_sid]
            _qa_st = str(_qa_c.get("status", ""))
            if ("⛔" in _qa_st) or ("pending" in _qa_st) or ("not_implemented" in _qa_st):
                continue
            _qa_fields = [("summary", hs_player_text(_qa_c.get("summary", "")))]
            if hs_can_reject(_qa_sid):
                for _qa_i, _qa_rb in enumerate(_qa_c.get("rebuttals", []) or []):
                    _qa_fields.append(("r%d" % _qa_i, hs_player_text(_qa_rb)))
            for _qa_f, _qa_t in _qa_fields:
                if not _qa_t:
                    continue
                for _qa_rx in _qa_card_rx:
                    if _qa_rx.search(_qa_t):
                        _qa_card_bad.append((_qa_sid, _qa_f, _qa_rx.pattern, _qa_t[:120]))
                        break
        _qa_pp5 = hs_player_text(SOLUTION_CARDS["P-P5"]["rebuttals"][2])
        _qa_pp11 = hs_player_text(SOLUTION_CARDS["P-P11"]["summary"])
        _qa_u1p1 = hs_player_text(SOLUTION_CARDS["U1-P-01"]["rebuttals"][0])
        _qa_u6m4 = hs_player_text(SOLUTION_CARDS["U6-M4"]["summary"])
    "QA card copy audit"
    return

label dot_chain_proof_copy:
    $ main_menu = False
    python:
        import re as _qa_rc_re
        _qa_rc_bad = []
        _qa_rc_bad_rx = r"\(\s*[,，、；;:：]|（\s*[,，、；;:：]|（\s*）|它是的|它把的|为什么的|（\s*的|与-[a-zA-Z]|不得入库|P 家族|M-\d+"
        _qa_rc_plain_rx = r"(?<![相共参不])[与同和及或]\s*（|" + _qa_rc_bad_rx
        for _qa_cid in sorted(REASONING_CHAINS):
            _qa_cfg = REASONING_CHAINS[_qa_cid] or {}
            _qa_plain = [
                ("name", str(_qa_cfg.get("name", "") or "")),
                ("hint", hs_player_text(_qa_cfg.get("conclusion_hint") or _qa_cfg.get("hint") or "")),
                ("conclusion", hs_player_text(_qa_cfg.get("conclusion", ""))),
            ]
            for _qa_i, _qa_s in enumerate(_qa_cfg.get("steps", []) or []):
                _qa_plain.append(("steps%d" % _qa_i, hs_player_text(_qa_s)))
            for _qa_f, _qa_t in _qa_plain:
                if _qa_t and _qa_rc_re.search(_qa_rc_plain_rx, _qa_t):
                    _qa_rc_bad.append((_qa_cid, _qa_f, _qa_t[:100]))
            _qa_pf = _qa_cfg.get("proof", {}) or {}
            if not _qa_pf:
                continue
            _qa_syms = _qa_pf.get("symbols", {}) or {}
            _qa_pf_fields = [("proof_conclusion", solution_proof_player_conclusion(_qa_pf))]
            for _qa_k, _qa_v in _qa_syms.items():
                _qa_pf_fields.append(("symbol_%s" % _qa_k, rc_player_chain_proof_text(_qa_v, _qa_syms)))
            for _qa_key in ("axioms", "derivation"):
                for _qa_i, _qa_v in enumerate(_qa_pf.get(_qa_key, []) or []):
                    _qa_pf_fields.append(("%s%d" % (_qa_key, _qa_i), rc_player_chain_proof_text(_qa_v, _qa_syms)))
            for _qa_f, _qa_t in _qa_pf_fields:
                if not _qa_t:
                    continue
                if _qa_rc_re.search(_qa_rc_bad_rx, _qa_t) or _qa_t.count("（") != _qa_t.count("）") or _qa_t.count("■") > 1:
                    _qa_rc_bad.append((_qa_cid, _qa_f, _qa_t[:100]))
        _qa_rc_syms_l3 = REASONING_CHAINS["RC_L3_001"]["proof"]["symbols"]
        _qa_rc_l3 = [rc_player_chain_proof_text(_x, _qa_rc_syms_l3) for _x in REASONING_CHAINS["RC_L3_001"]["proof"]["derivation"]]
        _qa_rc_l3_ax = [rc_player_chain_proof_text(_x, _qa_rc_syms_l3) for _x in REASONING_CHAINS["RC_L3_001"]["proof"]["axioms"]]
        _qa_rc_l4p_syms = REASONING_CHAINS["RC_L4_005"]["proof"]["symbols"]
        _qa_rc_l4p = [rc_player_chain_proof_text(_x, _qa_rc_l4p_syms) for _x in REASONING_CHAINS["RC_L4_005"]["proof"]["axioms"]]
        _qa_rc_l4h_syms = REASONING_CHAINS["RC_L4_004"]["proof"]["symbols"]
        _qa_rc_l4h = [rc_player_chain_proof_text(_x, _qa_rc_l4h_syms) for _x in REASONING_CHAINS["RC_L4_004"]["proof"]["axioms"]]
        _qa_rc_l4h_dv = [rc_player_chain_proof_text(_x, _qa_rc_l4h_syms) for _x in REASONING_CHAINS["RC_L4_004"]["proof"]["derivation"]]
        _qa_rc_math = rc_player_chain_proof_text(REASONING_CHAINS["RC_L3_004"]["proof"]["symbols"]["D"], REASONING_CHAINS["RC_L3_004"]["proof"]["symbols"])
    "QA chain proof copy"
    return

label dot_pattern_line_copy:
    $ main_menu = False
    python:
        _qa_pl_all = {}
        for _qa_sid, _qa_c in SOLUTION_CARDS.items():
            if _qa_c.get("pattern_line"):
                _qa_pl_all[_qa_sid] = pt_player_line(_qa_c.get("pattern_line"))
    "QA pattern line copy"
    return

label dot_revisited_note_copy:
    $ main_menu = False
    python:
        _qa_rev_saved = dict(store.hs_excluded or {})
        _qa_rev_all = {}
        store.hs_excluded = {_qa_sid: "revisited" for _qa_sid in SOLUTION_CARDS}
        for _qa_sid in sorted(SOLUTION_CARDS):
            _qa_nt = hs_revisited_note(_qa_sid)
            if _qa_nt:
                _qa_rev_all[_qa_sid] = _qa_nt
        store.hs_excluded = _qa_rev_saved
    "QA revisited note copy"
    return

label dot_pattern_theatre_copy:
    $ main_menu = False
    python:
        _qa_pt_ids = [str(_qa_e[0] or "") for _qa_e in PATTERN_LINES]
        _qa_pt_titles = [hs_player_title(str(_qa_e or "")) for _qa_e in PATTERN_TITLES]
        _qa_pt_lines = [pt_player_line(_qa_e[1]) for _qa_e in PATTERN_LINES]
        _qa_pt_bad = []
        for _qa_t in _qa_pt_titles + _qa_pt_lines:
            if (not str(_qa_t).strip()) or ("TODO" in str(_qa_t)) or ("TBD" in str(_qa_t)):
                _qa_pt_bad.append(str(_qa_t))
    "QA pattern theatre copy"
    return

testsuite dot_card_sources:
    testcase separate_suspects:
        run Start("dot_separate_suspects")
        advance until "QA witness" timeout 12.0
        assert eval SOLUTION_CARDS["U2-S1"]["title"] == "静马" and "旅行包" in SOLUTION_CARDS["U2-S1"]["summary"]
        assert eval "香月" not in str(SOLUTION_CARDS["U2-S1"]) and "山部" in SOLUTION_CARDS["U2-S1"]["proposer"]
        assert eval hs_results["U2-S1"] == "partial" and not hs_revealed_rebuttals("U2-S1")[0]
        assert eval "U2-S2" in SOLUTION_CARDS and not hs_visible("U2-S2")
        advance until "QA bag rebuttal" timeout 12.0
        assert eval hs_results["U2-S1"] == "rejected" and "旅行包" in hs_revealed_rebuttals("U2-S1")[0][0]
        assert eval hs_results["U2-S9"] == "partial" and not hs_can_reject("U2-S9")
        assert eval not hs_visible("U2-S2")
        advance until "QA designer" timeout 12.0
        assert eval hs_visible("U2-S2") and SOLUTION_CARDS["U2-S2"]["title"] == "香月"
        assert eval "香月" in SOLUTION_CARDS["U2-S2"]["summary"] and "静马" not in str(SOLUTION_CARDS["U2-S2"])
        assert eval hs_results["U2-S2"] == "partial" and not hs_can_reject("U2-S2")

    testcase arrival_before_coffin:
        run Start("dot_kirie_chronology")
        advance until "QA lakeshore" timeout 12.0
        assert eval hs_results["U4-S5"] == "thought" and not hs_can_reject("U4-S5")
        assert eval "五个月" in SOLUTION_CARDS["U4-S5"]["summary"] and "时间不符" not in str(SOLUTION_CARDS["U4-S5"])
        advance until "QA coffin" timeout 12.0
        assert eval hs_drive_state("U4-S5") == "full" and hs_results["U4-S5"] == "partial"
        assert eval "U4-S5" not in hs_excluded and not hs_revealed_rebuttals("U4-S5")[0]
        assert eval not any(hs_can_reject(s) for s in ("U1-M7", "U3-W3", "U3-W4", "U3-W7", "U5-W2", "U7-E10", "U7-F2", "U7-F3", "U7-F5", "U7-F6"))

    testcase hidden_unlock_condition_uses_story_copy:
        run Start("dot_hidden_card_copy")
        advance until "QA hidden card copy" timeout 12.0
        assert eval "纹章" in _qa_p13_summary
        assert eval all(token not in _qa_p13_summary for token in ("≥10", ">=10", "10 种", "10种", "驳回数达到"))

    testcase proof_copy_has_no_internal_anchors:
        run Start("dot_proof_player_copy")
        advance until "QA proof player copy" timeout 12.0
        assert eval not _qa_proof_bad
        assert eval "L2343" not in _qa_a1 and "心智幼稚不警戒" in _qa_a1 and _qa_a1.count("■") == 1
        assert eval "原文就是预设计的自白级证据" in _qa_c2 and _qa_c2.count("■") == 1
        assert eval "与另一条线索共同合成不在场证明闭环" in _qa_f10
        assert eval "与另一项推论相同" in _qa_f13
        assert eval "支撑另一条判断：有马是介入者" in _qa_f6
        assert eval "（原文：" in _qa_x5 and "（：" not in _qa_x5
        assert eval "F7" not in _qa_h17 and "（：" not in _qa_h17
        assert eval "T13" not in _qa_b5_title and "雇凶" in _qa_b5_title
        assert eval "k=" not in _qa_g1_step and "日纱位" in _qa_g1_step


    testcase card_copy_has_no_stripped_id_holes:
        run Start("dot_card_copy_audit")
        advance until "QA card copy audit" timeout 15.0
        assert eval not _qa_card_bad
        assert eval "与（" not in _qa_pp11 and "它是的" not in _qa_pp11 and "它把的" not in _qa_pp11
        assert eval "两种读法的分歧" in _qa_pp5
        assert eval "模板照搬句式" not in _qa_u1p1 and "否定它的理由本身" in _qa_u1p1
        assert eval " vs " not in _qa_u6m4 and "名单上" in _qa_u6m4

    testcase chain_proof_copy_keeps_step_ids:
        run Start("dot_chain_proof_copy")
        advance until "QA chain proof copy" timeout 15.0
        assert eval not _qa_rc_bad
        assert eval "S1: B ∧ H (A1, A2, ∧引入)" in _qa_rc_l3
        assert eval "A1: B" in _qa_rc_l3_ax
        assert eval "A1: P1 ∧ P2 → I（错置是为身份不明）" in _qa_rc_l4p
        assert eval any("A2: H3 需要" in _x for _x in _qa_rc_l4h) and "这一条" not in " ".join(_qa_rc_l4h + _qa_rc_l4h_dv)
        assert eval "S1: H2 与 H3 都需要" in " ".join(_qa_rc_l4h_dv)
        assert eval "线径不超过孔径" in _qa_rc_math and "≤" not in _qa_rc_math

    testcase pattern_line_copy_is_clean:
        run Start("dot_pattern_line_copy")
        advance until "QA pattern line copy" timeout 12.0
        assert eval len(_qa_pl_all) == 10 and all(str(_v).strip() for _v in _qa_pl_all.values())
        assert eval "前四案他根本不在场" in _qa_pl_all["P-P1"] and "U-1" not in _qa_pl_all["P-P1"]
        assert eval "木更津代言" in _qa_pl_all["P-P5"] and "M-01" not in _qa_pl_all["P-P5"]
        assert eval "第三次错置" in _qa_pl_all["P-P8"] and "D-01" not in _qa_pl_all["P-P8"]
        assert eval "那条推理" in _qa_pl_all["P-P11"] and "L5" not in _qa_pl_all["P-P11"] and "第五层" not in _qa_pl_all["P-P11"]

    testcase revisited_note_copy_is_clean:
        run Start("dot_revisited_note_copy")
        advance until "QA revisited note copy" timeout 12.0
        assert eval len(_qa_rev_all) == 44 and all(str(_v).strip() for _v in _qa_rev_all.values())
        assert eval _qa_rev_all["P-P3"] == "——这个读法是错的。戒指是凶手放的。"
        assert eval "她们死在第六天" in _qa_rev_all["AP-A1"] and "后面还有三桩" in _qa_rev_all["AP-A1"]
        assert eval "始终没人开过" in _qa_rev_all["AP-X2"]
        assert eval "十部作品" in _qa_rev_all["AP-B2"]
        assert eval all("TODO" not in _v and "TBD" not in _v for _v in _qa_rev_all.values())

    testcase pattern_theatre_copy_is_clean:
        run Start("dot_pattern_theatre_copy")
        advance until "QA pattern theatre copy" timeout 12.0
        assert eval len(_qa_pt_titles) == 10 and len(_qa_pt_lines) == 10
        assert eval all(str(_x).strip() for _x in _qa_pt_ids) and all(str(_x).strip() for _x in _qa_pt_titles + _qa_pt_lines)
        assert eval not _qa_pt_bad
        assert eval _qa_pt_titles[0] == hs_player_title(SOLUTION_CARDS["P-P1"]["title"])
        assert eval _qa_pt_titles[7] == hs_player_title(SOLUTION_CARDS["P-P5"]["title"])
        assert eval "双胞胎共谋" in _qa_pt_titles[0] and "木更津代言" in _qa_pt_titles[7]
        assert eval all(("U-1" not in _x) and ("L5" not in _x) and ("M-01" not in _x) and ("D-01" not in _x) for _x in _qa_pt_lines)
