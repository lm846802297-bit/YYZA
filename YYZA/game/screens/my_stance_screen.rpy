# -*- coding: utf-8 -*-
# ============================================================================
# screens/my_stance_screen.rpy —— 我的结案簿（随时回看屏）
#   ⚠ 2026-11-19 改名：原「我的态度史」→「我的结案簿」。
#     原因：名字读不出内容（玩家点进去才知道是结案文书回看）。功能未变。
# ----------------------------------------------------------------------------
# 为什么有它：E6 收据要等到世界崩坏后才摊开你一路的判断；但玩家中途就想回看
#   "我反对过谁、签过哪份保留、密室是怎么自己推的"——不该被锁到结局。
# 本屏把 e6 收据的取数（e6_receipt_rows / e6_receipt_judgment_details）原样复用，
#   做成一个全程可呼出的只读屏，挂在 quick_menu（见 screens.rpy）。
# 纪律：纯只读、不写任何状态、不影响层门；无记录时对应区块整段不显示（零分母）。
# ============================================================================

init python:
    def ms_ui_scale():
        try:
            return max(0.75, min(1.75, float(preferences.text_size_scale or 1.0)))
        except Exception:
            return 1.0

    def ms_fs(base, minimum=10, maximum=None):
        _v = int(round(base * ms_ui_scale()))
        if maximum is not None:
            _v = min(_v, maximum)
        return max(minimum, _v)


