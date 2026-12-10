init 999 python:
    def dot_post_text(value):
        import pygame_sdl2 as pg
        pg.event.post(pg.event.Event(pg.TEXTINPUT, text=value, test=True))

testsuite dot_n3_language:
    testcase negated_is_rejected:
        run Start("ch3_conclusion_desc")
        skip fast until screen "describe_panel" timeout 12.0
        pause 0.3
        run Function(dot_post_text, "她并不是不懂日语，而是不想拆信。")
        pause 0.3
        keysym "K_RETURN"
        skip fast until screen "choice" timeout 25.0
        assert "「……我再想想。」"
    testcase variants:
        assert eval not n3_matches_language_gap("她并非不识日文。")
        assert eval not n3_matches_language_gap("这不能说明她不懂日语")
        assert eval n3_matches_language_gap("她不是日本人。")
        assert eval n3_matches_language_gap("她不是不愿拆，而是不懂日语。")
        assert eval n3_matches_language_gap("她不是本地人所以不懂日语")
    testcase affirmative_is_accepted:
        run Start("ch3_conclusion_desc")
        skip fast until screen "describe_panel" timeout 12.0
        pause 0.3
        run Function(dot_post_text, "她其实不懂日语。")
        pause 0.3
        keysym "K_RETURN"
        skip fast until screen "choice" timeout 25.0
        assert "（把这一条记进手帐。）"
        click "（把这一条记进手帐。）"
        skip fast until eval has("R08") timeout 12.0
        assert eval has("R08")

