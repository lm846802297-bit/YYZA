# ============================================================================
# systems/statement_flip.rpy —— 旧信息翻面引擎（M-7 / P1-D）
# ----------------------------------------------------------------------------
# 来源：《那种可能性早已料及》借鉴分析 §四 M-7 · §六 P1-D
# 数据：data/statement_flips.rpy（STATEMENT_FLIPS）
# 挂点：script/d4_sizuma.rpy · search_ossuary（开棺发放 H10 之后）
#
# ★ 一句话：让玩家**翻回手帐，重新读一遍那个刚被推翻的陈词**。
#   不给新线索，只给一次重读——命题一（主交互是重读不是搜证）的直接兑现。
#
# ⛔⛔ 五条铁律（改本文件前必读）
#   ① 【只陈述，不指路】批注只说"你重新读了一遍"，⛔ 不评价、不判对错、
#      不说该信哪个。文案禁用"矛盾／错误／应该／相反"等判定词（探针自动拦截）。
#   ② 【只读，不写】⛔ 绝不修改任何 Flag／线索／层门／hs_results。
#      本引擎是**演出**不是**判定**（与 rebuttal_audit 同源纪律）。
#   ③ 【不碰 N3】⛔ 挂点不得是 N3，不得替换 N3 任一分支（D.2b 三态节点）。
#   ④ 【静默】未持有对应线索 → 不显示、不提示、不计数（§0.5 第 0 档）。
#   ⑤ 【不提前揭晓】⛔ 挂点必须在该事实**已经发生之后**（本作＝开棺之后），
#      ⛔ 不得在陈词之前翻出（那等于提前把答案递给玩家，违反 MEMORY #25）。
# ============================================================================

## ---- 一次性标记：每条翻面本 run 只触发一次（避免重入段落时重复打断）----
## ⛔ 纯演出记账，不写线索／Flag／层门（铁律 ②）。
default sf_l1_done = False
default sf_l3_done = False   # [P2-c · 2026-10-13] 第 2 条翻面（L3 神之圣手 × R09）本 run 只触发一次
default sf_hiasa_done = False   # [P2-c 扩条 · 2026-10-14] 第 3 条翻面（日纱备用钥匙证词 × R09）本 run 只触发一次


init python:

    def sf_table():
        """取翻面注册表（延迟读取，避开 init 顺序问题）。"""
        return dict(getattr(store, "STATEMENT_FLIPS", None) or {})

    def sf_available(fid):
        """该翻面当前是否可用。

        条件：玩家**已持有** counter_clue（确实存在的现象层事实）。
        ⛔ 未持有 → 静默不可用（不提示、不计数，铁律 ④）。
        """
        _it = sf_table().get(fid)
        if not _it:
            return False
        _c = _it.get("counter_clue")
        if not _c:
            return False
        try:
            return bool(has(_c))
        except Exception:
            return False

    def sf_get(fid):
        """取一条翻面的完整内容（quote／counter／note），不持有则返回 None。

        ⛔ 只读：不改任何状态（铁律 ②）。
        """
        if not sf_available(fid):
            return None
        _it = sf_table().get(fid) or {}
        return {
            "fid": fid,
            "speaker": str(_it.get("speaker", "")),
            "context": str(_it.get("context", "")),
            "quote": str(_it.get("quote", "")),
            "quote_src": str(_it.get("quote_src", "")),
            "counter_text": str(_it.get("counter_text", "")),
            "counter_src": str(_it.get("counter_src", "")),
            "note": str(_it.get("note", "")),
        }

    def sf_available_ids():
        """当前可用的翻面 id 列表（UI 用它决定是否显示入口）。"""
        return sorted([_k for _k in sf_table().keys() if sf_available(_k)])


