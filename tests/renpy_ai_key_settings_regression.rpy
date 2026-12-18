# Isolated saves only. QA91: session-only AI API key settings and save hygiene.

init 999 python:
    def qa_ai_key_slot_path(slot):
        import os
        return os.path.join(renpy.config.savedir, slot + renpy.savegame_suffix)

    def _qa_ai_key_contains(data, token):
        import zlib
        if token in data:
            return True
        for _ in range(3):
            try:
                data = zlib.decompress(data)
            except Exception:
                return False
            if token in data:
                return True
        return False

    def qa_ai_key_save_contains(slot, token):
        import zipfile
        path = qa_ai_key_slot_path(slot)
        encoded = token.encode("utf-8")
        with zipfile.ZipFile(path, "r") as zf:
            for name in zf.namelist():
                if _qa_ai_key_contains(zf.read(name), encoded):
                    return True
        return False

    def qa_ai_key_cleanup_slot(slot):
        try:
            renpy.unlink_save(slot)
        except Exception:
            pass

label regression_ai_key_start:
    $ main_menu = False
    $ ai_config["enabled"] = False
    $ ai_sessions = {}
    $ ai_input_buffer = ""
    $ _AIRuntime.api_key = ""
    $ _AIRuntime.api_key_draft = ""
    call ai_chat("kisarazu") from regression_ai_key_return
    "REGRESSION_AI_KEY_RETURNED"
    return

label regression_ai_key_save_start:
    $ main_menu = False
    $ ai_config["enabled"] = False
    $ ai_sessions = {"kisarazu": [{"role": "assistant", "text": "offline-positive-control", "layer_mode": None}]}
    $ ai_input_buffer = ""
    $ _AIRuntime.api_key = "offline-secret-key"
    call ai_chat("kisarazu") from regression_ai_key_save_return
    "REGRESSION_AI_KEY_SAVE_RETURNED"
    return

testsuite regression_ai_key:
    testcase settings_validate_and_clear:
        run Start("regression_ai_key_start")
        pause until screen "ai_chat_screen" timeout 12.0
        pause 0.4
        assert eval not _AIRuntime.api_key
        click "API 设置（预设对话）"
        pause 0.2
        assert screen "ai_api_key_settings"
        $ _AIRuntime.api_key_draft = "bad key"
        click "本次启用"
        pause 0.2
        assert eval renpy.get_screen("ai_api_key_settings") is not None and not _AIRuntime.api_key
        assert eval not ai_update_api_key("") and not ai_update_api_key("bad key") and not ai_update_api_key("a" * 257)
        $ _AIRuntime.api_key_draft = "offline-test-only"
        click "本次启用"
        pause 0.2
        assert eval renpy.get_screen("ai_api_key_settings") is None and _AIRuntime.api_key == "offline-test-only"
        assert eval _AIRuntime.api_key_draft == ""
        $ ai_input_buffer = "ZZQ_modal"
        $ regression_ai_key_count = len(ai_sessions["kisarazu"])
        click "API 设置（已填写）"
        pause 0.2
        assert screen "ai_api_key_settings"
        $ ai_submit_ui("kisarazu")
        assert eval len(ai_sessions["kisarazu"]) == regression_ai_key_count and ai_input_buffer == "ZZQ_modal"
        $ _AIRuntime.api_key_draft = "draft-should-be-discarded"
        click "取消"
        pause 0.2
        assert eval renpy.get_screen("ai_api_key_settings") is None and _AIRuntime.api_key_draft == ""
        $ ai_input_buffer = ""
        click "API 设置（已填写）"
        pause 0.2
        click "清除并离线"
        pause 0.2
        assert eval renpy.get_screen("ai_api_key_settings") is None and not _AIRuntime.api_key
        assert screen "ai_chat_screen"
        click "离开"
        pause until "REGRESSION_AI_KEY_RETURNED" timeout 12.0

    testcase key_not_written_to_save:
        run Start("regression_ai_key_save_start")
        pause until screen "ai_chat_screen" timeout 12.0
        pause 0.4
        run Function(renpy.save, "qa-ai-key-save")
        assert eval qa_ai_key_save_contains("qa-ai-key-save", "offline-positive-control")
        assert eval not qa_ai_key_save_contains("qa-ai-key-save", "offline-secret-key")
        $ qa_ai_key_cleanup_slot("qa-ai-key-save")
        $ _AIRuntime.api_key = ""
        click "离开"
        pause until "REGRESSION_AI_KEY_SAVE_RETURNED" timeout 12.0