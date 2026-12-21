# -*- coding: utf-8 -*-
# ============================================================
# 双对抗演出 UI（P1-2 §4.2 舞台视觉 / §4.3 文本规格）
# 2026-09-30 落地
# QA182：固定字号接入 pref_fs（0.75/1.0/1.75 三档）+ 布局随档伸缩；
#        同时修正展示拍与引擎 stage 错位、第 1/4 拍不显示的结构问题。
# ============================================================
# 架构：纯展示层。所有状态判定都走 dual_opposition_engine.rpy 的公开
#   接口（do_beat_current / do_snap / do_get_beat / do_rebuttal_candidates /
#   do_submit_rebuttal / do_advance_after_rebuttal / do_is_completed）。
#   UI 层不读 DUAL_OPPOSITIONS 原始数据、不判断拍数、不判断正解。
#
# 舞台位置（P1-2 §4.2）：
#   · A 陈词（拍 1）      → 舞台左（观众视角）
#   · B 驳斥（拍 2）      → 舞台右（观众视角）
#   · A 再驳（拍 3）      → 舞台左（保留 A 的位）
#   · 侦探终审（拍 4）    → 舞台正中（画外音/终幕）
#
# 时序：每次发言前短暂静默（0.5s）+ 画面聚焦当前发言人
#   → 用 Ren'Py 内建 `at (dissolve(0.5))` 实现（视觉静默 + 焦点切换）。
#
# 交互：
#   · 拍 1 / 2 / 3 / 4 由玩家点「下一拍」推进（也可由剧本用
#     StoreVariable + SetVariable 自动推进，供 P1-5 假高潮插入用）。
#   · 拍 2 播完后 UI 自动进入「玩家反驳」窗口（引擎 do_is_at_rebuttal）；
#     玩家从 2 候选中选 1（含证据 chip）；选错 → 引擎静默拒绝 + 计数；
#     选对 → do_advance_after_rebuttal 解锁拍 3。
#
# 层级（对齐 reasoning_chain_ui.rpy）：
#   · modal True + zorder 250 —— 高于手帐(200)/quick_menu(100)，
#     低于 toast(300)。双对抗是**演出**层，必须盖住整本手帐。
#   · ESC 关闭（不重置演出状态，剧本可用 do_reset 显式复位）。
#
# 数据驱动：色值/字号/布局全部取自 DUAL_OPPOSITION_STYLE
#   （data/dual_opposition_data.rpy），本文件零硬编码色值。
# ============================================================

