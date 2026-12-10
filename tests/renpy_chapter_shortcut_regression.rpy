# Isolated saves only. Seed with dot_chapter_autosave::chapter_snapshot_uses_new_day.
testsuite dot_chapter_shortcut:
    testcase fresh:
        pause until screen "main_menu" timeout 15.0
        assert eval recent_chapter_slot() is None
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "返回"
        pause until eval not renpy.get_screen("load") timeout 12.0

    testcase cold_latest:
        pause until screen "main_menu" timeout 15.0
        assert eval main_menu and recent_chapter_slot() == "chapter-d7" and not renpy.can_load("1-1")
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到这一章的开头"
        advance until "CHAPTER_AUTOSAVE_QA_DONE" timeout 20.0
        assert eval not main_menu and current_chapter == "第七日" and saved_story_day == ai_config["current_day"] == 7

    testcase cold_damaged_latest:
        pause until screen "main_menu" timeout 15.0
        assert eval main_menu and renpy.can_load("chapter-d7") and renpy.slot_json("chapter-d7") is None
        assert eval renpy.can_load("chapter-d6") and renpy.slot_json("chapter-d6") is not None
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到这一章的开头"
        advance until "CHAPTER_AUTOSAVE_D6_RESUMED" timeout 20.0
        assert eval not main_menu and current_chapter == "第六日" and saved_story_day == ai_config["current_day"] == 6

    testcase cold_missing_latest:
        pause until screen "main_menu" timeout 15.0
        assert eval not renpy.can_load("chapter-d7") and recent_chapter_slot() == "chapter-d6"
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到这一章的开头"
        advance until "CHAPTER_AUTOSAVE_D6_RESUMED" timeout 20.0
        assert eval not main_menu and current_chapter == "第六日" and saved_story_day == ai_config["current_day"] == 6

