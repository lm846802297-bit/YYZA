# -*- coding: utf-8 -*-
# ============================================================================
# screens/nohu_bird_notebook_screen.rpy —— 《鸦》DLC独立手账（野户村篇）
# ----------------------------------------------------------------------------
# 出处：用户裁定 m05454「鸦可以接入自己的手账（不共用主线手账）」
#
# 只读显示 case="C1" 的鸦DLC伪解答卡（8 张），不走主线
# notebook_3d_screen，不共用主线手账，不剧透主线 U/P/AP 卡。
#
# 形态：
#   · 卡列表：title＋nature（⛔ 不显卡片总数，零分母）
#   · 选中卡展开详情：proposer／summary／反证逐条
#   · ESC / × / 合上手账 关闭（overlay 语义，绝不 Return）
# ============================================================================

init python:
    def _bird_escape(t):
        """简易转义：剥 ** 防止文本里的 Markdown 加粗标记上屏。"""
        return str(t).replace("**", "").replace("[", "[[").replace("{", "{{")

    # QA147：鸦手账字号与几何随 preferences.text_size_scale 适配
    def nbn_ui_scale():
        try:
            _s = float(preferences.text_size_scale)
        except Exception:
            _s = 1.0
        return max(0.75, min(1.75, _s))

    def nbn_fs(base, lo, hi):
        return max(lo, min(hi, int(round(base * nbn_ui_scale()))))

