# ============================================================================
# systems/meta_chat_room.rpy —— Meta对话室（角色直接对玩家说话）
# 灵感：Ever17 + Jenny LeClue
# 三周目全景视角，角色跳出剧情，直接对屏幕前的你说话
# ============================================================================
init offset = -3

define META_DIALOGUES = [
    {"from": "麦卡托", "unlock_week": 3, "text": "又回到这座宅子了。"},
    {"from": "香月", "unlock_week": 3, "text": "你……是不是，比我更早知道这答案？"},
    {"from": "叙述者", "unlock_week": 3, "text": "这本手帐翻到哪一页，还是由你决定。"},
]

init python:
    def meta_chat_review_lines():
        if not has("R24"):
            return ()
        return tuple(line for line in META_DIALOGUES if week_count >= line["unlock_week"])


screen meta_chat_room_screen():
    modal True
    zorder 250
    key "game_menu" action Hide("meta_chat_room_screen")
    add Solid("#1a1a1a", xysize=(config.screen_width, config.screen_height))

    $ _mc_sc = pref_ui_scale()
    $ _mc_t = max(0.0, min((_mc_sc - 1.0) / 0.75, 1.0))
    $ _mc_fs_title = pref_fs(26, 20, 44)
    $ _mc_fs_speaker = pref_fs(17, 13, 30)
    $ _mc_fs_body = pref_fs(18, 14, 32)
    $ _mc_fs_close = pref_fs(14, 11, 26)
    $ _mc_y_title = 0.05 if _mc_sc <= 1.0 else 0.035
    $ _mc_y_line = 0.085 if _mc_sc <= 1.0 else 0.088
    $ _mc_rule = 350 if _mc_sc <= 1.0 else int(round(350 + 120 * _mc_t))
    $ _mc_fw = 850 if _mc_sc <= 1.0 else int(round(850 + 390 * _mc_t))
    $ _mc_pad = 25 if _mc_sc <= 1.0 else int(round(25 + 15 * _mc_t))
    $ _mc_sp = 18 if _mc_sc <= 1.0 else int(round(18 + 8 * _mc_t))

    text "对话室 · 当面说破":
        xalign 0.5 yalign _mc_y_title size _mc_fs_title color "#cdbfa0" bold True
    add "#b8924a" xalign 0.5 yalign _mc_y_line xsize _mc_rule ysize 1
    frame:
        xalign 0.5 yalign 0.4 xsize _mc_fw background "#2a2520" padding (_mc_pad, _mc_pad, _mc_pad, _mc_pad)
        vbox:
            spacing _mc_sp
            for dialogue in meta_chat_review_lines():
                text dialogue["from"] + "：":
                    size _mc_fs_speaker color "#b8924a" bold True
                text dialogue["text"]:
                    size _mc_fs_body color "#f3e2bc"

    textbutton "关闭":
        action Hide("meta_chat_room_screen") xalign 0.5 yalign 0.94 text_color "#888" text_size _mc_fs_close
