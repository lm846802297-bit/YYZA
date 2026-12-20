# -*- coding: utf-8 -*-
# ============================================================================
# screens/stuck_helper_screen.rpy —— 统一卡关求助屏（三档提示收拢成一处）
# ----------------------------------------------------------------------------
# 为什么有它：原来三档提示是散的——
#   · 元提示方向（「这一环，嫌疑落在谁身」）藏在 notebook_3d 手帐里；
#   · 内心独白（香月按线索数的倾向 OS）逻辑写好却全程没接线（internal_monologue.rpy）；
#   · 教堂物象回顾（原「十块砖」面板，2026-11-06 改粉笔浮现式）是场景固定演出，不是全局卡关入口。
# 本屏把前两档聚合成一个 quick_menu 随时可呼出的轻 overlay。
# 铁律（H.3.4 不代劳）：只给"方向感"，不给凶手名/不给答案；空态不硬撑。
# ============================================================================

init python:
    def sh_ui_scale():
        try:
            _s = float(preferences.text_size_scale)
        except Exception:
            _s = 1.0
        return max(0.75, min(1.75, _s))

    def sh_fs(base, lo, hi):
        return max(lo, min(hi, int(round(base * sh_ui_scale()))))


screen stuck_helper_screen():
    modal True
    zorder 250
    key "K_ESCAPE" action Hide("stuck_helper_screen")
    add Solid("#050303", xysize=(config.screen_width, config.screen_height))

    $ _sh_s = sh_ui_scale()
    $ _sh_panel_w = int(round(820 + 180 * (_sh_s - 1.0)))
    $ _sh_pad_x = int(round(32 * _sh_s))
    $ _sh_pad_y = int(round(24 * _sh_s))
    $ _sh_content_w = _sh_panel_w - 2 * _sh_pad_x
    $ _sh_gap = int(round(14 * _sh_s))
    $ _sh_line_w = min(_sh_content_w, int(round(500 * _sh_s)))
    $ _sh_title_fs = sh_fs(26, 20, 40)
    $ _sh_sub_fs = sh_fs(12, 10, 18)
    $ _sh_head_fs = sh_fs(12, 10, 18)
    $ _sh_mono_fs = sh_fs(15, 12, 24)
    $ _sh_cell_fs = sh_fs(13, 11, 22)
    $ _sh_notice_fs = sh_fs(11, 10, 18)
    $ _sh_scene_fs = sh_fs(13, 11, 22)
    $ _sh_foot_fs = sh_fs(11, 10, 18)
    $ _sh_btn_fs = sh_fs(14, 11, 22)
    $ _sh_btn_px = int(round(20 * _sh_s))
    $ _sh_btn_py = int(round(8 * _sh_s))
    $ _sh_gap_s = int(round(6 * _sh_s))
    $ _sh_gap_m = int(round(8 * _sh_s))
    $ _sh_gap_l = int(round(14 * _sh_s))

    frame:
        xalign 0.5
        yalign 0.5
        xsize _sh_panel_w
        background "#0d0b08"
        padding (_sh_pad_x, _sh_pad_y, _sh_pad_x, _sh_pad_y)

        vbox:
            spacing _sh_gap
            xalign 0.5
            xsize _sh_content_w

            text "卡在哪了？":
                size _sh_title_fs
                color "#f3e2bc"
                bold True
                xalign 0.5

            text "（不是答案——是香月自己也在犯嘀咕。）":
                size _sh_sub_fs
                color "#6b5d48"
                xalign 0.5
                xmaximum _sh_content_w

            add Solid("#b8924a", xsize=_sh_line_w, ysize=1):
                xalign 0.5

            # 香月的内心独白倾向（实时按已收集线索数算 lost/pointing/doubting）
            text "［香月心里］":
                size _sh_head_fs
                color "#8b7355"
                xalign 0.0
            $ _stuck_monologue = monologue.on_stuck() if hasattr(store, 'monologue') else "（香月沉默着——他还没想清楚。）"
            text "[_stuck_monologue]":
                size _sh_mono_fs
                color "#e8dcc0"
                xalign 0.0
                xmaximum _sh_content_w

            # 元提示方向（手帐此刻若有「嫌疑落在谁身」格，就一并列出；空则整段不显示）
            $ _mh = mh_rows_for_render()
            if _mh:
                null height _sh_gap_s
                text "—— 方向（不是结论）——":
                    size _sh_head_fs
                    color "#8b7355"
                    xalign 0.0
                for r in _mh:
                    if r["kind"] == "cell":
                        text "· [r['text']]":
                            size _sh_cell_fs
                            color "#cdbfa0"
                            xalign 0.0
                            xmaximum _sh_content_w
                    elif r["kind"] == "notice":
                        text "[r['text']]":
                            size _sh_notice_fs
                            color "#6b5d48"
                            xalign 0.0
                            xmaximum _sh_content_w

            # 第三档：现场/环境暗示方向（教堂物象、铭牌、唱片翻面——只指方向不代看）
            null height _sh_gap_s
            text "—— 现场（再点一次那些看过一眼的东西）——":
                size _sh_head_fs
                color "#8b7355"
                xalign 0.0
                xmaximum _sh_content_w
            text "· 铭牌、被翻面的唱片——有没有哪个你扫过一眼、却没停下来想的？":
                size _sh_scene_fs
                color "#cdbfa0"
                xalign 0.0
                xmaximum _sh_content_w

            null height _sh_gap_m
            add Solid("#8b2635", xsize=_sh_line_w, ysize=1):
                xalign 0.5

            text "系统不替你推理。——真卡住了，再回去翻手帐。":
                size _sh_foot_fs
                italic True
                color "#8b7355"
                xalign 0.5
                xmaximum _sh_content_w

            null height _sh_gap_l
            button:
                action Hide("stuck_helper_screen")
                background "#2a5a4a"
                hover_background "#3a6a5a"
                padding (_sh_btn_px, _sh_btn_py, _sh_btn_px, _sh_btn_py)
                xalign 0.5
                text "继续想":
                    size _sh_btn_fs
                    color "#e8f0e8"
                    bold True