# ============================================================================
# screens/unit_2d_matrices_player.rpy —— 玩家共犯可行性矩阵（22.3 七张）
# ----------------------------------------------------------------------------
# ★ 定位：给玩家看的"逐单元双人共犯可行性"矩阵。行列均为角色，
#   单元格 = 共犯类型（接/证/M/替/＝/使/扮）× 可行性（✅/⚠/❌）。
#   对角线 = 单人可行性。
# ★ 数据源：data/unit_2d_matrices.rpy 的 UNIT2D_CELLS（只读）。
# ★ 揭示节奏：玩家推进到 U-N → 解锁该单元整张表；未解锁显示「?」。
#   QA275：未揭示单元不在顶部选择器露名／不占位，只能看到已揭示的单元页签。
# ============================================================================

init -1 python:
    # 类型码颜色
    UNIT2D_TYPE_COLORS = {
        "接": "#7fa8c9",
        "证": "#c98ab0",
        "M":  "#d98a7a",
        "替": "#c9a35c",
        "＝": "#8fbf8a",
        "使": "#c97a4a",
        "扮": "#9a86c8",
        "独": "#e8ddc8",
        "designer": "#8a8a8a",
        "?": "#5c6470",
    }

    # 状态图标
    UNIT2D_STATUS_ICONS = {
        "ok": "✅",
        "warn": "⚠",
        "no": "❌",
        "designer": "●",
    }

    # 玩家面状态词（⛔ 不显示 ok/warn/no/designer 这类内部码）
    UNIT2D_STATUS_NAMES = {
        "ok": "合得上",
        "warn": "有点勉强",
        "no": "凑不到一块",
        "designer": "—",
    }

    # 12 个角色 ID（0-11）
    def _unit2d_player_ids():
        return [i for i in range(12) if matrix_cast_is_revealed(i + 1)]

    # 添加单元到已揭示集合（由剧情调用）
    def unit2d_reveal_unit(unit):
        """将指定单元标记为已揭示（由剧情调用）。"""
        try:
            units = getattr(store, "revealed_units", []) or []
            units.append(int(unit))
            store.revealed_units = units
        except Exception:
            pass

    # 清除已揭示集合（新游戏时调用）
    def unit2d_clear_revealed():
        """清除已揭示的单元列表。"""
        try:
            store.revealed_units = []
        except Exception:
            pass

    def unit2d_player_cell(unit, a, b, visible_units):
        """QA265：玩家矩阵单格渲染判定。
        未揭示单元整格统一返回 (None, True) 显示「?」，不泄露该格是否存在；
        已揭示单元返回 (unit2d_cell(...), False)，无数据格返回 (None, False) 显示空位。
        """
        try:
            u = int(unit)
        except (TypeError, ValueError):
            return None, True
        if u not in (visible_units or set()):
            return None, True
        return unit2d_cell(u, a, b), False

    def unit2d_player_tab_units(visible_units=None):
        """QA275：单元选择器只列已揭示单元（按编号排序，不泄露未揭示组名）。"""
        try:
            vis = set(int(u) for u in (visible_units if visible_units is not None else unit2d_visible_units()))
        except Exception:
            vis = set()
        return [u for u in sorted(UNIT2D_UNIT_NAMES) if u in vis]

    def unit2d_player_default_unit(wanted, visible_units=None):
        """QA275：默认选中单元只落在已揭示集合里。

        store 残留的 _u2d_current_unit 若指向未揭示组，回落到第一个已揭示组；
        一个已揭示组都没有时保持原值（供空态／测试渲染统一的雾面网格）。
        """
        try:
            w = int(wanted)
        except (TypeError, ValueError):
            w = 1
        vis = set(unit2d_player_tab_units(visible_units))
        if w in vis:
            return w
        for u in sorted(UNIT2D_UNIT_NAMES):
            if u in vis:
                return u
        return w

