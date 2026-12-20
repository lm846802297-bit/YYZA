# 已读两封信时，可以在原进度中并排重读；不代替读信或提交反思。
init python:
    def can_recompare_read_letters():
        return (not getattr(store, "main_menu", False)
                and not getattr(store, "_in_replay", False)
                and (getattr(store, "saved_story_day", 0) or 0) >= 1
                and has("H24") and has("H25") and not has("H26"))

    def record_recompared_letters():
        if can_recompare_read_letters():
            # Keep confirmed notes if the parent interaction restarts on load.
            renpy.retain_after_load()
            add_clue("H26", title="同时寄到的两封信",
                     text="两封信几乎同时寄达。", category="H")

screen recompare_read_letters():
    modal True
    zorder 320
    key "K_ESCAPE" action Hide("recompare_read_letters")
    default compared = False
    # QA166：字号与弹窗留白随系统字号档缩放；≤1.0 档保持 1.0 基线几何与字号。
    $ _rc_sc = pref_ui_scale()
    $ _rc_t = min(1.0, max(0.0, (_rc_sc - 1.0) / 0.75))
    $ _rc_fs_title = pref_fs(28, 21, 49)
    $ _rc_fs_body = pref_fs(24, 18, 42)
    $ _rc_fs_btn = pref_fs(33, 25, 58)
    $ _rc_fw = 820 if _rc_sc <= 1.0 else int(round(820 + 460 * _rc_t))
    $ _rc_pad_h = 42 if _rc_sc <= 1.0 else int(round(42 + 24 * _rc_t))
    $ _rc_pad_v = 34 if _rc_sc <= 1.0 else int(round(34 + 22 * _rc_t))
    $ _rc_pad = (_rc_pad_h, _rc_pad_v, _rc_pad_h, _rc_pad_v)
    $ _rc_sp = 20 if _rc_sc <= 1.0 else int(round(20 + 14 * _rc_t))
    $ _rc_btn_sp = 20 if _rc_sc <= 1.0 else int(round(20 + 14 * _rc_t))

    add Solid("#090705cf")

    frame:
        align (0.5, 0.5)
        xsize _rc_fw
        padding _rc_pad
        background Solid("#19150f")

        vbox:
            spacing _rc_sp
            text "委托信与恐吓信" size _rc_fs_title color "#f3e2bc"
            if compared:
                text "（两封信几乎同时送到。委托信和恐吓信的寄出时间，没差几个小时。）" size _rc_fs_body color "#e8dcc8"
            else:
                text "（我把署名伊都的委托信和那封剪贴的恐吓信并排放好。）" size _rc_fs_body color "#e8dcc8"
            hbox:
                spacing _rc_btn_sp
                textbutton "先收起来":
                    text_size _rc_fs_btn
                    action Hide("recompare_read_letters")
                if compared:
                    textbutton "把对照结果记进手帐":
                        text_size _rc_fs_btn
                        action [Function(record_recompared_letters), Hide("recompare_read_letters")]
                else:
                    textbutton "对照寄出的时间":
                        text_size _rc_fs_btn
                        action SetScreenVariable("compared", True)
