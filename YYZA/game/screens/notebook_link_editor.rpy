# ============================================================
# screens/notebook_link_editor.rpy —— 手帐自由关联编辑器
# P5 Feature · 2026-10-04
# ============================================================
# 功能：玩家在手帐「关联」页签中手动建立线索之间的关联
#   · 选择两条线索 → 选择关联类型（因果/对比/补充/疑问）
#   · 纯展示，不影响推理链判定
#   · persistent 跨存档保留
#
# 依据：《奥伯拉丁的回归》跨场景线索交叉借鉴（2026-10-04）
# ============================================================

init offset = -3

init python:
    def _clue_title(cid):
        """安全地获取线索标题（三系并查）。"""
        _candidates = []
        _m = None
        if hasattr(store, 'CLUES_H') and isinstance(store.CLUES_H, dict):
            _m = store.CLUES_H.get(cid)
        if not _m and hasattr(store, 'CLUES_R') and isinstance(store.CLUES_R, dict):
            _m = store.CLUES_R.get(cid)
        if not _m and hasattr(store, 'CLUES_U') and isinstance(store.CLUES_U, dict):
            _m = store.CLUES_U.get(cid)
        _t = (_m.get("title") if _m else "") or "一条线索"
        return hs_player_title(_t)

init python:
    def nl_ui_scale():
        try:
            return max(0.75, min(1.75, float(preferences.text_size_scale or 1.0)))
        except Exception:
            return 1.0

    def nl_fs(base, minimum=10, maximum=None):
        _v = int(round(base * nl_ui_scale()))
        if maximum is not None:
            _v = min(_v, maximum)
        return max(minimum, _v)

    def nl_clear_label(armed):
        """QA277：清空按钮的两段式确认文案（首点待确认，再点才执行）。"""
        return "确认清空？" if armed else "清空"

    def nl_msg_color(ok):
        """QA277：成功提示用绿色，待确认／失败提示用暖红，避免错误提示也显示绿色。"""
        return "#6a8542" if ok else "#c07a6a"