init python:

    # ---- 演出会话状态（store 级，UI 私有；⛔ 不写引擎 DO_STAGES）----
    store.do_current_pid = None        # 当前 pilot ID
    store.do_beat_current = 0          # 当前正在演的拍编号（0 = 尚未开场）
    store.do_silent = False            # 静默拒绝后的短暂提示
    store.do_closed = True             # UI 面板是否可见
    store.do_curtain = False           # 四拍演完后的落幕屏（⛔ 不是拍数进度）

    def do_clue_title(cid):
        """线索显示名（与 reasoning_chain_ui.rc_clue_title 同义）。"""
        info = CLUES.get(cid) or CLUES_H_NEW.get(cid) or {}
        return info.get("title") or "一条线索"

    def do_open(pid):
        """打开双对抗演出面板。剧本调用入口。

        做两件事：
        1) 引擎侧 do_init(pid)：确保 DO_STAGES 里有该 pilot 的状态；
        2) UI 侧：重置本次会话的展示位置与提示标志。

        ⚠ 引擎状态用 do_init(pid)（不 force）—— 已初始化则幂等保留，
        供剧本分支回滚时用 do_reset(pid) 显式清理。
        """
        do_init(pid)
        store.do_current_pid = pid
        store.do_beat_current = 0
        store.do_silent = False
        store.do_closed = False
        store.do_curtain = False

    def do_close():
        """关闭面板（保留引擎状态，剧本可决定后续走向）。"""
        store.do_closed = True
        store.do_silent = False

    def do_next_beat():
        """推进到下一拍（引擎驱动，UI 只记录展示位置）。

        返回 True 表示有新一拍可显示；False 表示已到终态或反驳窗口。
        """
        pid = store.do_current_pid
        if pid is None:
            return False
        if getattr(store, "do_curtain", False):
            return False
        # 第 4 拍已经显示完：下一次点击进入落幕屏（⛔ 不再找引擎要第 5 拍）
        if do_is_completed(pid) and \
                store.do_beat_current >= DUAL_OPPOSITION_STYLE["beat_total"]:
            store.do_curtain = True
            return True
        # 反驳窗口内：do_play_next 会返回 None（引擎已挡），UI 忽略
        snap = do_play_next(pid)
        if snap is None:
            return False
        store.do_beat_current = snap.get("index", store.do_beat_current)
        return True

    def do_next_beat_ui():
        """按钮封装：⛔ 吞掉 do_next_beat 的布尔返回值。

        🔴 2026-10-11 修（35eb 族）：`Function(do_next_beat)` 的 callable 返回
        True/False ⇒ `behavior.run()` 返回非 None（behavior.py:394 明言
        "Returns the result of the last action to return a value."）⇒
        `Button.event` 把它当交互结果返回（behavior.py:1113-1114）⇒ Ren'Py
        结束当前交互（core.py:2776 `while rv is None:`）。

        本屏由剧本 `show screen dual_opposition_panel` 打开（script/
        d1b_ch3.rpy:749、script/n3_vote.rpy:48），属 Show 语境且其后紧跟 say，
        点「下一拍」＝关屏＋把紧跟的独白推进掉，破坏既定演出节拍。

        现按 35dz 的薄包装先例（extract_keywords_ui / hs_submit_ui /
        diagram_system.rpy:208）改走返回 None 的封装；引擎语义与返回值不变。
        """
        do_next_beat()

    def do_pick_rebuttal(choice_id):
        """玩家提交反驳候选。选对→解锁拍 3；选错→静默拒绝 + 计数。"""
        pid = store.do_current_pid
        if pid is None:
            return
        res = do_submit_rebuttal(pid, choice_id)
        if res.get("accepted"):
            # 选对：立即解锁拍 3（引擎推进 stage），UI 记录展示位置
            snap3 = do_advance_after_rebuttal(pid)
            if snap3 is not None:
                store.do_beat_current = snap3.get("index", 3)
            store.do_silent = False
        elif res.get("no_evidence"):
            # 无足够证据：静默让路，跳过拍 3 直接进拍 4（对方占上风）
            snap4 = do_concede_no_evidence(pid)
            if snap4 is not None:
                store.do_beat_current = snap4.get("index", 4)
            store.do_silent = False
        else:
            # 选错：静默拒绝，不指出错因、不重置进度
            store.do_silent = True

    def do_clear_silent():
        """3 秒后清除静默提示（Ren'Py timer action 回调）。"""
        store.do_silent = False

    def do_display_snap():
        """当前正在显示的拍快照（按 UI 展示编号取，⛔ 不读引擎“下一拍 stage”）。

        引擎 do_snap() 返回的是 stage 指向的“下一待播拍”，而 UI 点完按钮后
        引擎已推进 stage；若直接渲染 do_snap()，会整体错一拍（拍 1 被跳过、
        拍 4 永不显示、角色名与文本错位）。
        """
        pid = store.do_current_pid
        if pid is None or store.do_beat_current <= 0:
            return None
        return do_get_beat(pid, store.do_beat_current)

    def do_current_style_key():
        """按拍编号返回角色样式 key（供 UI 查 DUAL_OPPOSITION_STYLE）。"""
        return {
            1: "role_a",
            2: "role_b",
            3: "role_a",           # A 再驳（仍在 A 位）
            4: "role_detector",
        }.get(store.do_beat_current, "role_a")

    def do_current_panel_key():
        """按拍编号返回面板底色 key。"""
        return {
            1: "role_a_panel",
            2: "role_b_panel",
            3: "role_a_panel",
            4: "role_detector_panel",
        }.get(store.do_beat_current, "role_a_panel")

    def do_current_xalign():
        """按拍编号返回舞台横向锚点（P1-2 §4.2 舞台位置）。"""
        st = DUAL_OPPOSITION_STYLE
        return {
            1: st["beat_xpos_a"],
            2: st["beat_xpos_b"],
            3: st["beat_xpos_a"],
            4: st["beat_xpos_detector"],
        }.get(store.do_beat_current, st["beat_xpos_detector"])

    def do_current_font_size():
        """按拍编号返回正文字号（P1-2 §4.3 文本规格）。"""
        st = DUAL_OPPOSITION_STYLE
        return {
            1: st["size_claim"],
            2: st["size_counter"],
            3: st["size_rebuttal"],
            4: st["size_final"],
        }.get(store.do_beat_current, st["size_counter"])

    def do_current_opponent_role():
        """返回当前拍的角色显示名（从 pilot 数据读，UI 不硬编码人名）。"""
        pid = store.do_current_pid
        if pid is None:
            return ""
        cfg = DUAL_OPPOSITIONS.get(pid, {})
        n = store.do_beat_current
        if n == 1 or n == 3:
            return cfg.get("antagonist", "")
        if n == 2:
            return cfg.get("protagonist", "")
        if n == 4:
            return cfg.get("detector", "")
        return ""

    def do_ui_tokens():
        """按当前字号档生成整套布局/字号 token（0.75/1.0 维持原尺寸）。"""
        st = DUAL_OPPOSITION_STYLE
        sc = pref_ui_scale()
        t = max(0.0, min(1.0, (sc - 1.0) / 0.75))
        U = {
            "style": st,
            "sc": sc,
            "t": t,
            "w_stage": int(round(1160 + 680 * t)),
            "outer_px": int(round(40 + 16 * t)),
            "outer_py": int(round(30 + 18 * t)),
            "pad_gap": int(round(16 + 10 * t)),
            "btn_x": int(round(60 + 28 * t)),
            "btn_y": int(round(44 + 24 * t)),
            "fs_title": pref_fs(30, 22, 53),
            "fs_close": pref_fs(26, 20, 46),
            "fs_role": pref_fs(17, 13, 30),
            "fs_meta": pref_fs(15, 11, 26),
            "fs_rebuttal": pref_fs(19, 14, 33),
            "fs_evidence": pref_fs(16, 12, 28),
            "fs_hint": pref_fs(17, 13, 30),
            "fs_open": pref_fs(20, 15, 35),
            "fs_curtain": pref_fs(22, 17, 39),
            "fs_open_btn": pref_fs(22, 17, 39),
            "fs_curtain_btn": pref_fs(20, 15, 35),
            "fs_prev_label": pref_fs(13, 10, 23),
            "fs_prev": pref_fs(14, 11, 25),
            "fs_bottom": pref_fs(17, 13, 30),
            "fs_next": pref_fs(20, 15, 35),
            "fs_silent": pref_fs(16, 12, 28),
            "stage_px": int(round(30 + 16 * t)),
            "stage_py": int(round(26 + 14 * t)),
            "stage_ymin": int(round(380 + 100 * t)),
            "card_px": int(round(24 + 18 * t)),
            "card_py": int(round(20 + 16 * t)),
            "card_gap": int(round(10 + 8 * t)),
            "prev_px": int(round(14 + 12 * t)),
            "prev_py": int(round(10 + 10 * t)),
            "reb_px": int(round(20 + 16 * t)),
            "reb_py": int(round(16 + 12 * t)),
            "reb_gap": int(round(10 + 8 * t)),
            "op_gap": int(round(14 + 8 * t)),
            "op_px": int(round(16 + 10 * t)),
            "op_py": int(round(12 + 8 * t)),
            "wide_gap": int(round(18 + 8 * t)),
        }
        U["inner_w"] = U["w_stage"] - 2 * U["outer_px"]
        U["title_h"] = int(round(max(U["btn_y"], U["fs_title"] * 1.4)))
        U["stage_in_w"] = U["inner_w"] - 2 * U["stage_px"]
        U["reb_in_w"] = U["inner_w"] - 2 * U["reb_px"]
        return U

