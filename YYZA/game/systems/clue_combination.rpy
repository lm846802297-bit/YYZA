# ============================================================================
# systems/clue_combination.rpy —— 线索组合台
# ----------------------------------------------------------------------------
# 灵感：福尔摩斯罪与罚 / Gorogoa
# 玩家把两个线索拖到一起，组合出新的推理结论
# ============================================================================
init offset = -3


# ============================================================================
# 数据：线索组合配方
# ============================================================================
# CLUE_COMBINATIONS is shared with the notebook. The toolbox lists owned clues only.
# ============================================================================


# ============================================================================
# 状态：组合台界面
# ============================================================================
default combo_selected_a = None
default combo_selected_b = None
default combo_result_title = ""


# ============================================================================
# Screen：线索组合台
# ============================================================================
screen clue_combination_screen():
    modal True
    zorder 100

    key "K_ESCAPE" action [Function(clear_combo_selection), Hide("clue_combination_screen")]
    add Solid("#1a1a1a")

    # QA159：字号随设置档位缩放；1.0 档几何与基线一致，1.75 档放宽卡片/列表与间距。
    $ _cc_sc = pref_ui_scale()
    $ _cc_fs_title = pref_fs(28, 22, 46)
    $ _cc_fs_sub = pref_fs(16, 13, 26)
    $ _cc_fs_sel = pref_fs(18, 14, 30)
    $ _cc_fs_ph = pref_fs(16, 13, 26)
    $ _cc_fs_plus = pref_fs(32, 24, 50)
    $ _cc_fs_head = pref_fs(18, 14, 30)
    $ _cc_fs_item = pref_fs(16, 13, 26)
    $ _cc_fs_btn = pref_fs(18, 14, 30)
    $ _cc_fs_btn2 = pref_fs(16, 13, 26)
    $ _cc_title_y = 0.05 if _cc_sc <= 1.0 else 0.03
    $ _cc_line_y = 0.09 if _cc_sc <= 1.0 else 0.095
    $ _cc_sub_y = 0.12 if _cc_sc <= 1.0 else 0.13
    $ _cc_sel_y = 0.18 if _cc_sc <= 1.0 else 0.19
    $ _cc_box_w = 200 if _cc_sc <= 1.0 else 300
    $ _cc_box_h = 80 if _cc_sc <= 1.0 else 112
    $ _cc_sel_gap = 60 if _cc_sc <= 1.0 else 44
    $ _cc_res_w = 180 if _cc_sc <= 1.0 else 270
    $ _cc_list_y = 0.50 if _cc_sc <= 1.0 else 0.655
    $ _cc_list_w = 800 if _cc_sc <= 1.0 else 1220
    $ _cc_list_h = 420 if _cc_sc <= 1.0 else 590
    $ _cc_vp_w = 740 if _cc_sc <= 1.0 else 1140
    $ _cc_vp_h = 315 if _cc_sc <= 1.0 else 430
    $ _cc_btn_gap = 40 if _cc_sc <= 1.0 else 56

    # 标题
    text "🧪 线索组合台":
        xalign 0.5
        yalign _cc_title_y
        size _cc_fs_title
        color "#cdbfa0"
        bold True

    # 装饰线
    add "#b8924a" xalign 0.5 yalign _cc_line_y xsize 300 ysize 1

    # 说明
    text "选择两个线索，看看它们能组合出什么":
        xalign 0.5
        yalign _cc_sub_y
        size _cc_fs_sub
        color "#888"

    # 已选线索区
    hbox:
        xalign 0.5
        yalign _cc_sel_y
        spacing _cc_sel_gap

        # 线索A
        frame:
            xsize _cc_box_w
            ysize _cc_box_h
            background "#2a2520"

            if combo_selected_a:
                text combo_clue_title(combo_selected_a):
                    xalign 0.5
                    yalign 0.5
                    size _cc_fs_sel
                    color "#f3e2bc"
            else:
                text "线索 A":
                    xalign 0.5
                    yalign 0.5
                    size _cc_fs_ph
                    color "#666"

        text "+" size _cc_fs_plus color "#8b7355"

        # 线索B
        frame:
            xsize _cc_box_w
            ysize _cc_box_h
            background "#2a2520"

            if combo_selected_b:
                text combo_clue_title(combo_selected_b):
                    xalign 0.5
                    yalign 0.5
                    size _cc_fs_sel
                    color "#f3e2bc"
            else:
                text "线索 B":
                    xalign 0.5
                    yalign 0.5
                    size _cc_fs_ph
                    color "#666"

        text "=" size _cc_fs_plus color "#8b7355"

        # 结果区
        frame:
            xsize _cc_box_w
            ysize _cc_box_h
            background "#3a3530"

            if combo_result_title:
                text combo_result_title:
                    xalign 0.5
                    yalign 0.5
                    xmaximum _cc_res_w
                    text_align 0.5
                    size _cc_fs_ph
                    color "#cdbfa0"
            else:
                text "？？？":
                    xalign 0.5
                    yalign 0.5
                    size _cc_fs_ph
                    color "#888"

    # 线索列表（玩家已收集的）
    frame:
        xalign 0.5
        yalign _cc_list_y
        xsize _cc_list_w
        ysize _cc_list_h
        background "#2a2520"
        padding (20, 20, 20, 20)

        has vbox
        text "📚 已收集的线索（点击选择）":
            xalign 0.5
            size _cc_fs_head
            color "#8b7355"
            bold True

        null height 15

        $ _owned_h = [c for c in clues_by_cat("H") if has(c)]
        if not _owned_h:
            text "（暂无可用于组合的线索）" size _cc_fs_item color "#aaa" id "combo_empty"
        else:
            viewport:
                xsize _cc_vp_w
                ysize _cc_vp_h
                mousewheel True
                draggable True
                scrollbars "vertical"
                vbox:
                    spacing 4
                    for _cid index _cid in _owned_h:
                        $ _picked = _cid in (combo_selected_a, combo_selected_b)
                        textbutton combo_clue_title(_cid):
                            xfill True
                            text_size _cc_fs_item
                            text_color "#f3e2bc"
                            background Solid("#655136" if _picked else "#3a3530")
                            hover_background Solid("#786347")
                            action Function(select_clue_for_combo, _cid)

    # 底部按钮
    hbox:
        xalign 0.5
        yalign 0.92
        spacing _cc_btn_gap

        textbutton "组合":
            action Function(try_combine_clues)
            text_color "#cdbfa0"
            text_size _cc_fs_btn

        button:
            id "cc_clear_btn"
            action Function(clear_combo_selection)
            sensitive bool(combo_selected_a or combo_selected_b or combo_result_title)
            text "清空":
                size _cc_fs_btn2
                color ("#888" if (combo_selected_a or combo_selected_b or combo_result_title) else "#4a4438")

        textbutton "离开":
            action [Function(clear_combo_selection), Hide("clue_combination_screen")]
            text_color "#888"
            text_size _cc_fs_btn2


