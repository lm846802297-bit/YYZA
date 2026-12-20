# -*- coding: utf-8 -*-
# ============================================================================
# screens/pre_judgment.rpy —— 剧场前预断（F.4 两侧玩家交互 · 缺口②）
# ----------------------------------------------------------------------------
# 时机：每场推理剧场（theater_l1..l5）**开始前**。
# 玩家做什么：从词块里挑出自己"此刻怎么看"（可挑 0 块＝我还看不出来，合法，不催）。
# 记录：pb_record_prejudgment()，进 pre_judgments；E6 收据会引用。
# 不做什么：不判对错、不计数、不在此暴露侦探将说什么；剧场本体仍无交互。
#
# 接线（theater 是定稿演出文件，只加一行）：
#   在 label theater_l1: 开头加一行
#       call prelude_prejudge("L1", "U-1", 1)
#   L2→("L2","U-1/U-2",2)  L3→("L3","U-3/U-4",3)  L4→("L4","U-5/U-6",4)  L5→("L5","U-7",5)
# ============================================================================

# 词块池：按层给（人物 / 手法 / 动机 / 密室判断各若干；都是"玩家可能猜的方向"，不是答案）
# 2026-10-02 按七单元口径校订：词块不得越层剧透——
#   L1=U-1(伊都+有马) / L2=U-1·U-2 密室 / L3=U-3(静马·西班牙披肩)+U-4(多侍摩·头颅) /
#   L4=U-5(双胞胎·暹罗连体人)+U-6(日纱=椎月) / L5=U-7+读者之位(叙述者)。
define PREJUDGE_BLOCKS = {
    1: ["馆内人", "外来者", "复仇", "遗产", "密室成立", "故布疑阵"],
    2: ["心理密室", "钥匙诡计", "从窗逃走", "麦卡托", "木更津"],
    3: ["雾绘", "西班牙披肩", "头颅被移动", "照着小说杀人", "密室成立"],
    4: ["日纱=椎月", "身份替换", "双胞胎", "绢代", "香月在隐瞒"],
    5: ["叙述者", "香月就是凶手", "没有凶手", "我被骗了"],
}

screen pre_judgment(theater_id, unit, layer):
    modal True
    zorder 250
    key "K_ESCAPE" action Return(("skip", []))
    # 遮罩（深于剧场，浅于 toast=300）
    add Solid("#0b0e14f2", xysize=(config.screen_width, config.screen_height))

    default picked = set()

    # QA160：字号随设置档位缩放；1.0 档几何与基线一致，1.75 档放大面板与间距。
    $ _pj_sc = pref_ui_scale()
    $ _pj_fs_title = pref_fs(20, 16, 34)
    $ _pj_fs_sub = pref_fs(13, 12, 22)
    $ _pj_fs_chunk = pref_fs(15, 13, 27)
    $ _pj_fs_btn = pref_fs(14, 12, 24)
    $ _pj_fs_btn2 = pref_fs(13, 12, 22)
    $ _pj_frame_w = 760 if _pj_sc <= 1.0 else 1120
    $ _pj_pad = (32, 24, 32, 24) if _pj_sc <= 1.0 else (44, 34, 44, 34)
    $ _pj_gap = 14 if _pj_sc <= 1.0 else 20
    $ _pj_chunk_gap = 10 if _pj_sc <= 1.0 else 14
    $ _pj_chunk_pad = (14, 6, 14, 6) if _pj_sc <= 1.0 else (24, 10, 24, 10)
    $ _pj_btns_gap = 18 if _pj_sc <= 1.0 else 26
    $ _pj_btn_pad = (18, 8, 18, 8) if _pj_sc <= 1.0 else (26, 12, 26, 12)

    frame:
        xalign 0.5
        yalign 0.5
        xsize _pj_frame_w
        background "#1a1a1add"
        padding _pj_pad

        vbox:
            spacing _pj_gap
            xalign 0.5

            text "—— 灯还没亮，你先想想 ——":
                size _pj_fs_title
                color "#f3e2bc"
                bold True
                xalign 0.5

            text "在他开口之前，你此刻怎么看这件事？（可一个都不选）":
                size _pj_fs_sub
                color "#8b7355"
                xalign 0.5

            # 词块按钮（toggle 选中）
            vbox:
                spacing _pj_chunk_gap
                xalign 0.5

                for chunk in PREJUDGE_BLOCKS.get(layer, []):
                    button:
                        # 🔴 2026-10-11 Bug#61 修复：原写 `ToggleScreenVariable("picked", chunk)`，
                        #   但 `picked` 是 **set**（L34 default）——见 SDK `00action_data.rpy`
                        #   `class Toggle(Manager)` 的 `value_to_set()`：传入 true_value 后，
                        #   第二次点击会返回 false_value＝None ⇒ 把 picked 覆成 None，
                        #   下一帧渲染 `chunk in picked` 直接 TypeError **崩整个预断屏**。
                        #   （首次点击还会把 set 换成字符串，L80 `list(picked)` 会把词拆成字符污染 E6 记录。）
                        # 正解＝SDK 为「集合成员 toggle」专设的 `ToggleSetMembership`（就地 add/remove
                        #   ＋自带 restart_interaction，L441-450），选中态仍由下方 `in picked` 驱动。
                        action ToggleSetMembership(picked, chunk)
                        background ("#3a3530" if chunk in picked else "#2a2520")
                        hover_background "#4a443c"
                        padding _pj_chunk_pad
                        xalign 0.5
                        text "[chunk]":
                            size _pj_fs_chunk
                            color ("#cdbfa0" if chunk in picked else "#8b7355")

            # 两个出路
            hbox:
                spacing _pj_btns_gap
                xalign 0.5

                button:
                    action Return(("done", list(picked)))
                    background "#8b7355"
                    hover_background "#a08565"
                    padding _pj_btn_pad
                    text "就这么想":
                        size _pj_fs_btn
                        color "#1a1a1a"
                        bold True

                button:
                    action Return(("skip", []))
                    background "#2a2520"
                    hover_background "#3a3530"
                    padding _pj_btn_pad
                    text "我还看不出来":
                        size _pj_fs_btn2
                        color "#888"


# 可复用 label：剧场前调它一次（call，不是 jump）
label prelude_prejudge(theater_id, unit, layer):
    call screen pre_judgment(theater_id, unit, layer)
    if _return and _return[0] == "done":
        $ pb_record_prejudgment(theater_id, unit, layer, _return[1], skipped=False)
    else:
        $ pb_record_prejudgment(theater_id, unit, layer, [], skipped=True)
    return
