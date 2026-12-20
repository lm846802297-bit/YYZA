# -*- coding: utf-8 -*-
# ============================================================================
# screens/estate_scene_screen.rpy —— 苍鸦城馆内「地点场景」屏（探索玩法 · 第 5 件套）
# ----------------------------------------------------------------------------
# 出处：主人 m00001「建议把探索做成跟鸦一样，有地图，有图标，点图标到场景后显示
#       bg，再显示在场的人物立绘，点击人物立绘可以和人物对话」
#   形态原型＝`screens/nohu_scene_screen.rpy`（鸦 DLC 地点场景屏：底图＋热点＋离开）
#   增量＝**在场人物立绘**与「点立绘说话」——鸦的场景屏没有这一层，本屏是主体新增。
#
# 分工（⛔ 屏里不写规则、不写数据）：
#   · 底图 ⇒ `systems/estate_scene.rpy:estate_scene_bg()`（二周目异变同源 get_week2_bg）
#   · 在场立绘 ⇒ `estate_cast_present()`（投影 ESTATE_CAST，⛔ 第二份日程）
#   · 点立绘听哪一句 ⇒ `estate_cast_talk_entry()`／`estate_cast_idle_line()`（hub 分派）
#   · 往里走 ⇒ `estate_scene_forward()` 报（剧情段／勘验站），本屏只管按钮在不在
#
# ⚠️ 已踩过的屏坑（同 nohu_map_screen.rpy 头注，⛔ 别重犯）：
#   ① ⛔ `text "[f()]"`（插值不认函数调用）⇒ 一律先 `$` 算好再插变量名
#   ② 立绘原图高约 1400px（`_SPR_SIZE`）⇒ 必须经 `spr_fit_alpha(name, 800)` 等比缩放，
#      ⛔ 直接 `add "spr_xxx"` 会顶出 1080 屏
#   ③ 立绘 `yalign 1.0`（同 `systems/stage.rpy:sprite_*` 的底对齐），
#      ⛔ 不要按顶对齐摆（脚会悬在半空）
#   ④ 屏内 ⛔ 不用三元表达式（判据 23）⇒ 一律 if/elif 块
#
# ⛔ 玩家面纪律：⛔ 不显示在场人数／遭遇条数（零分母 C3）；⛔ 不写「可交谈」标记、
#   ⛔ 不预告谁有话说（走过去、点一下才知道——同地图屏「不写某某在这里」的既定形态）。
#
# 出口（必须存在，判据 35fm／`check_modal_screen_return.py`）：
#   `Return("talk:<who>")` / `Return("in")` / `Return("leave")`
# ============================================================================


init python:
    ## 立绘上屏：等比缩到 h 高；hover 时整体提亮一档（⛔ 不换图、⛔ 不画框）
    def estate_scene_spr(name, h=800, glow=False):
        _t = spr_fit_alpha(name, h)
        if glow:
            return Transform(_t, matrixcolor=BrightnessMatrix(0.05))
        return _t

    # QA153：地点场景屏字号／顶底条／立绘高度随 preferences.text_size_scale 适配（0.75–1.75）
    def estate_scene_ui_scale():
        try:
            _s = float(preferences.text_size_scale)
        except Exception:
            _s = 1.0
        return max(0.75, min(1.75, _s))

    def estate_scene_fs(base, lo, hi):
        return max(lo, min(hi, int(round(base * estate_scene_ui_scale()))))


