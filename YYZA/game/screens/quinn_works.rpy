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
    modal True
    zorder 120
    key "game_menu" action Hide("quinn_works_screen")

    add Solid("#0e0c08f2", xysize=(config.screen_width, config.screen_height))

    frame:
        xalign 0.5
        yalign 0.5
        xsize 900
        ysize 620
        background "#1a1712"
        padding (28, 22, 28, 22)

        vbox:
            spacing 10
            xalign 0.5

            text "国名系列 · 十部" size 24 color "#cdbfa0" bold True xalign 0.5
            add "#8b7355" xalign 0.5 yalign 0.07 xsize 300 ysize 1
            text "这宅子的十天，照着十部旧书排下来——每一本，都收着一条人命。" size 13 color "#8b7355" xalign 0.5

            viewport:
                xsize 840
                ysize 480
                scrollbars "vertical"
                vbox:
                    spacing 8
                    for w in _quinn_rows:
                        $ _unlocked = _quinn_layer >= w["reveal_layer"]
                        frame:
                            xfill True
                            background "#241f18"
                            padding (14, 10, 14, 10)
                            if _unlocked:
                                hbox:
                                    spacing 16
                                    text "[w['title']]" size 18 color "#cdbfa0" bold True xsize 200
                                    vbox:
                                        spacing 2
                                        text "——[w['victim']]" size 14 color "#b8924a"
                                        text "[w['device']]" size 14 color "#9a8f78"
                            else:
                                hbox:
                                    spacing 16
                                    text "？？？" size 18 color "#4a443c" bold True xsize 200
                                    text "（还翻不到这一本）" size 14 color "#4a443c"

            if _quinn_target is not None:
                textbutton "查看全部":
                    action SetScreenVariable("_quinn_show_all", True)
                    text_color "#b8924a" text_size 14 xalign 0.5

            textbutton "合上":
                action Hide("quinn_works_screen")
                text_color "#8b7355" text_size 14 xalign 0.5
