# -*- coding: utf-8 -*-
# ============================================================================
# screens/quinn_works.rpy —— 国名系列·十部作品卡（§5.2）
# ----------------------------------------------------------------------------
# 入口：工具箱「国名系列」。只读，不可改。
# 未到 reveal_layer 的卡是墨点（？？？），到了才翻出作品名与本案比拟点。
# ============================================================================

init python:
    def quinn_visible_target(works, focus_id, layer):
        if focus_id is None:
            return None
        return next((w for w in works
                     if w["id"] == focus_id and layer >= w["reveal_layer"]), None)


screen quinn_works_screen(focus_id=None):
    default _quinn_show_all = False
    $ _quinn_layer = getattr(persistent, "max_layer_ever", 0)
    $ _quinn_target = None if _quinn_show_all else quinn_visible_target(QUINN_WORKS, focus_id, _quinn_layer)
    $ _quinn_rows = QUINN_WORKS if _quinn_target is None else [_quinn_target]
    # QA165：字号与框距随系统字号档缩放；≤1.0 档保持 1.0 基线几何与字号。
    $ _qw_sc = pref_ui_scale()
    $ _qw_t = min(1.0, max(0.0, (_qw_sc - 1.0) / 0.75))
    $ _qw_fs_title = pref_fs(24, 18, 42)
    $ _qw_fs_sub = pref_fs(13, 11, 23)
    $ _qw_fs_card_title = pref_fs(18, 14, 31)
    $ _qw_fs_card_meta = pref_fs(14, 11, 24)
    $ _qw_fs_btn = pref_fs(14, 11, 24)
    $ _qw_fw = 900 if _qw_sc <= 1.0 else int(round(900 + 600 * _qw_t))
    $ _qw_fh = 620 if _qw_sc <= 1.0 else int(round(620 + 400 * _qw_t))
    $ _qw_pad_h = 28 if _qw_sc <= 1.0 else int(round(28 + 16 * _qw_t))
    $ _qw_pad_v = 22 if _qw_sc <= 1.0 else int(round(22 + 12 * _qw_t))
    $ _qw_pad = (28, 22, 28, 22) if _qw_sc <= 1.0 else (_qw_pad_h, _qw_pad_v, _qw_pad_h, _qw_pad_v)
    $ _qw_vw = 840 if _qw_sc <= 1.0 else int(round(840 + 560 * _qw_t))
    $ _qw_vh = 480 if _qw_sc <= 1.0 else int(round(480 + 210 * _qw_t))
    $ _qw_rule_w = 300 if _qw_sc <= 1.0 else int(round(300 + 120 * _qw_t))
    $ _qw_title_col = 200 if _qw_sc <= 1.0 else int(round(200 + 160 * _qw_t))
    $ _qw_card_gap = 16 if _qw_sc <= 1.0 else int(round(16 + 14 * _qw_t))
    $ _qw_card_pad_h = 14 if _qw_sc <= 1.0 else int(round(14 + 10 * _qw_t))
    $ _qw_card_pad_v = 10 if _qw_sc <= 1.0 else int(round(10 + 8 * _qw_t))
    $ _qw_card_pad = (14, 10, 14, 10) if _qw_sc <= 1.0 else (_qw_card_pad_h, _qw_card_pad_v, _qw_card_pad_h, _qw_card_pad_v)
    $ _qw_list_sp = 8 if _qw_sc <= 1.0 else int(round(8 + 6 * _qw_t))
    $ _qw_meta_sp = 2 if _qw_sc <= 1.0 else int(round(2 + 2 * _qw_t))
    $ _qw_vbox_sp = 10 if _qw_sc <= 1.0 else int(round(10 + 8 * _qw_t))
    modal True
    zorder 120
    key "game_menu" action Hide("quinn_works_screen")

    add Solid("#0e0c08f2", xysize=(config.screen_width, config.screen_height))

    frame:
        xalign 0.5
        yalign 0.5
        xsize _qw_fw
        ysize _qw_fh
        background "#1a1712"
        padding _qw_pad

        vbox:
            spacing _qw_vbox_sp
            xalign 0.5

            text "国名系列 · 十部" size _qw_fs_title color "#cdbfa0" bold True xalign 0.5
            add "#8b7355" xalign 0.5 yalign 0.07 xsize _qw_rule_w ysize 1
            text "这宅子的十天，照着十部旧书排下来——每一本，都收着一条人命。" size _qw_fs_sub color "#8b7355" xalign 0.5

            viewport:
                xsize _qw_vw
                ysize _qw_vh
                scrollbars "vertical"
                vbox:
                    spacing _qw_list_sp
                    for w in _quinn_rows:
                        $ _unlocked = _quinn_layer >= w["reveal_layer"]
                        frame:
                            xfill True
                            background "#241f18"
                            padding _qw_card_pad
                            if _unlocked:
                                hbox:
                                    spacing _qw_card_gap
                                    text "[w['title']]" size _qw_fs_card_title color "#cdbfa0" bold True xsize _qw_title_col
                                    vbox:
                                        spacing _qw_meta_sp
                                        text "——[w['victim']]" size _qw_fs_card_meta color "#b8924a"
                                        text "[w['device']]" size _qw_fs_card_meta color "#9a8f78"
                            else:
                                hbox:
                                    spacing _qw_card_gap
                                    text "？？？" size _qw_fs_card_title color "#4a443c" bold True xsize _qw_title_col
                                    text "（还翻不到这一本）" size _qw_fs_card_meta color "#4a443c"

            if _quinn_target is not None:
                textbutton "查看全部":
                    action SetScreenVariable("_quinn_show_all", True)
                    text_color "#b8924a" text_size _qw_fs_btn xalign 0.5

            textbutton "合上":
                action Hide("quinn_works_screen")
                text_color "#8b7355" text_size _qw_fs_btn xalign 0.5