# ============================================================================
# 函数：选择线索
# ============================================================================
init python:
    def combo_clue_title(cid):
        info = CLUES.get(cid, CLUES_H_NEW.get(cid, {}))
        return store.clue_meta.get(cid, {}).get("title") or info.get("title") or "一条线索"

    def select_clue_for_combo(clue_id):
        global combo_selected_a, combo_selected_b, combo_result_title

        if clue_id not in clues_by_cat("H") or not has(clue_id):
            return
        combo_result_title = ""
        if combo_selected_a == clue_id:
            combo_selected_a, combo_selected_b = combo_selected_b, None
        elif combo_selected_b == clue_id:
            combo_selected_b = None
        elif combo_selected_a is None:
            combo_selected_a = clue_id
        elif combo_selected_b is None:
            combo_selected_b = clue_id
        else:
            combo_selected_a, combo_selected_b = combo_selected_b, clue_id

    def clear_combo_selection():
        global combo_selected_a, combo_selected_b, combo_result_title
        combo_selected_a = None
        combo_selected_b = None
        combo_result_title = ""

    def try_combine_clues():
        global combo_result_title
        a, b = combo_selected_a, combo_selected_b
        if not a or not b or a == b or not has(a) or not has(b):
            renpy.notify("请先选择两条不同的已收集线索")
            return
        for result, combo in CLUE_COMBINATIONS.items():
            required = combo.get("required", ())
            if len(required) != 2 or {a, b} != set(required):
                continue
            if has(result) or result in getattr(store, "pending_r_keys", ()):
                clear_combo_selection()
                combo_result_title = combo["title"]
                return
            if not can_obtain_r_key(result):
                return
            success, _, _, _ = attempt_combination(a, b)
            if success:
                clear_combo_selection()
                if has(result):
                    combo_result_title = combo["title"]
                    renpy.notify(combo["title"])
            return
        renpy.notify("这两条线索似乎没有直接关联。")
