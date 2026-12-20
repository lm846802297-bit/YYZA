# -*- coding: utf-8 -*-
# ============================================================================
# screens/locked_room_tree.rpy —— 麦卡托密室讲义 · 逐层排除（缺口④）
# ----------------------------------------------------------------------------
# 依据：原作麦卡托密室讲义（L6606–6634）＋真相圣经 L2；本手册 §4.3。
# 落点：在 layer_closure_report 的 L2「密室类型」之上，给玩家一棵逐层排除树，
#       亲手走到麦卡托的结论，而不是读他讲。不判对错。
# 交互：每层问一句，候选可「保留 / 排除 / 跳过」。
#       · 保留＝我觉得就是它（收入手帐判断）。
#       · 排除＝挑一条已获得的 H 当依据（已持有 H 为空则可直接排除，不卡死）。
# 接线：L2 结案文书提交后，剧本 call open_locked_room_tree("U-1")。
# ============================================================================

# 逐层排除（六常规 → 本作独有三类）
define LOCKED_ROOM_TREE = [
    {"step": 1, "ask": "第一道：门，真的是从里面锁上的吗？",
     "options": ["门其实没锁，是装成密室", "门确实从内锁上了"]},
    {"step": 2, "ask": "第二道：钥匙，能不能事后被送回？",
     "options": ["钥匙可从门外/机关送回", "钥匙始终在屋内，无法送回"]},
    {"step": 3, "ask": "第三道：除了门，还有别的出口吗？",
     "options": ["窗户/烟囱/暗道可出入", "所有出口都从内封死"]},
    {"step": 4, "ask": "第四道：尸体，是遇害当下就在那的吗？",
     "options": ["尸体被移动过/死后斩首伪装", "遇害现场就是发现现场"]},
    {"step": 5, "ask": "第五道（麦卡托的落点）：是不是目击者在心理上被操纵了？",
     "options": ["心理密室——证词本身做了手脚", "不存在心理误导"]},
    {"step": 6, "ask": "独有：这会不会是为照着某部小说布置出来的假密室？",
     "options": ["照着小说布置，密室是摆出来的", "和那十部小说无关"]},
    {"step": 7, "ask": "独有：这间密室的记录者，他自己可靠吗？",
     "options": ["叙述者在密室叙述里撒了谎", "叙述记录属实"]},
]


# 选一条已持有 H 作为"排除依据"的小屏
screen choose_h_for_eliminated(opt_text, available_H):
    modal True
    zorder 260
    key "K_ESCAPE" action Return(("none", None))
    # QA168：字号、弹窗宽与内边距随系统字号档缩放；≤1.0 档保持 1.0 基线。
    $ _ch_sc = pref_ui_scale()
    $ _ch_t = min(1.0, max(0.0, (_ch_sc - 1.0) / 0.75))
    $ _ch_fs_head = pref_fs(15, 12, 26)
    $ _ch_fs_btn = pref_fs(13, 10, 23)
    $ _ch_fs_note = pref_fs(12, 10, 21)
    $ _ch_fw = 560 if _ch_sc <= 1.0 else int(round(560 + 420 * _ch_t))
    $ _ch_pad = 24 if _ch_sc <= 1.0 else int(round(24 + 22 * _ch_t))
    $ _ch_padding = (_ch_pad, _ch_pad, _ch_pad, _ch_pad)
    $ _ch_sp = 10 if _ch_sc <= 1.0 else int(round(10 + 10 * _ch_t))
    $ _ch_bh = 10 if _ch_sc <= 1.0 else int(round(10 + 6 * _ch_t))
    $ _ch_bv = 5 if _ch_sc <= 1.0 else int(round(5 + 5 * _ch_t))
    $ _ch_bpad = (_ch_bh, _ch_bv, _ch_bh, _ch_bv)
    add Solid("#000000ee", xysize=(config.screen_width, config.screen_height))
    frame:
        xalign 0.5
        yalign 0.5
        xsize _ch_fw
        background "#1a1a1add"
        padding _ch_padding
        vbox:
            spacing _ch_sp
            text "排除「[opt_text]」——拿哪条现场作依据？":
                size _ch_fs_head
                color "#e0b8b8"
            if available_H:
                for h in available_H:
                    button:
                        action Return(("h", h))
                        background "#2a2520"
                        hover_background "#3a3530"
                        padding _ch_bpad
                        $ _htitle = (CLUES.get(h) or CLUES_H_NEW.get(h) or {}).get("title") or "一条线索"
                        text _htitle:
                            size _ch_fs_btn
                            color "#cdbfa0"
            else:
                text "（你手上还没有可用的现场，先凭直觉排除）":
                    size _ch_fs_note
                    color "#8b7355"
            button:
                action Return(("none", None))
                background "#3a3530"
                hover_background "#4a443c"
                padding _ch_bpad
                text "不挑了，就排除":
                    size _ch_fs_btn
                    color "#888"


