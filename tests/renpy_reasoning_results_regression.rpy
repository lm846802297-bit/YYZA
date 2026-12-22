# QA only. Run in an isolated Ren'Py copy.
label dot_chain_late:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(4)
    $ collected = ["H08"]
    $ hs_submit_ui("U2-E11")
    $ collected = ["H08", "H37", "H38"]
    $ _qa_late = rc_try_complete("RC_L3_006", ["H37", "H38"])
    "QA linked"
    $ hs_submit_ui("U2-E11")
    $ hs_submit_ui("U2-G4")
    "QA submitted again"
    return

label dot_chain_early:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(4)
    $ collected = ["H08", "H21", "H20", "R09", "H38", "U54"]
    $ hs_submit_ui("U1-C1")
    $ hs_submit_ui("U2-G14")
    "QA clues ready"
    $ _qa_key = rc_try_complete("RC_L4_001", ["H21", "H20", "R09"])
    $ _qa_door = rc_try_complete("RC_L3_007", ["H38", "U54"])
    "QA two proofs"
    return

label dot_chain_nonrefutable:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(4)
    $ collected = ["H08", "H09", "U55", "U56", "H05", "H16", "H33", "H17", "H20", "H21", "H22"]
    $ hs_submit_ui("U1-B6")
    $ hs_submit_ui("U1-C2")
    $ hs_submit_ui("U2-F9")
    $ hs_submit_ui("U3-W8")
    "QA no refutation"
    $ collected = list(SOLUTION_CARDS["U1-B4"]["drive"])
    $ hs_submit_ui("U1-B4")
    "QA valid refutation"
    return

label dot_chain_combo:
    $ main_menu = False
    $ set_layer(4)
    $ collected = ["H08", "H37", "H38"]
    $ hs_combo_toggle()
    $ hs_combo_select("U1-B6")
    $ hs_combo_submit()
    "QA short selection"
    $ hs_combo_select("U2-E11")
    $ hs_combo_submit()
    $ hs_combo_clear()
    "QA valid combination"
    return

label dot_chain_case_done:
    $ main_menu = False
    $ set_layer(4)
    $ collected = sorted({f for c in SOLUTION_CARDS.values() if c.get("case") == "U1" for f in (list(c.get("drive", [])) + list(c.get("gate", [])))})
    $ _qa_case = [s for s,c in SOLUTION_CARDS.items() if c.get("case") == "U1" and hs_visible(s)]
    $ hs_results = {s: "partial" for s in _qa_case[:-1]}
    $ hs_check_achievements()
    "QA one remaining"
    $ hs_submit_ui(_qa_case[-1])
    "QA case completed"
    return

label dot_chain_h29:
    $ main_menu = False
    $ set_story_day(1)
    $ set_layer(0)
    $ collected = ["H24", "H25", "H26"]
    $ _qa_h29_before = rc_is_available("RC_L3_002")
    $ _qa_h29_ids = rc_available_ids()
    $ _qa_h29_try = rc_try_complete("RC_L3_002", ["H24", "H25", "H26"])
    "QA h29 missing"
    $ collected = ["H24", "H25", "H26", "H29"]
    $ _qa_h29_after = rc_is_available("RC_L3_002")
    $ _qa_h29_ids2 = rc_available_ids()
    $ _qa_h29_done = rc_try_complete("RC_L3_002", ["H24", "H25", "H26", "H29"])
    "QA h29 ready"
    return

label dot_chain_l4_head_layer:
    $ main_menu = False
    $ set_story_day(6)
    $ set_layer(0)
    $ collected = ["H08", "H42", "H41", "H10"]
    $ _qa_l4h_before = rc_is_available("RC_L4_004")
    $ _qa_l4h_ids = rc_available_ids()
    $ _qa_l4h_try = rc_try_complete("RC_L4_004", ["H08", "H42", "H41", "H10"])
    "QA l4 head early"
    $ set_layer(4)
    $ _qa_l4h_after = rc_is_available("RC_L4_004")
    $ _qa_l4h_ids2 = rc_available_ids()
    $ _qa_l4h_done = rc_try_complete("RC_L4_004", ["H08", "H42", "H41", "H10"])
    "QA l4 head layer4"
    return

