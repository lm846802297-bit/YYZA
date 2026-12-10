label qa_evidence_gating_start:
    $ main_menu = False
    $ evidence_present_used_log = set()

    $ collected = ["H08"]
    $ qa_d3_before = evidence_present_available_rows("d3", "yamabe")
    $ collected = ["H08", "H18"]
    $ qa_d3_ready = evidence_present_available_rows("d3", "yamabe")
    $ use_evidence_on_person("d3", "yamabe", "H18")
    $ qa_d3_after_h18 = evidence_present_available_rows("d3", "yamabe")
    $ use_evidence_on_person("d3", "yamabe", "H08")
    $ qa_d3_after_both = evidence_present_available_rows("d3", "yamabe")
    $ qa_d3_clues_after = [has("U120"), has("U121"), has("U127")]

    $ collected = ["H31"]
    $ qa_d4_before = evidence_present_available_rows("d4", "yugao")
    $ collected = ["H31", "H41"]
    $ qa_d4_ready = evidence_present_available_rows("d4", "yugao")
    $ collected = ["H07", "H02", "H03"]
    $ qa_d4_makkato = evidence_present_available_rows("d4", "makkato")
    $ qa_d5_makkato_early_clues = evidence_present_available_rows("d5", "makkato")

    $ collected = ["H47"]
    $ qa_d5_before = evidence_present_available_rows("d5", "makkato")
    $ collected = ["H11", "H47"]
    $ qa_d5_ready = evidence_present_available_rows("d5", "makkato")

    $ collected = ["H30"]
    $ qa_d6_before = evidence_present_available_rows("d6", "tsujimura")
    $ collected = ["H30", "H49"]
    $ qa_d6_ready = evidence_present_available_rows("d6", "tsujimura")

    $ evidence_present_used_log = set()
    $ collected = ["H08", "H18", "H17", "H05", "H22"]
    $ qa_d3_roster = persons_with_evidence_to_offer("d3", ["yamabe", "hisae", "tsujimura", "kisarazu"])
    $ collected = ["H31", "H41", "H21"]
    $ qa_d4_roster = persons_with_evidence_to_offer("d4", ["yugao", "hisae"])
    $ collected = ["H11", "H47", "H10", "H26"]
    $ qa_d5_roster = persons_with_evidence_to_offer("d5", ["makkato", "tsujimura", "horii"])

    "QA 物证前置检查完成。"
    return

testsuite qa_evidence_gating:
    testcase prerequisites_and_repeat_filter:
        run Start("qa_evidence_gating_start")
        advance until "QA 物证前置检查完成。" timeout 15.0
        assert eval qa_d3_before == []
        assert eval len(qa_d3_ready) == 2
        assert eval len(qa_d3_after_h18) == 1 and qa_d3_after_h18[0].get("evidence") == "H08"
        assert eval qa_d3_after_both == []
        assert eval qa_d3_clues_after == [True, True, True]
        assert eval qa_d4_before == [] and len(qa_d4_ready) == 2
        assert eval qa_d4_makkato == []
        assert eval sorted(row.get("evidence") for row in qa_d5_makkato_early_clues) == ["H03", "H07"]
        assert eval qa_d5_before == [] and len(qa_d5_ready) == 2
        assert eval qa_d6_before == [] and len(qa_d6_ready) == 2
        assert eval sorted(qa_d3_roster) == ["hisae", "kisarazu", "tsujimura", "yamabe"]
        assert eval sorted(qa_d4_roster) == ["hisae", "yugao"]
        assert eval sorted(qa_d5_roster) == ["horii", "makkato", "tsujimura"]
