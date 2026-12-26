# ============================================================================
# screens/co_conspiracy_player.rpy —— 11.3 解答潜力矩阵（共犯潜力）玩家屏
# ----------------------------------------------------------------------------
# ★ 定位：§6.9.2.1 一等矩阵接入契约——手帐「共犯潜力」入口展开的 modal 屏。
#   与 attribution_matrix_player.rpy 同款结构（12×12 非对称网格 + 选中高亮
#   + 反查 + 类型图例 + 证据反馈），但本表是**对称上三角**（(a,b)==(b,a)），
#   只渲染 a<=b 半边，a>b 的下三角显示镜像提示（「同 (b,a)」）。
# ★ 揭示节奏：COCONSPIRACY_EDGES 只存 ✅/● 已入库格；未揭示格显示「?」，
#   绝不显示 ○/✗ 设计标记（避免泄露"哪些组合是作者没做的"）。
# ★ 类型图例：独=M主执行｜证=互为alibi｜接=接力｜使=指使｜==平等共谋
#            M=主谋执行｜替=顶替｜扮=冒充｜轮=轮演
# ============================================================================

init 64 python:
    # type 短码 → 玩家可读词（数据层 type 仍存单字代号，仅上屏翻译）
    COCONSPIRACY_TYPE_LABEL = {
        "独": "单独", "证": "互证", "接": "接力", "使": "指使",
        "=": "共谋", "M": "主谋", "替": "顶替", "扮": "冒充", "轮": "轮演",
    }
    def _coconspiracy_matrix_ids():
        return matrix_cast_revealed_ids(co_conspiracy_ids())

    def dead_relay_footer_text(rows):
        """QA273：死者接力页脚。designer 行（需 H10 已解锁）才可用「生前布置」定性；
        仅 ok 行时只说已公开的「早已去世、不在场」，不提前泄露设计者身份。"""
        rows = list(rows or ())
        has_designer = any(r.get("status") == "designer" for r in rows)
        has_ok = any(r.get("status") != "designer" for r in rows)
        if has_designer and has_ok:
            return "多侍摩一个月前就死了，只能看着别人布置；其他后面死的人，死前都来得及对前面的案子动手。"
        if has_designer:
            return "多侍摩一个月前就死了，只能看着别人布置。"
        if has_ok:
            return "多侍摩一个月前就死了，案发时已经不在场；后面死的人，死前都来得及对前面的案子动手。"
        return ""

