# -*- coding: utf-8 -*-
# 物证前后对照：只读抽屉子屏。

init python:
    renpy.music.register_channel("evidence_preview", mixer="music", loop=True)
    _evidence_preview_music_pause = None

    def evidence_chain_entries():
        return [entry for entry in EVIDENCE_CHAINS if all(has(cid) for cid in entry["requires"])]

    def evidence_chain_states(entry):
        return [state for state in entry["states"]
                if layer >= state.get("unlock_layer", 0)
                and all(has(cid) for cid in state.get("requires", ()))]

    def evidence_chain_stop():
        global _evidence_preview_music_pause
        renpy.music.stop(channel="evidence_preview", fadeout=0)
        if _evidence_preview_music_pause is not None:
            renpy.music.set_pause(_evidence_preview_music_pause, channel="music")
            _evidence_preview_music_pause = None

    def evidence_chain_play(path):
        global _evidence_preview_music_pause
        if not renpy.loadable(path):
            return
        if _evidence_preview_music_pause is None:
            _evidence_preview_music_pause = renpy.music.get_pause(channel="music")
        renpy.music.set_pause(True, channel="music")
        renpy.music.play(path, channel="evidence_preview", loop=True, fadeout=0)

screen evidence_chain_screen():
    modal True
    zorder 251
    default selected_id = None
    $ entries = evidence_chain_entries()
    $ entry = next((item for item in entries if item["id"] == selected_id), entries[0] if entries else None)
    # QA167：字号、栏宽与内边距随系统字号档缩放；≤1.0 档保持 1.0 基线。
    $ _ec_sc = pref_ui_scale()
    $ _ec_t = min(1.0, max(0.0, (_ec_sc - 1.0) / 0.75))
    $ _ec_fs_title = pref_fs(24, 18, 42)
    $ _ec_fs_item = pref_fs(16, 12, 28)
    $ _ec_fs_state = pref_fs(17, 13, 30)
    $ _ec_fs_btn = pref_fs(14, 11, 25)
    $ _ec_fw = 940 if _ec_sc <= 1.0 else int(round(940 + 560 * _ec_t))
    $ _ec_pad_h = 26 if _ec_sc <= 1.0 else int(round(26 + 14 * _ec_t))
    $ _ec_pad_v = 20 if _ec_sc <= 1.0 else int(round(20 + 12 * _ec_t))
    $ _ec_pad = (_ec_pad_h, _ec_pad_v, _ec_pad_h, _ec_pad_v)
    $ _ec_sp = 14 if _ec_sc <= 1.0 else int(round(14 + 8 * _ec_t))
    $ _ec_hsp = 18 if _ec_sc <= 1.0 else int(round(18 + 8 * _ec_t))
    $ _ec_lsp = 8 if _ec_sc <= 1.0 else int(round(8 + 5 * _ec_t))
    $ _ec_rsp = 12 if _ec_sc <= 1.0 else int(round(12 + 6 * _ec_t))
    $ _ec_aud_sp = 16 if _ec_sc <= 1.0 else int(round(16 + 10 * _ec_t))
    $ _ec_lw = 240 if _ec_sc <= 1.0 else int(round(240 + 140 * _ec_t))
    $ _ec_rw = 600 if _ec_sc <= 1.0 else int(round(600 + 360 * _ec_t))
    $ _ec_h = 420 if _ec_sc <= 1.0 else int(round(420 + 220 * _ec_t))
    $ _ec_lp = 12 if _ec_sc <= 1.0 else int(round(12 + 8 * _ec_t))
    $ _ec_lpad = (_ec_lp, _ec_lp, _ec_lp, _ec_lp)
    $ _ec_rpad_h = 16 if _ec_sc <= 1.0 else int(round(16 + 8 * _ec_t))
    $ _ec_rpad_v = 14 if _ec_sc <= 1.0 else int(round(14 + 6 * _ec_t))
    $ _ec_rpad = (_ec_rpad_h, _ec_rpad_v, _ec_rpad_h, _ec_rpad_v)
    $ _ec_item_pad_h = 10 if _ec_sc <= 1.0 else int(round(10 + 4 * _ec_t))
    $ _ec_item_pad_v = 8 if _ec_sc <= 1.0 else int(round(8 + 3 * _ec_t))
    $ _ec_item_pad = (_ec_item_pad_h, _ec_item_pad_v, _ec_item_pad_h, _ec_item_pad_v)
    $ _ec_view_h = 330 if _ec_sc <= 1.0 else int(round(330 + 200 * _ec_t))
    $ _ec_line_w = 280 if _ec_sc <= 1.0 else int(round(280 + 100 * _ec_t))

    key "game_menu" action [Function(evidence_chain_stop), Hide("evidence_chain_screen")]
    on "hide" action Function(evidence_chain_stop, _update_screens=False)
    on "replaced" action Function(evidence_chain_stop, _update_screens=False)
    add Solid("#0e0c08f2")

    frame:
        align (0.5, 0.5)
        xsize _ec_fw
        background "#1a1712"
        padding _ec_pad

        vbox:
            spacing _ec_sp
            xalign 0.5
            text "物证 · 它们后来怎么样了":
                size _ec_fs_title color "#cdbfa0" bold True xalign 0.5
            add "#8b7355" xalign 0.5 xsize _ec_line_w ysize 1

            if entry:
                hbox:
                    spacing _ec_hsp

                    frame:
                        xsize _ec_lw
                        ysize _ec_h
                        background "#241f18"
                        padding _ec_lpad
                        viewport:
                            mousewheel True
                            draggable True
                            scrollbars "vertical"
                            vbox:
                                spacing _ec_lsp
                                for item in entries:
                                    textbutton item["name"]:
                                        action [Function(evidence_chain_stop), SetScreenVariable("selected_id", item["id"])]
                                        selected item["id"] == entry["id"]
                                        xfill True
                                        padding _ec_item_pad
                                        background "#332d24"
                                        hover_background "#4a3f2c"
                                        selected_background "#4a3f2c"
                                        text_size _ec_fs_item text_color "#cdbfa0"

                    frame:
                        xsize _ec_rw
                        ysize _ec_h
                        background "#241f18"
                        padding _ec_rpad

                        vbox:
                            spacing _ec_rsp
                            viewport:
                                ysize _ec_view_h
                                mousewheel True
                                draggable True
                                scrollbars "vertical"
                                vbox:
                                    spacing _ec_rsp
                                    for state in evidence_chain_states(entry):
                                        text ("· " + state["text"]) size _ec_fs_state color "#c9bfa8"

                            if entry["id"] == "lp_record":
                                hbox:
                                    spacing _ec_aud_sp
                                    xalign 0.5
                                    if renpy.loadable("audio/bgm/bgm_schubert_tod.ogg"):
                                        textbutton "放 A 面 · 死神与少女":
                                            action Function(evidence_chain_play, "audio/bgm/bgm_schubert_tod.ogg")
                                            text_color "#b8924a" text_size _ec_fs_btn
                                    if renpy.loadable("audio/bgm/bgm_dvorak_american.flac"):
                                        textbutton "放 B 面 · 美国":
                                            action Function(evidence_chain_play, "audio/bgm/bgm_dvorak_american.flac")
                                            text_color "#b8924a" text_size _ec_fs_btn
                                    textbutton "停下":
                                        action Function(evidence_chain_stop)
                                        text_color "#888" text_size _ec_fs_btn

            textbutton "合上":
                action [Function(evidence_chain_stop), Hide("evidence_chain_screen")]
                text_color "#8b7355" text_size _ec_fs_btn xalign 0.5
