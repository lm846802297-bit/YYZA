# -*- coding: utf-8 -*-
# reasoning_chain_ui.rpy
# 手帐推理链 UI（2026-09-21 重写：选择式，无拖拽）
# ============================================================
# ⚠ Playtest 修复：原版依赖 Ren'Py 拖拽（drag 事件在 8.5.3 的
#   button 嵌套中不可靠，且引用虚构 reasoning_chain_states）。
#   重写为「点击线索 → 依序填入槽位 → 提交验证」的选择式交互，
#   交互全部走 store 级状态 + 引擎真实接口（reasoning_system.rpy）。
# ============================================================

init python:
    # ---- 推理链面板状态（store 级，切链/关闭时勿残留）----
    store.rc_viewing = None        # 当前查看的链 ID
    store.rc_sel = []              # 已选线索（按点击顺序）
    store.rc_result = None         # 上次提交结果 dict

    def rc_open(cid):
        """打开推理链面板：记录当前链，清空选择与结果。"""
        store.rc_viewing = cid
        store.rc_sel = []
        store.rc_result = None

    def rc_toggle(cid):
        """点选/取消一条候选线索（依点击顺序入列）。"""
        sel = list(store.rc_sel)
        if cid in sel:
            sel.remove(cid)
        else:
            _req = REASONING_CHAINS.get(store.rc_viewing, {}).get("required_clues", [])
            if len(sel) < len(_req):
                sel.append(cid)
        store.rc_sel = sel
        # QA261：改选/取消线索后清掉上次判定反馈，避免旧提示配着新选择残留。
        store.rc_result = None

    def rc_clear():
        store.rc_sel = []
        store.rc_result = None

    def rc_submit():
        """提交当前选择，执行推理验证。"""
        if not store.rc_viewing:
            return
        store.rc_result = rc_try_complete(store.rc_viewing, list(store.rc_sel))

    def rc_close_panel():
        """关闭推理链面板：清掉仅由屏内 timer 复位的引导 toast，避免提前关屏后重播。"""
        store.ll_toast_pending = False
        return None

    def rc_clue_title(cid):
        """线索显示名（注册表优先；⛔ 缺省不回退 cid，避免内部编号上屏）。"""
        info = CLUES.get(cid) or CLUES_H_NEW.get(cid) or {}
        return info.get("title") or "一条线索"

    def rc_player_chain_proof_text(s, symbols=None):
        r"""推理链「证明」页文本清洗：保留形式符号与步号（S1/A1/P1/H2…）。

        `hs_player_text` 会剥掉 [A-Z]{1,2}\d+，把推导行变成「T (, , Modus Ponens)」；
        这里改走 solution_proof_player_text，并先保护 proof.symbols 中本身是形式符号的键
        （RC_L4_004 的 H2/H3、RC_L4_005 的 P1~P3）。⛔ 不改数据。
        """
        import re
        _s = str(s or "")
        _holds = []
        _keys = sorted(
            {str(_k) for _k in (symbols or {}) if _k and re.search(r"[A-Za-z]\d", str(_k))},
            key=len, reverse=True)
        for _i, _k in enumerate(_keys):
            _rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(_k) + r"(?![A-Za-z0-9])")
            if _rx.search(_s):
                _ph = "\ue000%d\ue001" % _i
                _s = _rx.sub(_ph, _s)
                _holds.append((_ph, _k))
        _s = solution_proof_player_text(_s)
        for _ph, _k in _holds:
            _s = _s.replace(_ph, _k)
        _s = re.sub(r"\s*≤\s*", "不超过", _s)
        _s = re.sub(r"\s*≥\s*", "不少于", _s)
        return _s

    def rc_ui_scale():
        try:
            return max(0.75, min(1.75, float(preferences.text_size_scale or 1.0)))
        except Exception:
            return 1.0

    def rc_fs(base, minimum=12, maximum=None):
        _v = int(round(base * rc_ui_scale()))
        if maximum is not None:
            _v = min(_v, maximum)
        return max(minimum, _v)

    def rc_grow(v, start=1.0, span=0.75):
        try:
            return max(0.0, min(1.0, (float(v) - start) / span))
        except Exception:
            return 0.0

    def rc_wrap_lines(text, fs, width):
        _w = max(1, int(width))
        _total = 0
        for _seg in str(text or "").split("\n"):
            _n = max(1, (len(_seg) * int(fs) + _w - 1) // _w)
            _total += _n
        return max(1, _total)


# ============================================================
# 推理链面板（从手帐页签点入）
# ============================================================

screen reasoning_chain_panel(_script_call=False):
    """推理链详情：候选线索点选 + 结果反馈。"""

    tag reasoning_panel
    modal True
    # 🔴 2026-09-22 迁挂新账时的必改项：notebook_3d_screen 是 zorder 200，
    #   且自带全屏背板（notebook_3d.rpy:650-651 `add Solid(jbg_color)`）。
    #   本面板原为「对话中弹窗」无 zorder（默认 0），从手帐点入即被整本盖住。
    #   取 250＝高于手帐(200)/quick_menu(100)，低于 toast 层(300)——
    #   与 memory_recon_panel（memory_reconstruction_ui.rpy）同一取值。
    zorder 250

    default _mode = getattr(persistent, "reasoning_mode", "L1")  # 证明视图档位：L1 结论 / L2 推导 / L3 证明
    # 🔴 2026-10-03 优化：推理链面板缓存
    # 缓存键依赖：当前查看的链 ID
    # ⚠️ 2026-10-08 修复：移除 hs_results，避免缓存键异常导致面板空白
    default _rc_cfg_cache = None
    default _rc_cfg_cache_key = 0

    # 剧情入口是 call screen，退出须结束其交互；手帐入口只关自己的浮层。
    $ _rc_close = [Function(rc_close_panel), Return(None)] if _script_call else [Function(rc_close_panel), Hide("reasoning_chain_panel")]
    key "K_ESCAPE" action _rc_close

    # 🔴 2026-10-03 优化：配置缓存机制
    # 缓存键仅依赖：当前查看的链 ID
    $ _rc_cache_key = store.rc_viewing
    if _rc_cfg_cache is not None and _rc_cfg_cache_key == _rc_cache_key:
        $ _cfg = _rc_cfg_cache
        $ _req = list(_cfg.get("required_clues", []))
        $ _sel = list(store.rc_sel)
        $ _res = store.rc_result
        $ _dif = {1: "◆", 2: "◆◆", 3: "◆◆◆"}.get(_cfg.get("difficulty", 1), "◆")
    else:
        $ _cfg = REASONING_CHAINS.get(store.rc_viewing, {})
        $ _req = list(_cfg.get("required_clues", []))
        $ _sel = list(store.rc_sel)
        $ _res = store.rc_result
        $ _dif = {1: "◆", 2: "◆◆", 3: "◆◆◆"}.get(_cfg.get("difficulty", 1), "◆")
        $ _rc_cfg_cache = _cfg
        $ _rc_cfg_cache_key = _rc_cache_key

    $ _rc_sc = rc_ui_scale()
    $ _rc_g = rc_grow(_rc_sc)
    $ _rc_fs_toast = rc_fs(20, 15, 28)
    $ _rc_fs_title = rc_fs(34, 26, 44)
    $ _rc_fs_dif = rc_fs(26, 20, 32)
    $ _rc_fs_close = rc_fs(30, 23, 40)
    $ _rc_fs_desc = rc_fs(17, 14, 24)
    $ _rc_lead_desc = rc_fs(24, 18, 34)
    $ _rc_fs_sub = rc_fs(17, 13, 22)
    $ _rc_lead_sub = rc_fs(30, 22, 40)
    $ _rc_fs_body = rc_fs(22, 17, 30)
    $ _rc_lead_body = rc_fs(34, 26, 44)
    $ _rc_fs_step = rc_fs(17, 13, 24)
    $ _rc_lead_step = rc_fs(22, 17, 32)
    $ _rc_fs_proof = rc_fs(15, 12, 21)
    $ _rc_lead_proof = rc_fs(20, 16, 28)
    $ _rc_fs_head = rc_fs(16, 13, 22)
    $ _rc_fs_label = rc_fs(18, 14, 24)
    $ _rc_fs_tab = rc_fs(22, 17, 30)
    $ _rc_fs_tag = rc_fs(16, 13, 22)
    $ _rc_fs_pick = rc_fs(14, 12, 20)
    $ _rc_fs_slot = rc_fs(17, 13, 24)
    $ _rc_fs_slotnum = rc_fs(24, 18, 32)
    $ _rc_fs_res_title = rc_fs(19, 15, 26)
    $ _rc_fs_res_body = rc_fs(20, 16, 26)
    $ _rc_lead_res_body = rc_fs(30, 24, 38)
    $ _rc_fs_res_fail = rc_fs(18, 14, 24)
    $ _rc_lead_res_fail = rc_fs(26, 20, 34)
    $ _rc_fs_res_note = rc_fs(16, 13, 22)
    $ _rc_fs_btn = rc_fs(22, 17, 30)
    $ _rc_fs_btn2 = rc_fs(20, 16, 28)
    $ _rc_gap = 14 if _rc_sc <= 1.0 else 10
    $ _rc_req_n = max(1, len(_req))
    $ _rc_slot_gap = 14 if _rc_req_n <= 3 else 8
    $ _rc_pick_gap = 12 if _rc_req_n <= 3 else 8
    $ _rc_slot_w = min(330, int((1044 - _rc_slot_gap * (_rc_req_n - 1)) // _rc_req_n))
    $ _rc_link_slot = int(round(_rc_fs_slot * 1.4))
    $ _rc_link_pick = int(round(_rc_fs_pick * 1.4))
    $ _rc_link_num = int(round(_rc_fs_slotnum * 1.4))
    $ _rc_slot_lines = max([rc_wrap_lines(rc_clue_title(_cid), _rc_fs_slot, max(40, _rc_slot_w - 24)) for _cid in _req] or [1])
    $ _rc_slot_h = max(68, 16 + max(_rc_link_num, _rc_slot_lines * _rc_link_slot) + (8 if _rc_sc > 1.0 else 0))
    $ _rc_pick_h = max(74, 16 + _rc_slot_lines * _rc_link_slot + 4 + _rc_link_pick + (6 if _rc_sc > 1.0 else 0))
    $ _rc_proof_vp_h = 320 if _rc_sc <= 1.0 else int(round(320 + 140 * _rc_g))
    $ _rc_btn_h = 46 if _rc_sc <= 1.0 else int(round(46 + 20 * _rc_g))
    $ _rc_action_h = 48 if _rc_sc <= 1.0 else int(round(48 + 18 * _rc_g))
    $ _rc_line_sub = int(round(_rc_fs_sub * 1.4))
    $ _rc_line_desc = int(round(_rc_fs_desc * 1.4)) + _rc_lead_desc
    $ _rc_h_title = int(round(_rc_fs_title * 1.48))
    $ _rc_desc_text = hs_player_text(_cfg.get("conclusion_hint", _cfg.get("hint", "")))
    $ _rc_desc_lines = rc_wrap_lines(_rc_desc_text, _rc_fs_desc, 1044)
    $ _rc_h_desc = 30 + _rc_desc_lines * _rc_line_desc
    $ _rc_h_proof_head = int(round(_rc_fs_tab * 1.45))
    $ _rc_h_proof_reward = int(round(_rc_fs_sub * 1.45))
    $ _rc_proof_h = 430 if _rc_sc <= 1.0 else int(round(40 + _rc_h_proof_head + 10 + _rc_proof_vp_h + 10 + 8 + ((10 + _rc_h_proof_reward) if _cfg.get("reward_clue") else 0) + 8))
    $ _rc_h_slots = 34 + _rc_line_sub + 10 + _rc_slot_h
    $ _rc_h_sel = 34 + _rc_line_sub
    $ _rc_h_cand = 170 if abs(_rc_sc - 1.0) < 0.001 else 28 + _rc_line_sub + 10 + _rc_pick_h
    $ _rc_h_res = 0
    if _res is not None:
        if _res["success"]:
            $ _rc_res_lines = rc_wrap_lines(hs_player_text(_res.get("conclusion", "")), _rc_fs_res_body, 1040)
            $ _rc_res_line = int(round(_rc_fs_res_body * 1.4)) + _rc_lead_res_body
            $ _rc_h_res = 32 + int(round(_rc_fs_res_title * 1.4)) + 8 + _rc_res_lines * _rc_res_line
            if _res.get("reward_clue") or _res.get("reward_exp"):
                $ _rc_h_res += 8 + int(round(_rc_fs_res_note * 1.4))
        else:
            $ _rc_res_lines = rc_wrap_lines(hs_player_text(_res.get("message", "（似乎不对。）")), _rc_fs_res_fail, 1040)
            $ _rc_res_fail_line = int(round(_rc_fs_res_fail * 1.4)) + _rc_lead_res_fail
            $ _rc_h_res = 32 + _rc_res_lines * _rc_res_fail_line
    if abs(_rc_sc - 1.0) < 0.001:
        $ _rc_panel_h = 700
    elif store.rc_viewing in completed_reasoning_chains:
        $ _rc_panel_h = min(1040, max(600, int(round(60 + _rc_h_title + _rc_h_desc + _rc_proof_h + _rc_btn_h + 3 * _rc_gap + 6))))
    else:
        $ _rc_gaps = 5 + (1 if _res is not None else 0)
        $ _rc_panel_h = min(1040, max(600, int(round(60 + _rc_h_title + _rc_h_desc + _rc_h_slots + _rc_h_sel + _rc_h_res + _rc_h_cand + _rc_action_h + _rc_gaps * _rc_gap + 6))))

    add Solid("#0a0806ee")

    # ---- 逻辑课堂引导 toast（L3 首次打开时，三秒自动消失）----
    # ⚠️ 2026-10-08 修复：ll_toast_pending 可能在 logic_lesson_ui 未加载时不存在
    if getattr(store, "ll_toast_pending", False):
        frame:
            xalign 0.5
            ypos 90
            background Solid("#14100cee")
            padding (26, 14)
            text "（手帐里，多了一本《逻辑学讲义》。看不懂那些符号的话，可以翻一翻。）":
                size _rc_fs_toast
                color "#a09588"
        timer 3.0 action SetVariable("ll_toast_pending", False)

    frame:
        xalign 0.5
        yalign 0.5
        xsize 1160
        ysize _rc_panel_h
        background Solid("#14100c")
        padding (40, 30)

        vbox:
            spacing _rc_gap

            # ---- 标题 & 关闭 ----
            hbox:
                xfill True
                text _cfg.get("name", "推理链"):
                    size _rc_fs_title
                    color "#e8e0d0"
                null width 24
                text _dif:
                    size _rc_fs_dif
                    color "#b8924a"
                null width 300
                textbutton "×" action _rc_close:
                    style "nb_tab_btn"
                    text_size _rc_fs_close
                    xalign 1.0

            # ---- 描述 ----
            frame:
                xsize 1080
                background Solid("#1a140c")
                padding (18, 14)
                text hs_player_text(_cfg.get("conclusion_hint", _cfg.get("hint", ""))):
                    size _rc_fs_desc
                    color "#a09588"
                    line_leading _rc_lead_desc

            if store.rc_viewing in completed_reasoning_chains:
                # ---- 已完成态：证明视图（简 / 逻 / 证 三档） ----
                frame:
                    xsize 1080
                    ysize _rc_proof_h
                    background Solid("#1a1c14")
                    padding (24, 20)
                    vbox:
                        spacing 10
                        # 标题行 + 模式切换
                        hbox:
                            xfill True
                            text "◎ 已得出推论":
                                size _rc_fs_label
                                color "#6a8542"
                            null width 20
                            textbutton "结论" action [SetScreenVariable("_mode", "L1"), Function(renpy.restart_interaction)]:
                                style "nb_tab_btn"
                                text_size _rc_fs_tab
                                text_color ("#b8924a" if _mode == "L1" else "#6a6258")
                            textbutton "推导" action [SetScreenVariable("_mode", "L2"), Function(renpy.restart_interaction)]:
                                style "nb_tab_btn"
                                text_size _rc_fs_tab
                                text_color ("#b8924a" if _mode == "L2" else "#6a6258")
                            textbutton "证明" action [SetScreenVariable("_mode", "L3"), Function(renpy.restart_interaction)]:
                                style "nb_tab_btn"
                                text_size _rc_fs_tab
                                text_color ("#b8924a" if _mode == "L3" else "#6a6258")
                        # L1 结论：既有结论（缺省回退）
                        if _mode == "L1":
                            text hs_player_text(_cfg.get("conclusion", "")):
                                size _rc_fs_body
                                color "#e8e0d0"
                                line_leading _rc_lead_body
                        # L2 推导：steps 逐条（缺省回退 L1）
                        # v1.1 门槛（2026-10-09 主人拍板）：看过「木更津的挑战」后开放；
                        #   首次点击即 ll_bootstrap 解锁讲义（保持原发现漏斗），再指路末页。
                        elif _mode == "L2":
                            $ ll_bootstrap()
                            $ _steps = _cfg.get("steps", [])
                            if not _steps:
                                text hs_player_text(_cfg.get("conclusion", "")):
                                    size _rc_fs_body
                                    color "#e8e0d0"
                                    line_leading _rc_lead_body
                            elif not logic_graduation_viewed():
                                text "（这段推导，留给翻过《逻辑学讲义》末页的人。）":
                                    size _rc_fs_sub
                                    color "#8a8075"
                                    line_leading _rc_lead_sub
                            else:
                                viewport:
                                    xsize 1032
                                    ysize _rc_proof_vp_h
                                    scrollbars "vertical"
                                    vbox:
                                        spacing 6
                                        for _i, _s in enumerate(_steps, 1):
                                            $ _step_text = hs_player_text(_s)
                                            text "{}　{}".format(_i, _step_text):
                                                size _rc_fs_step
                                                color "#d0c8b8"
                                                line_leading _rc_lead_step
                        # L3 硬核：proof 形式化（缺省回退 L1）
                        # v1.1 门槛（2026-10-09 主人拍板）：看过「木更津的挑战」后开放
                        elif _mode == "L3":
                            $ ll_bootstrap()   # 首次进入 L2/L3：解锁逻辑课堂第0课 + 引导 toast（幂等）
                            $ _pf = _cfg.get("proof", {})
                            if not _pf:
                                text hs_player_text(_cfg.get("conclusion", "")):
                                    size _rc_fs_body
                                    color "#e8e0d0"
                                    line_leading _rc_lead_body
                            elif not logic_graduation_viewed():
                                text "（形式化证明，留给翻过《逻辑学讲义》末页的人。）":
                                    size _rc_fs_sub
                                    color "#8a8075"
                                    line_leading _rc_lead_sub
                            else:
                                viewport:
                                    xsize 1032
                                    ysize _rc_proof_vp_h
                                    scrollbars "vertical"
                                    vbox:
                                        spacing 5
                                        text "【命题符号】":
                                            size _rc_fs_head
                                            color "#b8924a"
                                        for _k, _v in _pf.get("symbols", {}).items():
                                            $ _sym_text = rc_player_chain_proof_text(_v, _pf.get("symbols", {}))
                                            text "{} = {}".format(_k, _sym_text):
                                                size _rc_fs_proof
                                                color "#c8c0b0"
                                                line_leading _rc_lead_proof
                                        text "【公理】":
                                            size _rc_fs_head
                                            color "#b8924a"
                                        for _a in _pf.get("axioms", []):
                                            $ _a_text = rc_player_chain_proof_text(_a, _pf.get("symbols", {}))
                                            text _a_text:
                                                size _rc_fs_proof
                                                color "#c8c0b0"
                                                line_leading _rc_lead_proof
                                        text "【推导】":
                                            size _rc_fs_head
                                            color "#b8924a"
                                        for _d in _pf.get("derivation", []):
                                            $ _d_text = rc_player_chain_proof_text(_d, _pf.get("symbols", {}))
                                            text _d_text:
                                                size _rc_fs_proof
                                                color "#e8e0d0"
                                                line_leading _rc_lead_proof
                                        if _pf.get("truth_table"):
                                            text "【真值表】":
                                                size _rc_fs_head
                                                color "#b8924a"
                                            $ _rows = _pf.get("truth_rows", [])
                                            for _r in _rows:
                                                hbox:
                                                    spacing 10
                                                    for _cell in _r.get("cells", []):
                                                        text str(_cell):
                                                            size _rc_fs_proof
                                                            color "#c8c0b0"
                                                    $ _mk = _r.get("mark", "")
                                                    text _mk:
                                                        size _rc_fs_proof
                                                        color ("#00ff00" if _mk.startswith("✅") else "#ff5555")
                                        null height 4
                                        ## ⚠ 2026-10-09：证明结束符 `∎`（U+220E）在项目全部 4 款
                                        ##   字体里**都缺字形** → 渲染成豆腐块。渲染层映射为
                                        ##   `■`（U+25A0，四款字体全有）。⛔ 数据不改。
                                        text "∴ {}".format(solution_proof_player_conclusion(_pf)):
                                            size _rc_fs_head
                                            color "#ffd700"
                        null height 8
                        if _cfg.get("reward_clue"):
                            $ _rt = rc_clue_title(_cfg["reward_clue"])
                            text "新线索已记入手帐：{}".format(_rt):
                                size _rc_fs_sub
                                color "#a09588"
                button:
                    xalign 0.5
                    ysize _rc_btn_h
                    background Solid("#2a241c")
                    hover_background Solid("#3a352c")
                    action _rc_close
                    text ("继续" if _script_call else "返回手帐"):
                        xalign 0.5
                        yalign 0.5
                        size _rc_fs_btn
                        color "#e8e0d0"
            else:
                # ---- 槽位：所需线索（依序） ----
                frame:
                    xsize 1080
                    background Solid("#1a140c")
                    padding (18, 16)
                    vbox:
                        spacing 10
                        text "所需线索（按序连成一条链）":
                            size _rc_fs_sub
                            color "#8a8075"
                        hbox:
                            spacing _rc_slot_gap
                            for _i, _cid in enumerate(_req):
                                $ _picked = _cid in _sel
                                $ _pos = _sel.index(_cid) + 1 if _picked else 0
                                $ _slot_txt = "○" if _pos == 0 else str(_pos)
                                $ _slot_col = "#6a8542" if _picked else "#6a6258"
                                $ _slot_title_col = "#c8bca8" if _picked else "#8a8075"
                                $ _slot_bg = Solid("#2a2520" if not _picked else "#3a4520")
                                frame:
                                    xsize _rc_slot_w
                                    ysize _rc_slot_h
                                    background _slot_bg
                                    padding (12, 8)
                                    hbox:
                                        spacing 10
                                        text _slot_txt:
                                            size _rc_fs_slotnum
                                            color _slot_col
                                        text rc_clue_title(_cid):
                                            size _rc_fs_slot
                                            color _slot_title_col

                # ---- 已选顺序（点击顺序即填入顺序） ----
                frame:
                    xsize 1080
                    background Solid("#1a140c")
                    padding (18, 12)
                    hbox:
                        spacing 8
                        text "已选：" size _rc_fs_sub color "#8a8075"
                        if not _sel:
                            text "（尚未选择线索）" size _rc_fs_sub color "#4a4438"
                        for _cid in _sel:
                            frame:
                                background Solid("#3a352c")
                                padding (10, 4)
                                text rc_clue_title(_cid):
                                    size _rc_fs_tag
                                    color "#e8e0d0"

                # ---- 结果区 ----
                if _res is not None:
                    $ _res_bg = Solid("#1a1c14" if _res["success"] else "#1a140c")
                    frame:
                        xsize 1080
                        background _res_bg
                        padding (20, 16)
                        vbox:
                            spacing 8
                            if _res["success"]:
                                text "◎ 推演成立":
                                    size _rc_fs_res_title
                                    color "#6a8542"
                                text hs_player_text(_res.get("conclusion", "")):
                                    size _rc_fs_res_body
                                    color "#e8e0d0"
                                    line_leading _rc_lead_res_body
                                if _res.get("reward_clue"):
                                    $ _rt2 = rc_clue_title(_res["reward_clue"])
                                    text "新线索已记入手帐：{}".format(_rt2):
                                        size _rc_fs_res_note
                                        color "#a09588"
                                if _res.get("reward_exp"):
                                    text "推理经验 +{}".format(_res["reward_exp"]):
                                        size _rc_fs_res_note
                                        color "#b8924a"
                            else:
                                text hs_player_text(_res.get("message", "（似乎不对。）")):
                                    size _rc_fs_res_fail
                                    color "#8a8075"
                                    line_leading _rc_lead_res_fail

                # ---- 候选线索（点选 toggle） ----
                frame:
                    xsize 1080
                    ysize _rc_h_cand
                    background Solid("#1a140c")
                    padding (18, 14)
                    vbox:
                        spacing 10
                        text "从手帐中依序点选线索：" size _rc_fs_sub color "#8a8075"
                        hbox:
                            spacing _rc_pick_gap
                            for _cid in _req:
                                $ _in = _cid in _sel
                                $ _in_txt = "已选" if _in else "未选"
                                $ _in_col = "#6a8542" if _in else "#6a6258"
                                $ _pick_bg = Solid("#2a2520" if not _in else "#3a5520")
                                button:
                                    xsize _rc_slot_w
                                    ysize _rc_pick_h
                                    background _pick_bg
                                    hover_background Solid("#3a3530")
                                    action Function(rc_toggle, _cid)
                                    padding (12, 8)
                                    vbox:
                                        spacing 4
                                        text rc_clue_title(_cid):
                                            size _rc_fs_slot
                                            color "#e8e0d0"
                                        text _in_txt:
                                            size _rc_fs_pick
                                            color _in_col

                # ---- 操作按钮 ----
                hbox:
                    spacing 16
                    xalign 0.5
                    $ _submit_ok = len(_sel) >= 2
                    $ _submit_bg = Solid("#3a5520") if _submit_ok else Solid("#2a2520")
                    button:
                        ysize _rc_action_h
                        xsize 220
                        background _submit_bg
                        hover_background Solid("#4a6530")
                        sensitive _submit_ok
                        action Function(rc_submit)
                        text "开始推理":
                            xalign 0.5
                            yalign 0.5
                            size _rc_fs_btn
                            color ("#e8e0d0" if _submit_ok else "#6a6258")
                    button:
                        ysize _rc_action_h
                        xsize 160
                        background Solid("#2a241c")
                        hover_background Solid("#3a352c")
                        sensitive bool(_sel)
                        action Function(rc_clear)
                        text "清空":
                            xalign 0.5
                            yalign 0.5
                            size _rc_fs_btn2
                            color ("#a09588" if _sel else "#4a4438")

# ============================================================
# 新推理链通知（克制 toast：剧本触发器置位后显示）
# ============================================================

screen rc_toast():
    """「手帐里多了点东西」——三秒自动消失，不吸引注意。"""

    tag rc_toast
    zorder 300
    $ _rc_toast_fs = rc_fs(20, 15, 28)

    if store.rc_pending_notify:
        frame:
            xalign 0.5
            ypos 90
            background Solid("#14100cee")
            padding (26, 14)
            text "（手帐里，似乎多了什么东西。）":
                size _rc_toast_fs
                color "#a09588"
        timer 3.0 action SetVariable("rc_pending_notify", False)
