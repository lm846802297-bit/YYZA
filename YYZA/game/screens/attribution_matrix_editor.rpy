# -*- coding: utf-8 -*-
# attribution_matrix_editor.rpy —— 编剧专用归因方向矩阵查表
# 仅依赖全局 ATTRIBUTION_EDGES / attribution_edge；缺失时安全显示空的 12x12 矩阵。

init -20 python:
    ATTRIBUTION_EDITOR_NAMES = {
        1: "香月", 2: "木更津", 3: "麦卡托", 4: "多侍摩", 5: "御诸", 6: "夕颜",
        7: "雾绘", 8: "日纱位", 9: "椎月", 10: "欣子", 11: "菅彦", 12: "宫古",
    }
    ATTRIBUTION_EDITOR_COLORS = {
        "替": "#d98a7a", "借": "#a8a06a", "共": "#8fbf8a", "互": "#c98ab0",
        "接": "#7fa8c9", "误": "#8a8a8a", "设": "#c9a35c", "指": "#c97a4a",
        "影": "#9a86c8", "?": "#777777",
    }

    def attribution_editor_raw_edges():
        try:
            raw = globals().get("ATTRIBUTION_EDGES", {})
            return raw if hasattr(raw, "items") else {}
        except Exception:
            return {}

    def attribution_editor_ids():
        # 编剧查表固定显示 1..12，避免稀疏数据改变矩阵尺寸。
        return list(range(1, 13))

    def attribution_editor_edge(subject, target):
        try:
            fn = globals().get("attribution_edge")
            if callable(fn):
                edge = fn(subject, target)
                if edge:
                    return dict(edge)
        except Exception:
            pass
        try:
            edge = attribution_editor_raw_edges().get((int(subject), int(target)))
            return dict(edge) if isinstance(edge, dict) else None
        except Exception:
            return None

    def attribution_editor_types():
        types = set()
        try:
            for edge in attribution_editor_raw_edges().values():
                if isinstance(edge, dict) and edge.get("type"):
                    types.add(str(edge.get("type")))
        except Exception:
            pass
        return ["全部"] + sorted(types)

    def attribution_editor_is_p3(edge, subject=None, target=None):
        try:
            evidence = edge.get("evidence", []) if isinstance(edge, dict) else []
            if any(str(token).upper() == "P3" for token in evidence):
                return True
            return (int(subject), int(target)) in ((4, 9), (8, 9))
        except Exception:
            return False

    def attribution_editor_join(value, fallback="暂无"):
        if not value:
            return fallback
        if isinstance(value, (list, tuple)):
            return "、".join(str(v) for v in value)
        return str(value)

    def attribution_editor_ui_scale():
        try:
            scale = float(getattr(preferences, "text_size_scale", 1.0) or 1.0)
        except Exception:
            scale = 1.0
        return max(0.75, min(1.75, scale))

    def attribution_editor_fs(base, minimum, maximum):
        return int(round(max(minimum, min(maximum, base * attribution_editor_ui_scale()))))

