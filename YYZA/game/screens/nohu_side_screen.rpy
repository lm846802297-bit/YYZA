# ============================================================================
# screens/nohu_side_screen.rpy —— 《鸦》DLC（野户村篇）· 村侧子地图屏
# ----------------------------------------------------------------------------
# 形态同探索地图屏（nohu_map_screen.rpy）的节点布局，但：
#   · 只出示村侧道路表的相邻节点（data/nohu_side.rpy）
#   · ⛔ 不调时段推进；走动零耗时
#   · 「看看这里」只在当前节点还有未拿的 NC 线索时出现（⛔ 不显示计数）
#
# ⚠️ 坑（判据见 skill renpy-dev-troubleshooting）：
#   ① text 插值不认函数调用 ⇒ 先 `$` 算好再插变量
#   ② 节点坐标屏幕相对 0–1 ⇒ 直接挂 screen 下，⛔ 不套 yalign frame
#
# 出口（判据 35fm）：Return("move:<pid>") / Return("look") / Return("leave")
# ============================================================================


init python:
    # QA151：村侧子地图屏字号与按钮内边距随 preferences.text_size_scale 适配
    def nsd_ui_scale():
        try:
            _s = float(preferences.text_size_scale)
        except Exception:
            _s = 1.0
        return max(0.75, min(1.75, _s))

    def nsd_fs(base, lo, hi):
        return max(lo, min(hi, int(round(base * nsd_ui_scale()))))


screen nohu_side_screen():
    modal True
    zorder 235
    # QA109：ESC 等同「（就到这里，回去。）」。
    key "K_ESCAPE" action Return("leave")

    $ _at = store.nohu_side_at
    $ _np = NOHU_SIDE_NODES.get(_at, {})
    $ _nb = nohu_side_neighbors(_at)
    $ _bg = _np.get("bg", "bg_nohu_village")
    $ _here_line = "（橘花站在：%s）" % _np.get("name", "")
    $ _show_look = not nohu_side_clue_taken_here()

    $ _nsd_s = nsd_ui_scale()
    $ _nsd_title = nsd_fs(20, 15, 38)
    $ _nsd_name = nsd_fs(19, 14, 36)
    $ _nsd_sub = nsd_fs(13, 10, 26)
    $ _nsd_btn = nsd_fs(19, 15, 32)
    $ _nsd_padx = 12 if _nsd_s <= 1.0 else int(round(12 * _nsd_s))
    $ _nsd_pady = 8 if _nsd_s <= 1.0 else int(round(8 * _nsd_s))
    $ _nsd_gap = 2 if _nsd_s <= 1.0 else int(round(2 * _nsd_s))
    $ _nsd_row_gap = 40 if _nsd_s <= 1.0 else int(round(40 * _nsd_s))
    $ _nsd_row_y = 630 if _nsd_s <= 1.0 else int(round(630 - 30 * (_nsd_s - 1.0)))
    $ _nsd_xw = 1.0 if _nsd_s <= 1.0 else 1.0 + 0.20 * (_nsd_s - 1.0) / 0.75

    add _bg

    text _here_line:
        xalign 0.5 ypos 26 size _nsd_title color "#e8dcc0"

    for _pid in _nb:
        $ _q = NOHU_SIDE_NODES.get(_pid, {})
        button:
            xpos (0.5 + (_q.get("x", 0.5) - 0.5) * _nsd_xw) ypos (0.10 + _q.get("y", 0.5) * 0.78)
            xanchor 0.5 yanchor 0.5
            xpadding _nsd_padx ypadding _nsd_pady
            background Solid("#1a1a1a88")
            hover_background Solid("#3a3222cc")
            action Return("move:%s" % _pid)

            vbox:
                spacing _nsd_gap
                xalign 0.5
                text _q.get("name", ""):
                    xalign 0.5 size _nsd_name color "#d8cbb8"
                text "（往这边走）":
                    xalign 0.5 size _nsd_sub color "#b8924a"

    hbox:
        xalign 0.5 ypos _nsd_row_y spacing _nsd_row_gap

        if _show_look:
            textbutton "（看看这里。）":
                text_size _nsd_btn text_color "#cfc3a8"
                action Return("look")

        textbutton "（就到这里，回去。）":
            text_size _nsd_btn text_color "#cfc3a8"
            action Return("leave")