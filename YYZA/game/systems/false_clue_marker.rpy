# ============================================================================
# systems/false_clue_marker.rpy —— 错误前提污染推理（假线索标记）
# 灵感：The Roottrees are Dead
# 过早把两人连错，后续会冒出一条"看起来合理但其实是被误导"的假证据
# ============================================================================
init offset = -3

# 2026-10-02 换本作真实"被错误前提导出的假结论"
define FALSE_CLUES = [
    {"id": "fake1", "text": "日纱就是这家里的管家（假）", "reason": "垂着额发、没人真看清过脸的那个「日纱」，早就不在了。你把一个死人当成了活着的人。"},
    {"id": "fake2", "text": "密室是用机械手法从外面锁上的（假）", "reason": "你盯着门上的孔想机关。可孔细得穿不过承重的线——那扇门，压根就没锁过。"},
    {"id": "fake3", "text": "凶手藏在这家人或仆人里（假）", "reason": "你顺着木更津的指认找凶手。可覆灰是事后撒的，备用钥匙本在她手里——答案从一开始就不在那间密室里。"},
]

init python:
    def false_clue_review_ready():
        return getattr(store, "layer", 0) >= 6

screen false_clue_marker_screen():
    modal True
    zorder 100
    key "game_menu" action Hide("false_clue_marker_screen")
    add Solid("#1a1a1a")

    $ _fc_sc = pref_ui_scale()
    $ _fc_t = max(0.0, min((_fc_sc - 1.0) / 0.75, 1.0))
    $ _fc_fs_title = pref_fs(26, 20, 44)
    $ _fc_fs_sub = pref_fs(14, 11, 26)
    $ _fc_fs_head = pref_fs(18, 14, 32)
    $ _fc_fs_clue = pref_fs(16, 12, 30)
    $ _fc_fs_reason = pref_fs(13, 10, 24)
    $ _fc_fs_quote = pref_fs(14, 11, 26)
    $ _fc_fs_close = pref_fs(14, 11, 26)
    $ _fc_y_title = 0.05 if _fc_sc <= 1.0 else 0.035
    $ _fc_y_line = 0.085 if _fc_sc <= 1.0 else 0.088
    $ _fc_y_sub = 0.115 if _fc_sc <= 1.0 else 0.112
    $ _fc_y_frame = 0.2 if _fc_sc <= 1.0 else 0.5
    $ _fc_rule_w = 350 if _fc_sc <= 1.0 else int(round(350 + 120 * _fc_t))
    $ _fc_fw = 850 if _fc_sc <= 1.0 else int(round(850 + 390 * _fc_t))
    $ _fc_fh = 650 if _fc_sc <= 1.0 else int(round(650 + 110 * _fc_t))
    $ _fc_pad = 25 if _fc_sc <= 1.0 else int(round(25 + 15 * _fc_t))
    $ _fc_null = 20 if _fc_sc <= 1.0 else int(round(20 + 10 * _fc_t))
    $ _fc_sp = 15 if _fc_sc <= 1.0 else int(round(15 + 9 * _fc_t))
    $ _fc_cpad = 15 if _fc_sc <= 1.0 else int(round(15 + 9 * _fc_t))
    $ _fc_csp = 5 if _fc_sc <= 1.0 else int(round(5 + 5 * _fc_t))

    text "—— 被推翻的说法 ——":
        xalign 0.5 yalign _fc_y_title size _fc_fs_title color "#cdbfa0" bold True
    add "#b8924a" xalign 0.5 yalign _fc_y_line xsize _fc_rule_w ysize 1
    text "有些「真相」，是从一个错的前提推出来的。记下来，别再回头信它。":
        xalign 0.5 yalign _fc_y_sub size _fc_fs_sub color "#888"

    # 假线索列表
    frame:
        xalign 0.5 yalign _fc_y_frame xsize _fc_fw ysize _fc_fh background "#2a2520" padding (_fc_pad, _fc_pad, _fc_pad, _fc_pad)
        has vbox
        text "被推翻的说法：":
            size _fc_fs_head color "#cdbfa0" bold True
        null height _fc_null
        vbox spacing _fc_sp:
            for clue in (FALSE_CLUES if false_clue_review_ready() else []):
                frame:
                    xfill True background "#3a3530" padding (_fc_cpad, _fc_cpad, _fc_cpad, _fc_cpad)
                    vbox spacing _fc_csp:
                        text clue["text"]:
                            size _fc_fs_clue color "#ff8a8a" bold True
                        text clue["reason"]:
                            size _fc_fs_reason color "#aaa"

        null height _fc_null
        text "推理得越漂亮，前提要是错了，就错得越离谱。":
            size _fc_fs_quote color "#b8924a" xalign 0.5

    textbutton "关闭":
        action Hide("false_clue_marker_screen") xalign 0.5 yalign 0.94 text_color "#888" text_size _fc_fs_close
