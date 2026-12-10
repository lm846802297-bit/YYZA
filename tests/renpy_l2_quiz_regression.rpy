# Run only in an isolated Ren'Py project with test saves.
label dot_l2_quiz_fixture:
    $ main_menu = False
    $ set_story_day(7)
    $ dot_quiz_clues = set(collected)
    call open_step_quiz("L2") from dot_l2_quiz_after_fixture
    "DOT_L2_QUIZ_DONE"
    return

testsuite dot_l2_quiz:
    testcase letter_question_records_dissent_without_evidence_grant:
        run Start("dot_l2_quiz_fixture")
        advance until screen "step_monologue_screen" timeout 20.0
        click "（我现在还说不好。）"
        advance until "（我不知道。这个家里的人都有嫌疑。）" timeout 20.0
        click "（我不知道。这个家里的人都有嫌疑。）"
        advance until "（不对。先弄清信是什么时候写的。要是那时伊都已经死了，署名就不能当真。）" timeout 20.0
        click "（不对。先弄清信是什么时候写的。要是那时伊都已经死了，署名就不能当真。）"
        advance until "DOT_L2_QUIZ_DONE" timeout 24.0
        assert eval set(collected) == dot_quiz_clues
        assert eval stance_records[-1]["theater_id"] == "L2" and stance_records[-1]["inner_stance"] == "oppose"
        assert eval not persistent.achieved_endings
