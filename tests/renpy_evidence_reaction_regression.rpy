label qa_evidence_read_start:
    $ main_menu = False
    $ set_story_day(3)
    $ collected = ["H08", "H18"]
    $ evidence_present_used_log = set()
    call start_evidence_present("d3", ["yamabe"])
    "QA 问询完成。"
    return

testsuite qa_evidence_read:
    testcase reaction_and_flip:
        run Start("qa_evidence_read_start")
        advance until screen "evidence_present_screen" timeout 15.0
        click "山部民生"
        click "门扉上的小孔"
        pause until eval evidence_reaction_pending timeout 5.0
        assert eval ("person", "yamabe", "H18") in evidence_present_used_log
        assert eval ("flip", "d3", "H18", "yamabe") in evidence_present_used_log
        assert eval has("U121") and has("U127")
        assert eval len(evidence_reaction_pending) > 1
        pause 4.0
        assert eval bool(evidence_reaction_pending)
        run Function(renpy.save, "qa-evidence-reading")
        click "继续"
        pause until screen "evidence_present_screen" timeout 10.0
        run Function(renpy.load, "qa-evidence-reading")
        pause until screen "evidence_present_screen" timeout 10.0
        assert eval bool(evidence_reaction_pending)
        assert eval ("person", "yamabe", "H18") in evidence_present_used_log
        assert eval has("U121") and has("U127")
        click "继续"
        pause until screen "evidence_present_screen" timeout 10.0
        click "（收起来）"
        advance until "QA 问询完成。" timeout 10.0