screen unit_2d_matrices_player(_as_overlay=False):
    tag unit2d
    modal True
    zorder 320

    default _ids = _unit2d_player_ids()
    default _revealed = unit2d_visible_units()
    default _current_unit = unit2d_player_default_unit(getattr(store, "_u2d_current_unit", 1), _revealed)
    default _sel = getattr(store, "_u2d_sel", None)
    default _feedback = ""

    # QA275：选择器只列已揭示单元（每次重绘按 _revealed 现算；非 default 状态变量）
    $ _tab_units = unit2d_player_tab_units(_revealed)

    $ _ui_s = preferences.text_size_scale
    $ _label_w = int(56 * _ui_s)
    $ _cell_w = int(42 * _ui_s)
    $ _cell_h = int(28 * _ui_s)
    $ _gap = 2
    $ _grid_w = _label_w + len(_ids) * (_cell_w + _gap) + 12
    $ _grid_h = len(_ids) * (_cell_h + _gap) + 8
    $ _grid_max_h = min(_grid_h, int(360 + 120 * _ui_s))

    key "K_ESCAPE" action (Hide("unit2d") if _as_overlay else [Hide("unit2d"), Return(True)])
    key "dismiss" action (Hide("unit2d") if _as_overlay else [Hide("unit2d"), Return(True)])

    add Solid("#10131ad9")

    vbox:
        xalign 0.5
        yalign 0.02
        spacing 4

        # ── 标题 ──────────────────────────────────────────────
        text "谁能和谁搭得上手":
            size max(int(24 * _ui_s), 18)
            color "#e8ddc8"
            xalign 0.5
        text "每行每列都是一个人；两个人交叉的那格，就是他们能不能合伙作案":
            size max(int(13 * _ui_s), 12)
            color "#9a8f78"
            xalign 0.5
            xmaximum 1500
            text_align 0.5
        text "格子里：✅合得上　⚠有点勉强　❌凑不到一块":
            size max(int(12 * _ui_s), 11)
            color "#9a8f78"
            xalign 0.5

        # ── 单元选择器（QA275：只列已揭示单元，未揭示组不露名也不占位）────
        if _tab_units:
            hbox:
                xalign 0.5
                spacing 4
                for _u in _tab_units:
                    $ _unit_name = UNIT2D_UNIT_NAMES.get(_u, "一组")
                    textbutton _unit_name:
                        text_size max(int(12 * _ui_s), 11)
                        background Solid("#8f6f3b" if _u == _current_unit else "#2a3a2a")
                        text_color ("#e8ddc8" if _u == _current_unit else "#b8a27c")
                        hover_background Solid("#3a342a")
                        action [SetScreenVariable("_current_unit", _u), SetScreenVariable("_sel", None), SetScreenVariable("_feedback", "")]

        # ── 统计 ──────────────────────────────────────────────
        # 🔴 2026-10-11 修（宪法 C3·不暴露计数与缺口）：
        #   原文＝「U-N：✅ok / ⚠warn / 共total格」，是三部分计数叠加——
        #     「✅N ⚠N」⇒ x/N 计数比（b3.3 禁止清单第 1 条）
        #     「共 N 格」⇒ 总数表达（第 2 条）
        #     ok＋warn＋剩余＝total ⇒ 间接报缺口（第 4 条）
        #   且本屏**当前玩家可达**（手帐「共犯可行性」页 → unit2d_entry → Show 本屏；
        #   发放点 d1/d3/d4/d5/d6/d7 六处 unit2d_reveal_unit(N) 全在 live）
        #   ⇒ 属**现网违规**，⛔ 不是 latent。
        #   ✅ 按 b3.4「未达成 → 不占位、靠数据源过滤」：已揭示时只陈述「这一组已经摊开」，
        #      ⛔ 连「✅N ⚠N」也不写——网格本身已把每格摆出来，玩家自己看即可，
        #      ⛔ 系统不代玩家数数 / 代报数量（同 C17「系统不得代劳推理」）。
        #      ⇒ `_counts`（含 ok/warn/total）因此不再被本屏消费，一并移除（⛔ 不留死代码）。
        if _current_unit in _revealed:
            $ _stat_text = UNIT2D_UNIT_NAMES.get(_current_unit, "这一组") + "：组合已摊在眼前"
            text _stat_text:
                size max(int(13 * _ui_s), 12)
                color "#c9b98a"
                xalign 0.5
        else:
            $ _locked_text = "这一组还隔着一层雾"
            text _locked_text:
                size max(int(13 * _ui_s), 12)
                color "#5c6470"
                xalign 0.5

        # ── 矩阵网格 ──────────────────────────────────────────
        # 列头
        hbox:
            xalign 0.5
            spacing _gap
            null width _label_w
            for _t in _ids:
                $ _short = matrix_cast_name(_t + 1)[:2]
                text _short:
                    size max(int(11 * _ui_s), 10)
                    color "#b8a27c"
                    xminimum _cell_w
                    xalign 0.5
                    text_align 0.5

        viewport:
            xalign 0.5
            xsize (_grid_w + 18)
            ymaximum _grid_max_h
            mousewheel True
            draggable True
            scrollbars "vertical"
            vbox:
                xalign 0.5
                spacing _gap
                for _s in _ids:
                    hbox:
                        spacing _gap
                        $ _short = matrix_cast_name(_s + 1)[:2]
                        text _short:
                            size max(int(11 * _ui_s), 10)
                            color "#b8a27c"
                            xminimum _label_w
                            xmaximum _label_w
                            xalign 0.5
                            text_align 0.5
                            yalign 0.5
                        for _t in _ids:
                            $ _cell, _locked_cell = unit2d_player_cell(_current_unit, _s, _t, _revealed)
                            $ _unlocked = not _locked_cell
                            $ _selected = _sel and _sel.get("a") == min(_s, _t) and _sel.get("b") == max(_s, _t)
                            if _s == _t:
                                # 对角线
                                if _unlocked and _cell:
                                    $ _icon = UNIT2D_STATUS_ICONS.get(_cell.get("status", ""), "?")
                                    $ _color = UNIT2D_TYPE_COLORS.get(_cell.get("type", "独"), "#e8ddc8")
                                    button:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#b8924a" if _selected else "#2a2620")
                                        hover_background Solid("#3a342a")
                                        action [SetScreenVariable("_sel", dict(_cell, a=_s, b=_t)), SetScreenVariable("_feedback", matrix_cast_player_label(_cell.get("label", "?")))]
                                        text _icon:
                                            size max(int(12 * _ui_s), 11)
                                            color _color
                                            xalign 0.5
                                            yalign 0.5
                                elif _locked_cell:
                                    button:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#191c22")
                                        hover_background Solid("#3a342a")
                                        action SetScreenVariable("_feedback", "这一格还隔着一层雾")
                                        text "?":
                                            size max(int(12 * _ui_s), 11)
                                            color "#5c6470"
                                            xalign 0.5
                                            yalign 0.5
                                else:
                                    frame:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#1a1d24")
                                        text "❌" size max(int(11 * _ui_s), 10) color "#444a55" xalign 0.5 yalign 0.5
                            else:
                                # 非对角线（对称格共用同一数据）
                                if _unlocked and _cell:
                                    $ _icon = UNIT2D_STATUS_ICONS.get(_cell.get("status", ""), "?")
                                    $ _type = _cell.get("type", "?")
                                    $ _color = UNIT2D_TYPE_COLORS.get(_type, "#e8ddc8")
                                    button:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#b8924a" if _selected else "#2a2620")
                                        hover_background Solid("#3a342a")
                                        action [SetScreenVariable("_sel", dict(_cell, a=min(_s,_t), b=max(_s,_t))), SetScreenVariable("_feedback", _icon + " " + matrix_cast_player_label(_cell.get("label", "?")))]
                                        text _type:
                                            size max(int(11 * _ui_s), 10)
                                            color _color
                                            xalign 0.5
                                            yalign 0.5
                                elif _locked_cell:
                                    button:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#191c22")
                                        hover_background Solid("#3a342a")
                                        action SetScreenVariable("_feedback", "这一格还隔着一层雾")
                                        text "?":
                                            size max(int(11 * _ui_s), 10)
                                            color "#5c6470"
                                            xalign 0.5
                                            yalign 0.5
                                else:
                                    frame:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#1a1d24")
                                        text "—" size max(int(11 * _ui_s), 10) color "#444a55" xalign 0.5 yalign 0.5

        null height 3

        # ── 选中详情 ──────────────────────────────────────────
        # QA260：切到另一组后不得残留上一组的格子详情；未揭示组不显示详情。
        if _sel and _current_unit in _revealed:
            frame:
                xalign 0.5
                xminimum min(520, _grid_w)
                xmaximum (_grid_w + 18)
                background Solid("#1d2129f2")
                padding (12, 8)
                vbox:
                    xfill True
                    spacing 3
                    $ _icon = UNIT2D_STATUS_ICONS.get(_sel.get("status", ""), "?")
                    $ _type_name = UNIT2D_TYPE_NAMES.get(_sel.get("type", ""), _sel.get("type", "?"))
                    $ _detail_text = _icon + " " + matrix_cast_player_label(_sel.get("label", "?"))
                    text _detail_text:
                        size max(int(15 * _ui_s), 13)
                        color UNIT2D_TYPE_COLORS.get(_sel.get("type", "?"), "#e8ddc8")
                        xfill True
                    $ _meta_text = "类型：" + _type_name + "    状态：" + UNIT2D_STATUS_NAMES.get(_sel.get("status", ""), "—")
                    text _meta_text:
                        size max(int(12 * _ui_s), 11)
                        color "#9a8f78"
                        xfill True
        elif _current_unit in _revealed:
            text "点击格子查看详情":
                size max(int(12 * _ui_s), 11)
                color "#5c6470"
                xalign 0.5

        null height 3

        # ── 反馈 ──────────────────────────────────────────────
        if _feedback:
            text _feedback:
                size max(int(12 * _ui_s), 11)
                color "#d98a7a"
                xalign 0.5
                xmaximum (_grid_w + 18)
                text_align 0.5

        null height 4

        # ── 关闭 ──────────────────────────────────────────────
        textbutton "关闭":
            xalign 0.5
            text_size max(int(15 * _ui_s), 13)
            text_color "#e8ddc8"
            text_hover_color "#ffffff"
            action (Hide("unit2d") if _as_overlay else [Hide("unit2d"), Return(True)])
