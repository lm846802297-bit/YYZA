# Run in an isolated project copy with isolated saves. The AI provider below is local.
init python:
    def regression_chat_provider(messages, api_key=None):
        # Accept the older one-argument provider and the session-key provider.
        assert api_key in (None, "offline-test-only")
        import time
        time.sleep(0.4)
        return "回复[regression_missing_symbol] {b}文字{/b}"

label regression_chat_start:
    $ main_menu = False
    $ ai_config["enabled"] = False
    $ ai_sessions = {}
    $ ai_last_clue = None
    call ai_chat("kisarazu") from regression_chat_return
    "REGRESSION_CHAT_RETURNED"
    return

label regression_chat_history_start:
    $ main_menu = False
    $ ai_config["enabled"] = False
    $ ai_sessions = {"kisarazu": [{"role": "user" if i % 2 else "assistant", "text": "较早对话记录 " + str(i)} for i in range(26)]}
    call ai_chat("kisarazu") from regression_chat_history_return
    "REGRESSION_CHAT_HISTORY_RETURNED"
    return

testsuite regression_chat:
    testcase send_stays_open_and_literal_text:
        run Start("regression_chat_start")
        pause until screen "ai_chat_screen" timeout 12.0
        pause 0.4
        $ regression_initial_count = len(ai_sessions["kisarazu"])
        $ ai_input_buffer = ""
        keysym "K_RETURN"
        click "发送"
        assert eval renpy.get_screen("ai_chat_screen") and len(ai_sessions["kisarazu"]) == regression_initial_count
        $ ai_input_buffer = "你是谁"
        click "发送"
        assert eval renpy.get_screen("ai_chat_screen") and has("U20") and ai_last_clue == "U20"
        $ regression_literal = "提问[regression_missing_symbol] {b}文字{/b} [[双"
        $ ai_input_buffer = regression_literal
        click "发送"
        pause 0.4
        assert eval renpy.get_screen("ai_chat_screen") and ai_sessions["kisarazu"][-2]["text"] == regression_literal
        click "离开"
        pause until "REGRESSION_CHAT_RETURNED" timeout 12.0

    testcase asynchronous_literal_reply:
        run Start("regression_chat_start")
        pause until screen "ai_chat_screen" timeout 12.0
        pause 0.4
        $ ai_provider_chat = regression_chat_provider
        $ _AIRuntime.api_key = "offline-test-only"
        $ ai_config["enabled"] = True
        $ ai_input_buffer = "ZZQ987650"
        click "发送"
        assert eval renpy.get_screen("ai_chat_screen") and _AIRuntime.pending.get("kisarazu")
        $ regression_pending_count = len(ai_sessions["kisarazu"])
        $ ai_input_buffer = "ZZQ_pending"
        click "发送"
        assert eval len(ai_sessions["kisarazu"]) == regression_pending_count and ai_input_buffer == "ZZQ_pending"
        pause until eval not _AIRuntime.pending.get("kisarazu") timeout 8.0
        pause 0.3
        assert eval renpy.get_screen("ai_chat_screen") and ai_sessions["kisarazu"][-1]["text"] == "回复[regression_missing_symbol] {b}文字{/b}"
        $ _AIRuntime.api_key = ""
        $ ai_config["enabled"] = False
        click "离开"
        pause until "REGRESSION_CHAT_RETURNED" timeout 12.0

    testcase follow_new_messages_but_allow_manual_scroll:
        run Start("regression_chat_history_start")
        pause until screen "ai_chat_screen" timeout 12.0
        pause 0.7
        assert eval _AIRuntime.vadj.range > 0 and _AIRuntime.vadj.value == _AIRuntime.vadj.range
        $ _AIRuntime.vadj.change(0)
        pause 0.5
        assert eval _AIRuntime.vadj.value == 0
        $ ai_input_buffer = "ZZQ567890"
        click "发送"
        pause 0.6
        assert eval ai_sessions["kisarazu"][-2]["text"] == "ZZQ567890" and _AIRuntime.vadj.value == _AIRuntime.vadj.range
        click "离开"
        pause until "REGRESSION_CHAT_HISTORY_RETURNED" timeout 12.0

label regression_perjury_start:
    $ main_menu = False
    $ collected = ["R08", "R09", "R10", "H15", "H21", "R25"]
    $ function_detected = False
    call screen perjury_detection_screen()
    "REGRESSION_PERJURY_RETURNED"
    return

label regression_perjury_missing_start:
    $ main_menu = False
    $ collected = ["H21"]
    $ function_detected = False
    call screen perjury_detection_screen()
    "REGRESSION_PERJURY_MISSING_RETURNED"
    return

label regression_perjury_review_start:
    $ main_menu = False
    $ collected = ["H21", "R09"]
    show screen perjury_detection_screen(review=True)
    "REGRESSION_PERJURY_REVIEW_HOST"
    return

testsuite regression_perjury:
    testcase story_only_shows_owned_evidence:
        run Start("regression_perjury_start")
        pause until screen "perjury_detection_screen" timeout 12.0
        pause 0.4
        assert eval not has("R03") and renpy.get_widget("perjury_detection_screen", "perjury_evidence_R03") is None
        assert eval renpy.get_widget("perjury_detection_screen", "perjury_evidence_R09") is not None
        click "保险柜覆灰均匀"
        assert eval renpy.get_screen("perjury_detection_screen") and not function_detected
        click "覆灰是撒上去的"
        pause until "REGRESSION_PERJURY_RETURNED" timeout 12.0
        assert eval function_detected

    testcase unowned_answer_cannot_be_used:
        run Start("regression_perjury_missing_start")
        pause until screen "perjury_detection_screen" timeout 12.0
        pause 0.4
        assert eval renpy.get_widget("perjury_detection_screen", "perjury_evidence_R09") is None
        $ perjury_present_evidence(CORRECT_EVIDENCE)
        assert eval not function_detected and renpy.get_screen("perjury_detection_screen")
        click "关闭"
        pause until "REGRESSION_PERJURY_MISSING_RETURNED" timeout 12.0

    testcase review_does_not_advance_host:
        run Start("regression_perjury_review_start")
        pause until screen "perjury_detection_screen" timeout 12.0
        pause 0.4
        assert eval renpy.get_widget("perjury_detection_screen", "perjury_evidence_R03") is None
        click "保险柜覆灰均匀"
        assert eval renpy.get_screen("perjury_detection_screen")
        click "覆灰是撒上去的"
        pause until "REGRESSION_PERJURY_REVIEW_HOST" timeout 12.0
        assert eval not renpy.get_screen("perjury_detection_screen")