# ============================================================
# 双对抗演出面板
# ============================================================

transform do_beat_fade:
    alpha 0.0
    linear 0.5 alpha 1.0


screen do_stage_body(_U, _w_in, _wide):
    """当前拍 + 上一拍回看（作为舞台内框的唯一 vbox 子项，⛔ 不重叠）。"""
    $ _style = _U["style"]
    $ _pid = store.do_current_pid
    $ _cur = store.do_beat_current
    $ _snap = do_display_snap()
    $ _col = _style.get(do_current_style_key(), _style["text_main"])
    $ _pcol = _style.get(do_current_panel_key(), _style["panel_bg"])
    $ _xal = 0.5 if _wide else do_current_xalign()
    $ _fs_base = do_current_font_size()
    $ _fs_body = pref_fs(
        _fs_base,
        int(round(_fs_base * 0.75)),
        int(round(_fs_base * 1.75)))
    $ _role = do_current_opponent_role()
    $ _card_w = _w_in if _wide else min(_w_in, int(round(820 * _U["sc"])))
    $ _card_in_w = _card_w - 2 * _U["card_px"]
    $ _prev_w = min(_w_in, int(round(620 * _U["sc"])))
    $ _prev_in_w = _prev_w - 2 * _U["prev_px"]

    vbox:
        xsize _w_in
        yalign 0.5
        spacing _U["card_gap"]

        frame:
            xalign _xal
            xsize _card_w
            background Solid(_pcol)
            padding (_U["card_px"], _U["card_py"])
            at do_beat_fade
            if _snap is not None:
                vbox:
                    xsize _card_in_w
                    spacing int(round(10 + 8 * _U["t"]))
                    hbox:
                        spacing int(round(12 + 10 * _U["t"]))
                        text _role:
                            size _U["fs_role"]
                            color _col
                        text "· 第 {} 拍".format(_snap.get("index", _cur)):
                            size _U["fs_meta"]
                            color _style["text_faint"]
                    text _snap.get("text", ""):
                        size _fs_body
                        color _style["text_main"]
                        line_leading int(round(12 * _U["sc"]))
                        xmaximum _card_in_w
                    if _snap.get("evidence_ref"):
                        hbox:
                            spacing int(round(8 + 6 * _U["t"]))
                            for _cid in _snap["evidence_ref"]:
                                frame:
                                    background Solid(_style["chip_bg"])
                                    padding (
                                        int(round(8 + 8 * _U["t"])),
                                        int(round(3 + 4 * _U["t"])))
                                    text do_clue_title(_cid):
                                        size _U["fs_evidence"]
                                        color _style["chip_text"]

        # 宽档反驳态把右栏留给举证窗口，前文不占高度（其余态照常回看）
        if _cur > 1 and _snap is not None and not _wide:
            $ _prev = do_get_beat(_pid, _cur - 1)
            if _prev is not None:
                frame:
                    xalign 0.5
                    xsize _prev_w
                    background Solid(_style["panel_bg"])
                    padding (_U["prev_px"], _U["prev_py"])
                    vbox:
                        xsize _prev_in_w
                        spacing int(round(4 + 4 * _U["t"]))
                        text "（前文）":
                            size _U["fs_prev_label"]
                            color _style["text_faint"]
                        text _prev.get("text", ""):
                            size _U["fs_prev"]
                            color _style["text_faint"]
                            line_leading int(round(20 * _U["sc"]))
                            xmaximum _prev_in_w


