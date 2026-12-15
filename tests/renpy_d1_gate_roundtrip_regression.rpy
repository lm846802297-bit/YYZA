# Native title route through D1; cold-load the actual lock-theory choice.
testsuite dot_d1_gate_roundtrip:
    testcase reach_gate_and_save:
        pause until screen "main_menu" timeout 15.0
        assert eval not renpy.can_load("1-1") and not renpy.can_load("chapter-d1")
        if "我已了解":
            click "我已了解"
            pause 0.25
        click "◆ 开始游戏"
        advance until "（什么也不问，直接拆。）" timeout 45.0
        click "（什么也不问，直接拆。）"
        advance until "（继续）" timeout 25.0
        click "（继续）"
        advance until "看那封白色的信。" timeout 18.0
        click "看那封白色的信。"
        advance until "看那封牛皮纸的信。" timeout 25.0
        assert eval has("H24") and not has("H25")
        click "看那封牛皮纸的信。"
        advance until "把两封信并在一起看。" timeout 25.0
        click "把两封信并在一起看。"
        advance until "把信放下，听木更津讲今镜家的事。" timeout 25.0
        assert eval all(has(x) and clue_order.count(x) == 1 for x in ("U02", "H24", "H25", "H26"))
        click "把信放下，听木更津讲今镜家的事。"
        advance until "翌日，我们向今镜家赶去。" timeout 55.0
        assert eval week_count == 1 and saved_story_day == ai_config["current_day"] == 1 and current_chapter == "第一日"
        assert eval renpy.can_load("chapter-prologue") and renpy.can_load("chapter-d1") and not has("U101")
        advance until "（快步跟上他。）" timeout 35.0
        click "（快步跟上他。）"
        advance until "（我站在木更津身后，没出声。）" timeout 25.0
        click "（我站在木更津身后，没出声。）"
        advance until "（只当他是个爽快的警官，没多想。）" timeout 25.0
        click "（只当他是个爽快的警官，没多想。）"
        advance until "（没特别留意，只顾听他和辻村斗嘴。）" timeout 45.0
        click "（没特别留意，只顾听他和辻村斗嘴。）"
        advance until "走近那对甲胄。" timeout 30.0
        assert eval not has("H17") and not has("U07") and not has("H01")
        click "走近那对甲胄。"
        advance until "看那位引路的用人。" timeout 15.0
        assert eval hall_seen == {"H17"} and clue_order.count("H17") == 1 and not has("U07")
        click "继续往前。"
        advance until "（跟上去。）" timeout 35.0
        click "（跟上去。）"
        advance until "（继续）" timeout 30.0
        click "（继续）"
        advance until "（继续）" timeout 30.0
        click "（继续）"
        advance until "（继续）" timeout 30.0
        click "（继续）"
        advance until "（继续）" timeout 30.0
        click "（继续）"
        advance until "（继续）" timeout 30.0
        click "（继续）"
        advance until "（继续）" timeout 30.0
        click "（继续）"
        advance until "（继续）" timeout 30.0
        click "（继续）"
        advance until screen "rewind_screen" timeout 40.0
        assert eval current_rewind_scene == "moon_room" and all(has(x) for x in ("H01","H02","H03"))
        click "离开"
        advance until "（走近看看断头台。）" timeout 25.0
        click "（走近看看断头台。）"
        advance until "（检查小孔，试想能不能从外面操纵门闩。）" timeout 25.0
        assert eval all(clue_order.count(x) == 1 for x in ("H01","H02","H03","H20","U59","U60","U90")) and not has("H04")
        run ShowMenu("save")
        pause until screen "save" timeout 12.0
        click "1"
        click "空存档位"
        assert eval FileJson(1, "chapter", page="1") == "第一日"
        click "返回"
        pause until "（检查小孔，试想能不能从外面操纵门闩。）" timeout 12.0

    testcase cold_continue:
        pause until screen "main_menu" timeout 15.0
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

    testcase cold_wrong_retry:
        pause until screen "main_menu" timeout 15.0
        click "读取游戏"
        pause until screen "load" timeout 12.0
        click "1"
        click "第一日"
        pause until "（检查小孔，试想能不能从外面操纵门闩。）" timeout 18.0
        assert eval renpy.showing("cg_arima_death") and not has("H04")
        click "（检查小孔，试想能不能从外面操纵门闩。）"
        advance until "（认定有人从门外用线操纵门闩，就此结案……）" timeout 18.0
        click "（认定有人从门外用线操纵门闩，就此结案……）"
        click "（确认：以丝线机关作为结案。）"
        advance until screen "bad_end_screen" timeout 42.0
        assert eval persistent.e_bad_ends.count("d1_gate_wrong") == 1 and not persistent.achieved_endings and not renpy.can_load("ending-E1")
        click "〔返回选择点〕"
        pause until "（检查小孔，试想能不能从外面操纵门闩。）" timeout 15.0
        assert eval renpy.showing("cg_arima_death") and not renpy.showing("black")
        assert eval saved_story_day == 1 and clue_order.count("H20") == 1 and not has("H04")
        click "（先不推测锁法，继续勘验现场。）"
        advance until "（凑近，细看这几粒橘核）" timeout 18.0
        assert eval clue_order.count("H04") == 1
        click "（继续）"
        advance until "我和木更津在二楼的会客室等候。" timeout 30.0
        assert eval week_count == 1 and persistent.e_bad_ends.count("d1_gate_wrong") == 1 and not persistent.achieved_endings

