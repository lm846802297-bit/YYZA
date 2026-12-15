# Copy only into an isolated QA project. Run seed with profile A. Copy only
# the generated chapter-d7 save to profile B, using a fresh token directory
# and isolated game/saves. Then run browse_imported with profile B.

label dot_shortcut_trust_anchor:
    "QA token test story anchor."
    return

testsuite dot_shortcut_trust:
    testcase seed:
        run Start("dot_shortcut_trust_anchor")
        pause until "QA token test story anchor." timeout 12.0
        $ renpy.save("chapter-d6")
        $ renpy.save("chapter-d7")
        assert eval renpy.can_load("chapter-d7")

    testcase browse_imported:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval renpy.can_load("chapter-d7")
        python:
            assert renpy.savetoken.signing_keys
            _qa_log, _qa_signature = renpy.loadsave.location.load("chapter-d7")
            assert not renpy.savetoken.verify_data(_qa_log, _qa_signature)
            assert renpy.savetoken.verify_data(_qa_log, _qa_signature, check_verifying=False)
        click "读取游戏"
        pause until screen "load" timeout 10.0
        assert eval renpy.get_screen("confirm") is None
        click "回到这一章的开头"
        pause until screen "confirm" timeout 5.0
        assert eval renpy.get_screen("confirm").scope["message"] == gui.UNKNOWN_TOKEN
        click "取消"
        pause 0.2
        assert eval renpy.get_screen("load") is not None and renpy.get_screen("confirm") is None
        click "回到这一章的开头"
        pause until screen "confirm" timeout 5.0
        assert eval renpy.get_screen("confirm").scope["message"] == gui.UNKNOWN_TOKEN
        click "确定"
        pause until eval renpy.get_screen("confirm") is not None and renpy.get_screen("confirm").scope["message"] == gui.TRUST_TOKEN timeout 5.0
        click "取消"
        pause until "QA token test story anchor." timeout 12.0

    # Use profile A with a copy of chapter-d7 whose story log fails CRC;
    # leave chapter-d6 intact. See the save audit corruption fixture.
    testcase damaged_log_falls_back:
        pause until screen "main_menu" timeout 12.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval renpy.can_load("chapter-d7") and isinstance(renpy.slot_json("chapter-d7"), dict)
        assert eval recent_chapter_slot() == "chapter-d6"
        click "读取游戏"
        pause until screen "load" timeout 10.0
        click "回到这一章的开头"
        pause until "QA token test story anchor." timeout 12.0
