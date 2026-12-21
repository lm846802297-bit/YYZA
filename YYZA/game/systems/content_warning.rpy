# ============================================================================
# systems/content_warning.rpy —— 内容警示（首发一次 ＋ 关于页可重看）
# ----------------------------------------------------------------------------
# 口径：
#   · 首次进入标题画面弹一次；确认后写 persistent.content_warning_ack（一次即止）。
#   · 只写**内容类别**（谋杀／尸体／暴力／心理压迫／噪点抖动），
#     ⛔ 不点角色、手法、结局、层数（宪法 C1 不剧透）。
#   · 关于页留「内容警示」入口，随时可重看。
#   · ⛔ 不写任何计数／进度／缺口（宪法 C3 零分母）。
# 接入：
#   · 标题画面 on "show" → If(未确认, show_screen(...), NullAction())
#   · 关于页按钮 → show_screen(...)
# ============================================================================

default persistent.content_warning_ack = False

define CONTENT_WARNING_LINES = [
    "本作是一部以封闭宅邸为舞台的推理作品。",
    "故事中包含谋杀、尸体、暴力行为与心理压迫的描写。",
    "部分演出使用画面噪点与镜头抖动。",
    "本作中的人物、地点与事件均为虚构。",
    "建议十六岁以上玩家游玩。",
]


init python:

    def _cw_ack():
        """记下「已读」；幂等。"""
        persistent.content_warning_ack = True


screen content_warning_notice():

    modal True
    zorder 400

    $ _cw_s = pref_ui_scale()
    $ _cw_title_fs = pref_fs(34, 26, 56)
    $ _cw_body_fs = pref_fs(24, 18, 38)
    $ _cw_btn_fs = pref_fs(24, 18, 38)
    $ _cw_frame_w = min(1180, max(760, int(round(840 * max(0.9, _cw_s)))))
    $ _cw_pad_x = pref_fs(70, 56, 108)
    $ _cw_pad_top = pref_fs(56, 44, 84)
    $ _cw_pad_bot = pref_fs(48, 38, 72)
    $ _cw_gap = pref_fs(18, 14, 28)
    $ _cw_line_gap = pref_fs(10, 8, 16)
    $ _cw_rule_w = pref_fs(200, 160, 300)
    $ _cw_btn_w = pref_fs(260, 200, 360)
    $ _cw_btn_h = int(round(_cw_btn_fs * 1.85))
    $ _cw_null_h = pref_fs(8, 6, 12)

    add Solid("#080605f4")

    key "K_ESCAPE" action [Function(_cw_ack), Hide("content_warning_notice")]

    ## QA185：内容警示并入系统暗金面板语言（细金边、装饰衬线标题、金色细线、卡片按钮）。
    frame:
        xalign 0.5
        yalign 0.5
        xsize _cw_frame_w
        background Frame("gui/frame.png", gui.confirm_frame_borders, tile=gui.frame_tile)
        padding (_cw_pad_x, _cw_pad_top, _cw_pad_x, _cw_pad_bot)

        vbox:
            spacing _cw_gap
            xfill True

            text _("阅读前须知"):
                xalign 0.5
                font gui.nameplate_font
                size _cw_title_fs
                color "#d8b878"

            add Solid("#b8924a66") xalign 0.5 xsize _cw_rule_w ysize 1

            vbox:
                spacing _cw_line_gap
                xfill True

                for _cw_ln in CONTENT_WARNING_LINES:
                    text _(_cw_ln):
                        size _cw_body_fs
                        color "#e6dcc8"
                        line_spacing _cw_line_gap

            null height _cw_null_h

            textbutton _("我已了解"):
                action [Function(_cw_ack), Hide("content_warning_notice")]
                xalign 0.5
                xsize _cw_btn_w
                ysize _cw_btn_h
                text_size _cw_btn_fs
                background Frame("gui/button/choice_idle_background.png", Borders(6, 2, 6, 2), tile=False)
                hover_background Frame("gui/button/choice_hover_background.png", Borders(6, 2, 6, 2), tile=False)
                text_color "#e6dcc8"
                text_hover_color "#f3e2bc"
                text_xalign 0.5
                hover_xoffset 0