screen notebook_link_editor():
    # Keep the notebook and its selection underneath this modal editor.
    modal True
    zorder 10

    key "K_ESCAPE" action Hide("notebook_link_editor")

    default _sel_a = None
    default _sel_b = None
    default _sel_type = "support"
    default _msg = ""
    default _msg_is_ok = True
    default _confirm_del = ""
    default _confirm_clear = False

    $ _nl_sc = nl_ui_scale()
    $ _nl_g = max(0.0, min(1.0, (_nl_sc - 1.0) / 0.75))
    $ _nl_panel_w = 1160 if _nl_sc <= 1.0 else int(round(1160 + 480 * _nl_g))
    $ _nl_panel_h = 800 if _nl_sc <= 1.0 else int(round(800 + 240 * _nl_g))
    $ _nl_content_w = _nl_panel_w - 48
    $ _nl_gap = 12 if _nl_sc <= 1.0 else int(round(12 + 2 * _nl_g))
    $ _nl_list_vp_h = 200 if _nl_sc <= 1.0 else int(round(200 + 80 * _nl_g))
    $ _nl_link_row_w = _nl_content_w - 36
    $ _nl_link_row_h = 42 if _nl_sc <= 1.0 else int(round(42 + 16 * _nl_g))
    $ _nl_dash_gap = 36 if _nl_sc <= 1.0 else int(round(36 + 14 * _nl_g))
    $ _nl_col_w = int((_nl_content_w - 2 * _nl_gap - _nl_dash_gap) / 2)
    $ _nl_clue_btn_w = _nl_col_w - 20
    $ _nl_clue_btn_h = 30 if _nl_sc <= 1.0 else int(round(30 + 14 * _nl_g))
    $ _nl_clue_h = 5 * _nl_clue_btn_h + 32

    window:
        xsize _nl_panel_w
        ysize _nl_panel_h
        xalign 0.5
        yalign 0.5
        padding (24, 20)
        background Solid("#0f0c08")

        vbox:
            xfill True
            spacing _nl_gap

            # ---- 标题 ----
            text "线索关联编辑器" size nl_fs(26, 20, 38) color "#e8e0d0"
            text "（纯展示，不改变推理结果）" size nl_fs(14, 12, 22) color "#6a6258"

            # ---- 关联列表 ----
            text "已有关联" size nl_fs(18, 15, 28) color "#c8bfa0"
            viewport:
                xsize _nl_content_w
                ysize _nl_list_vp_h
                scrollbars "vertical"
                mousewheel True
                vbox:
                    spacing 6
                    if player_links:
                        for _link in player_links:
                            $ _type_info = LINK_TYPES.get(_link["type"], {})
                            $ _type_color = _type_info.get("color", "#888888")
                            $ _from_title = _clue_title(_link["from"])
                            $ _to_title = _clue_title(_link["to"])
                            $ _link_key = str(_link["from"]) + "|" + str(_link["to"])
                            if _confirm_del == _link_key:
                                button:
                                    xsize _nl_link_row_w
                                    ysize _nl_link_row_h
                                    background Solid("#3a201c", alpha=0.95)
                                    hover_background Solid("#4a2822", alpha=0.95)
                                    padding (12, 8)
                                    action [
                                        SetScreenVariable("_confirm_clear", False),
                                        Function(remove_player_link_ui, _link["from"], _link["to"]),
                                        SetScreenVariable("_confirm_del", ""),
                                        SetScreenVariable("_msg", "已删除关联"),
                                        SetScreenVariable("_msg_is_ok", True),
                                    ]
                                    hbox:
                                        spacing nl_fs(10, 8, 14)
                                        yalign 0.5
                                        text "[_from_title]" size nl_fs(15, 12, 24) color "#d0c8b8" yalign 0.5
                                        text "→" size nl_fs(15, 12, 24) color _type_color yalign 0.5
                                        text "[_to_title]" size nl_fs(15, 12, 24) color "#d0c8b8" yalign 0.5
                                        text "再点确认删除" size nl_fs(13, 11, 20) color "#f0a08a" yalign 0.5
                            else:
                                button:
                                    xsize _nl_link_row_w
                                    ysize _nl_link_row_h
                                    background Solid("#1a1814", alpha=0.8)
                                    hover_background Solid("#2a2418", alpha=0.9)
                                    padding (12, 8)
                                    action [
                                        SetScreenVariable("_confirm_clear", False),
                                        SetScreenVariable("_confirm_del", _link_key),
                                        SetScreenVariable("_msg", "再点一次这条关联即可删除"),
                                        SetScreenVariable("_msg_is_ok", False),
                                    ]
                                    hbox:
                                        spacing nl_fs(10, 8, 14)
                                        yalign 0.5
                                        text "[_from_title]" size nl_fs(15, 12, 24) color "#d0c8b8" yalign 0.5
                                        text "→" size nl_fs(15, 12, 24) color _type_color yalign 0.5
                                        text "[_to_title]" size nl_fs(15, 12, 24) color "#d0c8b8" yalign 0.5
                                        text "[_type_info.get('label', '?')]" size nl_fs(13, 11, 20) color _type_color yalign 0.5
                    else:
                        text "（还没有关联，请在下方创建）" size nl_fs(14, 12, 22) color "#4a4438"

            # ---- 创建新关联 ----
            text "创建新关联" size nl_fs(18, 15, 28) color "#c8bfa0"

            hbox:
                spacing _nl_gap
                xalign 0.5

                # 线索 A
                vbox:
                    xsize _nl_col_w
                    spacing 6
                    text "线索 A" size nl_fs(14, 12, 22) color "#a09588"
                    frame:
                        xsize _nl_col_w
                        ysize _nl_clue_h
                        background Solid("#1c1410")
                        padding (8, 8)
                        viewport:
                            xfill True
                            yfill True
                            scrollbars "vertical"
                            mousewheel True
                            vbox:
                                spacing 4
                                for _cid in get_all_clue_ids():
                                    $ _meta = clue_meta.get(_cid, {})
                                    $ _title = hs_player_title(_meta.get("title") or "一条线索")
                                    if _sel_a == _cid:
                                        $ _bg = Solid("#2a2c24", alpha=0.95)
                                    else:
                                        $ _bg = Solid("#1a1814", alpha=0.8)
                                    button:
                                        xsize _nl_clue_btn_w
                                        ysize _nl_clue_btn_h
                                        background _bg
                                        hover_background Solid("#2a2820", alpha=0.9)
                                        padding (8, 4)
                                        action SetScreenVariable("_sel_a", _cid)
                                        text "[_title]" size nl_fs(14, 12, 22) color "#d0c8b8" yalign 0.5

                # 连接线
                text "—" size nl_fs(20, 16, 30) color "#6a6258" yalign 0.5

                # 线索 B
                vbox:
                    xsize _nl_col_w
                    spacing 6
                    text "线索 B" size nl_fs(14, 12, 22) color "#a09588"
                    frame:
                        xsize _nl_col_w
                        ysize _nl_clue_h
                        background Solid("#1c1410")
                        padding (8, 8)
                        viewport:
                            xfill True
                            yfill True
                            scrollbars "vertical"
                            mousewheel True
                            vbox:
                                spacing 4
                                for _cid in get_all_clue_ids():
                                    $ _meta = clue_meta.get(_cid, {})
                                    $ _title = hs_player_title(_meta.get("title") or "一条线索")
                                    if _sel_b == _cid:
                                        $ _bg = Solid("#2a2c24", alpha=0.95)
                                    else:
                                        $ _bg = Solid("#1a1814", alpha=0.8)
                                    button:
                                        xsize _nl_clue_btn_w
                                        ysize _nl_clue_btn_h
                                        background _bg
                                        hover_background Solid("#2a2820", alpha=0.9)
                                        padding (8, 4)
                                        action SetScreenVariable("_sel_b", _cid)
                                        text "[_title]" size nl_fs(14, 12, 22) color "#d0c8b8" yalign 0.5

            # ---- 关联类型选择 ----
            hbox:
                spacing nl_fs(8, 6, 12)
                text "类型：" size nl_fs(14, 12, 22) color "#a09588" yalign 0.5
                for _lt, _info in LINK_TYPES.items():
                    textbutton _info["label"] action SetScreenVariable("_sel_type", _lt):
                        text_size nl_fs(14, 12, 22)
                        text_color ("#e8e0d0" if _sel_type == _lt else "#8a8075")
                        text_hover_color "#f3e2bc"
                        background Solid("#1c1410")
                        hover_background Solid("#2a2418")
                        selected_background Solid("#2a2c24")

            # ---- 操作按钮 ----
            hbox:
                spacing _nl_gap

                textbutton "创建关联" action [
                    SetScreenVariable("_confirm_clear", False),
                    SetScreenVariable("_confirm_del", ""),
                    SetScreenVariable("_msg", player_link_add_feedback(_sel_a, _sel_b, _sel_type)),
                    SetScreenVariable("_msg_is_ok", player_link_add_feedback(_sel_a, _sel_b, _sel_type) == "关联已创建"),
                    Function(add_player_link_ui, _sel_a, _sel_b, _sel_type, ""),
                ]:
                    text_size nl_fs(16, 13, 24)
                    text_color "#6a8542"
                    text_hover_color "#8ab060"
                    background Solid("#1a1c14")
                    hover_background Solid("#2a2c24")
                    selected_background Solid("#2a2c24")
                    sensitive _sel_a and _sel_b and (_sel_a != _sel_b)

                textbutton nl_clear_label(_confirm_clear) action [
                    SetScreenVariable("_confirm_del", ""),
                    If(_confirm_clear, [
                        Function(clear_player_links),
                        SetScreenVariable("_confirm_clear", False),
                        SetScreenVariable("_msg", "已清空关联"),
                        SetScreenVariable("_msg_is_ok", True),
                    ], [
                        SetScreenVariable("_confirm_clear", True),
                        SetScreenVariable("_msg", "再点一次确认清空全部关联"),
                        SetScreenVariable("_msg_is_ok", False),
                    ]),
                ]:
                    text_size nl_fs(16, 13, 24)
                    text_color "#8a5050"
                    text_hover_color "#b06060"
                    background Solid("#1c1410")
                    hover_background Solid("#2a1818")
                    sensitive bool(player_links)

                textbutton "关闭" action Hide("notebook_link_editor"):
                    text_size nl_fs(16, 13, 24)
                    text_color "#a09588"
                    text_hover_color "#f3e2bc"
                    background Solid("#1c1410")
                    hover_background Solid("#2a2418")

            # ---- 消息提示 ----
            if _msg:
                text "[_msg]" size nl_fs(14, 12, 22) color nl_msg_color(_msg_is_ok)
            else:
                text "选择两条线索后点击「创建关联」" size nl_fs(14, 12, 22) color "#4a4438"
