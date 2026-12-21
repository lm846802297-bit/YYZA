# ============================================================================
# systems/testimony_reliability.rpy —— 诚实≠可信（玷污状态标签）
# 灵感：侦探杀 + 异病侦探
# 证词可信度四档：诚实可信/诚实但存疑/主动撒谎/包庇隐瞒
# ============================================================================
init offset = -3

# 回看只陈列当前存档已经读到的记录，不给证人贴结论。
define TESTIMONY_REVIEW = (
    ("H21", "保险柜的灰"),
    ("H24", "委托信"),
    ("H26", "两封信"),
)

init python:
    def testimony_review_entries():
        rows = []
        hidden = set(getattr(store, "hidden_clue_positions", None) or {})
        hidden.update(getattr(store, "hidden_clue_ids", ()) or ())
        hidden.difference_update(getattr(store, "clue_order", ()) or ())
        for key, name in TESTIMONY_REVIEW:
            if has(key) and key not in hidden:
                item = store.clue_meta.get(key, {})
                detail = item.get("text")
                if detail:
                    rows.append((item.get("title") or name, detail))
        return rows


screen testimony_reliability_screen():
    modal True
    zorder 250
    key "game_menu" action Hide("testimony_reliability_screen")
    add Solid("#1a1a1a", xysize=(config.screen_width, config.screen_height))

    $ _tr_sc = pref_ui_scale()
    $ _tr_t = max(0.0, min((_tr_sc - 1.0) / 0.75, 1.0))
    $ _tr_fs_title = pref_fs(26, 20, 44)
    $ _tr_fs_sub = pref_fs(14, 11, 26)
    $ _tr_fs_name = pref_fs(20, 15, 35)
    $ _tr_fs_detail = pref_fs(17, 13, 30)
    $ _tr_fs_close = pref_fs(14, 11, 26)
    $ _tr_y_title = 0.05 if _tr_sc <= 1.0 else 0.03
    $ _tr_y_line = 0.085 if _tr_sc <= 1.0 else 0.084
    $ _tr_y_sub = 0.115 if _tr_sc <= 1.0 else 0.105
    $ _tr_rule_w = 300 if _tr_sc <= 1.0 else int(round(300 + 120 * _tr_t))
    $ _tr_fw = 800 if _tr_sc <= 1.0 else int(round(800 + 520 * _tr_t))
    $ _tr_fh = 360 if _tr_sc <= 1.0 else int(round(360 + 280 * _tr_t))
    $ _tr_pad = 20 if _tr_sc <= 1.0 else int(round(20 + 16 * _tr_t))
    $ _tr_vsp = 16 if _tr_sc <= 1.0 else int(round(16 + 10 * _tr_t))

    text "证词回看":
        xalign 0.5 yalign _tr_y_title size _tr_fs_title color "#cdbfa0" bold True
    add "#b8924a" xalign 0.5 yalign _tr_y_line xsize _tr_rule_w ysize 1
    text "把说法和手里的记录放在一起，可信不可信，由你判断。":
        xalign 0.5 yalign _tr_y_sub size _tr_fs_sub color "#888"
    frame:
        xalign 0.5 yalign 0.40 xsize _tr_fw ysize _tr_fh background "#2a2520" padding (_tr_pad, _tr_pad, _tr_pad, _tr_pad)
        viewport:
            mousewheel True
            draggable True
            scrollbars "vertical"
            vbox:
                spacing _tr_vsp
                for name, detail in testimony_review_entries():
                    text name:
                        size _tr_fs_name color "#cdbfa0"
                    text detail:
                        substitute False
                        size _tr_fs_detail color "#f3e2bc"

    textbutton "关闭":
        action Hide("testimony_reliability_screen") xalign 0.5 yalign 0.94 text_color "#888" text_size _tr_fs_close
