# -*- coding: utf-8 -*-
# ============================================================================
# systems/private_notes.rpy —— 私人手札（玩家自由起草假说·纯记录零判定）
# ----------------------------------------------------------------------------
# 为什么有它：玩家是独立个体，可以不赞同侦探（圣经玩家位）。但系统不评判
#   玩家写得对不对、不卡层门、不影响结局——它只把你自己写过的猜想存下来，
#   E6 收据时摊给你看："你当初是这么想的。"
# 铁律：记录永不参与层门判定（H.5）；零评价；空文本不写。
# 形态：一个可滚动手札屏——上半写新猜想，下半回看自己写过的全部。
# ============================================================================
init offset = -3

default persistent.private_notes = []
default private_note_draft = ""

init python:
    def add_private_note(text):
        """存一句玩家私人猜想。记当时层与周目，不评判对错。"""
        if not text or not text.strip():
            return
        try:
            wk = getattr(store, "week_count", 1)
        except Exception:
            wk = 1
        layer = int(getattr(store, "truth_layer", 1.0))
        persistent.private_notes.append((text.strip(), layer, wk))

    def save_private_note_draft():
        add_private_note(store.private_note_draft)
        store.private_note_draft = ""

    def private_notes_count():
        return len(persistent.private_notes or [])

    def remove_private_note(idx):
        """玩家删掉自己写错/想撕的那一条。纯记录整理，不影响判定。"""
        try:
            del persistent.private_notes[idx]
        except Exception:
            pass

    # QA146：私人手札字号与几何随 preferences.text_size_scale 适配
    def pn_ui_scale():
        try:
            _s = float(preferences.text_size_scale)
        except Exception:
            _s = 1.0
        return max(0.75, min(1.75, _s))

    def pn_fs(base, lo, hi):
        return max(lo, min(hi, int(round(base * pn_ui_scale()))))


