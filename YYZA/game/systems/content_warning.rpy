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
    $ _cw_title_fs = pref_fs(30, 24, 52)
    $ _cw_body_fs = pref_fs(19, 16, 33)
    $ _cw_btn_fs = pref_fs(20, 16, 35)
    $ _cw_frame_w = min(1180, max(720, int(round(820 * max(0.9, _cw_s)))))
    $ _cw_pad_x = pref_fs(48, 36, 72)
    $ _cw_pad_top = pref_fs(40, 30, 54)
    $ _cw_pad_bot = pref_fs(36, 28, 50)
    $ _cw_gap = pref_fs(16, 12, 24)
    $ _cw_line_gap = pref_fs(8, 6, 12)
    $ _cw_rule_w = pref_fs(180, 150, 260)
    $ _cw_null_h = pref_fs(8, 6, 10)

    add Solid("#0b0a09ee")

    key "K_ESCAPE" action [Function(_cw_ack), Hide("content_warning_notice")]

    frame:
        xalign 0.5
        yalign 0.5
        xsize _cw_frame_w
        background "#1c1916f2"
        padding (_cw_pad_x, _cw_pad_top, _cw_pad_x, _cw_pad_bot)

        vbox:
            spacing _cw_gap
            xfill True

            text _("阅读前须知"):
                xalign 0.5
                size _cw_title_fs
                color "#cdbfa0"
                bold True

            add "#b8924a" xalign 0.5 xsize _cw_rule_w ysize 1

            for _cw_ln in CONTENT_WARNING_LINES:
                text _(_cw_ln):
                    size _cw_body_fs
                    color "#ded3bf"
                    line_spacing _cw_line_gap

            null height _cw_null_h

            textbutton _("我已了解"):
                action [Function(_cw_ack), Hide("content_warning_notice")]
                xalign 0.5
                text_size _cw_btn_fs
                text_color "#f3e2bc"
                text_hover_color "#ffffff"