screen nohu_bird_notebook_screen(initial_sel=None, initial_tab=None, initial_clue=None):
    tag nohu_bird_notebook
    modal True
    zorder 245

    key "K_ESCAPE" action Hide("nohu_bird_notebook_screen")

    # ⚠️ initial_sel 仅供截图探针（_bird_probe_shot.rpy）直达选中态；
    #   生产路径 Show() / use 不传 ⇒ None，行为不变。
    default _bird_sel = initial_sel
    # ⚠️ initial_tab 仅供截图探针直达「线索」页；生产路径不传 ⇒ 默认「判断」
    default _bird_tab = initial_tab or "cards"   # 2026-10-23：「判断」/「线索」页签
    # ⚠️ initial_clue 仅供截图探针直达选中态；生产路径不传 ⇒ None
    default _bird_clue_sel = initial_clue    # 2026-10-23：线索页当前选中项

    # 只取 case="C1" 的鸦卡（主线 U/P/AP 卡不进入此屏）
    $ _bird_cards = [(sid, SOLUTION_CARDS[sid]) for sid in SOLUTION_CARDS
                     if SOLUTION_CARDS[sid].get("case") == "C1"]
    # 详情和提交跟随列表门控，防止旧选择绕过章锁或读到非鸦卡。
    $ _bird_sel_visible = any(sid == _bird_sel and bird_card_revealed(sid)
                              for sid, _ in _bird_cards)

    # QA147：0.75/1.0 保持原几何（1.0 逐像素基线）；>1.0 按档放宽面板与列表区。
    $ _nbn_s = nbn_ui_scale()
    $ _nbn_big = _nbn_s > 1.0
    $ _nbn_no_sel = False
    $ _nbn_empty_list = False
    if _bird_tab == "cards":
        $ _nbn_no_sel = not _bird_sel_visible
    elif _bird_tab == "clues":
        $ _nbn_empty_list = not list(getattr(store, "nohu_clues", None) or [])
    elif _bird_tab == "paths":
        $ _nbn_empty_list = not list(getattr(persistent, "nohu_endings_seen", None) or [])
    $ _nbn_w = 1100 if not _nbn_big else int(round(1100 + 600 * (_nbn_s - 1.0)))
    $ _nbn_h = 720 if not _nbn_big else None
    if _nbn_big and _nbn_no_sel:
        # 未选卡时右详情为空：只按「左侧列表＋右侧预留」给宽，避免整块空白面板。
        $ _nbn_w = int(round(1100 + 250 * (_nbn_s - 1.0)))
    elif _nbn_big and _nbn_empty_list:
        # 线索／岔路空态：收成较小的面板，避免大字下自动高度变成细长横条。
        $ _nbn_w = int(round(680 + 160 * (_nbn_s - 1.0)))
        $ _nbn_h = int(round(440 + 100 * (_nbn_s - 1.0)))
    $ _nbn_px = 40 if not _nbn_big else int(round(40 * _nbn_s))
    $ _nbn_py = 24 if not _nbn_big else min(36, int(round(24 * _nbn_s)))
    $ _nbn_gap = 10 if not _nbn_big else min(14, int(round(10 * _nbn_s)))
    $ _nbn_cw = _nbn_w - 2 * _nbn_px
    $ _nbn_list_w = 380 if not _nbn_big else int(round(380 + 200 * (_nbn_s - 1.0)))
    $ _nbn_col_gap = 16 if not _nbn_big else int(round(16 * _nbn_s))
    $ _nbn_right_w = _nbn_cw - _nbn_list_w - _nbn_col_gap
    $ _nbn_list_h = 500 if (not _nbn_big and _nbn_s >= 1.0) else 460
    $ _nbn_card_px = 12 if not _nbn_big else int(round(12 * _nbn_s))
    $ _nbn_card_py = 10 if not _nbn_big else min(16, int(round(10 * _nbn_s)))
    $ _nbn_row_py = 6 if not _nbn_big else int(round(6 * _nbn_s))
    $ _nbn_tab_gap = 24 if not _nbn_big else int(round(24 * _nbn_s))
    $ _nbn_row_gap = 10 if not _nbn_big else int(round(10 * _nbn_s))
    $ _nbn_ro = 20 if not _nbn_big else int(round(20 * _nbn_s))
    $ _nbn_paths_w = 980 if not _nbn_big else (_nbn_cw - 40)

    add Solid("#0a0806ee")

    frame:
        xalign 0.5
        yalign 0.48
        xsize _nbn_w
        ysize _nbn_h
        background Solid("#14100c")
        padding (_nbn_px, _nbn_py)

        vbox:
            spacing _nbn_gap

            # ---- 标题 & 关闭 ----
            hbox:
                xfill True
                text "鸦手账":
                    size nbn_fs(32, 24, 46)
                    color "#e8e0d0"
                null width 300
                textbutton "×" action Hide("nohu_bird_notebook_screen"):
                    text_size nbn_fs(30, 22, 42)
                    xalign 1.0

            # ---- 2026-10-23 页签：判断 / 线索 ----
            # ---- 2026-11-13 加：「走过岔路」跨周目回顾（主人 opt=add_key_full）----
            hbox:
                spacing _nbn_tab_gap
                textbutton "判断":
                    action SetScreenVariable("_bird_tab", "cards")
                    text_size nbn_fs(20, 15, 30)
                    text_color ("#f3e2bc" if _bird_tab == "cards" else "#7a7268")
                textbutton "线索":
                    action SetScreenVariable("_bird_tab", "clues")
                    text_size nbn_fs(20, 15, 30)
                    text_color ("#f3e2bc" if _bird_tab == "clues" else "#7a7268")
                textbutton "走过的岔路":
                    action SetScreenVariable("_bird_tab", "paths")
                    text_size nbn_fs(20, 15, 30)
                    text_color ("#f3e2bc" if _bird_tab == "paths" else "#7a7268")

            if _bird_tab == "cards":
                # ---- 内容区（2026-10-18 优化：左右分栏——左卡列表可滚动，右详情固定不裁剪）----
                hbox:
                    xfill True
                    spacing _nbn_col_gap

                    # 左：卡列表（仅 C1 卡，不显总数，零分母；可滚动）
                    viewport:
                        xsize _nbn_list_w
                        ysize _nbn_list_h
                        mousewheel True
                        draggable True
                        scrollbars "vertical"
                        vbox:
                            spacing _nbn_row_gap

                            # 🔴 2026-10-18 信息投放表 §四：卡可见性门控（未到提出章不入手账）
                            for _sid, _c in _bird_cards:
                                if not bird_card_revealed(_sid):
                                    continue
                                button:
                                    action SetScreenVariable("_bird_sel", _sid)
                                    xfill True
                                    background Solid("#1c1810")
                                    hover_background Solid("#2a2520")
                                    padding (_nbn_card_px, _nbn_row_py)
                                    if _nbn_s > 1.05:
                                        vbox:
                                            spacing max(2, int(round(4 * _nbn_s)))
                                            text _bird_escape(hs_player_title(_c.get("title", ""))):
                                                size nbn_fs(19, 15, 28)
                                                color "#f3e2bc"
                                            text _bird_escape(hs_short_nature(_c.get("nature", ""))):
                                                size nbn_fs(15, 12, 22)
                                                color "#a09588"
                                    else:
                                        hbox:
                                            spacing _nbn_row_gap
                                            text _bird_escape(hs_player_title(_c.get("title", ""))):
                                                size nbn_fs(19, 15, 28)
                                                color "#f3e2bc"
                                            text _bird_escape(hs_short_nature(_c.get("nature", ""))):
                                                size nbn_fs(15, 12, 22)
                                                color "#a09588"

                    # 右：详情（固定不滚动，summary 完全可见）
                    if _bird_sel_visible:
                        $ _c = SOLUTION_CARDS[_bird_sel]
                        frame:
                            xfill True
                            background Solid("#1c1810")
                            padding (_nbn_card_px, _nbn_card_py)
                            vbox:
                                spacing max(7, min(10, int(round(7 * _nbn_s))))
                                text _bird_escape(hs_player_title(_c.get("title", ""))):
                                    size nbn_fs(23, 18, 32)
                                    color "#e8e0d0"
                                text _bird_escape(hs_proposer(_c.get("proposer", ""))):
                                    size nbn_fs(15, 12, 22)
                                    color "#a09588"
                                text _bird_escape(hs_player_text(_c.get("summary", ""))):
                                    size nbn_fs(17, 13, 24)
                                    color "#d4c5a9"
                                # 🔴 2026-10-18 信息投放表 §三：反证分级门控
                                #   （L3 终局真相锁到 ch26；未到揭示章不渲染，⛔ 不剧透）
                                # 🔴 2026-10-18 体验微调：接主线显示层清洗管线 hs_player_text
                                #   （剥原作行号 L####／驳回符号——初建漏接，实证截图
                                #   6_ch01_A5_after.png 详情区上屏「L2258 …」；同主线
                                #   hypothesis_ui.rpy:1028 管线）
                                $ _bird_visible_rs = bird_rebuttals_visible(_bird_sel)
                                if _bird_visible_rs:
                                    for _r in _bird_visible_rs:
                                        $ _rt = _bird_escape(hs_player_text(str(_r)))
                                        # F03（2026-12-14）：清洗后整条为空（研发批注）⇒ 不上空行
                                        if _rt.strip():
                                            if _nbn_big:
                                                text _rt:
                                                    size nbn_fs(15, 12, 22)
                                                    color "#9d8b6f"
                                                    xalign 0.0
                                                    xoffset _nbn_ro
                                                    xmaximum _nbn_right_w - 2 * _nbn_card_px - _nbn_ro
                                            else:
                                                text _rt:
                                                    size nbn_fs(15, 12, 22)
                                                    color "#9d8b6f"
                                                    xalign 0.0
                                                    xoffset _nbn_ro
                                elif _c.get("rebuttals"):
                                    # 该卡有反证但当前章全隐藏（分级门控）——中性说明，⛔ 不剧透
                                    if _nbn_big:
                                        text "（关于这个判断，你还没找到能戳破它的线索。）":
                                            size nbn_fs(15, 12, 22)
                                            color "#7d7468"
                                            xalign 0.0
                                            xoffset _nbn_ro
                                            xmaximum _nbn_right_w - 2 * _nbn_card_px - _nbn_ro
                                    else:
                                        text "（关于这个判断，你还没找到能戳破它的线索。）":
                                            size nbn_fs(15, 12, 22)
                                            color "#7d7468"
                                            xalign 0.0
                                            xoffset _nbn_ro

                # ---- 提交区（2026-10-18 P4 玩家面接线；仅选中卡时显示）----
                # ⛔ 固定在 viewport 外（否则被滚动内容挤出，玩家看不到「提交」按钮）；
                #   ⛔ 不走主线 hs_submit_ui（其 30% 残响/风格统计会带鸦卡入主线），
                #     走鸦侧专属 hs_submit_bird（hs_submit + hs_timeline_add + restart）。
                if _bird_sel_visible:
                    $ _bird_state = bird_card_result(_bird_sel)
                    # 🔴 2026-10-19 二修（试玩探针实锤）：屏局部变量⛔ 与全局函数同名——
                    #   `$ _bird_more_hint = …` 会在 store 建 bool 遮蔽 `_bird_more_hint()`
                    #   ⇒ 下一帧 `TypeError: 'bool' object is not callable`。
                    #   局部变量一律 `_bird_show_hint` 前缀区分。
                    $ _bird_show_hint = _bird_state == "rejected" and _bird_more_hint(_bird_sel)
                    frame:
                        xfill True
                        background Solid("#1a1812")
                        padding (_nbn_card_px, _nbn_card_py)
                        vbox:
                            spacing max(8, min(12, int(round(8 * _nbn_s))))
                            if _bird_state == "rejected":
                                text "已驳回——你找到了这判断的破绽。":
                                    size nbn_fs(17, 13, 26)
                                    color "#c98a6f"
                                # 🔴 2026-10-18 体验批·主人授权：渐进揭示的「再提交」引导。
                                #   ⛔ 零分母（宪法 C3）：不报「还有 N 条」（数字/缺口一律不出）；
                                #   中性叙事话术（已过零分母 14 形态＋宽面＋语域/口语腔探针）。
                                #   显隐＝_bird_more_hint()（与 hs_submit「显尽」同判据，
                                #   终局态 ⛔ 不再多嘴）；屏局部变量＝_bird_show_hint。
                                if _bird_show_hint:
                                    text "（再想想——也许换个角度就通了。）":
                                        size nbn_fs(15, 12, 22)
                                        color "#7d7468"
                            elif _bird_state == "partial":
                                text "你的证据没能戳破它。":
                                    size nbn_fs(17, 13, 26)
                                    color "#c0a070"
                            elif _bird_state == "thought":
                                text "你把这个念头记了下来。":
                                    size nbn_fs(17, 13, 26)
                                    color "#8f867a"
                            else:
                                text "尚未提交——把你对这个判断的念头记进手账吧。":
                                    size nbn_fs(17, 13, 26)
                                    color "#8f867a"
                            $ _bird_cached_feedback = bird_last_feedback(_bird_sel)
                            if _bird_cached_feedback:
                                text _bird_escape(_bird_cached_feedback):
                                    size nbn_fs(16, 12, 24)
                                    color "#d4c5a9"
                            hbox:
                                spacing _nbn_row_gap
                                textbutton "提交这个判断":
                                    action Function(hs_submit_bird, _bird_sel)
                                    text_size nbn_fs(18, 14, 27)
                                    text_color "#e8d0a0"

                # ---- 底部（固定，不随滚动）----
                hbox:
                    xalign 0.5
                    textbutton "合上手账":
                        action Hide("nohu_bird_notebook_screen")
                        text_size nbn_fs(19, 15, 28)
                        text_color "#cfc3a8"
            # ---- 2026-10-23 线索页（玩家收集的 N 类线索，此前**无任何界面可查**）----
            #   ⛔ 零分母：未收集的线索不现身、不显总数；只列已记下的。
            #   ⛔ 玩家面：title/text 原样呈现，⛔ 不加解释、不下结论。
            if _bird_tab == "clues":
                $ _ncl = list(getattr(store, "nohu_clues", None) or [])
                if not _ncl:
                    text "（还没有记下什么。）":
                        size nbn_fs(18, 14, 27)
                        color "#8a8078"
                else:
                    hbox:
                        xfill True
                        spacing _nbn_col_gap

                        # 左：线索列表（可滚动）
                        viewport:
                            xsize _nbn_list_w
                            ysize _nbn_list_h
                            mousewheel True
                            draggable True
                            scrollbars "vertical"
                            vbox:
                                spacing _nbn_row_gap
                                for _cid in _ncl:
                                    $ _cn = NOHU_CLUES.get(_cid) or {}
                                    button:
                                        action SetScreenVariable("_bird_clue_sel", _cid)
                                        xfill True
                                        background Solid("#1c1810")
                                        hover_background Solid("#2a2520")
                                        padding (_nbn_card_px, _nbn_row_py)
                                        text _bird_escape(_cn.get("title", "")):
                                            size nbn_fs(19, 15, 28)
                                            color "#f3e2bc"

                        # 右：线索详情（有图则显示图）
                        if _bird_clue_sel and _bird_clue_sel in _ncl:
                            $ _cn2 = NOHU_CLUES.get(_bird_clue_sel) or {}
                            $ _nbn_img_w = 560 if not _nbn_big else min(int(round(560 + 200 * (_nbn_s - 1.0))), _nbn_right_w - 2 * _nbn_card_px)
                            $ _nbn_img_h = 315 if not _nbn_big else int(round(_nbn_img_w * 315.0 / 560.0))
                            frame:
                                xfill True
                                background Solid("#1c1810")
                                padding (_nbn_card_px, _nbn_card_py)
                                vbox:
                                    spacing max(8, int(round(8 * _nbn_s)))
                                    text _bird_escape(_cn2.get("title", "")):
                                        size nbn_fs(23, 18, 34)
                                        color "#e8e0d0"
                                    if _cn2.get("image"):
                                        add _cn2["image"]:
                                            fit "contain"
                                            xsize _nbn_img_w
                                            ysize _nbn_img_h
                                    text _bird_escape(_cn2.get("text", "")):
                                        size nbn_fs(17, 13, 26)
                                        color "#d4c5a9"

                # 底部
                hbox:
                    xalign 0.5
                    textbutton "合上手账":
                        action Hide("nohu_bird_notebook_screen")
                        text_size nbn_fs(19, 15, 28)
                        text_color "#cfc3a8"

            # ---- 2026-11-13「走过岔路」跨周目回顾（主人 opt=add_key_full）----
            #   ⛔ 零分母：只列已走过的岔路（persistent.nohu_endings_seen），未走过的不出占位、不显总数。
            #   ⛔ 玩家面：只给那句现象（复用 NOHU_ENDING_LINE），不判对错、不解释、不出现「结局／路线」等出戏词（C4）。
            #   🔴 只读回顾：本屏零 persistent 写入（记账在 nohu_record_ending，§15 第 3 条）。
            if _bird_tab == "paths":
                $ _paths_seen = list(getattr(persistent, "nohu_endings_seen", None) or [])
                if not _paths_seen:
                    text "（你还没有走到过任何一处岔口。）":
                        size nbn_fs(18, 14, 27)
                        color "#8a8078"
                else:
                    viewport:
                        xsize _nbn_paths_w
                        ysize _nbn_list_h
                        mousewheel True
                        draggable True
                        scrollbars "vertical"
                        vbox:
                            spacing max(12, int(round(12 * _nbn_s)))
                            for _eid in _paths_seen:
                                $ _pl = nohu_ending_line(_eid)
                                if _pl:
                                    frame:
                                        xfill True
                                        background Solid("#1c1810")
                                        padding (max(14, int(round(14 * _nbn_s))), _nbn_card_py)
                                        text _bird_escape(_pl):
                                            size nbn_fs(18, 14, 27)
                                            color "#d4c5a9"
                # 底部
                hbox:
                    xalign 0.5
                    textbutton "合上手账":
                        action Hide("nohu_bird_notebook_screen")
                        text_size nbn_fs(19, 15, 28)
                        text_color "#cfc3a8"