# 主树屏：step / kept 由剧情 label 维护传入
screen locked_room_tree(unit_key, step, kept):
    modal True
    zorder 250
    add Solid("#0b0e14f2", xysize=(config.screen_width, config.screen_height))

    # QA168：字号、框宽、按钮内边距与间距随系统字号档缩放；≤1.0 档保持 1.0 基线。
    $ _lr_sc = pref_ui_scale()
    $ _lr_t = min(1.0, max(0.0, (_lr_sc - 1.0) / 0.75))
    $ _lr_fs_tag = pref_fs(12, 10, 21)
    $ _lr_fs_q = pref_fs(18, 14, 32)
    $ _lr_fs_btn = pref_fs(13, 10, 23)
    $ _lr_fs_opt = pref_fs(14, 11, 25)
    $ _lr_fs_note = pref_fs(11, 9, 19)
    $ _lr_fs_skip = pref_fs(12, 10, 21)
    $ _lr_fs_final = pref_fs(20, 15, 35)
    $ _lr_fs_keep = pref_fs(15, 12, 26)
    $ _lr_fs_empty = pref_fs(14, 11, 25)
    $ _lr_fs_done = pref_fs(14, 11, 25)
    $ _lr_fw = 720 if _lr_sc <= 1.0 else int(round(720 + 460 * _lr_t))
    $ _lr_pad = 30 if _lr_sc <= 1.0 else int(round(30 + 26 * _lr_t))
    $ _lr_padding = (_lr_pad, _lr_pad, _lr_pad, _lr_pad)
    $ _lr_sp = 14 if _lr_sc <= 1.0 else int(round(14 + 10 * _lr_t))
    $ _lr_hsp = 10 if _lr_sc <= 1.0 else int(round(10 + 8 * _lr_t))
    $ _lr_bh = 10 if _lr_sc <= 1.0 else int(round(10 + 6 * _lr_t))
    $ _lr_bv = 5 if _lr_sc <= 1.0 else int(round(5 + 5 * _lr_t))
    $ _lr_bpad = (_lr_bh, _lr_bv, _lr_bh, _lr_bv)
    $ _lr_null = 4 if _lr_sc <= 1.0 else int(round(4 + 4 * _lr_t))
    $ _lr_done_h = 18 if _lr_sc <= 1.0 else int(round(18 + 12 * _lr_t))
    $ _lr_done_v = 8 if _lr_sc <= 1.0 else int(round(8 + 12 * _lr_t))
    $ _lr_done_pad = (_lr_done_h, _lr_done_v, _lr_done_h, _lr_done_v)
    $ _lr_final_gap = 10 if _lr_sc <= 1.0 else int(round(10 + 8 * _lr_t))

    frame:
        xalign 0.5
        yalign 0.5
        xsize _lr_fw
        padding _lr_padding
        background "#1a1a1add"

        vbox:
            spacing _lr_sp

            if step < len(LOCKED_ROOM_TREE):
                key "K_ESCAPE" action Return(("skip", ""))
                $ node = LOCKED_ROOM_TREE[step]
                $ _lrt_auto = globals().get("_lrt_autopick", None)
                text "密室排查":
                    size _lr_fs_tag
                    color "#8b7355"
                text "[node['ask']]":
                    size _lr_fs_q
                    color "#f3e2bc"
                    bold True
                null height _lr_null

                if _lrt_auto:
                    timer 0.05 action Return(_lrt_auto(step, node)[0])
                else:
                    for opt in node["options"]:
                        hbox:
                            spacing _lr_hsp
                            button:
                                action Return(("keep", opt))
                                background "#3a4a3a"
                                hover_background "#4a5a4a"
                                padding _lr_bpad
                                text "保留它":
                                    size _lr_fs_btn
                                    color "#b8e0b8"
                            button:
                                action Return(("eliminate", opt))
                                background "#4a2a2a"
                                hover_background "#5a3a3a"
                                padding _lr_bpad
                                text "排除它":
                                    size _lr_fs_btn
                                    color "#e0b8b8"
                            text "[opt]":
                                size _lr_fs_opt
                                color "#cdbfa0"

                    text "（排除要挑一条现场作依据；保留不花。拿不准可先跳过这道）":
                        size _lr_fs_note
                        color "#6b5d48"
                    button:
                        action Return(("skip", ""))
                        background "#2a2520"
                        hover_background "#3a3530"
                        padding _lr_bpad
                        text "这道我还拿不准，跳过":
                            size _lr_fs_skip
                            color "#888"
            else:
                text "—— 你的密室判断 ——":
                    size _lr_fs_final
                    color "#f3e2bc"
                    bold True
                    xalign 0.5
                if kept:
                    for k in kept:
                        text "· [k]":
                            size _lr_fs_keep
                            color "#cdbfa0"
                else:
                    text "你暂时没有保留任何解释。这也是一种诚实。":
                        size _lr_fs_empty
                        color "#8b7355"
                        xalign 0.5
                null height _lr_final_gap
                button:
                    action Return(("done", list(kept)))
                    background "#8b7355"
                    hover_background "#a08565"
                    padding _lr_done_pad
                    xalign 0.5
                    text "把这个判断写进手帐":
                        size _lr_fs_done
                        color "#1a1a1a"
                        bold True


# 剧情 label：call open_locked_room_tree("U-1")
label open_locked_room_tree(unit_key):
    $ lrt_kept = []
    $ lrt_step = 0
    $ lrt_done = False
    $ lrt_evidence = []   # 被排除时用了哪些 H 作依据（留痕，不判对错）

    while not lrt_done:
        call screen locked_room_tree(unit_key, lrt_step, lrt_kept)
        $ _act = _return[0]

        if _act == "done":
            $ lrt_kept = _return[1]
            $ lrt_done = True

        elif _act == "keep":
            $ lrt_kept.append(_return[1])
            $ lrt_step += 1

        elif _act == "eliminate":
            $ _opt = _return[1]
            $ _avail = [c for c in store.collected if c and c[:1] == "H"]
            call screen choose_h_for_eliminated(_opt, _avail)
            if _return[0] == "h":
                $ lrt_evidence.append((_opt, _return[1]))
            $ lrt_step += 1

        else:   # skip
            $ lrt_step += 1

    # 把保留下来的解释 + 排除依据 H 一起留痕（E6 收据可回看；不判对错、不进现象 Flag 库）
    $ pb_record_judgment(unit_key, lrt_kept, lrt_evidence)
    centered "—— 你筛掉了那些不成立的密室；留下的，是你此刻相信的解释 ——"
    pause 2
    return