screen my_stance_screen():
    modal True
    zorder 250

    $ _ms_sc = ms_ui_scale()
    $ _ms_g = max(0.0, min(1.0, (_ms_sc - 1.0) / 0.75))
    $ _ms_frame_w = 720 if _ms_sc <= 1.0 else int(round(720 + 260 * _ms_g))
    $ _ms_frame_h = 600 if _ms_sc <= 1.0 else int(round(600 + 240 * _ms_g))
    $ _ms_sep_w = 560 if _ms_sc <= 1.0 else int(round(560 + 220 * _ms_g))
    # QA106：ESC 等同「合上」。
    key "K_ESCAPE" action Hide("my_stance_screen")
    add Solid("#050303", xysize=(config.screen_width, config.screen_height))

    frame:
        xalign 0.5
        yalign 0.5
        xsize _ms_frame_w
        ysize _ms_frame_h
        background "#0d0b08"
        padding (36, 28, 36, 28)

        viewport:
            mousewheel True
            draggable True
            yinitial 0.0
            vbox:
                spacing 18
                xalign 0.5

                text "我的结案簿":
                    size ms_fs(28, 22, 42)
                    color "#f3e2bc"
                    bold True
                    xalign 0.5

                text "（你一路上做过的判断。随时回看——它不评对错，结局也会再见到。）":
                    size ms_fs(12, 11, 18)
                    color "#6b5d48"
                    xalign 0.5

                null height 8
                add Solid("#b8924a", xsize=_ms_sep_w, ysize=1):
                    xalign 0.5

                # 我写下的结案文书（persistent.closure_history，纯只读回看）
                if persistent.closure_history:
                    # 2026-10-07 修：closure_history 跨周目 append（二周目重走会再写一遍 L1/L3/L4），
                    #   直接遍历全表会把同一层的一周目/二周目文书重复列出。按 layer 取最新一条
                    #   （与 L5 批注总览 _latest 同一口径），只显示每层你最后写下的那份。
                    $ _cs_latest = {}
                    $ _cs_latest.update({rec["layer"]: rec for rec in persistent.closure_history})
                    text "我写下的结案文书：":
                        size ms_fs(18, 14, 28)
                        color "#cdbfa0"
                        bold True
                        xalign 0.5
                    for rec in _cs_latest.values():
                        $ _r = CLOSURE_REPORT_DATA.get(rec["layer"], {})
                        text "[_r.get('title','')]":
                            size ms_fs(13, 11, 19)
                            color "#8b7355"
                            xalign 0.5
                        for f in _r.get("fields", []):
                            $ _v = rec.get("answers", {}).get(f["key"], "")
                            text "    · [f['label']]：[_v]":
                                size ms_fs(12, 11, 18)
                                color "#aaa"
                        if rec.get("reserve"):
                            text "    （附保留意见）":
                                size ms_fs(11, 10, 17)
                                color "#c08060"
                        null height 6

                # 行为计数（与 E6 收据同一份数据）
                for row in e6_receipt_rows():
                    hbox:
                        xalign 0.5
                        spacing 18
                        text "[row[0]]":
                            size ms_fs(15, 12, 23)
                            color "#cdbfa0"
                            xalign 0.0
                        text "[row[1]]":
                            size ms_fs(16, 12, 24)
                            color "#f5e6c8"
                            bold True
                            xalign 1.0

                # 剧场前预断明细（无则整段不显示）：你开演前先猜过什么
                $ _pj = e6_receipt_prejudgment_details()
                if _pj:
                    null height 6
                    add Solid("#3a3530", xsize=_ms_sep_w, ysize=1):
                        xalign 0.5
                    text "—— 你开演前先猜过什么 ——":
                        size ms_fs(13, 11, 19)
                        color "#8b7355"
                        xalign 0.5
                    for p in _pj:
                        $ _pj_line = "、".join(p["blocks"])
                        text "灯亮之前：[_pj_line]":
                            size ms_fs(13, 11, 19)
                            color "#cdbfa0"
                            xalign 0.0

                # 立场明细：你在哪几处没买账（无则整段不显示）
                $ _st = e6_receipt_stance_details()
                if _st:
                    null height 6
                    add Solid("#3a3530", xsize=_ms_sep_w, ysize=1):
                        xalign 0.5
                    text "—— 你在哪几处没买账 ——":
                        size ms_fs(13, 11, 19)
                        color "#8b7355"
                        xalign 0.5
                    for s in _st:
                        text "对[s['who']]，你心里[s['how']]":
                            size ms_fs(13, 11, 19)
                            color "#e0b8b8"
                            xalign 0.0

                # 嘴上表态明细：你真正当众说出口的（无则整段不显示）
                $ _al = e6_receipt_aloud_details()
                if _al:
                    null height 6
                    add Solid("#3a3530", xsize=_ms_sep_w, ysize=1):
                        xalign 0.5
                    text "—— 你嘴上说出口的 ——":
                        size ms_fs(13, 11, 19)
                        color "#8b7355"
                        xalign 0.5
                    for s in _al:
                        text "对[s['who']]，你[s['how']]":
                            size ms_fs(13, 11, 19)
                            color "#b8c8e0"
                            xalign 0.0

                # 递证明细：你对质时递过哪些证据（无则整段不显示）
                $ _rl = e6_receipt_relay_details()
                if _rl:
                    null height 6
                    add Solid("#3a3530", xsize=_ms_sep_w, ysize=1):
                        xalign 0.5
                    text "—— 你在对质里递过的证据 ——":
                        size ms_fs(13, 11, 19)
                        color "#8b7355"
                        xalign 0.5
                    for r in _rl:
                        $ _proof_line = "、".join(r["proofs"]) if r["proofs"] else "（你抢着说了话）"
                        $ _led_mark = " 〔你主导了这次反驳〕" if r["led"] else ""
                        text "[r['scene']][_led_mark]":
                            size ms_fs(13, 11, 19)
                            color "#c8b8d8"
                            xalign 0.0
                        text "    → [_proof_line]":
                            size ms_fs(12, 11, 18)
                            color "#b9a98c"
                            xalign 0.0

                # 私人推理链明细（无则整段不显示）
                $ _details = e6_receipt_judgment_details()
                if _details:
                    null height 6
                    add Solid("#3a3530", xsize=_ms_sep_w, ysize=1):
                        xalign 0.5
                    text "—— 你当时是怎么想的 ——":
                        size ms_fs(13, 11, 19)
                        color "#8b7355"
                        xalign 0.5
                    for d in _details:
                        text "「[d['unit']]」":
                            size ms_fs(13, 11, 19)
                            color "#b8924a"
                            xalign 0.0
                        for k in d["kept"]:
                            hbox:
                                spacing 8
                                text "留":
                                    size ms_fs(12, 11, 18)
                                    color "#8fae7a"
                                text "[k]":
                                    size ms_fs(13, 11, 19)
                                    color "#e8dcc8"
                        for e in d["eliminated"]:
                            hbox:
                                spacing 8
                                text "排":
                                    size ms_fs(12, 11, 18)
                                    color "#8b2635"
                                text "[e[0]]":
                                    size ms_fs(13, 11, 19)
                                    color "#b9a98c"
                                if e[1]:
                                    text "（据 [e[1]]）":
                                        size ms_fs(11, 10, 17)
                                        color "#6b5d48"

                null height 10
                add Solid("#8b2635", xsize=_ms_sep_w, ysize=1):
                    xalign 0.5

                null height 16
                button:
                    action Hide("my_stance_screen")
                    background "#8b7355"
                    hover_background "#a83a48"
                    padding (22, 9, 22, 9)
                    xalign 0.5
                    text "合上":
                        size ms_fs(15, 12, 23)
                        color "#f5e6c8"
                        bold True
