# 交接文档第 5 节底线：第六天日纱自室三访旁白（2026-12-15）
#   「首访与重访旁白不同，第二次插入生前话语的回忆，第三次不重复第二次专属回忆」
#   ⛔ 不改产品文案、不抽函数——三个检查器按字面量搜索剧情，搬走文案会让它们失去可达性。
#   ✅ 断言手段：Ren'Py say 会写 store._last_say_what，逐句核对即可。
#   ⛔ 本套件屏蔽 persistent 写入：日纱自室入口会 unlock_music("paper")。

label dot_d6_stub_persistent:
    $ _d6_noop = lambda *a, **k: None
    $ unlock_music = _d6_noop
    $ renpy.save_persistent = _d6_noop
    return


label dot_d6_hisae_first:
    $ main_menu = False
    $ set_story_day(6)
    $ store.act_visit_counts["d6_visit_hisae_room"] = 0
    call dot_d6_stub_persistent
    jump search_hisae


label dot_d6_hisae_second:
    $ main_menu = False
    $ set_story_day(6)
    $ store.act_visit_counts["d6_visit_hisae_room"] = 1
    call dot_d6_stub_persistent
    jump search_hisae


label dot_d6_hisae_third:
    $ main_menu = False
    $ set_story_day(6)
    $ store.act_visit_counts["d6_visit_hisae_room"] = 2
    call dot_d6_stub_persistent
    jump search_hisae


testsuite dot_d6_hisae_visit:
    testcase first_visit_has_room_copy:
        run Start("dot_d6_hisae_first")
        advance until screen "investigation" timeout 20.0
        assert eval act_visits("d6_visit_hisae_room") == 1
        assert eval "床头那只旧木箱的锁扣，擦得很亮。" in _last_say_what

    testcase second_visit_recalls_prior_words:
        run Start("dot_d6_hisae_second")
        advance until screen "investigation" timeout 20.0
        assert eval act_visits("d6_visit_hisae_room") == 2
        assert eval "两位小姐" in _last_say_what

    testcase third_visit_drops_recall:
        run Start("dot_d6_hisae_third")
        advance until screen "investigation" timeout 20.0
        assert eval act_visits("d6_visit_hisae_room") == 3
        assert eval "两位小姐" not in _last_say_what