# ============================================================================
# screens/coverage_matrix_player.rpy -- 玩家「归因覆盖」面板（2026-10-07 重做）
# ----------------------------------------------------------------------------
# ★ 定位（对齐 docs/02_系统设计/推理游戏借鉴机制总报告.md §3.1）：
#   只读面板，展示「你的归因解释了 7 个单元中的几个」——
#   ⛔ 不显示真解、不显示层号、不显示覆盖率百分比、不显示 official answer（避免封闭答案）。
# ★ 数据源：systems/hypothesis_system.rpy 的 hs_player_unit_coverage_list()
#   （由假设提交结果 hs_results 推出的**玩家侧**覆盖）。
# ★ 旧版说明：本屏曾直接渲染 data/coverage_matrix.rpy 的 COVERAGE_CANDIDATES /
#   DEPTH_TABLE / LAYER_GATES（**设计者分析数据**：英文凶手名、"Kuroda (official answer)"、
#   层号 L1–L5、分母 4.5/7）——等于把「六层结构＋每层答案」显示给玩家，2026-10-07 弃用。
#   那三个数据表本身保留（其它工具/圣经口径仍用），只是不再上屏。
# ============================================================================

init -1 python:
    COVC_COLORS = {
        "ok": "#8fbf8a",
        "warn": "#d9b87a",
        "no": "#c97a7a",
        "na": "#3a3d44",
        "title": "#e8ddc8",
        "sub": "#9a8f78",
    }

style coverage_matrix_text is default:
    font "fonts/SourceHanSansCN-Regular.otf"

style coverage_matrix_button_text is button_text:
    font "fonts/SourceHanSansCN-Regular.otf"

screen coverage_matrix_player(_as_overlay=False):
    tag coverage
    modal True
    zorder 330
    style_prefix "coverage_matrix"

    key "K_ESCAPE" action (Hide("coverage") if _as_overlay else [Hide("coverage"), Return(True)])
    key "dismiss" action (Hide("coverage") if _as_overlay else [Hide("coverage"), Return(True)])

    # QA169：字号、勾选格、间距与垂直位置随系统字号档缩放；≤1.0 档保持 1.0 基线。
    $ _cm_sc = pref_ui_scale()
    $ _cm_t = min(1.0, max(0.0, (_cm_sc - 1.0) / 0.75))
    $ _cm_fs_title = pref_fs(24, 18, 42)
    $ _cm_fs_sub = pref_fs(14, 11, 25)
    $ _cm_fs_empty = pref_fs(16, 13, 28)
    $ _cm_fs_line = pref_fs(17, 13, 30)
    $ _cm_fs_btn = pref_fs(15, 12, 26)
    $ _cm_fs_check = pref_fs(24, 18, 42)
    $ _cm_box = 56 if _cm_sc <= 1.0 else int(round(56 + 28 * _cm_t))
    $ _cm_sp = 10 if _cm_sc <= 1.0 else int(round(10 + 8 * _cm_t))
    $ _cm_hsp = 12 if _cm_sc <= 1.0 else int(round(12 + 8 * _cm_t))
    $ _cm_null_s = 6 if _cm_sc <= 1.0 else int(round(6 + 6 * _cm_t))
    $ _cm_null_l = 8 if _cm_sc <= 1.0 else int(round(8 + 8 * _cm_t))
    $ _cm_null_btn = 12 if _cm_sc <= 1.0 else int(round(12 + 10 * _cm_t))
    $ _cm_y = 0.3 if _cm_sc <= 1.0 else 0.46

    add Solid("#10131ad9")

    $ _cm_units = hs_player_unit_coverage_list()
    $ _cm_done = [_u for _u in _cm_units if _u]

    vbox:
        xalign 0.5
        yalign _cm_y
        spacing _cm_sp

        text "你的归因":
            font "fonts/SourceHanSansCN-Regular.otf" size _cm_fs_title color COVC_COLORS["title"] xalign 0.5
        text "这一路，你亲手圆上的地方。":
            font "fonts/SourceHanSansCN-Regular.otf" size _cm_fs_sub color COVC_COLORS["sub"] xalign 0.5

        null height _cm_null_s

        # 零分母：只列已经圆上的地方，⛔ 不画空格、不报总数、不显缺口。
        if _cm_done:
            hbox:
                xalign 0.5
                spacing _cm_hsp
                for _u in _cm_done:
                    frame:
                        xsize _cm_box
                        ysize _cm_box
                        background Solid("#2a2620")
                        text "✓":
                            xalign 0.5
                            yalign 0.5
                            size _cm_fs_check
                            color COVC_COLORS["ok"]
        else:
            text "还没有圆上的地方。":
                font "fonts/SourceHanSansCN-Regular.otf" size _cm_fs_empty color COVC_COLORS["sub"] xalign 0.5

        null height _cm_null_l

        text "你亲手圆上的地方，都在这里。":
            font "fonts/SourceHanSansCN-Regular.otf" size _cm_fs_line color COVC_COLORS["title"] xalign 0.5

        null height _cm_null_btn

        textbutton "关闭":
            xalign 0.5
            text_size _cm_fs_btn
            text_color "#e8ddc8"
            text_hover_color "#ffffff"
            action (Hide("coverage") if _as_overlay else [Hide("coverage"), Return(True)])