screen co_conspiracy_player(_as_overlay=False):
    tag co_conspiracy
    modal True
    zorder 330

    default _ids = _coconspiracy_matrix_ids()
    # 2026-10-07 真渐进：只亮当前推理层该揭示的格（L5 香月系/Q9 二周目彩蛋
    # 在 layer<5 时显示「?」，不再开局全量泄底）。判定见 co_conspiracy_edge_unlocked。
    default _cur_layer = current_layer()
    default _visible = { (a, b): dict(e, subject=a, target=b)
                         for (a, b), e in COCONSPIRACY_EDGES.items()
                         if co_conspiracy_edge_unlocked((a, b), e, _cur_layer) }
    default _sel = None
    default _sel_key = None
    default _subject_filter = None
    default _feedback = ""
    default _tab = "co_tab"   # "co_tab"＝共犯潜力｜"relay_tab"＝死者接力

    $ _ui_s = preferences.text_size_scale
    $ _label_w = int(60 * _ui_s)
    $ _cell_w = int(54 * _ui_s)
    $ _cell_h = int(32 * _ui_s)
    $ _gap = 2
    $ _grid_w = _label_w + len(_ids) * (_cell_w + _gap) + 12
    $ _grid_h = len(_ids) * (_cell_h + _gap) + 8
    $ _grid_max_h = min(_grid_h, int(380 + 130 * _ui_s))
    # QA272：死者接力只展示「前案已揭示＋后案死者已揭晓」的格；全空时整枚页签不出现
    $ _relay_rows = dead_relay_player_cells(
        set((getattr(store, "timeline_marks", {}) or {}).keys()),
        set(getattr(store, "collected", ()) or ()))
    $ _tab = "relay_tab" if (_tab == "relay_tab" and _relay_rows) else "co_tab"

    key "K_ESCAPE" action (Hide("co_conspiracy") if _as_overlay else [Hide("co_conspiracy"), Return(True)])
    key "dismiss" action (Hide("co_conspiracy") if _as_overlay else [Hide("co_conspiracy"), Return(True)])

    add Solid("#10131ad9")

    vbox:
        xalign 0.5
        yalign 0.03
        spacing 6

        text "谁能和谁搭伙":
            size max(int(26 * _ui_s), 18)
            color "#e8ddc8"
            xalign 0.5
        text "行 × 列 ＝ 能搭伙做凶手；? ＝ 还没看清":
            size max(int(14 * _ui_s), 12)
            color "#9a8f78"
            xalign 0.5
            xmaximum 1500
            text_align 0.5
        text "图例：单独·互证·接力·指使·共谋·主谋":
            size max(int(12 * _ui_s), 11)
            color "#9a8f78"
            xalign 0.5

        # ── 共犯潜力 / 死者接力 tab 切换（§6.9.2.3）──────────────
        hbox:
            xalign 0.5
            spacing 6
            textbutton "共犯潜力" action [SetScreenVariable("_tab", "co_tab"), SetScreenVariable("_sel", None), SetScreenVariable("_sel_key", None), SetScreenVariable("_feedback", "")]:
                text_size max(int(14 * _ui_s), 12)
                text_color ("#e8ddc8" if _tab == "co_tab" else "#6b7280")
            if _relay_rows:
                textbutton "死者接力" action [SetScreenVariable("_tab", "relay_tab"), SetScreenVariable("_sel", None), SetScreenVariable("_sel_key", None), SetScreenVariable("_feedback", "")]:
                    text_size max(int(14 * _ui_s), 12)
                    text_color ("#e8ddc8" if _tab == "relay_tab" else "#6b7280")

        text "有些东西已经对上了。":
            size max(int(13 * _ui_s), 12)
            color "#8d9a88"
            xalign 0.5

        # QA264：反查筛选与反馈只属于共犯潜力矩阵；死者接力页签不显示矩阵控件
        if _tab == "co_tab":
            hbox:
                xalign 0.5
                spacing 4
                text "反查角色：":
                    size max(int(13 * _ui_s), 12)
                    color "#9a8f78"
                    yalign 0.5
                for _tid in _ids:
                    textbutton matrix_cast_name(_tid):
                        background Solid("#8f6f3b" if _subject_filter == _tid else "#241d15")
                        text_size max(int(11 * _ui_s), 10)
                        action SetScreenVariable("_subject_filter", _tid)
                button:
                    id "coc_filter_clear_btn"
                    action SetScreenVariable("_subject_filter", None)
                    sensitive _subject_filter is not None
                    text "清除":
                        size max(int(11 * _ui_s), 10)
                        color ("#c9b98a" if _subject_filter is not None else "#5c6470")
            if _feedback:
                text _feedback:
                    size max(int(13 * _ui_s), 12)
                    color "#d98a7a"
                    xalign 0.5
                    xmaximum (_grid_w + 24)
                    text_align 0.5


        # ── 死者接力 tab 内容（§6.9.2.3）────────────────────────
        if _tab == "relay_tab":
            text "后面的人，死前能不能对前面的案子动过手" size max(int(13 * _ui_s), 12) color "#9a8f78" xalign 0.5
            for _rc in _relay_rows:
                $ _later_name = DEAD_RELAY_LATER_NAMES.get(_rc["later_case"], "一人")
                $ _earlier_name = DEAD_RELAY_EARLIER_NAMES.get(_rc["earlier_day"], "一人")
                text "%s → %s（%s）" % (
                    _later_name, _earlier_name,
                    "只能看着别人布置" if _rc["status"] == "designer" else "生前来得及动手"):
                    size max(int(13 * _ui_s), 12)
                    color ("#c9b98a" if _rc["status"] == "designer" else "#d8c9a3")
                    xalign 0.5
            $ _relay_footer = dead_relay_footer_text(_relay_rows)
            if _relay_footer:
                text _relay_footer size max(int(12 * _ui_s), 11) color "#6b7280" xalign 0.5
            null height 6
        else:
            hbox:
                xalign 0.5
                spacing _gap
                null width _label_w
                for t in _ids:
                    text matrix_cast_name(t):
                        size max(int(13 * _ui_s), 11)
                        color "#b8a27c"
                        xminimum _cell_w
                        xmaximum _cell_w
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
                    for s in _ids:
                        hbox:
                            spacing _gap
                            text matrix_cast_name(s):
                                size max(int(13 * _ui_s), 11)
                                color "#b8a27c"
                                xminimum _label_w
                                xmaximum _label_w
                                xalign 0.5
                                text_align 0.5
                                yalign 0.5
                            for t in _ids:
                                if s > t:
                                    # 下三角：对称镜像，不重复渲染，只标「↖」
                                    frame:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#15171c")
                                        text "↖" size max(int(12 * _ui_s), 11) color "#3c4250" xalign 0.5 yalign 0.5
                                else:
                                    $ _key = (s, t) if s <= t else (t, s)
                                    $ _unlocked = _key in _visible
                                    $ _e = _visible.get(_key) if _unlocked else None
                                    $ _typ = COCONSPIRACY_TYPE_LABEL.get(_e.get("type", "?"), "?") if _e else "?"
                                    $ _selected = _sel_key == _key
                                    $ _filtered = (_subject_filter is None
                                                  or _subject_filter == s or _subject_filter == t)
                                    button:
                                        xysize (_cell_w, _cell_h)
                                        background Solid("#b8924a" if _selected else
                                                        ("#2a2620" if _unlocked and _filtered else "#12151b"))
                                        hover_background Solid("#3a342a")
                                        action ([SetScreenVariable("_sel", dict(_e)),
                                                 SetScreenVariable("_sel_key", _key),
                                                 SetScreenVariable("_feedback",
                                                                    co_conspiracy_guess_feedback(s, t, _cur_layer).get("text", ""))]
                                                if _unlocked else
                                                [SetScreenVariable("_sel", None),
                                                 SetScreenVariable("_sel_key", None),
                                                 SetScreenVariable("_feedback",
                                                                    co_conspiracy_guess_feedback(s, t, _cur_layer).get("text", ""))])
                                        text _typ:
                                            size max(int(14 * _ui_s), 12)
                                            color ("#e8ddc8" if _unlocked else "#5c6470")
                                            xalign 0.5
                                            yalign 0.5

        null height 4

        # ── 选中格详情（仅共犯潜力矩阵；QA264：死者接力无矩阵格）────
        if _tab == "co_tab":
            # ── 选中格详情 ────────────────────────────────────────────
            if _sel:
                frame:
                    xalign 0.5
                    xminimum min(520, _grid_w)
                    xmaximum (_grid_w + 18)
                    background Solid("#1d2129f2")
                    padding (16, 10)
                    vbox:
                        xfill True
                        spacing 4
                        # 🔴 2026-12-11：ref／evidence 编号／note 均为开发注记，⛔ 不上屏（C1/C4）
                        text "%s（类型：%s）" % (co_conspiracy_player_label(_sel.get("label", "?")),
                                                   COCONSPIRACY_TYPE_LABEL.get(_sel.get("type", "?"), "?")):
                            size max(int(17 * _ui_s), 13)
                            color "#e8ddc8"
                            xfill True
            else:
                text "点击亮起的格子查看详情":
                    size max(int(13 * _ui_s), 12)
                    color "#5c6470"
                    xalign 0.5

        null height 6

        textbutton "关闭":
            xalign 0.5
            text_size max(int(16 * _ui_s), 13)
            text_color "#e8ddc8"
            text_hover_color "#ffffff"
            action (Hide("co_conspiracy") if _as_overlay else [Hide("co_conspiracy"), Return(True)])
