# ============================================================================
# 侦探信箱：只读回看本档已读正文或已见信封；不发送书信、不授线索。
# ============================================================================
init offset = -3

define LETTER_OFFICE_ENTRIES = (
    ("H24", "白色的委托信", (
        "十二月二日上午十点来我住处，有事与你商议。",
        "署名：今镜伊都。",
    )),
    ("H25", "剪贴的恐吓信", (
        "苍鸦城中潜伏着死神。切勿靠近！",
        "文字剪自报纸，字的大小和字体各不相同。",
    )),
    ("H29", "未拆的信", (
        "信封上写着「河原町祗圆先生」。",
        "这封信没有拆开。",
    )),
)

init python:
    def letter_office_entries():
        return tuple(entry for entry in LETTER_OFFICE_ENTRIES if has(entry[0]))

screen letter_office_screen(story=False):
    modal True
    zorder 251
    $ _exit = Return() if story else Hide("letter_office_screen")
    $ _entries = letter_office_entries()
    $ _lo_t = max(0.0, min(1.0, (pref_ui_scale() - 1.0) / 0.75))
    $ _lo_w = int(round(760 + 360 * _lo_t))
    $ _lo_px = int(round(36 + 18 * _lo_t))
    $ _lo_py = int(round(28 + 16 * _lo_t))
    $ _lo_gap = int(round(16 + 10 * _lo_t))
    $ _lo_inner_w = _lo_w - 2 * _lo_px
    $ _lo_btn_px = int(round(16 + 8 * _lo_t))
    $ _lo_btn_py = int(round(12 + 6 * _lo_t))
    key "game_menu" action _exit
    add Solid("#100e0bf7")

    frame:
        align (0.5, 0.5)
        xsize _lo_w
        background "#211c16"
        padding (_lo_px, _lo_py, _lo_px, _lo_py)

        vbox:
            spacing _lo_gap
            text "侦探信箱" size pref_fs(30, 23, 52) color "#dfd0ae" bold True
            add Solid("#8b7355") xsize _lo_inner_w ysize 1
            for _cid, _title, _paragraphs in _entries:
                textbutton _title:
                    id ('letter_entry_' + _cid)
                    action ShowTransient("letter_conversation_screen", cid=_cid, _zorder=252)
                    xfill True
                    padding (_lo_btn_px, _lo_btn_py, _lo_btn_px, _lo_btn_py)
                    background "#332b21"
                    hover_background "#493b29"
                    text_color "#dfd0ae"
                    text_size pref_fs(21, 16, 37)
            if has("H24") and has("H25") and has("H26"):
                text "手帐记着：两封信几乎同时送到。" size pref_fs(18, 14, 32) color "#b9a482" id "letter_coincidence"
            textbutton "收起信件":
                action _exit
                xalign 1.0
                text_color "#cdbfa0"
                text_size pref_fs(19, 14, 34)

screen letter_conversation_screen(cid):
    modal True
    zorder 252
    $ _entry = next((item for item in letter_office_entries() if item[0] == cid), None)
    $ _lc_t = max(0.0, min(1.0, (pref_ui_scale() - 1.0) / 0.75))
    $ _lc_w = int(round(780 + 380 * _lc_t))
    $ _lc_px = int(round(40 + 20 * _lc_t))
    $ _lc_py = int(round(32 + 16 * _lc_t))
    $ _lc_gap = int(round(18 + 10 * _lc_t))
    $ _lc_inner_w = _lc_w - 2 * _lc_px
    key "game_menu" action Hide("letter_conversation_screen")
    add Solid("#100e0bf7")

    frame:
        align (0.5, 0.5)
        xsize _lc_w
        background "#e8dcc4"
        padding (_lc_px, _lc_py, _lc_px, _lc_py)

        vbox:
            spacing _lc_gap
            if _entry is not None:
                text _entry[1] size pref_fs(28, 21, 49) color "#372a1b" bold True
                add Solid("#a48a60") xsize _lc_inner_w ysize 1
                for _i, _paragraph in enumerate(_entry[2]):
                    text _paragraph size pref_fs(23, 18, 40) color "#33291e" id ("letter_body_%d" % _i)
            textbutton "返回信箱列表":
                action Hide("letter_conversation_screen")
                xalign 1.0
                text_color "#59452b"
                text_hover_color "#8b542b"
                text_size pref_fs(19, 14, 34)
