# F01 · 手帐卡可见性门控矩阵（2026-12-15）
#   交接文档 F01 的验收要求：分别验证「没有 / 部分 / 全部持有」与「相邻案件的无关证据」。
#   ⛔ 本文件只读 SOLUTION_CARDS 与 hs_visible／hs_drive_state，不写卡库、不改剧情。

label dot_card_gate_matrix:
    $ main_menu = False
    $ set_layer(5)
    $ hs_results = {}
    $ hs_retries = {}
    $ store.n4_identified = False
    $ collected = []
    python:
        # ① 一场戏都没看：每个案的全部卡都必须不可见
        _qa_arrival_without = {}
        for _case in HS_CASE_ARRIVAL:
            _qa_arrival_without[_case] = [
                s for s in SOLUTION_CARDS
                if str(SOLUTION_CARDS[s].get("case", "")) == _case and hs_visible(s)
            ]
    "QA gate arrival empty"
    python:
        # ② 只拿到「本案到场」那一条：该案必须至少放出一张（门确实开了）
        _qa_arrival_with = {}
        for _case, _need in HS_CASE_ARRIVAL.items():
            store.collected = list(_need)
            _qa_arrival_with[_case] = [
                s for s in SOLUTION_CARDS
                if str(SOLUTION_CARDS[s].get("case", "")) == _case and hs_visible(s)
            ]
    "QA gate arrival reached"

    # ③ 单卡点：U6-F1 要等 L4 揭示段的进度标记 R21
    $ store.collected = ["H12"]
    $ _qa_u6f1_gated = hs_visible("U6-F1")
    $ store.collected = ["H12", "R21"]
    $ _qa_u6f1_open = hs_visible("U6-F1")

    # ④ 单卡点：U7-E10（握刀的手）与 U7-F6（闭幕）各自等自己的事实
    $ store.collected = ["H50"]
    $ _qa_u7e10_gated = hs_visible("U7-E10")
    $ _qa_u7f6_gated = hs_visible("U7-F6")
    $ store.collected = ["H50", "R32"]
    $ _qa_u7e10_open = hs_visible("U7-E10")
    $ store.collected = ["H50", "R13"]
    $ _qa_u7f6_open = hs_visible("U7-F6")

    # ⑤ 答案卡：指认前不摊「谁是凶手」
    $ store.collected = ["H12"]
    $ store.n4_identified = False
    $ _qa_u6f2_before = hs_visible("U6-F2")
    $ store.n4_identified = True
    $ _qa_u6f2_after = hs_visible("U6-F2")
    $ store.n4_identified = False

    # QA56：七张直陈实施者的答案卡必须整体受 N4 亲口指认门，不能只保 U6-F2 单点。
    python:
        _qa_answer_all_ids = set(CLUES.keys()) | set(CLUES_H_NEW.keys()) | set(store.clue_meta.keys())
        store.collected = sorted(_qa_answer_all_ids)
        store.n4_identified = False
        _qa_answer_all_before = {_sid: hs_visible(_sid) for _sid in HS_ANSWER_CARDS}
        store.n4_identified = True
        _qa_answer_all_after = {_sid: hs_visible(_sid) for _sid in HS_ANSWER_CARDS}
        store.n4_identified = False

    # QA58：案别筛选签与可见卡同源。首日 H01/H06/H20 只应出现 U1 与 H06 drive 的 AP 伪解答；
    #   全线索到 L4 且未指认时，答案单卡隐藏不等于整案消失，U2–U7 筛选签仍须存在。
    $ set_layer(1)
    $ store.collected = ["H01", "H06", "H20"]
    $ _qa_available_day1 = hs_available_cases()
    python:
        _qa_qa58_all_ids = set(CLUES.keys()) | set(CLUES_H_NEW.keys()) | set(store.clue_meta.keys())
        set_layer(4)
        store.collected = sorted(_qa_qa58_all_ids)
        store.n4_identified = False
        _qa_available_l4_pre_identify = hs_available_cases()
        store.n4_identified = True
        _qa_available_l4_identified = hs_available_cases()
        store.n4_identified = False

    # ⑥ P 谱分层：说破主谋的几张压在 L5
    $ set_layer(4)
    $ store.collected = []
    $ _qa_pp1_l4 = hs_visible("P-P1")
    $ _qa_pp2_l4 = hs_visible("P-P2")
    $ _qa_pp5_l4 = hs_visible("P-P5")
    $ _qa_pp7_l4_partial = hs_visible("P-P7")
    $ _qa_pp11_l4 = hs_visible("P-P11")
    $ set_layer(5)
    $ _qa_pp1_l5 = hs_visible("P-P1")
    $ _qa_pp2_l5 = hs_visible("P-P2")
    $ _qa_pp5_l5 = hs_visible("P-P5")
    $ _qa_pp11_l5 = hs_visible("P-P11")
    $ store.collected = ["U01"]
    $ _qa_pp7_l5_partial = hs_visible("P-P7")
    $ store.collected = list(unresolved_clue_ids())
    $ _qa_pp7_l5_full = hs_visible("P-P7")

    # ⑦ 相邻案的无关证据：只持第一案线索，后期案一张都不许冒头
    $ store.collected = ["H01", "H02", "H03", "H04", "H05", "H06", "H07"]
    python:
        _qa_adjacent_leak = [
            s for s in SOLUTION_CARDS
            if str(SOLUTION_CARDS[s].get("case", "")) in ("U6", "U7") and hs_visible(s)
        ]
    "QA gate adjacent"

    # ⑧ drive 部分 / 全部：部分持有只能得「还差证据」，不得判完整驳回
    $ store.collected = ["R05"]
    $ _qa_drive_partial = hs_drive_state("U7-S2")
    $ store.collected = ["R05", "R06"]
    $ _qa_drive_full = hs_drive_state("U7-S2")

    # ⑨ F01 第二批：U5 三张便条卡改挂现场锦书 H52，不再误挂后期无关的 U01/U03/U93
    $ store.collected = ["U01", "U03", "U93"]
    $ _qa_u5_note_old = [hs_drive_state(s) for s in ("U5-E11", "U5-E12", "U5-F1")]
    $ store.collected = ["H52"]
    $ _qa_u5_note_h52 = [hs_drive_state(s) for s in ("U5-E11", "U5-E12", "U5-F1")]
    # ⑩ U5-F5/F6 卡面同样写着便条／袖兜细节，与 E11～F4 一起等 H52 到手才可见
    $ _qa_u5_note_ids = ("U5-E11", "U5-E12", "U5-F1", "U5-F2", "U5-F3", "U5-F4", "U5-F5", "U5-F6")
    $ store.collected = ["H11", "H45"]
    $ _qa_u5_note_before = [hs_visible(s) for s in _qa_u5_note_ids]
    $ store.collected = ["H11", "H45", "H52"]
    $ _qa_u5_note_after = [hs_visible(s) for s in _qa_u5_note_ids]
    $ store.collected = ["H11", "H45"]
    $ _qa_u5_note_after_rollback = [hs_visible(s) for s in _qa_u5_note_ids]

    # ⑪ F01 第四批：U5-F5/F6 上游明写「无独立判据」，不得被驳回；drive 应为便条 H52
    $ store.collected = ["H11", "H45", "H52", "R05", "R06"]
    $ _qa_u5_f5_rejectable = hs_can_reject("U5-F5")
    $ _qa_u5_f6_rejectable = hs_can_reject("U5-F6")
    $ _qa_u5_f5_drive = hs_drive_state("U5-F5")
    $ _qa_u5_f6_drive = hs_drive_state("U5-F6")
    $ _qa_u5_f5_submit = hs_submit("U5-F5")
    $ _qa_u5_f6_submit = hs_submit("U5-F6")

    # ⑫ F01 第五批：U5-E7/M4/M6/M8/W1 上游写无支撑／无文本判据／建议保留／待裁定，不得被驳回
    $ store.collected = ["H11", "H45", "H46", "R06", "R07"]
    $ _qa_u5_unfounded_ids = ("U5-E7", "U5-M4", "U5-M6", "U5-M8", "U5-W1")
    $ _qa_u5_unfounded_rejectable = [hs_can_reject(s) for s in _qa_u5_unfounded_ids]
    $ _qa_u5_unfounded_submit = [hs_submit(s)["result"] for s in _qa_u5_unfounded_ids]

    # ⑬ F01 第六批：跨案八张「无支撑」卡同样不得被驳回；U3-E9 改挂 H09、U6-E5 改挂 H48
    $ store.collected = ["H09"]
    $ _qa_u3e9_drive = hs_drive_state("U3-E9")
    $ store.collected = ["H48"]
    $ _qa_u6e5_drive = hs_drive_state("U6-E5")
    $ store.collected = ["H08", "H09", "H12", "H38", "H43", "H48", "H50", "H51", "R10", "U56", "U61"]
    $ _qa_unfounded_more_ids = ("U2-E6", "U2-G3", "U3-E7", "U3-E9", "U3-E12", "U4-E11", "U6-E5", "U6-E10")
    $ _qa_unfounded_more_rejectable = [hs_can_reject(s) for s in _qa_unfounded_more_ids]
    $ _qa_unfounded_more_submit = [hs_submit(s)["result"] for s in _qa_unfounded_more_ids if s != "U3-E12"]

    # ⑭ F01 第七批：U3-E12/G4 判定不投放应不可见；五张非独立答案/无支撑卡不得驳回；U3-F9→H09、U6-E10→H12
    $ store.collected = ["H08", "H09", "H11", "H38", "H41", "H50", "H52", "R06", "U56"]
    $ _qa_u3_not_deployed = [hs_visible(s) for s in ("U3-G1", "U3-E12", "U3-G4")]
    $ store.collected = ["H09"]
    $ _qa_u3f9_drive = hs_drive_state("U3-F9")
    $ store.collected = ["H12"]
    $ _qa_u6e10_drive = hs_drive_state("U6-E10")
    $ store.collected = ["H08", "H09", "H12", "H20", "H21", "H23", "H38", "R06", "U56"]
    $ _qa_more_support_ids = ("U2-F5", "U2-M12", "U2-M16", "U3-F9")
    $ _qa_more_support_rejectable = [hs_can_reject(s) for s in _qa_more_support_ids]
    $ _qa_more_support_submit = [hs_submit(s)["result"] for s in _qa_more_support_ids]

    # ⑮ F01 第八批：显式判定不投放卡应隐藏；U2-S13 应等 L4；六张叙述层卡不得驳回
    $ store.collected = ["H08", "H11", "H12", "H14", "H50", "R21"]
    $ _qa_not_deployed_more = [hs_visible(s) for s in ("U2-S11", "U2-S14", "U5-S8", "U6-F3", "U7-S1", "U7-S6")]
    $ store.collected = ["H08", "H05"]
    $ _qa_u2s13_before = hs_visible("U2-S13")
    $ store.collected = ["H08", "H05", "R21"]
    $ _qa_u2s13_after = hs_visible("U2-S13")
    $ store.collected = ["H11", "H12", "H14", "H40", "H50", "R10", "R12", "R13", "R21", "R25", "R26"]
    $ _qa_narrative_ids = ("U5-M9", "U6-F8", "U6-F10", "U6-M6", "U6-S6", "U7-M9")
    $ _qa_narrative_rejectable = [hs_can_reject(s) for s in _qa_narrative_ids]
    $ _qa_narrative_submit = [hs_submit(s)["result"] for s in _qa_narrative_ids]

    # ⑯ F01 第九批：U2-M15/U2-S5 可被驳回但玩家可见文本不得泄底或带研发备注；U2-W1/W2 不得被彻底驳回
    $ store.collected = ["H05"]
    $ _qa_u2m15_rejectable = hs_can_reject("U2-M15")
    $ _qa_u2m15_submit = hs_submit("U2-M15")
    $ _qa_u2m15_text = hs_player_text(" ".join(SOLUTION_CARDS["U2-M15"].get("rebuttals", [])))
    $ store.collected = ["H08", "U16"]
    $ _qa_u2s5_rejectable = hs_can_reject("U2-S5")
    $ _qa_u2s5_submit = hs_submit("U2-S5")
    $ _qa_u2s5_text = hs_player_text(" ".join(SOLUTION_CARDS["U2-S5"].get("rebuttals", [])))
    $ store.collected = ["H05", "H33"]
    $ _qa_b9_whys = [hs_can_reject(s) for s in ("U2-W1", "U2-W2")]
    $ _qa_b9_why_submit = [hs_submit(s)["result"] for s in ("U2-W1", "U2-W2")]

    # ⑰ F01 第十批：可驳回卡清洗后的反证不得残留研发措辞或残句
    python:
        _qa_b10_ids = ("U1-A13", "U2-G13", "U2-S3", "U4-M6", "U7-M6", "U7-M7", "AP-A1", "AP-C1", "AP-C2")
        _qa_b10_texts = {
            s: " ".join(hs_player_text(str(r)) for r in SOLUTION_CARDS[s].get("rebuttals", []))
            for s in _qa_b10_ids
        }

    # ⑱ F01 第十一批：U1 三张卡曾把下一节标题/备注吞进正文，修正解析边界后 drive 归位
    $ _qa_b11_a13 = list(SOLUTION_CARDS["U1-A13"]["drive"])
    $ _qa_b11_b1 = list(SOLUTION_CARDS["U1-B1"]["drive"])
    $ _qa_b11_b8 = list(SOLUTION_CARDS["U1-B8"]["drive"])
    $ _qa_b11_c15 = list(SOLUTION_CARDS["U1-C15"]["drive"])

    # ⑲ F01 第十二批：错配编号回归（drive 只留真实证据；可驳回卡不再被无关/可选线索卡住）
    $ _qa_b12_drive = {
        s: list(SOLUTION_CARDS[s]["drive"])
        for s in ("U1-B2", "U1-C1", "U1-C8", "U1-C9", "U1-M8", "U2-F2", "U5-F2",
                  "P-P4", "P-P5", "P-P5（P5-b）")
    }
    $ store.collected = ["H16"]
    $ _qa_b12_b2_submit = hs_submit("U1-B2")
    $ store.collected = ["H01", "H04", "H19"]
    $ _qa_b12_m8_submit = hs_submit("U1-M8")

    # ㉓ QA213：status 备注里的 ⛔（时序纪律／自造台词说明）不得被当成「不投放」而误隐藏
    $ store.collected = ["H01", "H04", "H11"]
    $ _qa_status_note_visible = (hs_visible("U1-M8"), hs_visible("U5-E2"))
    $ _qa_status_blocked_visible = [hs_visible(s) for s in ("U3-G1", "P-P12", "P-P10")]

    # ⑳ F01 第十三批：P 系列触发编号与运行时口径对齐（R08→R16、H30/H20/R20→H31/R19；P5 压在 L5）
    $ _qa_b13_drive = {
        s: list(SOLUTION_CARDS[s]["drive"])
        for s in ("P-P1", "P-P2", "P-P5", "P-P5（P5-b）", "P-P9", "P-P7")
    }

    # ㉑ QA 第十六批：真机走查发现「补可证伪伪解／不可证伪：／不可判定性表」残留玩家面
    python:
        _qa_b15_ids = ("U1-C14", "U2-F6", "U2-G13", "U3-F8", "P-P11")
        _qa_b15_texts = {
            s: " ".join(hs_player_text(str(r)) for r in SOLUTION_CARDS[s].get("rebuttals", []))
            for s in _qa_b15_ids
        }

    # ㉒ F01 第二十批：并悬／未收敛／叙述读法／证据错配卡，线索齐套也不能硬驳回。
    $ store.collected = ["H05", "H08", "H20", "H21", "H33", "H37", "U61"]
    $ _qa_b20_open_ids = ("U1-C5", "U2-W3", "U2-W7", "U2-F6", "U2-F7", "U2-G13", "U2-M13")
    $ _qa_b20_rejectable = [hs_can_reject(s) for s in _qa_b20_open_ids]
    $ _qa_b20_drive = {s: hs_drive_state(s) for s in _qa_b20_open_ids}
    $ _qa_b20_submit = [hs_submit(s)["result"] for s in _qa_b20_open_ids]
    "QA gate done"
    return


