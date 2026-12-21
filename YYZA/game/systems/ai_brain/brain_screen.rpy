# ============================================================================
# systems/ai_brain/brain_screen.rpy —— AI 角色对话 UI（2026-09-18 原型）
# ----------------------------------------------------------------------------
# ★ 布局（1920x1080 基准，随分辨率缩放）：
#   左侧＝角色立绘＋名牌；右侧＝对话历史（viewport 滚动）；底部＝输入区。
# ★ Ren'Py 8.5.3 坑遵守：坐标全 int；text 渲染一律过 ai_esc（[ 转义）；
#   timer 只驱动纯函数（ai_poll / ai_try_focus），不驱动 $/ATL 状态。
# ★ 名牌色复用 data/characters.rpy 的 who_color（单一事实源）。
# ============================================================================
init -1 python:

    def ai_who_color(char):
        """取角色名牌色（characters.rpy 单一事实源）。
        ⚠️ 8.5.3 实测：Character 无 who_color 属性——该参数经 split_properties
        拆进 who_args，键名为 "color"。"""
        try:
            c = getattr(store, char)
            args = getattr(c, "who_args", None)
            if args and "color" in args:
                return args["color"]
        except Exception:
            pass
        return "#FFFFFF"

    def ai_display_name(char):
        return AI_CHARACTERS.get(char, {}).get("display", char)

    class AIApiKeyInput(InputValue):
        default = True

        def get_text(self):
            return _AIRuntime.api_key_draft

        def set_text(self, value):
            _AIRuntime.api_key_draft = value

    def ai_discard_key_draft():
        _AIRuntime.api_key_draft = ""

    def ai_accept_key_draft():
        if ai_update_api_key(_AIRuntime.api_key_draft):
            renpy.hide_screen("ai_api_key_settings")
        else:
            renpy.notify("请输入有效格式的 Agnes AI 密钥。")
        renpy.restart_interaction()

