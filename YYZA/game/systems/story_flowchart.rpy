# ============================================================================
# 读法轨迹：只回看本档已到达的读法及亲手提交的判断。
# ============================================================================
init offset = -3

init python:
    def fc_visible_layers():
        reached = current_layer()
        return [item for item in LAYER_TABLE if item[0] <= reached]

    def fc_readings(want):
        readings = []
        for sid, state in (hs_results or {}).items():
            if state in want and hs_visible(sid):
                card = SOLUTION_CARDS[sid]
                readings.append((hs_case_label(card.get("case", "")), sid, hs_escape(hs_player_title(card.get("title") or "一张卡"))))
        return sorted(readings)

    def fc_ui_scale():
        try:
            scale = float(getattr(preferences, "text_size_scale", 1.0) or 1.0)
        except Exception:
            scale = 1.0
        return max(0.75, min(1.75, scale))

    def fc_fs(base, minimum, maximum):
        return int(round(max(minimum, min(maximum, base * fc_ui_scale()))))

screen story_flowchart_screen():
    modal True
    zorder 251

    add Solid("#14110d")
    key "game_menu" action Hide("story_flowchart_screen")

    $ _layers = fc_visible_layers()
    $ _blood = fc_readings(("rejected",))
    $ _kept = fc_readings(("verified",))
    $ _hang = fc_readings(("partial",))

    $ _ui_s = fc_ui_scale()
    $ _ui_g = max(0.0, min(1.0, (_ui_s - 1.0) / 0.75))
    $ _vp_w = int(round(1040 + 420 * _ui_g))
    $ _content_w = _vp_w - 40
    $ _divider_w = int(round(360 + 120 * _ui_g))
    $ _top_margin = int(round(34 + 10 * _ui_g))
    $ _head_gap = int(round(8 + 4 * _ui_g))
    $ _vp_h = int(round(620 + 180 * _ui_g))
    $ _main_gap = int(round(12 + 8 * _ui_g))
    $ _row_gap = int(round(7 + 4 * _ui_g))
    $ _col_gap = int(round(10 + 6 * _ui_g))
    $ _break_gap = int(round(8 + 6 * _ui_g))
    $ _tiny_gap = int(round(4 + 4 * _ui_g))
    $ _end_gap = int(round(10 + 6 * _ui_g))

    $ _fs_title = fc_fs(26, 20, 34)
    $ _fs_sub = fc_fs(14, 11, 20)
    $ _fs_sec = fc_fs(17, 13, 24)
    $ _fs_layer = fc_fs(19, 14, 28)
    $ _fs_row = fc_fs(15, 12, 23)
    $ _fs_tag = fc_fs(13, 11, 20)
    $ _fs_empty1 = fc_fs(15, 12, 23)
    $ _fs_empty2 = fc_fs(13, 11, 20)
    $ _fs_close = fc_fs(16, 13, 22)
    $ _title_max_w = max(240, _content_w - (4 * _fs_row + 2 * _fs_tag + 2 * _col_gap + 20))

    vbox:
        xalign 0.5
        ypos _top_margin
        xsize _vp_w
        spacing _head_gap

        text "读法轨迹 · 你走过的路":
            xalign 0.5
            size _fs_title
            color "#cdbfa0"

        add Solid("#7a6a44", xsize=_divider_w, ysize=1):
            xalign 0.5

        text "立住的亮着，没走通的留着印——这些印子，就是你读这本书的路":
            xalign 0.5
            text_align 0.5
            size _fs_sub
            color "#8a8270"

        viewport:
            xsize _vp_w
            ysize _vp_h
            scrollbars "vertical"
            draggable True
            mousewheel True
            spacing 0

            vbox:
                xsize _content_w
                xalign 0.5
                spacing _main_gap

                if _layers:
                    text "走过的读法" size _fs_sec color "#b8924a"
                    add Solid("#3a3328", xsize=_content_w, ysize=1)
                    for _num, _name, _color in _layers:
                        text ("· " + _name) id ("fc_layer_%d" % _num) size _fs_layer color _color
                    null height _break_gap

                if _blood:
                    null height _tiny_gap
                    text "被现实划掉的读法":
                        size _fs_sec
                        color "#a85a4e"
                    vbox:
                        xsize _content_w
                        spacing _row_gap
                        for _case, _sid, _title in _blood:
                            hbox:
                                spacing _col_gap
                                text _case:
                                    size _fs_row
                                    color "#6e463f"
                                text _title:
                                    id ("fc_reading_" + _sid)
                                    size _fs_row
                                    color "#8a3b32"
                                    xmaximum _title_max_w
                                text "驳回":
                                    size _fs_tag
                                    color "#6e463f"

                if _kept:
                    null height _tiny_gap
                    text "立住的读法":
                        size _fs_sec
                        color "#cdbfa0"
                    vbox:
                        xsize _content_w
                        spacing _row_gap
                        for _case, _sid, _title in _kept:
                            hbox:
                                spacing _col_gap
                                text _case:
                                    size _fs_row
                                    color "#8a7d5a"
                                text _title:
                                    id ("fc_reading_" + _sid)
                                    size _fs_row
                                    color "#cdbfa0"
                                    xmaximum _title_max_w
                                text "印证":
                                    size _fs_tag
                                    color "#8a7d5a"

                if _hang:
                    null height _tiny_gap
                    text "还悬着、没被定论的读法":
                        size _fs_sec
                        color "#7a7468"
                    vbox:
                        xsize _content_w
                        spacing _row_gap
                        for _case, _sid, _title in _hang:
                            hbox:
                                spacing _col_gap
                                text _case:
                                    size _fs_row
                                    color "#5d5850"
                                text _title:
                                    id ("fc_reading_" + _sid)
                                    size _fs_row
                                    color "#7a7468"
                                    xmaximum _title_max_w
                                text "存疑":
                                    size _fs_tag
                                    color "#5d5850"

                if not (_blood or _kept or _hang):
                    null height _end_gap
                    text "到这里，还没有你亲手下的判断。":
                        xalign 0.5
                        text_align 0.5
                        size _fs_empty1
                        color "#6a6258"
                    text "去手帐的「假设」页，把你此刻信的读法写下来——错了也留着，那也是路。":
                        xalign 0.5
                        text_align 0.5
                        size _fs_empty2
                        color "#5a544c"
                        xmaximum _content_w

                null height _end_gap

    textbutton "合上":
        action Hide("story_flowchart_screen")
        xalign 0.5
        yalign 0.95
        text_size _fs_close
        text_color "#9a8f76"
        text_hover_color "#e0d4b0"
