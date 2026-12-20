# 旧档兼容：在现有进度内补读第三日问讯，不跳回主线，也不改终局门槛。
init python:
    def d3_questionnaire_review_pending():
        return (not getattr(store, "main_menu", False)
                and not getattr(store, "_in_replay", False)
                and (getattr(store, "saved_story_day", 0) or 0) >= 4
                and (not has("U15") or not has("H39")))

    def d3_questionnaire_review_finish():
        if not d3_questionnaire_review_pending():
            return
        # Keep confirmed notes if the parent interaction restarts on load.
        renpy.retain_after_load()
        for cid in ("U15", "H39"):
            if not has(cid):
                info = CLUES[cid]
                add_clue(cid, title=info["title"], text=info["text"],
                         category=cid[0], silent=(cid == "U15"))

screen d3_questionnaire_review():
    modal True
    zorder 320
    key "K_ESCAPE" action Hide("d3_questionnaire_review")
    default page = 0
    # QA166：字号与弹窗留白随系统字号档缩放；≤1.0 档保持 1.0 基线几何与字号。
    $ _d3_sc = pref_ui_scale()
    $ _d3_t = min(1.0, max(0.0, (_d3_sc - 1.0) / 0.75))
    $ _d3_fs_title = pref_fs(28, 21, 49)
    $ _d3_fs_body = pref_fs(24, 18, 42)
    $ _d3_fs_btn = pref_fs(33, 25, 58)
    $ _d3_fw = 820 if _d3_sc <= 1.0 else int(round(820 + 460 * _d3_t))
    $ _d3_pad_h = 42 if _d3_sc <= 1.0 else int(round(42 + 24 * _d3_t))
    $ _d3_pad_v = 34 if _d3_sc <= 1.0 else int(round(34 + 22 * _d3_t))
    $ _d3_pad = (_d3_pad_h, _d3_pad_v, _d3_pad_h, _d3_pad_v)
    $ _d3_sp = 20 if _d3_sc <= 1.0 else int(round(20 + 14 * _d3_t))
    $ _d3_btn_sp = 20 if _d3_sc <= 1.0 else int(round(20 + 14 * _d3_t))

    add Solid("#090705cf")
    frame:
        align (0.5, 0.5)
        xsize _d3_fw
        padding _d3_pad
        background Solid("#19150f")

        vbox:
            spacing _d3_sp

            text "第三日 · 问讯摘录":
                size _d3_fs_title
                color "#f3e2bc"

            if page == 0:
                text "木更津：还有一点。另有一个山部可能会看漏的人。" size _d3_fs_body color "#e8dcc8"
                text "「另有一个？其他还有谁……你是说大厨吗？」" size _d3_fs_body color "#e8dcc8"
            elif page == 1:
                text "木更津：非也。" size _d3_fs_body color "#e8dcc8"
                text "我也思考了一下，但是想不出来。今镜家的人也好，用人也好，甚至连查案方的人应该都被包含在文氏图里了。" size _d3_fs_body color "#e8dcc8"
                text "「那你说是谁？」" size _d3_fs_body color "#e8dcc8"
            else:
                text "木更津：就是畝傍自己啊。" size _d3_fs_body color "#e8dcc8"

            hbox:
                spacing _d3_btn_sp
                textbutton "先不看":
                    text_size _d3_fs_btn
                    action Hide("d3_questionnaire_review")
                if page < 2:
                    textbutton "继续读":
                        text_size _d3_fs_btn
                        action SetScreenVariable("page", page + 1)
                else:
                    textbutton "把笔录收进手帐":
                        text_size _d3_fs_btn
                        action [Function(d3_questionnaire_review_finish), Hide("d3_questionnaire_review")]