# ============================================================================
# Screen：旧信息翻面
#   · 上排：陈词者当时说过的话（只读呈现）
#   · 下排：玩家点「翻回手帐」后，显示与之冲突的那条现象 + 一句陈述批注
#   ⛔ 无任何对错判定、无计数、无奖励、无 Flag 写入。
# ============================================================================
screen statement_flip(fid):
    modal True
    zorder 100
    # QA105：补 ESC 出口，与「不翻 / 合上手帐」同语义（modal 屏原无键盘出口）。
    key "K_ESCAPE" action Return()

    default _sf_data = sf_get(fid)
    default _sf_flipped = False

    if _sf_data:
        # QA169：字号随系统字号档缩放；≤1.0 档保持基线几何，>1.0 档卡片放进滚动区，
        #        并将标题/上下文/按钮固定在上方与下方，长引文不再互挤或被屏幕裁掉。
        $ _sf_sc = pref_ui_scale()
        $ _sf_fs_title = pref_fs(26, 20, 46)
        $ _sf_fs_ctx = pref_fs(15, 12, 28)
        $ _sf_fs_head = pref_fs(17, 13, 30)
        $ _sf_fs_body = pref_fs(20, 15, 35)
        $ _sf_fs_note = pref_fs(17, 13, 30)
        $ _sf_fs_btn_main = pref_fs(22, 16, 38)
        $ _sf_fs_btn_close = pref_fs(20, 15, 38)
        $ _sf_fs_btn_alt = pref_fs(17, 13, 30)

        add Solid("#0a0806")

        $ _sf_ctx = _sf_data.get("context", "") if isinstance(_sf_data, dict) else ""

        if _sf_sc <= 1.0:
            text "◈ 旧信息翻面":
                xalign 0.5
                yalign 0.08
                size _sf_fs_title
                color "#cdbfa0"
                bold True

            # 🔴 Bug#58 修正：原 `text "[_sf_data[context]]"`——Ren'Py 文本插值**不支持裸 key 嵌套**
            #   （`context` 被当变量名 → NameError）→ d4 L1 翻面场景（d4_sizuma:830 主线必经）
            #   一 call 就崩。改用 $ 预取 + 简单插值（_screen_sweep_probe 实测命中）。
            text "[_sf_ctx]":
                xalign 0.5
                yalign 0.13
                size _sf_fs_ctx
                color "#8a8075"

            # ---- 上排：他当时说的话 ----
            frame:
                xalign 0.5
                yalign 0.24
                xsize 900
                background Solid("#1a140c")
                padding (20, 16)
                vbox:
                    spacing 8
                    text "{}（当时）".format(_sf_data["speaker"]):
                        size _sf_fs_head
                        color "#b8924a"
                        bold True
                    text _sf_data["quote"]:
                        size _sf_fs_body
                        color "#e8e0d0"

            # ---- 下排：翻面后 ----
            if _sf_flipped:
                frame:
                    xalign 0.5
                    yalign 0.52
                    xsize 900
                    background Solid("#141a1c")
                    padding (20, 16)
                    vbox:
                        spacing 8
                        text "你在手帐里翻到的那一条":
                            size _sf_fs_head
                            color "#7fb8b8"
                            bold True
                        text _sf_data["counter_text"]:
                            size _sf_fs_body
                            color "#e8e0d0"
                        null height 6
                        text _sf_data["note"]:
                            size _sf_fs_note
                            color "#9a9285"

                textbutton "合上手帐":
                    xalign 0.5
                    yalign 0.88
                    action Return()
                    text_color "#cdbfa0"
                    text_size _sf_fs_btn_close
            else:
                textbutton "翻回手帐":
                    xalign 0.5
                    yalign 0.72
                    action SetScreenVariable("_sf_flipped", True)
                    text_color "#cdbfa0"
                    text_size _sf_fs_btn_main

                textbutton "（不翻）":
                    xalign 0.5
                    yalign 0.82
                    action Return()
                    text_color "#888"
                    text_size _sf_fs_btn_alt
        else:
            $ _sf_t = min(1.0, max(0.0, (_sf_sc - 1.0) / 0.75))
            $ _sf_w = int(round(900 + 300 * _sf_t))
            $ _sf_pad_h = int(round(20 + 14 * _sf_t))
            $ _sf_pad_v = int(round(16 + 12 * _sf_t))
            $ _sf_padding = (_sf_pad_h, _sf_pad_v, _sf_pad_h, _sf_pad_v)
            $ _sf_sp = int(round(8 + 6 * _sf_t))
            $ _sf_card_sp = int(round(10 + 8 * _sf_t))
            $ _sf_null = int(round(6 + 4 * _sf_t))
            $ _sf_H = int(config.screen_height)
            $ _sf_title_y = 18
            $ _sf_ctx_y = 18 + int(round(34 * _sf_sc))
            $ _sf_vp_y = _sf_ctx_y + int(round(_sf_fs_ctx * 1.3)) + 12
            $ _sf_vp_max = _sf_H - _sf_vp_y - int(round(160 + 70 * _sf_t))
            $ _sf_inner_w = max(100, _sf_w - 2 * _sf_pad_h - 32)
            $ _sf_head_lh = int(round(_sf_fs_head * 1.5 + 6))
            $ _sf_body_lh = int(round(_sf_fs_body * 1.5 + 6))
            $ _sf_note_lh = int(round(_sf_fs_note * 1.5 + 6))
            $ _sf_quote = str(_sf_data.get("quote", ""))
            $ _sf_counter = str(_sf_data.get("counter_text", ""))
            $ _sf_note = str(_sf_data.get("note", ""))
            $ _sf_cpl = max(10, int(_sf_inner_w / max(1.0, _sf_fs_body * 1.02)))
            $ _sf_note_cpl = max(10, int(_sf_inner_w / max(1.0, _sf_fs_note * 1.02)))
            $ _sf_quote_lines = max(1, (len(_sf_quote) + _sf_cpl - 1) // _sf_cpl)
            $ _sf_counter_lines = max(1, (len(_sf_counter) + _sf_cpl - 1) // _sf_cpl)
            $ _sf_note_lines = max(1, (len(_sf_note) + _sf_note_cpl - 1) // _sf_note_cpl)
            $ _sf_top_h = 2 * _sf_pad_v + _sf_head_lh + _sf_sp + _sf_quote_lines * _sf_body_lh
            $ _sf_bot_h = 2 * _sf_pad_v + _sf_head_lh + _sf_sp + _sf_counter_lines * _sf_body_lh + _sf_sp + _sf_null + _sf_sp + _sf_note_lines * _sf_note_lh
            $ _sf_content_h = _sf_top_h + ((_sf_card_sp + _sf_bot_h) if _sf_flipped else 0)
            $ _sf_need_scroll = _sf_content_h > _sf_vp_max

            text "◈ 旧信息翻面":
                xalign 0.5
                ypos _sf_title_y
                size _sf_fs_title
                color "#cdbfa0"
                bold True

            text "[_sf_ctx]":
                xalign 0.5
                ypos _sf_ctx_y
                size _sf_fs_ctx
                color "#8a8075"

            if _sf_need_scroll:
                viewport:
                    xalign 0.5
                    ypos _sf_vp_y
                    xsize _sf_w
                    ysize _sf_vp_max
                    mousewheel True
                    draggable True
                    scrollbars "vertical"
                    vbox:
                        xfill True
                        spacing _sf_card_sp

                        frame:
                            xfill True
                            background Solid("#1a140c")
                            padding _sf_padding
                            vbox:
                                spacing _sf_sp
                                text "{}（当时）".format(_sf_data["speaker"]):
                                    size _sf_fs_head
                                    color "#b8924a"
                                    bold True
                                text _sf_data["quote"]:
                                    size _sf_fs_body
                                    color "#e8e0d0"

                        if _sf_flipped:
                            frame:
                                xfill True
                                background Solid("#141a1c")
                                padding _sf_padding
                                vbox:
                                    spacing _sf_sp
                                    text "你在手帐里翻到的那一条":
                                        size _sf_fs_head
                                        color "#7fb8b8"
                                        bold True
                                    text _sf_data["counter_text"]:
                                        size _sf_fs_body
                                        color "#e8e0d0"
                                    null height _sf_null
                                    text _sf_data["note"]:
                                        size _sf_fs_note
                                        color "#9a9285"
            else:
                vbox:
                    xalign 0.5
                    ypos _sf_vp_y
                    xsize _sf_w
                    spacing _sf_card_sp

                    frame:
                        xfill True
                        background Solid("#1a140c")
                        padding _sf_padding
                        vbox:
                            spacing _sf_sp
                            text "{}（当时）".format(_sf_data["speaker"]):
                                size _sf_fs_head
                                color "#b8924a"
                                bold True
                            text _sf_data["quote"]:
                                size _sf_fs_body
                                color "#e8e0d0"

                    if _sf_flipped:
                        frame:
                            xfill True
                            background Solid("#141a1c")
                            padding _sf_padding
                            vbox:
                                spacing _sf_sp
                                text "你在手帐里翻到的那一条":
                                    size _sf_fs_head
                                    color "#7fb8b8"
                                    bold True
                                text _sf_data["counter_text"]:
                                    size _sf_fs_body
                                    color "#e8e0d0"
                                null height _sf_null
                                text _sf_data["note"]:
                                    size _sf_fs_note
                                    color "#9a9285"

            if _sf_flipped:
                textbutton "合上手帐":
                    xalign 0.5
                    yalign 1.0
                    yoffset -14
                    action Return()
                    text_color "#cdbfa0"
                    text_size _sf_fs_btn_close
            else:
                vbox:
                    xalign 0.5
                    yalign 1.0
                    yoffset -12
                    spacing 6
                    textbutton "翻回手帐":
                        xalign 0.5
                        action SetScreenVariable("_sf_flipped", True)
                        text_color "#cdbfa0"
                        text_size _sf_fs_btn_main
                    textbutton "（不翻）":
                        xalign 0.5
                        action Return()
                        text_color "#888"
                        text_size _sf_fs_btn_alt


# ============================================================================
# Label：供剧本 call（唯一入口，保证挂点可控）
# ============================================================================
label statement_flip_scene(fid):
    if sf_available(fid):
        call screen statement_flip(fid)
    return
