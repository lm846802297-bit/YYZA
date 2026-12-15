label dot_meta_speech_repeat:
    call meta_blocked_a
    call meta_blocked_a
    call meta_blocked_a
    "DOT_META_RETURNED"
    return

# Fresh-profile runtime regression, isolated QA copy only. No state injection.
# Start via the title menu, take required prologue choices, and complete the first speech.
testsuite dot_organic:
    testcase first:
        assert screen "main_menu"
        if "我已了解":
            click "我已了解"
            pause 0.3
        assert eval persistent.content_warning_ack
        click "◆ 开始游戏"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（什么也不问，直接拆。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "看那封白色的信。"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "看那封牛皮纸的信。"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "把信放下，听木更津讲今镜家的事。"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（快步跟上他。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（我也朝辻村挥了挥手：好久不见啊，警部。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（我多看了他两眼——他笑得热络，可那双眼在数我们。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（盯着他那副眼镜看——没度数的。他这是在扮酷。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "继续往前。"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（跟上去。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "rewind_screen" timeout 35.0
        pause 0.35
        click "离开"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（先把断头台列为待查物件。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（先不推测锁法，继续勘验现场。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（靠着椅背，陪他一起等。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（打量一下这间会客室。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续听。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续听。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（继续听。）"
        skip fast until screen "dual_opposition_panel" timeout 35.0
        pause 0.35
        click "×"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        assert eval has("H21") and not getattr(persistent, "speech_history", None)
        click "（不。我想说说我想到的。）"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "摆出「伊都的无头尸」"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "摆出「伊都的头」"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "摆出「有马的头与躯」"
        skip fast until screen "choice" timeout 35.0
        pause 0.35
        click "（把这几条并在一起——就这些。）"
        skip fast until eval has("H30") timeout 20.0
        assert eval has("H21") and has("H30")
        assert eval act_done("d1s06_speak_up")
        assert eval persistent.speech_history == ["d1s06"]
        assert eval week_count == 1
    testcase third_refusal_returns_without_crash:
        assert eval not getattr(persistent, "meta_blocked", None)
        run Start("dot_meta_speech_repeat")
        skip fast until "DOT_META_RETURNED" timeout 25.0
        assert eval persistent.meta_blocked_count == 3
        assert eval persistent.meta_blocked == ["d1s06"]

