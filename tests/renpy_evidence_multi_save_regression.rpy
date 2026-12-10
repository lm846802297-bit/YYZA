label qa_present_saves_start:
    $ main_menu = False
    $ set_story_day(3)
    $ collected = ["H08", "H18"]
    $ evidence_present_used_log = set()
    call start_evidence_present("d3", ["yamabe"])
    "QA 结束。"
    return

testsuite qa_present_saves:
    testcase multi_evidence_during_second:
        run Start("qa_present_saves_start")
        advance until screen "evidence_present_screen" timeout 15.0
        click "山部民生"
        click "门扉上的小孔"
        pause until eval evidence_reaction_pending timeout 10.0
        click "继续"
        pause until screen "evidence_present_screen" timeout 10.0
        assert eval has("U121") and has("U127") and ("person", "yamabe", "H18") in evidence_present_used_log
        click "山部民生"
        click "畝傍的白粉"
        pause until eval evidence_reaction_pending timeout 10.0
        assert eval has("U120")
        run Function(renpy.save, "qa-multi-evidence")
        click "继续"
        run Function(renpy.load, "qa-multi-evidence")
        pause until screen "evidence_present_screen" timeout 10.0
        assert eval has("U121") and has("U127") and ("person", "yamabe", "H18") in evidence_present_used_log
        assert eval has("U120") and ("person", "yamabe", "H08") in evidence_present_used_log
        assert eval bool(evidence_reaction_pending)
        click "继续"
        pause until eval not evidence_reaction_pending timeout 10.0
        click "（收起来）"
        advance until "QA 结束。" timeout 10.0
