# Native Day 1 ending; seed with dot_d1_gate_roundtrip::reach_gate_and_save.
testsuite dot_day1_to_day2:
    testcase play_through:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "1"
        click "第一日"
        pause until "（检查小孔，试想能不能从外面操纵门闩。）" timeout 18.0
        assert eval saved_story_day == ai_config["current_day"] == 1 and has("H20") and not has("H04")
        click "（检查小孔，试想能不能从外面操纵门闩。）"
        advance until "（认定有人从门外用线操纵门闩，就此结案……）" timeout 18.0
        click "（认定有人从门外用线操纵门闩，就此结案……）"
        pause until "（不结案。回现场继续查。）" timeout 12.0
        click "（不结案。回现场继续查。）"
        advance until "（凑近，细看这几粒橘核）" timeout 18.0
        assert eval clue_order.count("H04") == 1 and clue_order.count("H20") == 1
        click "（继续）"
        advance until "我和木更津在二楼的会客室等候。" timeout 30.0
        assert eval current_chapter == "第一日" and saved_story_day == 1 and all(clue_order.count(x) == 1 for x in ("H02","H03","H04","H20"))
        advance until "（靠着椅背，陪他一起等。）" timeout 25.0
        click "（靠着椅背，陪他一起等。）"
        advance until "（继续）" timeout 25.0
        click "（继续）"
        advance until "（听他们谈。）" timeout 25.0
        click "（听他们谈。）"
        advance until "（继续）" timeout 25.0
        click "（继续）"
        advance until "（继续）" timeout 25.0
        click "（继续）"
        advance until "（继续）" timeout 25.0
        click "（继续）"
        advance until "（继续听。）" timeout 25.0
        click "（继续听。）"
        advance until "（继续听。）" timeout 25.0
        click "（继续听。）"
        advance until "（继续听。）" timeout 25.0
        click "（继续听。）"
        advance until screen "dual_opposition_panel" timeout 40.0
        click "×"
        advance until "「……没有。」" timeout 25.0
        assert eval all(clue_order.count(x) == 1 for x in ("H07","H21","H05","H06","H23","H35"))
        click "「……没有。」"
        advance until screen "closure_report_screen" timeout 45.0
        assert eval not renpy.can_load("chapter-d2") and has("R04")
        click "我不完全认同，先记下"
        advance until "（我现在还说不好。再看看吧。）" timeout 35.0
        click "（我现在还说不好。再看看吧。）"
        advance until "（我不知道。我想不明白。）" timeout 30.0
        click "（我不知道。我想不明白。）"
        advance until "（我还说不好，先记着。）" timeout 30.0
        click "（我还说不好，先记着。）"
        advance until "甲胄——门厅那对缺了铁靴的甲胄。" timeout 40.0
        assert eval not dot_has_choice("肖像——楼梯平台上那幅微微歪斜的肖像画。")
        click "甲胄——门厅那对缺了铁靴的甲胄。"
        advance until "第二天早上……" timeout 50.0
        assert eval saved_story_day == ai_config["current_day"] == 2 and current_chapter == "第二日" and week_count == 1
        assert eval renpy.can_load("chapter-d2") and chapter_reflect_done["d1"]
        assert eval persistent.closure_history[-1] == {"layer":"L1","answers":{},"reserve":True}
        assert eval all(clue_order.count(x) == 1 for x in ("H17","H04","H07","H21","R04"))

    testcase cold_chapter_day2:
        pause until screen "main_menu" timeout 15.0
        if "我已了解":
            click "我已了解"
            pause 0.25
        assert eval recent_chapter_slot() == "chapter-d2"
        click "读取游戏"
        pause until screen "load" timeout 15.0
        click "回到这一章的开头"
        advance until "第二天早上……" timeout 40.0
        assert eval saved_story_day == ai_config["current_day"] == 2 and current_chapter == "第二日" and week_count == 1
        assert eval chapter_reflect_done["d1"] and all(clue_order.count(x) == 1 for x in ("H17","H04","H07","H21","R04"))
        assert eval len(persistent.closure_history) == 1 and persistent.closure_history[-1].get("reserve")

