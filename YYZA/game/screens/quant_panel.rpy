# -*- coding: utf-8 -*-
# ============================================================================
# screens/quant_panel.rpy —— 定量反证 · 填数面板（M-2 / P0-B）
# ----------------------------------------------------------------------------
# 来源：《那种可能性早已料及》借鉴分析 §四 M-2 ＋ §六 P0-B
# 引擎：systems/quant_rebuttal.rpy（quant_check / quant_attempt）
# 数据：data/quant_constraints.rpy（QUANT_CONSTRAINTS）
# 入口：screens/hypothesis_ui.rpy「假设」页 · 定量反证区块（Show("quant_panel")）
#
# ★ 交互：左列选一条**已登记的量** → 右列看题面 → 填一个数 → 提交
#         → 只得到三态之一（说得通／对不上／还不够）。
#
# ⛔ 铁律（与引擎同源）
#   · 只回三态，⛔ 不解释、不指错、不给答案（§0.5 静默纪律）
#   · ⛔ 不显示总数（A.5 神秘感守则）——不报"共 N 条"
#   · ⛔ 不写任何 Flag／层门／hs_results；提交只往 qr_attempts_log 追加
#   · zorder 260 —— 高于 hypothesis_panel(250)，低于 toast 层(300)
#   · overlay 语义：关闭走 Hide()，⛔ 绝不 Return()
# ============================================================================

# ---- 面板会话状态（仅本屏使用；命名 qr_ 前缀，全库无占用）----
default qr_sel = ""
default qr_input = ""
default qr_reply = ""


screen quant_panel():
    default _qr_show_source = False
    modal True
    zorder 260
    key "K_ESCAPE" action Function(qr_close_panel)

    # QA162：字号随设置档位缩放；1.0 及以下保留 1140×640，>1.0 放宽面板避免列表／输入／按钮挤压。
    $ _qp_sc = pref_ui_scale()
    $ _qp_panel_w = 1140 if _qp_sc <= 1.0 else 1760
    $ _qp_panel_h = 640 if _qp_sc <= 1.0 else 860
    $ _qp_pad_x = 20 if _qp_sc <= 1.0 else 28
    $ _qp_pad_y = 16 if _qp_sc <= 1.0 else 24
    $ _qp_gap_outer = 10 if _qp_sc <= 1.0 else 16
    $ _qp_gap_cols = 14 if _qp_sc <= 1.0 else 24
    $ _qp_gap_left = 3 if _qp_sc <= 1.0 else 6
    $ _qp_gap_right = 8 if _qp_sc <= 1.0 else 14
    $ _qp_left_w = 560 if _qp_sc <= 1.0 else 860
    $ _qp_right_w = 520 if _qp_sc <= 1.0 else 800
    $ _qp_prompt_max = 510 if _qp_sc <= 1.0 else 780
    $ _qp_source_h = 170 if _qp_sc <= 1.0 else 300
    $ _qp_fs_title = pref_fs(21, 16, 36)
    $ _qp_fs_desc = pref_fs(13, 11, 22)
    $ _qp_fs_item = pref_fs(15, 12, 26)
    $ _qp_fs_prompt = pref_fs(16, 13, 28)
    $ _qp_fs_unit = pref_fs(14, 12, 24)
    $ _qp_fs_input = pref_fs(33, 24, 44)
    $ _qp_fs_small = pref_fs(14, 12, 24)
    $ _qp_fs_source_title = pref_fs(16, 13, 28)
    $ _qp_fs_source_body = pref_fs(15, 12, 26)
    $ _qp_fs_reply = pref_fs(19, 15, 32)
    $ _qp_fs_btn = pref_fs(33, 24, 44)
    # QA274：已算对的量只留回执与物证，不再露出输入与提交（防重复提交覆盖回执）。
    $ _qp_solved = quant_solved(store.qr_sel)

    frame:
        xalign 0.5
        yalign 0.5
        xsize _qp_panel_w
        ysize _qp_panel_h
        background Solid("#12100e")
        padding (_qp_pad_x, _qp_pad_y)

        vbox:
            spacing _qp_gap_outer

            text "定量反证 · 自己填一个数":
                size _qp_fs_title
                color "#c8b98a"

            text "只对着已登记的量作答。系统只回一句，不解释。":
                size _qp_fs_desc
                color "#8a8075"

            hbox:
                spacing _qp_gap_cols

                # ---- 左列：已登记的量（只列已登记；⛔ 不报总数）----
                vbox:
                    xsize _qp_left_w
                    spacing _qp_gap_left
                    if quant_available_cids():
                        for _cid in quant_available_cids():
                            $ _qc = quant_get(_cid)
                            textbutton "{}".format(_qc.get("label") or "一条线索"):
                                action Function(qr_open, _cid)
                                text_size _qp_fs_item
                    else:
                        text "（还没有能拿来算的物证。）":
                            size _qp_fs_small
                            color "#8a8075"

                # ---- 右列：题面 + 填数 + 提交 + 回执 ----
                vbox:
                    xsize _qp_right_w
                    spacing _qp_gap_right
                    if quant_question_available(store.qr_sel):
                        $ _qsel = quant_get(store.qr_sel)
                        $ _qsource = quant_source_entry(store.qr_sel)
                        text "{}".format(_qsel.get("prompt", "")):
                            size _qp_fs_prompt
                            color "#d8cfc0"
                            xmaximum _qp_prompt_max
                        if _qp_solved:
                            text "（这一条你已经算对了。）":
                                size _qp_fs_small
                                color "#6a8542"
                        else:
                            hbox:
                                spacing 6
                                input value VariableInputValue("qr_input") length 10:
                                    size _qp_fs_input
                                text "{}".format(_qsel.get("unit", "")):
                                    size _qp_fs_unit
                                    color "#8a8075"
                        if _qsource.get("text"):
                            textbutton ("收起物证" if _qr_show_source else "翻看物证"):
                                action SetScreenVariable("_qr_show_source", not _qr_show_source)
                                text_size _qp_fs_btn
                            if _qr_show_source:
                                viewport:
                                    xsize _qp_prompt_max
                                    ymaximum _qp_source_h
                                    mousewheel True
                                    draggable True
                                    vbox:
                                        text hs_escape(_qsource.get("title", "")):
                                            size _qp_fs_source_title
                                        text hs_escape(_qsource["text"]):
                                            size _qp_fs_source_body
                        if not _qp_solved:
                            textbutton "提交":
                                action Function(qr_submit)
                                text_size _qp_fs_btn
                        if store.qr_reply:
                            text quant_reply_text(store.qr_reply):
                                size _qp_fs_reply
                                color quant_reply_color(store.qr_reply)
                    elif not quant_available_cids():
                        text "（先找到对得上的物证，再回来算。）":
                            size _qp_fs_small
                            color "#8a8075"
                    else:
                        text "（先在左边选一条。）":
                            size _qp_fs_small
                            color "#8a8075"

            textbutton "关闭":
                action Function(qr_close_panel)
                text_size _qp_fs_btn