testsuite dot_card_gate:
    testcase arrival_blocks_whole_case:
        run Start("dot_card_gate_matrix")
        advance until "QA gate arrival empty" timeout 15.0
        assert eval all(len(v) == 0 for v in _qa_arrival_without.values())
        assert eval sorted(_qa_arrival_without) == ["U2", "U3", "U4", "U5", "U6", "U7"]
        advance until "QA gate arrival reached" timeout 15.0
        assert eval all(len(v) > 0 for v in _qa_arrival_with.values())

    testcase named_fact_gates_sensitive_cards:
        run Start("dot_card_gate_matrix")
        advance until "QA gate done" timeout 15.0
        assert eval not _qa_u6f1_gated and _qa_u6f1_open
        assert eval not _qa_u7e10_gated and _qa_u7e10_open
        assert eval not _qa_u7f6_gated and _qa_u7f6_open
        assert eval not _qa_u6f2_before and _qa_u6f2_after
        assert eval not any(_qa_answer_all_before.values())
        assert eval all(_qa_answer_all_after.values())
        assert eval _qa_available_day1 == ["U1", "AP"]
        assert eval all(_c in _qa_available_l4_pre_identify for _c in ("U1", "U2", "U3", "U4", "U5", "U6", "U7"))
        assert eval _qa_available_l4_pre_identify == _qa_available_l4_identified
        assert eval all(s == "none" for s in _qa_u5_note_old)
        assert eval all(s == "full" for s in _qa_u5_note_h52)
        assert eval not any(_qa_u5_note_before)
        assert eval all(_qa_u5_note_after)
        assert eval not any(_qa_u5_note_after_rollback)
        assert eval not _qa_u5_f5_rejectable and not _qa_u5_f6_rejectable
        assert eval _qa_u5_f5_drive == _qa_u5_f6_drive == "full"
        assert eval _qa_u5_f5_submit["result"] != "rejected" and _qa_u5_f6_submit["result"] != "rejected"
        assert eval not any(_qa_u5_unfounded_rejectable)
        assert eval all(r == "partial" for r in _qa_u5_unfounded_submit)
        assert eval _qa_u3e9_drive == _qa_u6e5_drive == "full"
        assert eval not any(_qa_unfounded_more_rejectable)
        assert eval all(r == "partial" for r in _qa_unfounded_more_submit)
        assert eval not any(_qa_u3_not_deployed)
        assert eval _qa_u3f9_drive == _qa_u6e10_drive == "full"
        assert eval not any(_qa_more_support_rejectable)
        assert eval all(r == "partial" for r in _qa_more_support_submit)
        assert eval not any(_qa_not_deployed_more)
        assert eval not _qa_u2s13_before and _qa_u2s13_after
        assert eval not any(_qa_narrative_rejectable)
        assert eval all(r == "partial" for r in _qa_narrative_submit)
        assert eval _qa_u2m15_rejectable
        assert eval _qa_u2m15_submit["result"] == "rejected"
        assert eval _qa_u2m15_text and "双头计" not in _qa_u2m15_text and "多侍摩" not in _qa_u2m15_text
        assert eval _qa_u2s5_rejectable
        assert eval _qa_u2s5_submit["result"] == "rejected"
        assert eval _qa_u2s5_text and "官方" not in _qa_u2s5_text and "共犯" not in _qa_u2s5_text
        assert eval not any(_qa_b9_whys)
        assert eval all(r == "partial" for r in _qa_b9_why_submit)
        assert eval all(_qa_b10_texts.values())
        assert eval not any(term in t for t in _qa_b10_texts.values() for term in ("本条为", "反证方向", "官方形态", "预设的作品分配表", "共犯机制", "咬合有趣", "无层采用", "太泛，更精确", "、的", "宪法 #3", "本作"))
        assert eval "密室" in _qa_b10_texts["U1-A13"] and "时间线" in _qa_b10_texts["U2-S3"]
        assert eval "预先排好" in _qa_b10_texts["AP-C1"] and "预先排好" in _qa_b10_texts["AP-C2"]
        assert eval _qa_b11_a13 == ["H20", "H21"]
        assert eval _qa_b11_b1 == ["H05", "H33"]
        assert eval _qa_b11_b8 == ["H04"]
        assert eval _qa_b11_c15 == []
        assert eval _qa_b12_drive["U1-B2"] == ["H16"]
        assert eval _qa_b12_b2_submit["result"] == "rejected"
        assert eval _qa_b12_drive["U1-C1"] == ["H21", "R09"]
        assert eval _qa_b12_drive["U1-C8"] == ["H25"]
        assert eval _qa_b12_drive["U1-C9"] == ["H26"]
        assert eval _qa_b12_drive["U1-M8"] == ["H01", "H04", "H19"]
        assert eval _qa_b12_m8_submit["result"] == "rejected"
        assert eval _qa_status_note_visible == (True, True)
        assert eval not any(_qa_status_blocked_visible)
        assert eval _qa_b12_drive["U2-F2"] == ["H08"]
        assert eval _qa_b12_drive["U5-F2"] == ["H45", "H52"]
        assert eval _qa_b12_drive["P-P4"] == ["H10", "H32", "R19", "R21", "R22"]
        assert eval _qa_b12_drive["P-P5"] == ["U51", "U52"]
        assert eval _qa_b12_drive["P-P5（P5-b）"] == ["U51", "U52"]
        assert eval _qa_b13_drive["P-P1"] == ["H13", "R14", "R16", "U06"]
        assert eval _qa_b13_drive["P-P2"] == ["H31", "R19", "R20", "R21", "U06"]
        assert eval _qa_b13_drive["P-P5"] == ["U51", "U52"]
        assert eval _qa_b13_drive["P-P5（P5-b）"] == ["U51", "U52"]
        assert eval _qa_b13_drive["P-P9"] == ["H24", "H29", "R03", "U03"]
        assert eval _qa_b13_drive["P-P7"] == ["H24", "H26", "R06"]
        assert eval not any(term in t for t in _qa_b15_texts.values() for term in ("补可证伪", "不可证伪", "不可判断性表", "不可判定性表", "设计意图", "文本内不可判定"))
        assert eval "不能据此排除：" in _qa_b15_texts["U1-C14"]
        assert eval all("另一种读法：" in _qa_b15_texts[s] for s in ("U2-F6", "U2-G13", "U3-F8"))
        assert eval "只是把原来的疑问换了一个说法" in _qa_b15_texts["P-P11"]
        assert eval not any(_qa_b20_rejectable)
        assert eval all(v == "full" for v in _qa_b20_drive.values())
        assert eval all(r == "partial" for r in _qa_b20_submit)

    testcase p_spectrum_waits_for_layer_five:
        run Start("dot_card_gate_matrix")
        advance until "QA gate done" timeout 15.0
        assert eval not (_qa_pp1_l4 or _qa_pp2_l4 or _qa_pp5_l4 or _qa_pp11_l4)
        assert eval _qa_pp1_l5 and _qa_pp2_l5 and _qa_pp5_l5 and _qa_pp11_l5
        assert eval not _qa_pp7_l4_partial and not _qa_pp7_l5_partial and _qa_pp7_l5_full
        assert eval _qa_drive_partial == "partial" and _qa_drive_full == "full"

    testcase adjacent_case_evidence_stays_closed:
        run Start("dot_card_gate_matrix")
        advance until "QA gate adjacent" timeout 15.0
        assert eval not _qa_adjacent_leak
        advance until "QA gate done" timeout 15.0