testsuite dot_reasoning_results:
    testcase resubmission:
        run Start("dot_chain_late")
        advance until "QA linked" timeout 12.0
        assert eval _qa_late["success"] and _qa_late["linked_cards"] == 1
        assert eval hs_results == {"U2-E11": "verified"}
        assert eval hs_timeline_get()[0]["result"] == "verified"
        assert eval "intuitive" in hs_achievements
        advance until "QA submitted again" timeout 12.0
        assert eval hs_results == {"U2-E11": "verified", "U2-G4": "verified"}
        assert eval not hs_excluded and not hs_reveal_count
        assert eval len(hs_timeline_get()) == 2 and all(e["result"] == "verified" for e in hs_timeline_get())
    testcase before_proof:
        run Start("dot_chain_early")
        advance until "QA clues ready" timeout 12.0
        assert eval hs_results == {"U1-C1": "partial", "U2-G14": "partial"}
        assert eval not hs_excluded and not hs_reflect_fired
        advance until "QA two proofs" timeout 12.0
        assert eval _qa_key["linked_cards"] == 1 and _qa_door["linked_cards"] == 1
        assert eval hs_results == {"U1-C1": "verified", "U2-G14": "verified"}
        assert eval "intuitive" not in hs_achievements
    testcase unsupported_rejection:
        run Start("dot_chain_nonrefutable")
        advance until "QA no refutation" timeout 12.0
        assert eval len(hs_results) == 4 and all(r in ("thought", "partial") for r in hs_results.values())
        assert eval not hs_excluded and not hs_reflect_fired and not hs_reveal_count
        advance until "QA valid refutation" timeout 12.0
        assert eval hs_results["U1-B4"] == "rejected" and hs_exclusion_state("U1-B4") == "excluded"
        assert eval hs_revealed_rebuttals("U1-B4")[2]
        assert eval hs_reflect_fired.get("U1-B4")
    testcase combination_award:
        run Start("dot_chain_combo")
        advance until "QA short selection" timeout 12.0
        assert eval "combo_master" not in hs_achievements
        advance until "QA valid combination" timeout 12.0
        assert eval "combo_master" in hs_achievements and not hs_results
        assert eval len(hs_timeline_get()) == 1
    testcase complete_case:
        run Start("dot_chain_case_done")
        advance until "QA one remaining" timeout 12.0
        assert eval "perfect_case" not in hs_achievements and "thorough" not in hs_achievements
        advance until "QA case completed" timeout 12.0
        assert eval "thorough" in hs_achievements and "perfect_case" in hs_achievements
    testcase h29_gate:
        run Start("dot_chain_h29")
        advance until "QA h29 missing" timeout 12.0
        assert eval not _qa_h29_before
        assert eval "RC_L3_002" not in _qa_h29_ids
        assert eval not _qa_h29_try["success"]
        assert eval not rc_is_completed("RC_L3_002")
        advance until "QA h29 ready" timeout 12.0
        assert eval _qa_h29_after
        assert eval "RC_L3_002" in _qa_h29_ids2
        assert eval _qa_h29_done["success"]
        assert eval rc_is_completed("RC_L3_002")
        assert eval has("C_信函伪造")
    testcase l4_head_layer_gate:
        run Start("dot_chain_l4_head_layer")
        advance until "QA l4 head early" timeout 12.0
        assert eval not _qa_l4h_before
        assert eval "RC_L4_004" not in _qa_l4h_ids
        assert eval not _qa_l4h_try["success"]
        assert eval not rc_is_completed("RC_L4_004")
        advance until "QA l4 head layer4" timeout 12.0
        assert eval _qa_l4h_after
        assert eval "RC_L4_004" in _qa_l4h_ids2
        assert eval _qa_l4h_done["success"]
        assert eval rc_is_completed("RC_L4_004")
