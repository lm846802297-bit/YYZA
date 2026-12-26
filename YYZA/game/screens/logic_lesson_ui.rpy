# -*- coding: utf-8 -*-
# logic_lesson_ui.rpy
# 逻辑课堂 UI（2026-12-19 落盘；2026-12-20 QA128 字号与布局适配）
# ============================================================
# 讲义无角色（《逻辑学讲义》随时可查）；结业「木更津的挑战」
# 走 rc_graduation_from_notebook（reasoning_chain_triggers.rpy）。
# 练习静默判定（对/再想想，不计分、无分母——对齐铁律）。
# ============================================================

init python:
    # ---- 逻辑课堂面板状态（store 级）----
    store.ll_viewing = None          # 当前查看的课 ID
    store.ll_show_answer = False     # 是否已揭晓答案
    store.ll_result = None           # None / "ok" / "retry"
    store.ll_toast_pending = False   # 引导 toast 标记

    def ll_open(lid):
        """打开一课：记录当前课并解锁到该课（幂等）。"""
        store.ll_viewing = lid
        store.ll_show_answer = False
        store.ll_result = None
        if lid in LOGIC_LESSONS:
            logic_lesson_unlock(lid)

    def ll_prev(lid):
        """上一课 id；已是第0课返回 None。"""
        keys = list(LOGIC_LESSONS.keys())
        idx = keys.index(lid) if lid in keys else 0
        return keys[idx - 1] if idx > 0 else None

    def ll_quiz_check(lid, choice_idx):
        """静默判定：对→揭晓答案；错→仅提示「再想想」。不计数、不写统计。"""
        q = LOGIC_LESSONS.get(lid, {}).get("quiz", {})
        if str(q.get("answer", "")) == str(choice_idx):
            store.ll_show_answer = True
            store.ll_result = "ok"
        else:
            store.ll_result = "retry"

    def ll_bootstrap():
        """L2/L3 首次打开引导：置已见标记、解锁第0课、挂 toast。幂等。"""
        if not persistent.logic_lesson_booted:
            persistent.logic_lesson_booted = True
            logic_lesson_unlock("LG_00")
            store.ll_toast_pending = True

    def ll_clear_feedback():
        """清掉本课的答题反馈临时态，避免关屏/重开时残留上次揭晓结果。"""
        store.ll_show_answer = False
        store.ll_result = None
        return None

    def ll_ui_scale():
        """当前界面字号倍率（0.75 / 1.0 / 1.25 / 1.5 / 1.75 五档）。"""
        try:
            return max(0.75, min(1.75, float(preferences.text_size_scale or 1.0)))
        except Exception:
            return 1.0

    def ll_fs(base, scale=None, minimum=12, maximum=None):
        """按字号档位取像素字号；小档不破下限，大档设上限防溢出。"""
        s = ll_ui_scale() if scale is None else scale
        val = max(minimum, int(round(base * s)))
        if maximum is not None:
            val = min(val, maximum)
        return val

    def ll_lead(fs):
        """多行文本的行间附加间距（克制，避免空行过大挤爆面板）。"""
        return max(4, min(10, int(round(fs * 0.45))))

    def ll_wrap_lines(text, fs, width=980):
        """按字号与可用宽度估算折行数（含显式换行）。"""
        try:
            total = 0
            for seg in str(text).split("\n"):
                total += max(1, int((len(seg) * fs + width - 1) // width))
            return max(1, total)
        except Exception:
            return 1

# ============================================================
# 逻辑课堂面板（讲义正文 / 例题 / 练习 / 末页挑战）
# ============================================================

screen logic_lesson_panel():
    """逻辑课堂：一课四区 + 上一课/下一课；末页为「木更津的挑战」。"""

    tag logic_panel
    modal True
    zorder 250
    on "show" action Function(ll_clear_feedback)
    $ _ll_close = [Function(ll_clear_feedback), Hide("logic_lesson_panel")]

    key "K_ESCAPE" action _ll_close

    $ _lid = store.ll_viewing or "LG_00"
    $ _cfg = LOGIC_LESSONS.get(_lid, {})
    $ _keys = list(LOGIC_LESSONS.keys())
    $ _idx = _keys.index(_lid) if _lid in _keys else 0
    $ _prev = _keys[_idx - 1] if _idx > 0 else None
    $ _next = _keys[_idx + 1] if _idx + 1 < len(_keys) else None
    $ _last = (_next is None)   # 末页

    # ---- 字号与尺寸（随 preferences.text_size_scale 适配）----
    $ _sc = ll_ui_scale()
    $ _fs_title = ll_fs(30, _sc, 24, 44)
    $ _fs_concept = ll_fs(16, _sc, 12, 22)
    $ _fs_body = ll_fs(17, _sc, 13, 25)
    $ _fs_label = ll_fs(15, _sc, 12, 21)
    $ _fs_opt = ll_fs(15, _sc, 12, 21)
    $ _fs_note = ll_fs(14, _sc, 12, 19)
    $ _fs_btn = ll_fs(16, _sc, 13, 21)
    $ _lead_body = ll_lead(_fs_body)
    $ _lead_label = ll_lead(_fs_label)
    $ _lead_note = ll_lead(_fs_note)
    $ _lh_title = int(_fs_title * 1.45)
    $ _lh_concept = int(_fs_concept * 1.45)
    $ _lh_label = int(_fs_label * 1.45)
    $ _lh_note = int(_fs_note * 1.45)
    $ _h_title = _lh_title
    $ _h_concept = _lh_concept + 24
    $ _h_label = _lh_label
    $ _dlg_h = 270 if _sc <= 1.0 else (222 if _sc < 1.5 else 200)
    $ _ex_h = 150 if _sc <= 1.0 else (138 if _sc < 1.5 else 160)
    $ _ex_vp_h = max(40, _ex_h - 24 - _h_label - 5)
    $ _opt_h = max(30, min(54, int(round(36 * _sc))))
    $ _q = _cfg.get("quiz", {})
    $ _q_rows = 2 if _sc >= 1.25 else 1
    $ _q_opt_h = _q_rows * _opt_h + (_q_rows - 1) * 8
    $ _q_prompt = _q.get("prompt", "")
    $ _q_prompt_lines = ll_wrap_lines(_q_prompt, _fs_label)
    $ _h_prompt = _q_prompt_lines * _lh_label + max(0, _q_prompt_lines - 1) * _lead_label
    $ _q_fb_text = "（{}）{}".format(_q.get("answer", ""), _q.get("explain", ""))
    $ _q_fb_lines = ll_wrap_lines(_q_fb_text, _fs_note)
    $ _h_fb = _q_fb_lines * _lh_note + max(0, _q_fb_lines - 1) * _lead_note
    $ _quiz_h = 28 + _h_label + 6 + _h_prompt + 6 + _q_opt_h + 6 + _h_fb + 14
    $ _h_nav = _lh_label + 14
    $ _panel_h = min(1020, max(760, _h_title + _h_concept + _dlg_h + _ex_h + (_quiz_h if _q else 0) + _h_nav + 50 + 52 + 18))

    add Solid("#0a0806ee")

    frame:
        xalign 0.5
        yalign 0.5
        xsize 1160
        ysize _panel_h
        background Solid("#14100c")
        padding (40, 26)

        vbox:
            xfill True
            spacing 10

            # ---- 标题 & 关闭 ----
            hbox:
                xfill True
                text _cfg.get("title", "逻辑课堂"):
                    size _fs_title
                    color "#e8e0d0"
                null xfill True
                # 🔴 2026-10-10 修（宪法 C3 零分母）：原写
                #   `text "第{}/{}课".format(_idx + 1, len(_keys))`
                #   —— 「第 x / y 课」命中 §一·补2 b3.3 第①类（x/N 计数），
                #      暴露「共几课」＝总数/进度暴露。
                #   ⇒ **整行删除**，⛔ 不另补文本：
                #      `_cfg.title` 已经显示课名（如「第0课 · 为什么需要逻辑学」），
                #      导航由下方上一课／下一课按钮承担 ⇒ ⛔ 不缺信息。
                #   ⚠️ 我第一版曾改为 `_keys[_idx]`——那是**内部 ID**（"LG_00"），
                #      会违四不（无开发者术语）⇒ 已撤回，改为不显示。
                textbutton "×" action _ll_close:
                    style "nb_tab_btn"
                    text_size _fs_title
                    xalign 1.0

            # ---- 概念 ----
            frame:
                xsize 1080
                background Solid("#1a140c")
                padding (18, 12)
                text _cfg.get("concept", ""):
                    size _fs_concept
                    color "#a09588"
                    xmaximum 1044

            # ---- 讲义正文（可滚动） ----
            frame:
                xsize 1080
                ysize _dlg_h
                background Solid("#1a1c14")
                padding (24, 18)
                viewport:
                    xsize 1032
                    ysize _dlg_h - 36
                    scrollbars "vertical"
                    mousewheel True
                    vbox:
                        spacing 7
                        for _line in _cfg.get("dialog", []):
                            text _line:
                                size _fs_body
                                color "#d0c8b8"
                                line_leading _lead_body

            # ---- 例题 ----
            frame:
                xsize 1080
                ysize _ex_h
                background Solid("#1a140c")
                padding (18, 12)
                vbox:
                    spacing 5
                    text "【例题】":
                        size _fs_label
                        color "#b8924a"
                    viewport:
                        xsize 1044
                        ysize _ex_vp_h
                        scrollbars "vertical"
                        mousewheel True
                        vbox:
                            spacing 3
                            for _ex in _cfg.get("example", []):
                                text _ex:
                                    size _fs_label
                                    color "#c8bca8"
                                    line_leading _lead_label

            # ---- 练习（静默判定） ----
            $ _q = _cfg.get("quiz", {})
            if _q:
                frame:
                    xsize 1080
                    ysize _quiz_h
                    background Solid("#1a1c14")
                    padding (20, 14)
                    vbox:
                        spacing 6
                        text "【练习】":
                            size _fs_label
                            color "#b8924a"
                        text _q.get("prompt", ""):
                            size _fs_label
                            color "#e8e0d0"
                        if _q_rows == 2:
                            grid 2 2:
                                xspacing 8
                                yspacing 8
                                for _i, _opt in enumerate(_q.get("options", []), 1):
                                    button:
                                        id "ll_quiz_opt_%d" % _i
                                        xsize 486
                                        ysize _opt_h
                                        background Solid("#2a241c")
                                        hover_background Solid("#3a352c")
                                        action Function(ll_quiz_check, _lid, _i)
                                        sensitive not store.ll_show_answer
                                        text "{}　{}".format(_i, _opt):
                                            xalign 0.5
                                            yalign 0.5
                                            size _fs_opt
                                            color "#c8bca8"
                        else:
                            hbox:
                                spacing 8
                                for _i, _opt in enumerate(_q.get("options", []), 1):
                                    button:
                                        id "ll_quiz_opt_%d" % _i
                                        xsize 248
                                        ysize _opt_h
                                        background Solid("#2a241c")
                                        hover_background Solid("#3a352c")
                                        action Function(ll_quiz_check, _lid, _i)
                                        sensitive not store.ll_show_answer
                                        text "{}　{}".format(_i, _opt):
                                            xalign 0.5
                                            yalign 0.5
                                            size _fs_opt
                                            color "#c8bca8"
                        if store.ll_show_answer:
                            text "（{}）{}".format(_q.get("answer", ""), _q.get("explain", "")):
                                size _fs_note
                                color "#6a8542"
                                line_leading _lead_note
                        elif store.ll_result == "retry":
                            text "（再想想。）":
                                size _fs_note
                                color "#8a8075"

            # ---- 底部导航 ----
            hbox:
                xfill True
                spacing 16
                if _prev:
                    textbutton "← 上一课" action Function(ll_open, _prev):
                        style "nb_tab_btn"
                        text_size _fs_btn
                        xalign 0.0
                else:
                    null
                null xfill True
                if _next:
                    textbutton "下一课 →" action Function(ll_open, _next):
                        style "nb_tab_btn"
                        text_size _fs_btn
                        xalign 1.0
                elif _last:
                    # 用独立交互暂时盖过讲义，返回时不跳过宿主剧情或手帐。
                    textbutton "木更津的挑战" action Function(renpy.call_in_new_context, "rc_graduation_from_notebook"):
                        style "nb_tab_btn"
                        text_size _fs_btn
                        text_color "#b8924a"
                        xalign 1.0

# ============================================================
# 逻辑课堂引导 toast（L3 首次打开时显示，三秒自动消失）
# ============================================================

screen ll_toast():
    """「手帐里多了本讲义」——克制提示，不吸引注意。"""

    tag ll_toast
    zorder 300

    if store.ll_toast_pending:
        frame:
            xalign 0.5
            ypos 90
            background Solid("#14100cee")
            padding (26, 14)
            text "（手帐里，多了一本《逻辑学讲义》。看不懂那些符号的话，可以翻一翻。）":
                size 20
                color "#a09588"
        timer 3.0 action SetVariable("ll_toast_pending", False)