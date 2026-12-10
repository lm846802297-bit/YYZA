# Run only in an isolated Ren'Py project with test saves.
label dot_chapter_autosave_fixture:
    $ main_menu = False
    $ set_story_day(4)
    call chapter_title_intro("第五日", "QA") from dot_chapter_autosave_d5_return
    call chapter_title_intro("第六日", "QA") from dot_chapter_autosave_d6_return
    "CHAPTER_AUTOSAVE_D6_RESUMED"
    call chapter_title_intro("第七日", "QA") from dot_chapter_autosave_d7_return
    "[dot_chapter_autosave_done]"
    return

define dot_chapter_autosave_done = "CHAPTER_AUTOSAVE_QA_DONE"

testsuite dot_chapter_autosave:
    testcase chapter_snapshot_uses_new_day:
        run Start("dot_chapter_autosave_fixture")
        advance until "CHAPTER_AUTOSAVE_QA_DONE" timeout 35.0
        assert eval all(renpy.can_load("chapter-d" + str(day)) for day in (5, 6, 7))
        python:
            dot_chapter_roots = [renpy.get_save_data("chapter-d" + str(day)) for day in (5, 6, 7)]
        assert eval [data.get("saved_story_day") for data in dot_chapter_roots] == [5, 6, 7]
        assert eval [data.get("current_chapter") for data in dot_chapter_roots] == ["第五日", "第六日", "第七日"]
        assert eval all("ai_config" not in data for data in dot_chapter_roots)
        run Function(renpy.load, "chapter-d6")
        advance until "CHAPTER_AUTOSAVE_D6_RESUMED" timeout 20.0
        assert eval current_chapter == "第六日" and saved_story_day == ai_config["current_day"] == 6
