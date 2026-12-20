# -*- coding: utf-8 -*-
# ============================================================================
# screens/courtroom_testimony.rpy —— 麦卡托证言 · 逆转裁判式法庭轻量 UI
# ----------------------------------------------------------------------------
# 落点：麦卡托集会演说（d7_church lecture3）关键证言句（2026-10-12 m05631③：集会底＝会客厅）。
# 形式感：半透明暗底压在现场背景上；证言大字居中；底部「追问 / 异议！」两钮。
#   · 追问（press）：逼麦卡托多解释一句，不扣分、不判对错。
#   · 异议（objection）：仅 allow_objection=True（玩家攒够 R）时亮红可点；
#     点了弹「异议！」大字屏，剧本再接麦卡托压回来——不真驳倒。
# 接线（剧本侧）：
#   $ _ret = renpy.call_screen("testimony_church", line="……", allow_objection=(n>=3))
#   if _ret[0] == "objection": call screen objection_popup() ; ...
# ============================================================================

screen testimony_church(line, allow_objection):
    modal True
    zorder 260
    # QA167：字号、行距与按钮内边距随系统字号档缩放；≤1.0 档保持 1.0 基线。
    $ _tst_sc = pref_ui_scale()
    $ _tst_t = min(1.0, max(0.0, (_tst_sc - 1.0) / 0.75))
    $ _tst_fs_tag = pref_fs(13, 10, 23)
    $ _tst_fs_line = pref_fs(24, 18, 42)
    $ _tst_leading = pref_fs(38, 29, 66)
    $ _tst_fs_btn = pref_fs(18, 14, 32)
    $ _tst_line_w = 1100 if _tst_sc <= 1.0 else int(round(1100 + 500 * _tst_t))
    $ _tst_gap = 22 if _tst_sc <= 1.0 else int(round(22 + 10 * _tst_t))
    $ _tst_pad_h = 30 if _tst_sc <= 1.0 else int(round(30 + 18 * _tst_t))
    $ _tst_pad_v = 12 if _tst_sc <= 1.0 else int(round(12 + 8 * _tst_t))
    $ _tst_pad = (_tst_pad_h, _tst_pad_v, _tst_pad_h, _tst_pad_v)

    add Solid("#000000b8", xysize=(config.screen_width, config.screen_height))

    # 顶部小标签
    text "证言":
        size _tst_fs_tag
        color "#8a7a5a"
        xalign 0.5
        yalign 0.30

    # 证言大字
    text "[line]":
        size _tst_fs_line
        color "#ece0c2"
        xalign 0.5
        yalign 0.42
        text_align 0.5
        line_leading _tst_leading
        xsize _tst_line_w

    # 底部操作钮
    hbox:
        xalign 0.5
        yalign 0.72
        spacing _tst_gap

        button:
            action Return(("press",))
            background "#2a2520"
            hover_background "#3d362c"
            padding _tst_pad
            text "追问":
                size _tst_fs_btn
                color "#cdbfa0"

        button:
            if allow_objection:
                action Return(("objection",))
                background "#5a1818"
                hover_background "#7a2424"
            else:
                action Return(("noop",))
                background "#1c1c1c"
                hover_background "#1c1c1c"
            padding _tst_pad
            text "异议！":
                size _tst_fs_btn
                color ("#ff7a6a" if allow_objection else "#4a4a4a")


# 「异议！」大字弹屏（自消）。拍桌那一下的视觉锤。
transform objection_hit:
    on show:
        xalign 0.5 yalign 0.5
        xoffset 0
        linear 0.06 xoffset -14
        linear 0.06 xoffset 12
        linear 0.06 xoffset -8
        linear 0.06 xoffset 4
        linear 0.05 xoffset 0

screen objection_popup():
    modal False
    zorder 400
    # QA167：异议大字与描边随字号档缩放；≤1.0 档保持 1.0 基线。
    $ _obj_fs = pref_fs(92, 69, 161)
    $ _obj_outline = pref_fs(3, 2, 5)
    add Solid("#00000000", xysize=(config.screen_width, config.screen_height))
    text "异议！":
        size _obj_fs
        color "#e02020"
        outlines [(_obj_outline, "#ffffff", 0, 0)]
        text_align 0.5
        at objection_hit
