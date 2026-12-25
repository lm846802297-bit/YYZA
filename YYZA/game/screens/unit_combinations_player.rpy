# ============================================================================
# screens/unit_combinations_player.rpy -- 玩家共犯穷举组合（22.8/22.9）
# ----------------------------------------------------------------------------
# ★ 定位：给玩家看的"共犯组合穷举"结果。
#   · 二人组：12 组满覆盖
#   · 三人组：3 组 robust=7/7（抗单点失效）
#   · 四人组：12 组 (robust1=7, robust2=6)
# ★ 数据源：data/unit_combinations.rpy 的 COMBO_* 常量（只读）。
# ★ 揭示节奏：全部已揭示（这是结构知识，不随剧情解锁）。
# ============================================================================

init -1 python:
    # 颜色配置
    COMBO_COLORS = {
        "pair": "#7fa8c9",      # 二人组：蓝色
        "triple": "#8fbf8a",     # 三人组：绿色
        "quad": "#d98a7a",      # 四人组：红色
        "title": "#e8ddc8",
        "sub": "#9a8f78",
        "bg": "#191c22",
        "bg_highlight": "#2a2620",
    }

init python:
    def uc_ui_scale():
        try:
            return max(0.75, min(1.75, float(preferences.text_size_scale or 1.0)))
        except Exception:
            return 1.0

    def uc_fs(base, minimum=10, maximum=None):
        _v = int(round(base * uc_ui_scale()))
        if maximum is not None:
            _v = min(_v, maximum)
        return max(minimum, _v)