# ────────────────────────────────────────────────────────────────────────
# 对话 screen
# ────────────────────────────────────────────────────────────────────────
screen ai_chat_screen(char):

    tag menu
    zorder 500

    # QA175：字号随系统字号档缩放；>1.0 时顶栏改上下排、历史区下移并扩栏位，防大字重叠。
    $ _ab_sc = pref_ui_scale()
    $ _ab_t = min(1.0, max(0.0, (_ab_sc - 1.0) / 0.75))
    $ _ab_fs_name = pref_fs(26, 20, 46)
    $ _ab_fs_title = pref_fs(24, 18, 42)
    $ _ab_fs_wait = pref_fs(22, 17, 39)
    $ _ab_fs_idle = pref_fs(20, 15, 35)
    $ _ab_fs_api = pref_fs(22, 16, 38)
    $ _ab_fs_role = pref_fs(20, 15, 35)
    $ _ab_fs_msg = pref_fs(21, 16, 37)
    $ _ab_fs_tag = pref_fs(16, 12, 28)
    $ _ab_fs_input = pref_fs(24, 18, 42)
    $ _ab_fs_btn = pref_fs(22, 16, 38)
    $ _ab_label_w = 126 if _ab_sc <= 1.0 else int(round(126 + 92 * _ab_t))
    $ _ab_msg_w = 886 if _ab_sc <= 1.0 else int(round(886 - 92 * _ab_t))
    $ _ab_hist_y = 100 if _ab_sc <= 1.0 else int(round(100 + 72 * _ab_t))
    $ _ab_hist_h = 760 if _ab_sc <= 1.0 else int(round(760 - 72 * _ab_t))
    $ _ab_name_y = 1010 if _ab_sc <= 1.0 else int(round(1010 - 20 * _ab_t))
    $ _ab_input_w = 830 if _ab_sc <= 1.0 else int(round(830 - 60 * _ab_t))
    $ _ab_btn_w = 90 if _ab_sc <= 1.0 else int(round(90 + 30 * _ab_t))
    $ _ab_btn_h = 56 if _ab_sc <= 1.0 else int(round(56 + 26 * _ab_t))

    # QA113：ESC 等同「离开」，正常关闭会话。
    key "K_ESCAPE" action Return()

    default _ab_vadj = _AIRuntime.vadj
    default _ab_first = True

    # 背景：半透明深色遮罩
    add Solid("#101018EE")

    # ── 左侧：角色立绘 ──
    add AI_CHARACTERS.get(char, {}).get("spr", "") at ab_spr_left

    # 立绘名牌（左下）
    frame:
        xpos 24
        ypos _ab_name_y
        padding (16, 6)
        background Solid("#20202ADD")
        text ai_display_name(char):
            color ai_who_color(char)
            size _ab_fs_name

    # ── 顶部：标题条 ──
    frame:
        xpos 780
        ypos 40
        xsize 1060
        padding (20, 10)
        background Solid("#1C1C24EE")
        if _ab_sc > 1.0:
            vbox:
                spacing 4
                text "与「" + ai_display_name(char) + "」对话":
                    color "#F0F0F0"
                    size _ab_fs_title
                if _AIRuntime.pending.get(char, False):
                    text "思考中……":
                        color "#8AB8D8"
                        size _ab_fs_wait
                else:
                    text "可以自由提问":
                        color "#8890A0"
                        size _ab_fs_idle
        else:
            hbox:
                spacing 12
                text "与「" + ai_display_name(char) + "」对话":
                    color "#F0F0F0"
                    size _ab_fs_title
                if _AIRuntime.pending.get(char, False):
                    text "思考中……":
                        color "#8AB8D8"
                        size _ab_fs_wait
                        yalign 0.5
                else:
                    text "可以自由提问":
                        color "#8890A0"
                        size _ab_fs_idle
                        yalign 0.5

    if _ab_sc <= 1.0:
        textbutton ("API 设置（已填写）" if _AIRuntime.api_key else "API 设置（预设对话）"):
            xpos 1550
            ypos 46
            style "ai_style_button"
            text_size _ab_fs_api
            action [Function(ai_discard_key_draft), Show("ai_api_key_settings")]
    else:
        textbutton ("API 设置（已填写）" if _AIRuntime.api_key else "API 设置（预设对话）"):
            xpos 1840
            xanchor 1.0
            ypos 46
            style "ai_style_button"
            text_size _ab_fs_api
            action [Function(ai_discard_key_draft), Show("ai_api_key_settings")]

    # ── 中部：对话历史（viewport 滚动）──
    frame:
        xpos 780
        ypos _ab_hist_y
        xsize 1060
        ysize _ab_hist_h
        background Solid("#15151CEE")
        viewport id "ai_vp":
            yadjustment _ab_vadj
            mousewheel True
            draggable True
            vbox:
                spacing 10
                for msg in ai_sessions.get(char, []):
                    hbox:
                        xsize 1020
                        spacing 8
                        if msg.get("role") == "user":
                            text ai_esc("香月"):
                                color "#CCCCCC"
                                size _ab_fs_role
                                xsize _ab_label_w
                            text ai_esc(msg.get("text", "")):
                                color "#E8E8E8"
                                size _ab_fs_msg
                                xsize _ab_msg_w
                        else:
                            text ai_esc(ai_display_name(char)):
                                color ai_who_color(char)
                                size _ab_fs_role
                                xsize _ab_label_w
                            hbox:
                                xsize _ab_msg_w
                                spacing 4
                                # D6 · C4：layer 模式指示器（回读变义）
                                if msg.get("layer_mode") == "inner":
                                    text "·内层":
                                        color "#8B2635"
                                        size _ab_fs_tag
                                        yalign 0.5
                                elif msg.get("layer_mode") == "surface":
                                    text "·表层":
                                        color "#8890A0"
                                        size _ab_fs_tag
                                        yalign 0.5
                                text ai_esc(msg.get("text", "")):
                                    color "#F5F5F0"
                                    size _ab_fs_msg

    # ── 底部：输入区 ──
    frame:
        xpos 780
        ypos 880
        xsize 1060
        ysize 160
        background Solid("#1C1C24EE")
        hbox:
            spacing 10
            xpos 16
            ypos 40
            input id "chat_input":
                value VariableInputValue("ai_input_buffer")
                xsize _ab_input_w
                length 80
                size _ab_fs_input
                color "#FFFFFF"
            textbutton "发送" action [Function(ai_submit_ui, char), Function(ai_try_focus)]:
                xsize _ab_btn_w
                ysize _ab_btn_h
                style "ai_style_button"
                text_size _ab_fs_btn
            textbutton "离开" action Return():
                xsize _ab_btn_w
                ysize _ab_btn_h
                style "ai_style_button"
                text_size _ab_fs_btn

    # Enter 提交（input 焦点内；8.5.3 无 input_enter_says 键名，实测报错）
    key "K_RETURN" action Function(ai_submit_ui, char)
    key "K_KP_ENTER" action Function(ai_submit_ui, char)

    # 先处理已完成布局的消息，再取新回复；新回复会在下次计时滚动。
    timer 0.2 repeat True action [Function(ai_scroll_latest, char), Function(ai_poll, char)]

    # 首次显示后聚焦输入框
    if _ab_first:
        timer 0.01 action [SetScreenVariable("_ab_first", False), Function(ai_try_focus)]

