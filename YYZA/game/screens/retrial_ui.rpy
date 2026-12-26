# -*- coding: utf-8 -*-
# retrial_ui.rpy
# 重审面板（P1-4 · DLC 重审机制 · 工程骨架）
# ============================================================
# 结构（对齐 screens/memory_reconstruction_ui.rpy 既有形态）：
#   · retrial_panel —— 重审详情面板
#       拍1 旧结论复盘（rt_targets_text）
#       拍2 新证据碎片排序（复用 mr_fragment_lines 取数 + ↑/↓ 调序）
#       拍3 推翻点选择（rt_overturn_options，2-3 选 1，零剧透）
#       拍4 重结（rt_reconclusion；⛔ 不点破真凶）
#
# 纪律（与引擎侧一致）：
#   · 零分母——不显 concordance / 不显对错计数 / 不显失败次数
#   · C.3b 追记——partial 只投定性追问，不点破击穿点
#   · 取数只走 rt_evidence_lines（→ mr_fragment_lines，返回 list[str]，无 id）
#   · 提交只走 rt_try_retrial_lines（引擎内部反查 id，判定逻辑一处不改）
#   · ⛔ 禁渲染 id / anchor / src / difficulty / concordance / correct 字段
# 红线：R-1 真相常量不动｜R-2 不换舞台｜R-4 真解可达不覆盖
# ============================================================

init python:
    # ==========================================================
    # 面板会话状态（store 级）
    # ⛔ 不落 persistent：玩家的排序/选择过程关面板即弃，只有判定成功的
    #    重结才进 completed_retrials（随存档回退）。
    # ==========================================================
    store.rt_viewing = None       # 当前重审单元 ID
    store.rt_seq = []             # 已排入次序的 line（按玩家排列顺序）
    store.rt_overturn_pick = None # 玩家选中的击穿点 id（None=未选）
    store.rt_result = None        # 上次提交结果 dict

    # ---- 打开 / 关闭 ----
    def rt_open_panel(uid):
        """打开重审面板：记录当前单元，清空次序/选择/结果。"""
        store.rt_viewing = uid
        store.rt_seq = []
        store.rt_overturn_pick = None
        store.rt_result = None

    def rt_panel_done():
        """当前面板的重审单元是否已完成。"""
        return store.rt_viewing in completed_retrials

    # ---- 取数（⛔ 唯一出口：rt_evidence_lines → mr_fragment_lines，无 id）----
    def rt_all_lines():
        """本单元新证据全部 line（数据序——数据层已打乱，故直用即安全）。"""
        return list(rt_evidence_lines(store.rt_viewing) or [])

    def rt_pool_lines():
        """碎片池：数据序中尚未排入次序的 line。"""
        _seq = list(store.rt_seq or [])
        return [ln for ln in rt_all_lines() if ln not in _seq]

    def rt_seq_full():
        """次序是否已凑齐全部碎片。只给布尔，不给数字（零分母）。"""
        return len(list(store.rt_seq or [])) >= len(rt_all_lines())

    # ---- 排序操作 ----
    def rt_take_line(line):
        """点碎片池里一片 → 追加到次序末尾。排动即作废上次判定。"""
        _all = rt_all_lines()
        _seq = list(store.rt_seq or [])
        if line not in _all or line in _seq:
            return
        _seq.append(line)
        store.rt_seq = _seq
        store.rt_result = None

    def rt_drop_line(line):
        """点次序里一片 → 退回碎片池。"""
        store.rt_seq = [ln for ln in (store.rt_seq or []) if ln != line]
        store.rt_result = None

    def rt_can_move(idx, delta):
        """QA282：该位置的碎片能否向 delta 方向移动（供调序箭头禁用态）。"""
        _seq = list(store.rt_seq or [])
        j = idx + delta
        return 0 <= idx < len(_seq) and 0 <= j < len(_seq)

    def rt_move_line(idx, delta):
        """次序内移动一位（delta=-1 上移 / +1 下移）。越界静默不动。"""
        if not rt_can_move(idx, delta):
            return
        _seq = list(store.rt_seq or [])
        j = idx + delta
        _seq[idx], _seq[j] = _seq[j], _seq[idx]
        store.rt_seq = _seq
        store.rt_result = None

    def rt_reset_seq():
        """清空次序、选择与结果。"""
        store.rt_seq = []
        store.rt_overturn_pick = None
        store.rt_result = None

    def rt_set_pick(op_id):
        """选中一个击穿点。选动即作废上次判定。"""
        store.rt_overturn_pick = op_id
        store.rt_result = None

    def rt_submit():
        """提交（碎片排列 + 击穿点指认）——走引擎 line 版入口，判定逻辑一处不改。"""
        if not store.rt_viewing or not store.rt_overturn_pick:
            return None
        store.rt_result = rt_try_retrial_lines(
            store.rt_viewing,
            list(store.rt_seq or []),
            store.rt_overturn_pick)
        return store.rt_result

    def rt_submit_ui():
        """按钮封装：⛔ 吞掉 rt_submit 的返回值。

        🔴 2026-10-11 修（35eb 族）：同 memory_reconstruction_ui.rpy 的
        mr_submit_seq_ui——判定成功时返回判定 dict ⇒ `behavior.run()` 返回
        非 None ⇒ `Button.event` 返回非 None ⇒ Ren'Py 结束当前交互
        （core.py:2776）。本屏由 systems/notebook_3d.rpy:2603
        `Function(renpy.show_screen, "retrial_panel")` 打开，属 Show 语境，
        判定结果在同屏渲染 ⇒ 一按「提交重审」屏就关，玩家看不到判定。

        ⚠️ 不动 rt_submit 原返回语义（供探针/其它调用方读判定）。
        """
        rt_submit()