screen unit_combinations_player(_as_overlay=False):
    tag combo
    modal True
    zorder 330

    $ _uc_sc = uc_ui_scale()
    $ _uc_g = max(0.0, min(1.0, (_uc_sc - 1.0) / 0.75))
    $ _uc_vp_h = 500 if _uc_sc <= 1.0 else int(round(500 - 100 * _uc_g))
    $ _uc_detail_w = 500 if _uc_sc <= 1.0 else int(round(500 + 160 * _uc_g))
    $ _uc_gap = 6 if _uc_sc <= 1.0 else 8

    default _tab = getattr(store, "_uc_tab", "pair")  # pair / triple / quad
    default _sel = getattr(store, "_uc_sel", None)
    default _feedback = ""

    key "K_ESCAPE" action (Hide("combo") if _as_overlay else [Hide("combo"), Return(True)])
    key "dismiss" action (Hide("combo") if _as_overlay else [Hide("combo"), Return(True)])

    add Solid("#10131ad9")

    vbox:
        xalign 0.5
        yalign 0.02
        spacing _uc_gap

        # -- 标题 --
        text "谁和谁能搭伙作案" size uc_fs(24, 18, 38) color COMBO_COLORS["title"] xalign 0.5
        text "把所有可能的搭伙组合列出来，看哪些能解释这全部七起命案。" size uc_fs(13, 10, 18) color COMBO_COLORS["sub"] xalign 0.5

        # -- 标签页 --
        # QA260：切页签必须清空上一页的选中组合，否则详情按新页签长度取下标会越界。
        hbox:
            xalign 0.5
            spacing 8
            textbutton "二人组":
                text_size uc_fs(14, 11, 21)
                background Solid("#8f6f3b" if _tab == "pair" else "#191c22")
                text_color ("#e8ddc8" if _tab == "pair" else "#5c6470")
                hover_background Solid("#3a342a")
                action [SetScreenVariable("_tab", "pair"), SetScreenVariable("_sel", None), SetScreenVariable("_feedback", "")]
            textbutton "三人组":
                text_size uc_fs(14, 11, 21)
                background Solid("#8f6f3b" if _tab == "triple" else "#191c22")
                text_color ("#e8ddc8" if _tab == "triple" else "#5c6470")
                hover_background Solid("#3a342a")
                action [SetScreenVariable("_tab", "triple"), SetScreenVariable("_sel", None), SetScreenVariable("_feedback", "")]
            textbutton "四人组":
                text_size uc_fs(14, 11, 21)
                background Solid("#8f6f3b" if _tab == "quad" else "#191c22")
                text_color ("#e8ddc8" if _tab == "quad" else "#5c6470")
                hover_background Solid("#3a342a")
                action [SetScreenVariable("_tab", "quad"), SetScreenVariable("_sel", None), SetScreenVariable("_feedback", "")]

        # -- 内容区 --
        viewport:
            xalign 0.5
            if _uc_sc <= 1.0:
                ymaximum 0.6
            else:
                ysize _uc_vp_h
            mousewheel True
            scrollbars "vertical"
            vbox:
                spacing 4

                if _tab == "pair":
                    text "能解释全部七起命案的二人组" size uc_fs(14, 11, 21) color "#c9b98a" xalign 0.5
                    for i, combo in enumerate(COMBO_PAIRS_7, 1):
                        $ name_a = COMBO_NAMES.get(combo[0], "某人")
                        $ name_b = COMBO_NAMES.get(combo[1], "某人")
                        button:
                            xfill True
                            background Solid("#2a2620" if _sel == combo else "#191c22")
                            hover_background Solid("#3a342a")
                            padding (12, 8)
                            action SetScreenVariable("_sel", combo)
                            hbox:
                                spacing 8
                                text str(i):
                                    size uc_fs(13, 10, 18)
                                    color "#5c6470"
                                    xminimum 24
                                text (name_a + " × " + name_b):
                                    size uc_fs(15, 11, 22)
                                    color COMBO_COLORS["pair"]
                                    xfill True
                                text "全解释":
                                    size uc_fs(11, 10, 17)
                                    color "#5c6470"

                elif _tab == "triple":
                    text "少了谁也照样成立的三人组" size uc_fs(14, 11, 21) color "#c9b98a" xalign 0.5
                    text "两个主力，再加一个宫古打配合" size uc_fs(11, 10, 17) color "#9a8f78" xalign 0.5
                    for i, combo in enumerate(COMBO_TRIPLES_ROBUST, 1):
                        $ name_a = COMBO_NAMES.get(combo[0], "某人")
                        $ name_b = COMBO_NAMES.get(combo[1], "某人")
                        $ name_c = COMBO_NAMES.get(combo[2], "某人")
                        button:
                            xfill True
                            background Solid("#2a2620" if _sel == combo else "#191c22")
                            hover_background Solid("#3a342a")
                            padding (12, 8)
                            action SetScreenVariable("_sel", combo)
                            hbox:
                                spacing 8
                                text str(i):
                                    size uc_fs(13, 10, 18)
                                    color "#5c6470"
                                    xminimum 24
                                text (name_a + " × " + name_b + " × " + name_c):
                                    size uc_fs(15, 11, 22)
                                    color COMBO_COLORS["triple"]
                                    xfill True
                                text "少一个也行":
                                    size uc_fs(11, 10, 17)
                                    color "#5c6470"

                elif _tab == "quad":
                    text "能解释全部命案的四人组" size uc_fs(14, 11, 21) color "#c9b98a" xalign 0.5
                    text "日纱始终在场，其余三人配合" size uc_fs(11, 10, 17) color "#9a8f78" xalign 0.5
                    for i, combo in enumerate(COMBO_QUADS_ROBUST, 1):
                        $ name_a = COMBO_NAMES.get(combo[0], "某人")
                        $ name_b = COMBO_NAMES.get(combo[1], "某人")
                        $ name_c = COMBO_NAMES.get(combo[2], "某人")
                        $ name_d = COMBO_NAMES.get(combo[3], "某人")
                        button:
                            xfill True
                            background Solid("#2a2620" if _sel == combo else "#191c22")
                            hover_background Solid("#3a342a")
                            padding (12, 8)
                            action SetScreenVariable("_sel", combo)
                            hbox:
                                spacing 8
                                text str(i):
                                    size uc_fs(13, 10, 18)
                                    color "#5c6470"
                                    xminimum 24
                                text (name_a + " × " + name_b + " × " + name_c + " × " + name_d):
                                    size uc_fs(14, 11, 21)
                                    color COMBO_COLORS["quad"]
                                    xfill True
                                text "稳当":
                                    size uc_fs(11, 10, 17)
                                    color "#5c6470"

        # -- 选中详情 --
        # QA260：防御性校验组合长度与当前页签匹配，避免异常旧状态把屏幕撑崩。
        if _sel and len(_sel) == {"pair": 2, "triple": 3, "quad": 4}.get(_tab, 0):
            frame:
                xalign 0.5
                xminimum _uc_detail_w
                background Solid("#1d2129f2")
                padding (16, 12)
                vbox:
                    spacing _uc_gap
                    if _tab == "pair":
                        text "二人组详情" size uc_fs(14, 11, 21) color "#e8ddc8" xalign 0.5
                        $ text = COMBO_NAMES.get(_sel[0], "某人") + " × " + COMBO_NAMES.get(_sel[1], "某人")
                        text text:
                            size uc_fs(18, 13, 26)
                            color COMBO_COLORS["pair"]
                            xalign 0.5
                        text "能解释这七起命案的全部" size uc_fs(12, 10, 18) color "#9a8f78" xalign 0.5
                        text "两人合伙，一人顶不上时另一人能补上" size uc_fs(11, 10, 17) color "#9a8f78" xalign 0.5

                    elif _tab == "triple":
                        text "三人组详情" size uc_fs(14, 11, 21) color "#e8ddc8" xalign 0.5
                        $ text = COMBO_NAMES.get(_sel[0], "某人") + " × " + COMBO_NAMES.get(_sel[1], "某人") + " × " + COMBO_NAMES.get(_sel[2], "某人")
                        text text:
                            size uc_fs(18, 13, 26)
                            color COMBO_COLORS["triple"]
                            xalign 0.5
                        text "少了他们当中任何一个人，剩下两个也照样能解释全部命案" size uc_fs(12, 10, 18) color "#9a8f78" xalign 0.5
                        text "两个主力，再加一个宫古打配合" size uc_fs(11, 10, 17) color "#9a8f78" xalign 0.5
                        text "两人合伙，另有一人被蒙在鼓里帮忙打掩护" size uc_fs(11, 10, 17) color "#9a8f78" xalign 0.5

                    elif _tab == "quad":
                        text "四人组详情" size uc_fs(14, 11, 21) color "#e8ddc8" xalign 0.5
                        $ text = COMBO_NAMES.get(_sel[0], "某人") + " × " + COMBO_NAMES.get(_sel[1], "某人") + " × " + COMBO_NAMES.get(_sel[2], "某人") + " × " + COMBO_NAMES.get(_sel[3], "某人")
                        text text:
                            size uc_fs(18, 13, 26)
                            color COMBO_COLORS["quad"]
                            xalign 0.5
                        text "很稳当：动一两个人，整套说法也塌不了" size uc_fs(12, 10, 18) color "#9a8f78" xalign 0.5
                        text "日纱始终在场，其余三人配合" size uc_fs(11, 10, 17) color "#9a8f78" xalign 0.5
                        text "靠的是四次看见「日纱」时，她的样子都不一样" size uc_fs(11, 10, 17) color "#9a8f78" xalign 0.5

        # -- 关闭 --
        textbutton "关闭":
            xalign 0.5
            text_size uc_fs(15, 11, 22)
            text_color "#e8ddc8"
            text_hover_color "#ffffff"
            action (Hide("combo") if _as_overlay else [Hide("combo"), Return(True)])
