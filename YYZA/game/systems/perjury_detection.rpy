# ============================================================================
# systems/perjury_detection.rpy —— 伪证系统
# 灵感：逆转裁判
# 证人会故意做伪证——识别出来，拍桌！
# ============================================================================
init offset = -3

# 正确证据（对照圣经 R09：保险柜覆灰是伪证，灰是撒上去的 → 密室根本不存在）
define CORRECT_EVIDENCE = "R09 覆灰是撒上去的"

# 证据列表（本作真实钥匙；圣经 L594：R09 须与 R10 合用才锚定人，这里先戳穿伪证本身）
define EVIDENCE_LIST = [
    "H21 保险柜覆灰均匀",
    "R09 覆灰是撒上去的",
    "R03 委托信冒名伪造",
    "R10 额发后的脸",
    "H15 断头台上的雾绘",
    "R25 几十亿分之一",
]

init python:
    def evidence_label(ev):
        # 玩家面只显示名称，不带线索编号（四不：无开发者术语）
        # 数据保留 'ID 名称' 便于溯源；清洗只发生在渲染层（同 hs_player_text 思路）
        parts = ev.split(" ", 1)
        return parts[1] if len(parts) > 1 else ev

    function_detected = False

    def perjury_present_evidence(evidence, review=False):
        """拿出证据戳穿这句伪证；错了不惩罚，停在这一层（圣经 A.3）"""
        global function_detected
        if not has(evidence.split()[0]) or (review and not has(CORRECT_EVIDENCE.split()[0])):
            return None
        if evidence == CORRECT_EVIDENCE:
            renpy.notify("⚡ 就是这一条——灰是撒上去的。所谓密室，根本不存在。")
            # 解锁对应的手法三态图（diagram_system）：覆灰撒放 + 备用钥匙复原，
            # 玩家刚戳穿伪证，立刻在图解里看到"均匀→扰动→复原"，形成闭环。
            if review:
                renpy.hide_screen("perjury_detection_screen")
                return None
            try:
                unlock_diagram("b4_ash_restore")
                unlock_diagram("b2_spare_key")
            except Exception:
                pass
            function_detected = True
            return True
        else:
            renpy.notify("…还戳不破。这句'密室成立'的假，到底是哪一条掀的？再想想。")


screen perjury_detection_screen(review=False):
    modal True
    zorder 100
    $ _perjury_close = Hide("perjury_detection_screen") if review else Return()
    key "K_ESCAPE" action _perjury_close
    add Solid("#1a1a1a")

    # QA164：字号、框距与证据格随系统字号档缩放；≤1.0 档保持 1.0 基线几何与字号。
    $ _pj_sc = pref_ui_scale()
    $ _pj_t = min(1.0, max(0.0, (_pj_sc - 1.0) / 0.75))
    $ _pj_fs_title = pref_fs(26, 20, 40)
    $ _pj_fs_sub = pref_fs(14, 11, 24)
    $ _pj_fs_head = pref_fs(18, 14, 31)
    $ _pj_fs_quote = pref_fs(18, 14, 31)
    $ _pj_fs_hint = pref_fs(14, 11, 24)
    $ _pj_fs_ev = pref_fs(15, 12, 26)
    $ _pj_fs_close = pref_fs(14, 11, 24)
    $ _pj_rule_w = 300 if _pj_sc <= 1.0 else int(round(300 + 140 * _pj_t))
    $ _pj_rule_y = 0.085 if _pj_sc <= 1.0 else 0.12
    $ _pj_sub_y = 0.115 if _pj_sc <= 1.0 else 0.15
    $ _pj_w = 900 if _pj_sc <= 1.0 else int(round(900 + 620 * _pj_t))
    $ _pj_pad_x = 25 if _pj_sc <= 1.0 else int(round(25 + 15 * _pj_t))
    $ _pj_pad_y = 25 if _pj_sc <= 1.0 else int(round(25 + 11 * _pj_t))
    $ _pj_pad = (_pj_pad_x, _pj_pad_y, _pj_pad_x, _pj_pad_y)
    $ _pj_gap = 15 if _pj_sc <= 1.0 else int(round(15 + 7 * _pj_t))
    $ _pj_h1 = 210 if _pj_sc <= 1.0 else int(round(210 + 70 * _pj_t))
    $ _pj_h2 = 260 if _pj_sc <= 1.0 else int(round(260 + 160 * _pj_t))
    $ _pj_y1 = 0.17 if _pj_sc <= 1.0 else 208
    $ _pj_a1 = 0.17 if _pj_sc <= 1.0 else 0
    $ _pj_y2 = 0.46 if _pj_sc <= 1.0 else (_pj_y1 + _pj_h1 + 22)
    $ _pj_a2 = 0.46 if _pj_sc <= 1.0 else 0
    $ _pj_grid_sp = 15 if _pj_sc <= 1.0 else int(round(15 + 9 * _pj_t))
    $ _pj_btn_w = 380 if _pj_sc <= 1.0 else int(round(380 + 320 * _pj_t))
    $ _pj_btn_h = 45 if _pj_sc <= 1.0 else int(round(45 + 23 * _pj_t))

    text "⚡ 这句证词里有假":
        xalign 0.5 yalign 0.05 size _pj_fs_title color "#cdbfa0" bold True
    add "#b8924a" xalign 0.5 yalign _pj_rule_y xsize _pj_rule_w ysize 1
    text "走到这一步，要先把'密室成立'这句假话戳穿":
        xalign 0.5 yalign _pj_sub_y size _pj_fs_sub color "#888"

    # 伪证（低层陈词里"密室成立"的说法）
    frame:
        xalign 0.5 ypos _pj_y1 yanchor _pj_a1 xsize _pj_w ysize _pj_h1 background "#2a2520" padding _pj_pad
        has vbox
        text "👤 上一层的陈词这么说：":
            size _pj_fs_head color "#cdbfa0" bold True
        null height _pj_gap
        text "\"保险柜覆灰均匀，没人动过——这是一间完美密室，外人不可能进出。\"":
            size _pj_fs_quote color "#f3e2bc" xalign 0.5
        null height _pj_gap
        text "（覆灰真的是'没人动过'吗？哪一条能掀了这句假？）":
            size _pj_fs_hint color "#888" xalign 0.5

    # 证据列表
    frame:
        xalign 0.5 ypos _pj_y2 yanchor _pj_a2 xsize _pj_w ysize _pj_h2 background "#2a2520" padding _pj_pad
        has vbox
        text "💼 你持有的证据：":
            size _pj_fs_head color "#cdbfa0" bold True
        null height _pj_gap
        grid 2 3:
            allow_underfull True
            spacing _pj_grid_sp
            for evidence in [e for e in EVIDENCE_LIST if has(e.split()[0])]:
                button:
                    id "perjury_evidence_" + evidence.split()[0]
                    action Function(perjury_present_evidence, evidence, review=review)
                    xsize _pj_btn_w ysize _pj_btn_h background "#3a3530" hover_background "#ff6b6b"
                    text evidence_label(evidence):
                        xalign 0.5 yalign 0.5 size _pj_fs_ev color "#f3e2bc"

    textbutton "关闭":
        action _perjury_close xalign 0.5 yalign 0.94 text_color "#888" text_size _pj_fs_close
