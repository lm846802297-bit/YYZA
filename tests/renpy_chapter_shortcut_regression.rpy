# Isolated saves only. 四个套件**分别跑**，各自自建前置（2026-12-15 重构）：
#   dot_chapter_shortcut_fresh   —— 空存档目录（无任何 chapter 槽）
#   dot_chapter_shortcut         —— 健康 latest：fixture 生成 chapter-d5/6/7，回看第七章
#   dot_chapter_shortcut_damaged —— 坏档 latest：把 chapter-d7 写成不可读，回落到第六章
#   dot_chapter_shortcut_missing —— 缺档 latest：删掉 chapter-d7，回落到第六章
# ⛔ 别把四个套件塞进同一个 save-dir 连跑：fresh 要求空目录，其余要求有槽。

define dot_chapter_qa_done = "CHAPTER_AUTOSAVE_QA_DONE"
define dot_chapter_qa_d6 = "CHAPTER_AUTOSAVE_D6_RESUMED"

init 999 python:
    def dot_chapter_slot_path(slot):
        import os
        return os.path.join(renpy.config.savedir, slot + renpy.savegame_suffix)

    def dot_chapter_refresh():
        """外部改动存档文件后必须重扫：只 clear_cache() 不会更新槽位 mtime。"""
        try:
            renpy.loadsave.location.scan()
        except Exception:
            pass
        renpy.loadsave.clear_cache()

    def dot_chapter_all_paths(slot):
        """同一槽可能同时存在于多个 FileLocation（工程内 saves／外部 save-dir），逐处取真实路径。"""
        import os
        paths = []
        for loc in getattr(renpy.loadsave.location, "locations", []):
            try:
                path = loc.filename(slot)
            except Exception:
                continue
            if isinstance(path, bytes):
                path = path.decode("utf-8", "replace")
            if path and os.path.exists(path):
                paths.append(path)
        return paths

    def dot_chapter_corrupt(slot):
        """把槽写成不可解析的文件：can_load 仍 True（mtime 在），slot_json 变 None。"""
        import time
        paths = dot_chapter_all_paths(slot)
        if not paths:
            return False
        for path in paths:
            with open(path, "wb") as fh:
                fh.write(b"QA_CORRUPTED_SLOT")
        for _ in range(10):
            dot_chapter_refresh()
            if renpy.can_load(slot) and renpy.slot_json(slot) is None:
                return True
            time.sleep(0.05)
        return False

    def dot_chapter_remove(slot):
        import time
        renpy.unlink_save(slot)
        for _ in range(10):
            dot_chapter_refresh()
            if not renpy.can_load(slot):
                return True
            time.sleep(0.05)
        return False


label dot_chapter_fixture:
    $ main_menu = False
    $ set_story_day(4)
    call chapter_title_intro("第五日", "QA") from dot_chapter_fixture_d5_return
    call chapter_title_intro("第六日", "QA") from dot_chapter_fixture_d6_return
    "CHAPTER_AUTOSAVE_D6_RESUMED"
    call chapter_title_intro("第七日", "QA") from dot_chapter_fixture_d7_return
    "[dot_chapter_qa_done]"
    return


testsuite dot_chapter_shortcut_fresh:
    testcase fresh:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval recent_chapter_slot() is None
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "返回"
        pause until eval not renpy.get_screen("load") timeout 12.0


testsuite dot_chapter_shortcut:
    testcase cold_latest:
        run Start("dot_chapter_fixture")
        advance until "CHAPTER_AUTOSAVE_QA_DONE" timeout 35.0
        click "CHAPTER_AUTOSAVE_QA_DONE"
        pause 0.3
        run MainMenu(confirm=False)
        assert eval renpy.can_load("chapter-d7") and renpy.slot_json("chapter-d7") is not None
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval main_menu and recent_chapter_slot() == "chapter-d7" and not renpy.can_load("1-1")
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到这一章的开头"
        advance until "CHAPTER_AUTOSAVE_QA_DONE" timeout 20.0
        assert eval not main_menu and current_chapter == "第七日" and saved_story_day == ai_config["current_day"] == 7


testsuite dot_chapter_shortcut_damaged:
    testcase cold_damaged_latest:
        run Start("dot_chapter_fixture")
        advance until "CHAPTER_AUTOSAVE_QA_DONE" timeout 35.0
        click "CHAPTER_AUTOSAVE_QA_DONE"
        pause 0.3
        run MainMenu(confirm=False)
        assert eval dot_chapter_corrupt("chapter-d7")
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval main_menu and renpy.can_load("chapter-d7") and renpy.slot_json("chapter-d7") is None
        assert eval renpy.can_load("chapter-d6") and renpy.slot_json("chapter-d6") is not None
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到这一章的开头"
        advance until "CHAPTER_AUTOSAVE_D6_RESUMED" timeout 20.0
        assert eval not main_menu and current_chapter == "第六日" and saved_story_day == ai_config["current_day"] == 6


testsuite dot_chapter_shortcut_missing:
    testcase cold_missing_latest:
        run Start("dot_chapter_fixture")
        advance until "CHAPTER_AUTOSAVE_QA_DONE" timeout 35.0
        click "CHAPTER_AUTOSAVE_QA_DONE"
        pause 0.3
        assert eval dot_chapter_remove("chapter-d7")
        run MainMenu(confirm=False)
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval not renpy.can_load("chapter-d7") and recent_chapter_slot() == "chapter-d6"
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "回到这一章的开头"
        advance until "CHAPTER_AUTOSAVE_D6_RESUMED" timeout 20.0
        assert eval not main_menu and current_chapter == "第六日" and saved_story_day == ai_config["current_day"] == 6