screen attribution_matrix_editor():
    tag attribution_matrix_editor
    modal True
    zorder 500

    default _type_filter = "全部"
    default _selected = None
    $ _ids = attribution_editor_ids()
    $ _types = attribution_editor_types()

    # 🔴 2026-10-11 修：本屏由 Show("attribution_matrix_editor") 叠加层打开
    #   （attribution_matrix_player.rpy:179，非 transient、modal zorder 500）——
    #   裸 Return(True) 只结束交互、**不关屏**，modal 吞 ESC ⇒ 打开后无法退出。
    #   正解＝Hide 本屏，露出下层 attribution_dlc（同族 attribution_matrix_player
    #   的关闭按钮本就用 [Hide("..."), Return(...)] 成对写法，本屏漏了 Hide 半句）。
    key "K_ESCAPE" action Hide("attribution_matrix_editor")
    key "dismiss" action Hide("attribution_matrix_editor")

    add Solid("#080a0eee")

    $ _ui_s = attribution_editor_ui_scale()
    $ _ui_g = max(0.0, min(1.0, (_ui_s - 1.0) / 0.75))
    $ _panel_w = int(round(1380 + 360 * _ui_g))
    $ _panel_h = int(round(900 + 140 * _ui_g))
    $ _pad_x = int(round(28 + 6 * _ui_g))
    $ _pad_y = 22
    $ _content_w = _panel_w - _pad_x * 2
    $ _gap = int(round(10 + 4 * _ui_g))
    $ _gap_filter = int(round(5 + 3 * _ui_g))
    $ _btn_pad_x = int(round(10 + 3 * _ui_g))
    $ _btn_pad_y = int(round(5 + 2 * _ui_g))
    $ _cell_w = int(round(72 + 24 * _ui_g))
    $ _cell_h = int(round(34 + 3 * _ui_g))
    $ _cell_gap = int(round(2 + 1 * _ui_g))
    $ _head_w = _cell_w
    $ _grid_w = _head_w + _cell_gap + 12 * _cell_w + 11 * _cell_gap
    $ _grid_h = 13 * _cell_h + 12 * _cell_gap
    $ _matrix_pad = int(round(10 + 2 * _ui_g))
    $ _matrix_h = _grid_h + _matrix_pad * 2 + int(round(20 + 4 * _ui_g))
    $ _detail_h = int(round(180 + 20 * _ui_g))
    $ _detail_gap = int(round(12 + 4 * _ui_g))
    $ _audit_w = int(round(300 + 100 * _ui_g))
    $ _detail_left_w = _content_w - _audit_w - _detail_gap
    $ _detail_pad_x = int(round(14 + 6 * _ui_g))
    $ _detail_pad_y = int(round(10 + 4 * _ui_g))
    $ _detail_spacing = int(round(5 + 3 * _ui_g))
    $ _audit_spacing = int(round(4 + 2 * _ui_g))

    $ _fs_title = attribution_editor_fs(30, 24, 34)
    $ _fs_sub = attribution_editor_fs(14, 11, 20)
    $ _fs_close = attribution_editor_fs(16, 13, 22)
    $ _fs_filter_label = attribution_editor_fs(14, 11, 21)
    $ _fs_filter_btn = attribution_editor_fs(13, 11, 20)
    $ _fs_note = attribution_editor_fs(13, 11, 19)
    $ _fs_head = attribution_editor_fs(12, 10, 19)
    $ _fs_dash = attribution_editor_fs(13, 11, 20)
    $ _fs_cell = attribution_editor_fs(15, 12, 24)
    $ _fs_detail_title = attribution_editor_fs(19, 16, 30)
    $ _fs_detail_dir = attribution_editor_fs(14, 12, 22)
    $ _fs_detail_evidence = attribution_editor_fs(13, 11, 20)
    $ _fs_detail_warn = attribution_editor_fs(14, 12, 21)
    $ _fs_empty = attribution_editor_fs(14, 12, 21)
    $ _fs_audit_title = attribution_editor_fs(16, 14, 24)
    $ _fs_audit = attribution_editor_fs(12, 10, 18)
    $ _fs_status = attribution_editor_fs(13, 11, 19)

    frame:
        xalign 0.5
        yalign 0.5
        xsize _panel_w
        ysize _panel_h
        background Solid("#15120f")
        padding (_pad_x, _pad_y)
        vbox:
            spacing _gap
            hbox:
                xfill True
                text "编剧查表 · 归因方向矩阵" size _fs_title color "#e8ddc8"
                null width 25
                text "行＝主体，列＝对象；方向不可逆推" size _fs_sub color "#9a8f78" yalign 0.65
                null
                textbutton "关闭":
                    text_size _fs_close
                    text_color "#e8ddc8"
                    text_hover_color "#ffffff"
                    action Hide("attribution_matrix_editor")

            hbox:
                spacing _gap_filter
                text "类型筛选：" size _fs_filter_label color "#b8a27c" yalign 0.5
                for _typ in _types:
                    textbutton _typ:
                        text_size _fs_filter_btn
                        text_color ("#ffffff" if _type_filter == _typ else "#b8a27c")
                        background Solid("#5b4930" if _type_filter == _typ else "#27221c")
                        hover_background Solid("#765f3c")
                        padding (_btn_pad_x, _btn_pad_y)
                        action [SetScreenVariable("_type_filter", _typ), SetScreenVariable("_selected", None)]

            text "12×12 完整方向矩阵　·　空白＝未登记　·　灰点＝有边但被当前类型筛选隐藏" size _fs_note color "#77736b"
            frame:
                xfill True
                ysize _matrix_h
                background Solid("#0f0e0c")
                padding (_matrix_pad, _matrix_pad)
                viewport:
                    xalign 0.5
                    xsize _grid_w
                    mousewheel True
                    scrollbars "horizontal"
                    hbox:
                        spacing _cell_gap
                        vbox:
                            spacing _cell_gap
                            null width _head_w height _cell_h
                            for _s in _ids:
                                frame:
                                    xysize (_cell_w, _cell_h)
                                    background Solid("#1f1a14")
                                    text ATTRIBUTION_EDITOR_NAMES.get(_s, "角色 %s" % _s) size _fs_head color "#b8a27c" xalign 0.5 yalign 0.5
                        vbox:
                            spacing _cell_gap
                            hbox:
                                spacing _cell_gap
                                for _t in _ids:
                                    frame:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#1f1a14")
                                        text ATTRIBUTION_EDITOR_NAMES.get(_t, "角色 %s" % _t) size _fs_head color "#b8a27c" xalign 0.5 yalign 0.5
                            for _s in _ids:
                                hbox:
                                    spacing _cell_gap
                                    for _t in _ids:
                                        if _s == _t:
                                            frame:
                                                xysize (_cell_w, _cell_h)
                                                background Solid("#1b1a18")
                                                text "—" size _fs_dash color "#4b4b46" xalign 0.5 yalign 0.5
                                        else:
                                            $ _all_e = attribution_editor_edge(_s, _t)
                                            $ _visible_e = _all_e if (_all_e and (_type_filter == "全部" or _all_e.get("type") == _type_filter)) else None
                                            button:
                                                xysize (_cell_w, _cell_h)
                                                background Solid("#332a20" if _visible_e else ("#242424" if _all_e else "#151515"))
                                                hover_background Solid("#5b4930" if _visible_e else "#222222")
                                                action (SetScreenVariable("_selected", dict(_visible_e, subject=_s, target=_t)) if _visible_e else NullAction())
                                                if _visible_e:
                                                    text _visible_e.get("type", "?"):
                                                        size _fs_cell
                                                        color ATTRIBUTION_EDITOR_COLORS.get(_visible_e.get("type"), "#e8ddc8")
                                                        xalign 0.5
                                                        yalign 0.5

            hbox:
                spacing _detail_gap
                frame:
                    xsize _detail_left_w
                    ysize _detail_h
                    background Solid("#1d2129")
                    padding (_detail_pad_x, _detail_pad_y)
                    if _selected:
                        vbox:
                            spacing _detail_spacing
                            text "%s  [[%s]" % (_selected.get("label", "未命名边"), _selected.get("type", "?")) size _fs_detail_title color ATTRIBUTION_EDITOR_COLORS.get(_selected.get("type"), "#e8ddc8")
                            text "方向：%s → %s" % (ATTRIBUTION_EDITOR_NAMES.get(_selected.get("subject"), "角色 %s" % _selected.get("subject")), ATTRIBUTION_EDITOR_NAMES.get(_selected.get("target"), "角色 %s" % _selected.get("target"))) size _fs_detail_dir color "#d0c5b5"
                            text "证据：%s" % attribution_editor_join(_selected.get("evidence")) size _fs_detail_evidence color "#9a8f78"
                            if attribution_editor_is_p3(_selected, _selected.get("subject"), _selected.get("target")):
                                text "⚠ P3 陷阱警示：此边是设计性陷阱/误导，不可直接作为正式解答终点。" size _fs_detail_warn color "#e6a06b"
                    else:
                        text "点击矩阵中的已登记边，查看方向、类型、证据与 P3 警示。" size _fs_empty color "#77736b" yalign 0.5
                frame:
                    xsize _audit_w
                    ysize _detail_h
                    background Solid("#201b16")
                    padding (_detail_pad_x, _detail_pad_y)
                    vbox:
                        spacing _audit_spacing
                        text "审计提示" size _fs_audit_title color "#e8ddc8"
                        text "• A→B 与 B→A 独立判定" size _fs_audit color "#b8a27c"
                        text "• P3 仅作陷阱/误导" size _fs_audit color "#e6a06b"
                        text "• 证据 token 以数据文件为准" size _fs_audit color "#b8a27c"

            text "当前筛选：%s　（依赖缺失时安全显示空矩阵）" % _type_filter size _fs_status color "#77736b" xalign 1.0
