# ============================================================================
# systems/bookmark_system.rpy —— 三色书签标注系统
# 灵感：诡计×逻辑 1-2
# 绿色=有点在意，红色=非常在意，三周目回放高亮
# ============================================================================
init offset = -3

default persistent.bookmarks = []
default new_bookmark_text = ""

init python:
    def add_bookmark(color):
        """添加书签"""
        entry = new_bookmark_text.strip()
        if entry:
            persistent.bookmarks.append({
                "text": entry,
                "color": color,
            })
            store.new_bookmark_text = ""
            try: unlock_achievement("bookmark_added")
            except Exception: pass
            renpy.notify("书签记下了。")
            renpy.save_persistent()

    def close_bookmark_system():
        """关闭书签屏：清掉未提交的输入草稿，避免下次打开残留。"""
        store.new_bookmark_text = ""
        renpy.hide_screen("bookmark_system_screen")


screen bookmark_system_screen():
    modal True
    zorder 100
    # QA168：字号、框宽高、输入框与列表区随系统字号档缩放；≤1.0 档保持 1.0 基线。
    $ _bm_sc = pref_ui_scale()
    $ _bm_t = min(1.0, max(0.0, (_bm_sc - 1.0) / 0.75))
    $ _bm_fs_title = pref_fs(26, 20, 46)
    $ _bm_fs_sub = pref_fs(14, 11, 25)
    $ _bm_fs_label = pref_fs(16, 13, 28)
    $ _bm_fs_btn = pref_fs(14, 11, 25)
    $ _bm_fs_input = pref_fs(33, 25, 58)
    $ _bm_fs_dot = pref_fs(18, 14, 32)
    $ _bm_fs_item = pref_fs(14, 11, 25)
    $ _bm_fw = 700 if _bm_sc <= 1.0 else int(round(700 + 420 * _bm_t))
    $ _bm_f1_h = 150 if _bm_sc <= 1.0 else int(round(150 + 90 * _bm_t))
    $ _bm_f2_h = 400 if _bm_sc <= 1.0 else int(round(400 + 140 * _bm_t))
    $ _bm_f1_y = 0.18 if _bm_sc <= 1.0 else 0.215
    $ _bm_f2_y = 0.52 if _bm_sc <= 1.0 else 0.80
    $ _bm_title_y = 0.05 if _bm_sc <= 1.0 else 0.042
    $ _bm_line_y = 0.085 if _bm_sc <= 1.0 else 0.093
    $ _bm_sub_y = 0.115 if _bm_sc <= 1.0 else 0.128
    $ _bm_pad = 20 if _bm_sc <= 1.0 else int(round(20 + 12 * _bm_t))
    $ _bm_padding = (_bm_pad, _bm_pad, _bm_pad, _bm_pad)
    $ _bm_null1 = 10 if _bm_sc <= 1.0 else int(round(10 + 6 * _bm_t))
    $ _bm_null2 = 15 if _bm_sc <= 1.0 else int(round(15 + 8 * _bm_t))
    $ _bm_input_w = 500 if _bm_sc <= 1.0 else int(round(500 + 380 * _bm_t))
    $ _bm_input_h = 35 if _bm_sc <= 1.0 else int(round(35 + 35 * _bm_t))
    $ _bm_btn_sp = 20 if _bm_sc <= 1.0 else int(round(20 + 12 * _bm_t))
    $ _bm_vp_w = 640 if _bm_sc <= 1.0 else int(round(640 + 300 * _bm_t))
    $ _bm_vp_h = 310 if _bm_sc <= 1.0 else int(round(310 + 120 * _bm_t))
    $ _bm_close_y = 0.94 if _bm_sc <= 1.0 else 0.965
    $ _bm_item_sp = 10 if _bm_sc <= 1.0 else int(round(10 + 8 * _bm_t))
    $ _bm_item_pad = 10 if _bm_sc <= 1.0 else int(round(10 + 6 * _bm_t))
    $ _bm_item_padding = (_bm_item_pad, _bm_item_pad, _bm_item_pad, _bm_item_pad)
    $ _bm_row_sp = 12 if _bm_sc <= 1.0 else int(round(12 + 8 * _bm_t))

    add Solid("#1a1a1a")

    text "三色书签":
        xalign 0.5 yalign _bm_title_y size _bm_fs_title color "#cdbfa0" bold True
    add "#b8924a" xalign 0.5 yalign _bm_line_y xsize 300 ysize 1
    text "用不同颜色记下你在意的剧情点，之后可在这里翻看。":
        xalign 0.5 yalign _bm_sub_y size _bm_fs_sub color "#888"

    # 添加新书签
    frame:
        xalign 0.5 yalign _bm_f1_y xsize _bm_fw ysize _bm_f1_h background "#2a2520" padding _bm_padding
        vbox:
            text "添一条书签：":
                size _bm_fs_label color "#8b7355" bold True
            null height _bm_null1

            input:
                id "bookmark_input"
                value VariableInputValue("new_bookmark_text")
                xalign 0.5
                xsize _bm_input_w
                ysize _bm_input_h
                size _bm_fs_input
                color "#f3e2bc"

            null height _bm_null2

            hbox:
                xalign 0.5 spacing _bm_btn_sp
                textbutton "🟢 绿色（有点在意）":
                    action Function(add_bookmark, "green")
                    text_color "#cdbfa0" text_size _bm_fs_btn
                textbutton "🔴 红色（非常在意）":
                    action Function(add_bookmark, "red")
                    text_color "#ff6b6b" text_size _bm_fs_btn

    # 当前书签列表
    frame:
        xalign 0.5 yalign _bm_f2_y xsize _bm_fw ysize _bm_f2_h background "#2a2520" padding _bm_padding
        vbox:
            text "📑 你贴过的书签：":
                size _bm_fs_label color "#8b7355" bold True
            null height _bm_null2

            if len(persistent.bookmarks) == 0:
                text "还没有书签——在上面添加第一个吧！":
                    size _bm_fs_item color "#888" xalign 0.5 yalign 0.5
            else:
                viewport:
                    xsize _bm_vp_w
                    ysize _bm_vp_h
                    mousewheel True
                    draggable True
                    scrollbars "vertical"
                    vbox:
                        spacing _bm_item_sp
                        for bookmark in persistent.bookmarks:
                            frame:
                                xfill True background "#3a3530" padding _bm_item_padding
                                hbox:
                                    spacing _bm_row_sp
                                    if bookmark["color"] == "red":
                                        text "🔴" size _bm_fs_dot
                                    else:
                                        text "🟢" size _bm_fs_dot
                                    text bookmark["text"].replace("{", "{{"):
                                        substitute False
                                        size _bm_fs_item color "#f3e2bc"

    textbutton "关闭":
        action Function(close_bookmark_system) xalign 0.5 yalign _bm_close_y text_color "#888" text_size _bm_fs_btn

    key "game_menu" action Function(close_bookmark_system)