screen do_rebut_option(_U, _opt, _ocol_w, _opt_in_w):
    """单个反驳候选按钮（宽度显式约束，保证长文本换行不横向溢出）。"""
    $ _style = _U["style"]
    $ _is_no_evid = (_opt.get("kind") == "no_evidence")
    button:
        xsize _ocol_w
        background Solid(
            _style["chip_muted"] if _is_no_evid else _style["chip_bg"])
        hover_background Solid(
            _style["chip_muted"] if _is_no_evid else _style["chip_hover"])
        padding (_U["op_px"], _U["op_py"])
        action Function(do_pick_rebuttal, _opt["id"])
        vbox:
            xsize _opt_in_w
            spacing int(round(6 + 6 * _U["t"]))
            text _opt.get("text", ""):
                size _U["fs_rebuttal"]
                color _style["text_muted" if _is_no_evid else "text_main"]
                text_align 0.0
                xmaximum _opt_in_w
            if not _is_no_evid:
                $ _eid = _opt.get("evidence", "")
                text "证据：{}".format(do_clue_title(_eid)):
                    size _U["fs_evidence"]
                    color _style["chip_done_text"]
                    xmaximum _opt_in_w


screen do_rebut_body(_U, _w_in, _wide):
    """玩家反驳窗口内容；宽档改为纵向候选列，避免大字档超高。"""
    $ _style = _U["style"]
    $ _pid = store.do_current_pid
    $ _opts = do_rebuttal_candidates(_pid)
    $ _on = max(1, len(_opts))
    $ _op_gap = _U["op_gap"]
    $ _ocol_w = _w_in if _wide else int((_w_in - _op_gap * (_on - 1)) // _on)
    $ _opt_in_w = _ocol_w - 2 * _U["op_px"]

    vbox:
        xsize _w_in
        spacing _U["reb_gap"]
        # ---- 举证规则（M-5 先行半步 · 2026-10-03）----
        # 演出层 UI 文案，⛔ 非剧情台词。源自《那种可能性早已料及》P86/P92：
        # 否定方必须基于确实存在的事实或证言——玩家在此即"否定方"。
        # ⛔ 只陈述规则，不指路、不评价（§0.5）。
        text "举证规则 · 反驳必须基于你已掌握的事实——凭空的怀疑，不算数。":
            size _U["fs_evidence"]
            color _style["text_faint"]
            xmaximum _w_in
        text _style["rebuttal_prompt"]:
            size _U["fs_hint"]
            color _style["accent_gold"]
        if store.do_silent:
            text _style["rebuttal_silent"]:
                size _U["fs_silent"]
                color _style["text_faint"]
            timer 3.0 action Function(do_clear_silent)
        if _wide:
            vbox:
                xsize _w_in
                spacing _op_gap
                for _opt in _opts:
                    use do_rebut_option(_U, _opt, _ocol_w, _opt_in_w)
        else:
            hbox:
                xsize _w_in
                spacing _op_gap
                for _opt in _opts:
                    use do_rebut_option(_U, _opt, _ocol_w, _opt_in_w)


screen dual_opposition_panel():
    """双对抗剧场演出：4 拍 + 玩家反驳窗口（挂 P0-2 推理剧场之前）。"""

    tag dual_opposition_panel
    modal True
    zorder 250

    $ _pid = store.do_current_pid
    $ _st = DUAL_OPPOSITIONS.get(_pid, {})
    $ _style = DUAL_OPPOSITIONS_STYLE_REF()
    $ _cur = store.do_beat_current
    $ _cfg_pid = _pid
    $ _U = do_ui_tokens()
    $ _sc = _U["sc"]
    $ _curtain = bool(getattr(store, "do_curtain", False))
    $ _is_rebut = (_cur >= 2 and do_is_at_rebuttal(_pid))
    $ _wide = (_is_rebut and _sc > 1.0001)
    $ _wide_gap = _U["wide_gap"]
    $ _wide_left_w = int(round((_U["inner_w"] - _wide_gap) * 0.54))
    $ _wide_right_w = _U["inner_w"] - _wide_gap - _wide_left_w
    $ _stage_w_now = _wide_left_w if _wide else _U["inner_w"]
    $ _stage_in_now = _stage_w_now - 2 * _U["stage_px"]
    $ _reb_w_now = _wide_right_w if _wide else _U["inner_w"]
    $ _reb_in_now = _reb_w_now - 2 * _U["reb_px"]

    if not store.do_closed and _pid is not None and do_has(_pid):
        # 🔴 2026-10-12 修（判据 35fw）：原为两条同键 key "K_ESCAPE" ⇒ 合成一条按序动作
        key "K_ESCAPE" action [Hide("dual_opposition_panel"), Function(do_close)]

        # ---- 舞台背板（暗调剧场氛围）----
        add Solid(_style["stage_bg"])

        # ---- 舞台外框 ----
        frame:
            xalign 0.5
            yalign 0.5
            xsize _U["w_stage"]
            yminimum int(round(700 + 280 * _U["t"]))
            background Solid(_style["frame_bg"])
            padding (_U["outer_px"], _U["outer_py"])

            vbox:
                xsize _U["inner_w"]
                spacing _U["pad_gap"]

                # ---- 顶部标题栏（fixed 保证关闭钮贴右，不随字号挤动）----
                fixed:
                    xsize _U["inner_w"]
                    ysize _U["title_h"]
                    text "双对抗剧场":
                        xalign 0.0
                        yalign 0.5
                        size _U["fs_title"]
                        color _style["text_main"]
                    button:
                        xalign 1.0
                        yalign 0.5
                        xsize _U["btn_x"]
                        ysize _U["btn_y"]
                        background Solid(_style["chip_bg"])
                        hover_background Solid(_style["chip_hover"])
                        action [Hide("dual_opposition_panel"), Function(do_close)]
                        text "×":
                            xalign 0.5
                            yalign 0.5
                            size _U["fs_close"]
                            color _style["text_main"]

                if _wide:
                    # ---- 宽档反驳态：左舞台 / 右举证并排（不裁字、不超高）----
                    hbox:
                        xsize _U["inner_w"]
                        spacing _wide_gap
                        frame:
                            xsize _stage_w_now
                            background Solid(_style["stage_vignette"])
                            padding (_U["stage_px"], _U["stage_py"])
                            use do_stage_body(_U, _stage_in_now, True)
                        frame:
                            xsize _reb_w_now
                            background Solid(_style["panel_bg"])
                            padding (_U["reb_px"], _U["reb_py"])
                            use do_rebut_body(_U, _reb_in_now, True)
                else:
                    # ---- 舞台演出区（占中央）----
                    frame:
                        xsize _U["inner_w"]
                        yminimum _U["stage_ymin"]
                        background Solid(_style["stage_vignette"])
                        padding (_U["stage_px"], _U["stage_py"])

                        if _cur == 0:
                            # ---- 开场：暗场，仅一行提示 ----
                            vbox:
                                yalign 0.5
                                xalign 0.5
                                spacing int(round(14 + 10 * _U["t"]))
                                text "（舞台漆黑。只听见脚步声。）":
                                    size _U["fs_open"]
                                    color _style["text_faint"]
                                button:
                                    xalign 0.5
                                    xsize int(round(320 + 190 * _U["t"]))
                                    ysize int(round(54 + 38 * _U["t"]))
                                    background Solid(_style["chip_bg"])
                                    hover_background Solid(_style["chip_hover"])
                                    action Function(do_next_beat_ui)
                                    text "（拉开帷幕）":
                                        xalign 0.5
                                        yalign 0.5
                                        size _U["fs_open_btn"]
                                        color _style["text_main"]

                        elif _curtain and do_is_completed(_pid) and _cur >= _style["beat_total"]:
                            # ---- 落幕 ----
                            vbox:
                                yalign 0.5
                                xalign 0.5
                                spacing int(round(12 + 10 * _U["t"]))
                                text "（灯光熄灭。）":
                                    size _U["fs_curtain"]
                                    color _style["text_dim"]
                                button:
                                    xalign 0.5
                                    ysize int(round(48 + 34 * _U["t"]))
                                    padding (
                                        int(round(14 + 10 * _U["t"])),
                                        int(round(8 + 6 * _U["t"])))
                                    background Solid(_style["chip_bg"])
                                    hover_background Solid(_style["chip_hover"])
                                    action [Hide("dual_opposition_panel"), Function(do_close)]
                                    text "（散场）":
                                        xalign 0.5
                                        yalign 0.5
                                        size _U["fs_curtain_btn"]
                                        color _style["text_main"]

                        else:
                            use do_stage_body(_U, _stage_in_now, False)

                    # ---- 玩家反驳窗口（拍 2 后自动出现）----
                    if _is_rebut:
                        frame:
                            xsize _U["inner_w"]
                            background Solid(_style["panel_bg"])
                            padding (_U["reb_px"], _U["reb_py"])
                            use do_rebut_body(_U, _reb_in_now, False)

                # ---- 底栏：下一拍 / 落幕 / 状态提示 ----
                if _cur > 0 and not _curtain:
                    if do_is_at_rebuttal(_pid):
                        text "（此刻轮到你开口。）":
                            xalign 0.5
                            size _U["fs_bottom"]
                            color _style["text_dim"]
                    else:
                        $ _is_last_shown = (do_is_completed(_pid)
                            and _cur >= _style["beat_total"])
                        $ _next_label = "（落幕）" if _is_last_shown else "（继续下一拍）"
                        button:
                            xalign 0.5
                            xsize int(round(260 + 160 * _U["t"]))
                            ysize int(round(48 + 36 * _U["t"]))
                            background Solid(_style["chip_bg"])
                            hover_background Solid(_style["chip_hover"])
                            action Function(do_next_beat_ui)
                            text _next_label:
                                xalign 0.5
                                yalign 0.5
                                size _U["fs_next"]
                                color _style["text_main"]


    # ============================================================
    # 样式数据引用（避免每次渲染 dict.get 的重复开销；数据驱动别名）
    # ============================================================

init python:
    def DUAL_OPPOSITIONS_STYLE_REF():
        """UI 内取 DUAL_OPPOSITION_STYLE 的便捷别名（保持调用点简短）。"""
        return DUAL_OPPOSITION_STYLE