screen ai_api_key_settings():
    modal True
    zorder 510

    $ _ak_sc = pref_ui_scale()
    $ _ak_t = min(1.0, max(0.0, (_ak_sc - 1.0) / 0.75))
    $ _ak_fs_title = pref_fs(32, 24, 56)
    $ _ak_fs_desc1 = pref_fs(23, 17, 40)
    $ _ak_fs_desc2 = pref_fs(21, 16, 37)
    $ _ak_fs_input = pref_fs(22, 16, 38)
    $ _ak_fs_btn = pref_fs(22, 16, 38)
    $ _ak_w = 850 if _ak_sc <= 1.0 else int(round(850 + 400 * _ak_t))
    $ _ak_pad_x = 34 if _ak_sc <= 1.0 else int(round(34 + 18 * _ak_t))
    $ _ak_text_w = 770 if _ak_sc <= 1.0 else (_ak_w - 2 * _ak_pad_x)
    $ _ak_input_w = 740 if _ak_sc <= 1.0 else (_ak_text_w - 24)

    on "hide" action Function(ai_discard_key_draft)
    key "game_menu" action Hide("ai_api_key_settings")
    key "rollback" action NullAction()
    key "rollforward" action NullAction()

    add Solid("#00000099")
    frame:
        align (0.5, 0.5)
        xsize _ak_w
        padding (_ak_pad_x, 30)
        background Solid("#1C1C24")
        vbox:
            spacing 16
            text "在线对话 · Agnes AI" size _ak_fs_title color "#F5F5F0"
            text "填入你自己的 Agnes AI（中国站）API 密钥。只在本次运行中保留，不写入存档。未填写时使用预设对话。" size _ak_fs_desc1 color "#E8E8E8" xsize _ak_text_w
            text "在线模式会把相关对话内容发给 Agnes AI，并使用你的账号额度。" size _ak_fs_desc2 color "#C5D4E3" xsize _ak_text_w
            frame:
                xfill True
                background Solid("#30303C")
                input:
                    value AIApiKeyInput()
                    mask "*"
                    length 256
                    copypaste True
                    action Function(ai_accept_key_draft)
                    xsize _ak_input_w
                    size _ak_fs_input
                    color "#FFFFFF"
            hbox:
                spacing 20
                textbutton "本次启用" action Function(ai_accept_key_draft) style "ai_style_button" text_size _ak_fs_btn
                textbutton "清除并离线" action [Function(ai_clear_api_key), Hide("ai_api_key_settings")] style "ai_style_button" text_size _ak_fs_btn
                textbutton "取消" action Hide("ai_api_key_settings") style "ai_style_button" text_size _ak_fs_btn

# ────────────────────────────────────────────────────────────────────────
# 样式与变换
# ────────────────────────────────────────────────────────────────────────
transform ab_spr_left:
    yalign 1.0
    xalign 0.0
    zoom 0.72

style ai_style_button is button:
    background Solid("#3A4A5A")
    hover_background Solid("#4A5A6A")
    padding (10, 10)
    size 22

style ai_style_button_text is button_text:
    color "#FFFFFF"
    size 22
    xalign 0.5
    yalign 0.5