screen estate_scene_screen():
    modal True
    zorder 240
    # QA114：ESC 等同「（回身。）」。
    key "K_ESCAPE" action Return("leave")
    ## 悬停中的人物（底行提示）——屏内变量，⛔ 不写进 store
    default _hov = ""
    default _hov_who = ""

    ## ---- 预计算（text 插值不认函数调用）----
    $ _pid = estate_here
    $ _p = estate_place(_pid)
    $ _nm = _p.get("name", "")
    $ _ds = _p.get("desc", "")
    $ _now = estate_time_label()
    $ _bg = estate_scene_bg(_pid)
    $ _fk, _fv = estate_scene_forward(_pid)
    $ _peo = estate_cast_present(_pid)
    $ _nn = len(_peo)
    $ _slots = estate_scene_slots(_nn)

    ## ---- QA153 响应式几何：1.0 档与原布局逐像素一致；0.75–1.75 档随字号伸缩 ----
    $ _us = estate_scene_ui_scale()
    $ _ut = max(0.0, min(1.0, (_us - 1.0) / 0.75))
    $ _W = int(config.screen_width)
    $ _H = int(config.screen_height)
    $ _fs_title = estate_scene_fs(36, 27, 63)
    $ _fs_time = estate_scene_fs(22, 17, 39)
    $ _fs_name = estate_scene_fs(22, 17, 39)
    $ _fs_hov = estate_scene_fs(23, 17, 40)
    $ _fs_desc = estate_scene_fs(21, 16, 37)
    $ _fs_btn = estate_scene_fs(25, 19, 44)
    $ _top_pad = int(round(12 * _us))
    $ _title_lh = int(round(_fs_title * 1.22))
    $ _time_gap = int(round(8 * _us))
    $ _title_y = _top_pad
    $ _time_y = _title_y + _title_lh + _time_gap
    $ _time_lh = int(round(_fs_time * 1.22))
    $ _top_bottom = int(round(21 * _us))
    $ _top_h = _time_y + _time_lh + _top_bottom
    $ _name_y = int(round(4 * _us))
    $ _name_lh = int(round(_fs_name * 1.25))
    $ _desc_y = _name_y + _name_lh + int(round(2 * _ut))
    $ _hov_y = _desc_y - int(round(2 * (1.0 - _ut)))
    $ _second_fs = max(_fs_desc, _fs_hov)
    $ _second_lh = int(round(_second_fs * 1.25))
    $ _btn_y = _desc_y + _second_lh + int(round(11 * _us))
    $ _btn_lh = int(round(_fs_btn * 1.25))
    if _us <= 1.0:
        $ _bottom_pad = int(round(49 * (0.8 + 0.2 * _us)))
    else:
        $ _bottom_pad = int(round(49 + 12 * _ut))
    $ _bottom_h = _btn_y + _btn_lh + _bottom_pad
    $ _stage_h = _H - _top_h - _bottom_h
    $ _portrait_h = min(800, max(240, _stage_h - int(round(8 * _us))))
    $ _btn_gap = int(round(44 * _us))
    $ _text_w = _W - 160

    ## ---- 底图：到这儿了 ----
    add _bg
    add Solid("#00000022")

    ## ---- 顶部：这是哪儿、眼下什么时候（⛔ 无分母、⛔ 无探索度）----
    ## 宽度取画布实宽：`gui.init(1920, 1080)`，⛔ 写死 1280（只盖 2/3 宽，实测踩过）
    fixed:
        xpos 0
        ypos 0
        xysize (_W, _top_h)
        add Solid("#000000aa") xysize (_W, _top_h)

        text _nm:
            xalign 0.5 ypos _title_y size _fs_title color "#efe2bd" bold True

        text "（眼下：%s。）" % _now:
            xalign 0.5 ypos _time_y size _fs_time color "#b3a68c"

    ## ---- 在场人物立绘：直接站在那儿，点一下说话 ----
    ## ⚠️ 2026-10-23 真机截图实证：底条会盖住立绘下半身 ⇒ 立绘底边落在底条上沿
    ##    （QA153：yoffset 随底条高度 _bottom_h 自适应，立绘高度随舞台剩余高度伸缩）。
    for _i in range(_nn):
        $ _c = _peo[_i]
        $ _who = _c["who"]
        $ _cnm = _c["nm"]
        $ _hint = "（点一下%s。）" % _cnm
        if _hov_who == _who:
            $ _simg = estate_scene_spr(_c["spr"], _portrait_h, True)
        else:
            $ _simg = estate_scene_spr(_c["spr"], _portrait_h, False)
        button:
            ## 语义 id：供真机点击探针（`tools/probe_estate_click.py`）按 `click id` 定位。
            ## ⛔ 不影响渲染、⛔ 不参与玩法判定——纯测试锚点（判据 35qf）。
            id "estate_cast_%s" % _who
            xalign _slots[_i]
            yalign 1.0
            yoffset int(-_bottom_h)
            padding (0, 0)
            background None
            hover_background None
            action Return("talk:%s" % _who)
            hovered [SetScreenVariable("_hov", _hint), SetScreenVariable("_hov_who", _who)]
            unhovered [SetScreenVariable("_hov", ""), SetScreenVariable("_hov_who", "")]

            add _simg

    ## ---- 底部：名字／所见／悬停提示 ＋ 操作（整条高度随字号伸缩）----
    fixed:
        xpos 0
        ypos (_H - _bottom_h)
        xysize (_W, _bottom_h)
        add Solid("#000000aa") xysize (_W, _bottom_h)

        ## 立绘脚边的名字：跟立绘同一列，压在底条上沿内侧（⛔ 零分母：只写名字）
        for _i in range(_nn):
            $ _n2 = _peo[_i]["nm"]
            if _n2:
                text _n2:
                    xalign _slots[_i]
                    ypos _name_y
                    size _fs_name
                    color "#eedcb0"
                    outlines [(1, "#000000cc", 0, 0)]

        if _hov:
            text _hov:
                xalign 0.5 ypos _hov_y size _fs_hov color "#d8c9a4"
                xmaximum _text_w text_align 0.5
        else:
            if _ds:
                text _ds:
                    xalign 0.5 ypos _desc_y size _fs_desc color "#a89c86"
                    xmaximum _text_w text_align 0.5
            else:
                text "（四下里静着。）":
                    xalign 0.5 ypos _desc_y size _fs_desc color "#a89c86"
                    xmaximum _text_w text_align 0.5

        hbox:
            xalign 0.5 ypos _btn_y spacing _btn_gap

            if _fk == "label":
                textbutton "（往里头走。）":
                    text_size _fs_btn text_color "#e2d3ad"
                    action Return("in")
            elif _fk == "site":
                textbutton "（在这里仔细看看。）":
                    text_size _fs_btn text_color "#e2d3ad"
                    action Return("in")

            textbutton "（回身。）":
                text_size _fs_btn text_color "#8f8a7e"
                action Return("leave")