# ============================================================
# 重审详情面板
# ============================================================

screen retrial_panel():
    """旧结论复盘 + 新证据碎片排序 + 推翻点选择 + 重结。

    布局：左列碎片池／右列已排次序（最多 7 片，超出可滚），
    下方推翻点选择，标题与操作按钮固定不参与滚动。
    """

    tag retrial_panel
    modal True
    # 250 = 高于 notebook_3d(200)，低于 mr_toast/rc_toast(300)（对齐 memory_recon_panel）
    zorder 250

    # QA262：每次渲染重算完成态；default 只在首次显示时求值，提交成功后会滞留旧界面。
    $ done = rt_panel_done()

    key "K_ESCAPE" action Hide("retrial_panel")

    $ _uid = store.rt_viewing
    $ _cfg = RETRIAL_UNITS.get(_uid, {})
    $ _seq = list(store.rt_seq or [])
    $ _pool = rt_pool_lines()
    $ _full = rt_seq_full()
    $ _pick = store.rt_overturn_pick
    $ _res = store.rt_result
    $ _can_submit = bool(_full and _pick and not done)
    $ _circ = "①②③④⑤⑥⑦⑧⑨⑩"
    $ _full_col = "#e8e0d0" if _full else "#6a6258"
    $ _pick_col = "#b8924a"
    # QA68：字号随大字档缩放（≤1.0 守原值，1.75 档封顶）；面板同步放宽，
    # 主内容放进滚动视口，底部操作条固定——长旧结论/长选项不再把按钮挤出屏幕。
    $ _s = preferences.text_size_scale
    $ _k = max(0.0, min((_s - 1.0) / 0.75, 1.0))
    $ _panel_w = 1160 + int(round(240 * _k))
    $ _panel_h = 700 + int(round(320 * _k))
    $ _pad_x = 40
    $ _pad_y = 26
    $ _gap = 12
    $ _inner_w = _panel_w - _pad_x * 2 - 24
    $ _col_gap = 20
    $ _col_w = (_inner_w - _col_gap) // 2
    $ _col_inner_w = _col_w - 32 - 48
    $ _col_h = 300 + int(round(110 * _k))
    $ _vp_h = _col_h - (62 + int(round(40 * _k)))
    $ _btn_h = 46 + int(round(12 * _k))
    $ _res_h = 66 + int(round(84 * _k))
    $ _body_h = _panel_h - _pad_y * 2 - (44 + int(round(20 * _k))) - _btn_h - _gap * 2 - ((_res_h + _gap) if _res is not None else 0)
    $ _lead_old = 24 - int(round(8 * _k))
    $ _lead_done = 34 - int(round(12 * _k))
    $ _lead_res = 26 - int(round(8 * _k))

    add Solid("#0a0806ee")

    frame:
        xalign 0.5
        yalign 0.5
        xsize _panel_w
        ysize _panel_h
        background Solid("#14100c")
        padding (_pad_x, _pad_y)

        vbox:
            xfill True
            spacing _gap

            # ---- 标题 & 关闭（固定，不随内容滚动）----
            hbox:
                xfill True
                text _cfg.get("name", "重审"):
                    size max(min(int(34 * _s), 46), 34)
                    color "#e8e0d0"
                    xmaximum _panel_w - _pad_x * 2 - 72
                null xfill True
                textbutton "×" action Hide("retrial_panel"):
                    style "nb_tab_btn"
                    text_size max(min(int(30 * _s), 42), 30)
                    xalign 1.0

            # ---- 主内容滚动视口（长旧结论/长碎片/长选项都在此区内滚动）----
            viewport:
                xfill True
                ysize _body_h
                scrollbars "vertical"
                mousewheel True
                vbox:
                    xfill True
                    spacing _gap

                    if done:
                        # ---- 拍4 · 重结（已完成态）----
                        frame:
                            xsize _inner_w
                            background Solid("#1a1c14")
                            padding (24, 20)
                            vbox:
                                spacing 10
                                text "◎ 重结":
                                    size max(min(int(18 * _s), 26), 18)
                                    color "#6a8542"
                                text rt_reconclusion(_uid):
                                    size max(min(int(22 * _s), 32), 22)
                                    color "#e8e0d0"
                                    line_leading _lead_done
                                null height 8
                                $ _rw = _cfg.get("reward_clue")
                                if _rw:
                                    text "新线索已记入手帐：{}".format(rc_clue_title(_rw)):
                                        size max(min(int(17 * _s), 24), 17)
                                        color "#a09588"
                    else:
                        # ---- 拍1 · 旧结论复盘（被推翻的旧结论；⛔ 中间结论，非真解）----
                        frame:
                            xsize _inner_w
                            background Solid("#1a140c")
                            padding (18, 14)
                            vbox:
                                spacing 6
                                text "◎ 旧结论复盘":
                                    size max(min(int(17 * _s), 24), 17)
                                    color "#8a8075"
                                for _claim in rt_targets_text(_uid):
                                    text _claim:
                                        size max(min(int(18 * _s), 25), 18)
                                        color "#a09588"
                                        line_leading _lead_old

                        # ---- 拍2 · 左：碎片池 ／ 右：已排次序 ----
                        hbox:
                            spacing _col_gap

                            frame:
                                xsize _col_w
                                ysize _col_h
                                background Solid("#1a140c")
                                padding (16, 12)
                                vbox:
                                    spacing 10
                                    text "新证据·碎片池（点此排入次序）":
                                        size max(min(int(17 * _s), 24), 17)
                                        color "#8a8075"
                                    viewport:
                                        ysize _vp_h
                                        scrollbars "vertical"
                                        mousewheel True
                                        vbox:
                                            xsize _col_inner_w
                                            spacing 8
                                            if not _pool:
                                                text "（碎片都已排入。）":
                                                    size max(min(int(16 * _s), 22), 16)
                                                    color "#4a4438"
                                            for _ln in _pool:
                                                button:
                                                    xfill True
                                                    xmaximum _col_inner_w
                                                    background Solid("#2a2520")
                                                    hover_background Solid("#3a352c")
                                                    action Function(rt_take_line, _ln)
                                                    padding (14, 10)
                                                    hbox:
                                                        spacing 12
                                                        text "○":
                                                            size max(min(int(20 * _s), 28), 20)
                                                            color "#6a6258"
                                                        text _ln:
                                                            size max(min(int(18 * _s), 25), 18)
                                                            color "#e8e0d0"
                                                            xfill True

                            frame:
                                xsize _col_w
                                ysize _col_h
                                background Solid("#1a140c")
                                padding (16, 12)
                                vbox:
                                    spacing 10
                                    text "已排的次序（↑ ↓ 调序　× 退回）":
                                        size max(min(int(17 * _s), 24), 17)
                                        color "#8a8075"
                                    viewport:
                                        ysize _vp_h
                                        scrollbars "vertical"
                                        mousewheel True
                                        vbox:
                                            xsize _col_inner_w
                                            spacing 8
                                            if not _seq:
                                                text "（尚未排入任何碎片。）":
                                                    size max(min(int(16 * _s), 22), 16)
                                                    color "#4a4438"
                                            for _i, _ln in enumerate(_seq):
                                                frame:
                                                    xfill True
                                                    xmaximum _col_inner_w
                                                    background Solid("#2a241c")
                                                    padding (12, 8)
                                                    hbox:
                                                        spacing 8
                                                        text _circ[_i]:
                                                            size max(min(int(22 * _s), 30), 22)
                                                            color "#b8924a"
                                                        vbox:
                                                            xfill True
                                                            spacing 2
                                                            text _ln:
                                                                size max(min(int(17 * _s), 24), 17)
                                                                color "#e8e0d0"
                                                                xfill True
                                                            # QA68：调序/退回按钮放在文字下方右对齐，
                                                            # 长文折行时不会被文字挤出卡片（原版会整组被推出可视区）。
                                                            hbox:
                                                                spacing 6
                                                                xalign 0.0
                                                                textbutton "↑" action Function(rt_move_line, _i, -1):
                                                                    text_size max(min(int(18 * _s), 26), 18)
                                                                    sensitive rt_can_move(_i, -1)
                                                                    text_color ("#cdbfa0" if rt_can_move(_i, -1) else "#4a4438")
                                                                textbutton "↓" action Function(rt_move_line, _i, 1):
                                                                    text_size max(min(int(18 * _s), 26), 18)
                                                                    sensitive rt_can_move(_i, 1)
                                                                    text_color ("#cdbfa0" if rt_can_move(_i, 1) else "#4a4438")
                                                                textbutton "×" action Function(rt_drop_line, _ln):
                                                                    text_size max(min(int(18 * _s), 26), 18)
                                                                    text_color "#8a8075"

                        # ---- 拍3 · 推翻点选择（2-3 选 1，零剧透；⛔ 不渲染 correct）----
                        frame:
                            xsize _inner_w
                            background Solid("#1a140c")
                            padding (18, 14)
                            vbox:
                                spacing 8
                                text "◎ 指认：旧结论的哪一条被新证据击穿？":
                                    size max(min(int(17 * _s), 24), 17)
                                    color "#8a8075"
                                for _op_id, _op_label in rt_overturn_options(_uid):
                                    $ _sel = (_op_id == _pick)
                                    $ _bg = Solid("#3a2c1c") if _sel else Solid("#2a241c")
                                    $ _hbg = Solid("#3a2c1c")
                                    button:
                                        xfill True
                                        background _bg
                                        hover_background _hbg
                                        action Function(rt_set_pick, _op_id)
                                        padding (14, 10)
                                        hbox:
                                            spacing 12
                                            text ("●" if _sel else "○"):
                                                size max(min(int(20 * _s), 28), 20)
                                                color _pick_col
                                            text _op_label:
                                                size max(min(int(18 * _s), 25), 18)
                                                color "#e8e0d0"
                                                xfill True

            # ---- 判定结果（固定显示在操作条上方，提交后无需滚动即可看到）----
            if _res is not None:
                $ _r_ok = bool(_res.get("success"))
                $ _r_col = "#6a8542" if _r_ok else "#8a8075"
                $ _r_bg = Solid("#1a1c14") if _r_ok else Solid("#1a140c")
                frame:
                    xsize _inner_w
                    background _r_bg
                    padding (20, 16)
                    viewport:
                        ysize _res_h - 32
                        scrollbars "vertical"
                        mousewheel True
                        text _res.get("message", ""):
                            size max(min(int(18 * _s), 25), 18)
                            color _r_col
                            line_spacing 4
                            xfill True

            # ---- 底部固定操作条（始终在屏幕内，不被长内容挤出）----
            if done:
                button:
                    xalign 0.5
                    xsize 180 + int(round(60 * _k))
                    ysize _btn_h
                    background Solid("#2a241c")
                    hover_background Solid("#3a352c")
                    action Hide("retrial_panel")
                    text "返回":
                        xalign 0.5
                        yalign 0.5
                        size max(min(int(22 * _s), 30), 22)
                        color "#e8e0d0"
            else:
                hbox:
                    spacing 16
                    xalign 0.5

                    button:
                        xsize 160 + int(round(40 * _k))
                        ysize _btn_h
                        background Solid("#2a241c")
                        hover_background Solid("#3a352c")
                        sensitive bool(_seq) or (_pick is not None) or (_res is not None)
                        action Function(rt_reset_seq)
                        text "清空":
                            xalign 0.5
                            yalign 0.5
                            size max(min(int(20 * _s), 28), 20)
                            color ("#cdbfa0" if (bool(_seq) or (_pick is not None) or (_res is not None)) else "#4a4438")

                    button:
                        xsize 220 + int(round(60 * _k))
                        ysize _btn_h
                        background (Solid("#2a3c1c") if _can_submit else Solid("#2a241c"))
                        hover_background Solid("#3a352c")
                        sensitive _can_submit
                        action Function(rt_submit_ui)
                        text "提交重审":
                            xalign 0.5
                            yalign 0.5
                            size max(min(int(20 * _s), 28), 20)
                            color (_full_col if _can_submit else "#6a6258")