# ============================================================================
# Screen：私人手札（写新 + 回看）
# ============================================================================
screen private_notebook_screen():
    modal True
    zorder 250
    tag private_notebook
    add Solid("#050303", xysize=(config.screen_width, config.screen_height))

    # ESC 关闭（Show 叠加模式用 Hide）
    key "K_ESCAPE" action Hide("private_notebook")

    on "show" action SetVariable("private_note_draft", "")

    # QA146：0.75 档收紧边距；>1.0 起按档放宽面板与列表区；1.0 档保持原尺寸与排版。
    $ _pn_s = pn_ui_scale()
    $ _pn_w = int(round(680 + 360 * max(0.0, _pn_s - 1.0)))
    $ _pn_h = int(round(680 + 450 * max(0.0, _pn_s - 1.0)))
    $ _pn_px = int(round(32 * _pn_s))
    $ _pn_py = int(round(24 * _pn_s))
    $ _pn_cw = 580 if _pn_s <= 1.0 else _pn_w - 2 * _pn_px
    $ _pn_gap = int(round(12 * _pn_s))
    $ _pn_head_gap = int(round(8 * _pn_s))
    $ _pn_title_fs = pn_fs(26, 20, 42)
    $ _pn_close_fs = pn_fs(20, 16, 32)
    $ _pn_sub_fs = pn_fs(11, 10, 18)
    $ _pn_label_fs = pn_fs(12, 10, 19)
    $ _pn_input_fs = pn_fs(33, 25, 44)
    $ _pn_btn_fs = pn_fs(14, 11, 24)
    $ _pn_hint_fs = pn_fs(13, 11, 23)
    $ _pn_meta_fs = pn_fs(11, 10, 18)
    $ _pn_note_fs = pn_fs(14, 12, 24)
    $ _pn_del_fs = pn_fs(11, 10, 18)
    $ _pn_btn_px = int(round(16 * _pn_s))
    $ _pn_btn_py = int(round(6 * _pn_s))
    $ _pn_btn_gap = int(round(16 * _pn_s))
    $ _pn_close_px = int(round(8 * _pn_s))
    $ _pn_close_py = int(round(4 * _pn_s))
    $ _pn_input_h = max(64, int(round(64 + 30 * max(0.0, _pn_s - 1.0))))
    $ _pn_input_px = int(round(10 * _pn_s))
    $ _pn_input_py = int(round(6 * _pn_s))
    $ _pn_list_h = max(300, int(round(300 + 250 * max(0.0, _pn_s - 1.0))))
    $ _pn_list_px = int(round(12 * _pn_s))
    $ _pn_list_py = int(round(8 * _pn_s))
    $ _pn_row_gap = int(round(8 * _pn_s))
    $ _pn_meta_w = max(90, int(round(_pn_meta_fs * 7.5)))
    $ _pn_del_w = max(28, int(round(_pn_del_fs * 2.5)))
    $ _pn_list_inner_w = _pn_cw - 2 * _pn_list_px
    $ _pn_note_w = 360 if _pn_s <= 1.0 else max(180, _pn_list_inner_w - _pn_meta_w - 2 * _pn_row_gap - _pn_del_w)
    $ _pn_card = _pn_s > 1.3

    frame:
        xalign 0.5
        yalign 0.5
        xsize _pn_w
        ysize _pn_h
        background "#0d0b08"
        padding (_pn_px, _pn_py, _pn_px, _pn_py)

        vbox:
            spacing _pn_gap
            xalign 0.5

            hbox:
                xfill True
                xalign 0.5
                spacing _pn_head_gap
                text "私 人 手 札":
                    size _pn_title_fs
                    color "#f3e2bc"
                    bold True
                    xalign 0.5
                # × 关闭按钮（右上角）
                textbutton "×" action Hide("private_notebook"):
                    text_size _pn_close_fs
                    text_color "#8b7355"
                    background Solid("#00000000")
                    hover_background Solid("#2a1416")
                    padding (_pn_close_px, _pn_close_py)
                    xalign 1.0

            text "（写下你自己的猜想。这里没有对错——只是你此刻的想法。）":
                size _pn_sub_fs
                color "#6b5d48"
                xalign 0.5
                xmaximum _pn_cw

            add Solid("#b8924a", xsize=_pn_cw, ysize=1):
                xalign 0.5

            # 写新一条：输入框
            text "—— 新的猜想 ——":
                size _pn_label_fs
                color "#8b7355"
                xalign 0.0
            frame:
                xsize _pn_cw
                ysize _pn_input_h
                background "#1a1610"
                padding (_pn_input_px, _pn_input_py, _pn_input_px, _pn_input_py)
                input value VariableInputValue("private_note_draft") length 120 size _pn_input_fs

            hbox:
                xalign 0.5
                spacing _pn_btn_gap
                textbutton "写下这条" action Function(save_private_note_draft):
                    text_size _pn_btn_fs
                    text_color "#e8f0e8"
                    background "#2a5a4a"
                    hover_background "#3a6a5a"
                    padding (_pn_btn_px, _pn_btn_py, _pn_btn_px, _pn_btn_py)
                textbutton "合上" action Hide("private_notebook"):
                    text_size _pn_btn_fs
                    text_color "#e8dcc0"
                    background "#3a3530"
                    hover_background "#4a4540"
                    padding (_pn_btn_px, _pn_btn_py, _pn_btn_px, _pn_btn_py)

            add Solid("#3a3530", xsize=_pn_cw, ysize=1):
                xalign 0.5

            # 回看：自己写过的全部
            # 🔴 2026-10-10 修（零分母）：原写「—— 你写过的（[private_notes_count()] 条）——」
            #   ——「（N 条）」＝**总数表达**，命中《开发要求》§一·补2 b3.3 第②类。
            #   ⚠️ 甄别：它计的是**玩家自己的产出**（非系统进度/缺口），语义上**不构成剧透**；
            #      但既然字面命中判据、且玩家**不需要**知道条数（往下滚就能看全），
            #      故去计数 ⇒ 与 `systems/notebook.rpy:100-103` 的
            #      「零吸引：不提示、不高亮、无计数」纪律同调。
            text "—— 你写下的 ——":
                size _pn_label_fs
                color "#8b7355"
                xalign 0.0

            frame:
                xsize _pn_cw
                ysize _pn_list_h
                background "#14110d"
                padding (_pn_list_px, _pn_list_py, _pn_list_px, _pn_list_py)
                viewport:
                    mousewheel True
                    draggable True
                    yinitial 1.0  # 新写的在底部，滚到底
                    if _pn_card:
                        vbox:
                            spacing _pn_row_gap
                            xsize _pn_list_inner_w
                            xalign 0.0
                            if not (persistent.private_notes or []):
                                text "（还没写过。想到什么，就写在这里。）":
                                    size _pn_hint_fs
                                    color "#555"
                                    xalign 0.5
                                    xsize _pn_list_inner_w
                            for idx, note in enumerate(persistent.private_notes or []):
                                vbox:
                                    xsize _pn_list_inner_w
                                    xalign 0.0
                                    spacing _pn_row_gap
                                    hbox:
                                        xsize _pn_list_inner_w
                                        xalign 0.0
                                        spacing _pn_row_gap
                                        text "[note[1]]层·[note[2]]周":
                                            size _pn_meta_fs
                                            color "#6b5d48"
                                            xalign 0.0
                                            xsize _pn_list_inner_w - _pn_del_w - _pn_row_gap
                                        textbutton "撕":
                                            text_size _pn_del_fs
                                            text_color "#8b2635"
                                            hover_background "#2a1416"
                                            xsize _pn_del_w
                                            xalign 1.0
                                            action Function(remove_private_note, idx)
                                    text "[note[0]!q]":
                                        size _pn_note_fs
                                        color "#d8c8a0"
                                        xalign 0.0
                                        xsize _pn_list_inner_w
                                        hover_color "#f0e0b0"
                    else:
                        vbox:
                            spacing _pn_row_gap
                            if not (persistent.private_notes or []):
                                text "（还没写过。想到什么，就写在这里。）":
                                    size _pn_hint_fs
                                    color "#555"
                                    xalign 0.5
                            for idx, note in enumerate(persistent.private_notes or []):
                                hbox:
                                    spacing _pn_row_gap
                                    xfill True
                                    text "[note[1]]层·[note[2]]周":
                                        size _pn_meta_fs
                                        color "#6b5d48"
                                        xalign 0.0
                                        xsize _pn_meta_w
                                    text "[note[0]!q]":
                                        size _pn_note_fs
                                        color "#d8c8a0"
                                        xalign 0.0
                                        xsize _pn_note_w
                                        hover_color "#f0e0b0"
                                    textbutton "撕":
                                        text_size _pn_del_fs
                                        text_color "#8b2635"
                                        hover_background "#2a1416"
                                        xalign 1.0
                                        action Function(remove_private_note, idx)


# 剧情 label（兜底）：直接命令行写一条
label open_private_note:
    centered "—— 私人手札 ——"
    pause 1.0
    $ _pn = renpy.input("你的猜想：", length=120)
    if _pn.strip():
        $ add_private_note(_pn.strip())
        "（记下来了。没人会评价它。）"
        pause 1.0
    return