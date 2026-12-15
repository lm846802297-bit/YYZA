# Drive the second day from the chapter save produced by a normal Day 1.
testsuite dot_day2_close:
    testcase regular:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 15.0
        click "回到这一章的开头"
        advance until "（把早饭吃了。）" timeout 35.0
        click "（把早饭吃了。）"
        advance until "（对两个孩子挥了挥手。）" timeout 60.0
        click "（对两个孩子挥了挥手。）"
        advance until "（随口补了一句：不过，我也在帮着看看这桩案子。）" timeout 45.0
        click "（随口补了一句：不过，我也在帮着看看这桩案子。）"
        advance until screen "investigation_map" timeout 42.0
        assert eval in_investigation_window() and clue_order.count("U58") == 1
        click "肖像廊"
        advance until "（楼梯平台的画，还是那两幅——男人豪放，女人高贵。画框似乎比我先前看到时更歪了一些。）" timeout 15.0
        advance until "（夕颜先前说，这是她的养祖父母。画中的人，与今镜家的人们……确实有相似之处。）" timeout 15.0
        assert eval saved_story_day == 2 and get_window_visits(2) == ["portrait_hall"]
        advance until screen "investigation_map" timeout 20.0
        click "（结束搜查）"
        advance until "（今日就到此为止。）" timeout 20.0
        click "（今日就到此为止。）"
        advance until "（继续）" timeout 30.0
        assert eval all(clue_order.count(x) == 1 for x in ("U12","U58","U57")) and waved_at_twins and talked_to_yugao
        click "（继续）"
        advance until "（继续）" timeout 40.0
        click "（继续）"
        advance until "（继续）" timeout 40.0
        click "（继续）"
        advance until "（继续）" timeout 40.0
        click "（继续）"
        advance until "（继续）" timeout 40.0
        click "（继续）"
        advance until "（隔着门应了声：知道了。）" timeout 30.0
        click "（隔着门应了声：知道了。）"
        advance until eval renpy.get_screen("letter_office_screen") or not letter_office_entries() and _last_say_what == "——今晚就写到这儿吧。" timeout 60.0
        if eval renpy.get_screen("letter_office_screen"):
            click "收起信件"
        advance until eval _last_say_what == "伊都和有马……都是被斩首的。" or dot_has_choice("麦秆帽——中庭里那顶无人认领的蓝色麦秆帽。") timeout 35.0
        assert eval dot_has_choice("麦秆帽——中庭里那顶无人认领的蓝色麦秆帽。") and saved_story_day == 2 and not in_investigation_window()
        assert eval dot_has_choice("持物——加奈绘手里的扑克牌，万里绘手里的福尔摩斯。") and dot_has_choice("夜——案发那夜你自称四点未睡，却无人能证明。")
        click "麦秆帽——中庭里那顶无人认领的蓝色麦秆帽。"
        advance until "这一天的开端，与昨日没什么两样。" timeout 50.0
        assert eval saved_story_day == ai_config["current_day"] == 3 and current_chapter == "第三日"
        assert eval renpy.can_load("chapter-d3") and chapter_reflect_done["d2"] and all(clue_order.count(x) == 1 for x in ("H04","R04","U12","U58","U57"))

