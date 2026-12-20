# ============================================================================
# systems/achievement_system.rpy —— 成就系统
# 收集R钥匙、解锁周目、完成谜题、走完结局都会解锁成就
# ----------------------------------------------------------------------------
# 2026-12-10 扩充（专业对标 · 成就扩充）：
#   ① 主成就 11 → 17：新增「落幕／走不回来的路／第一眼／翻开的手／另一座村庄／
#      自己拆自己」；每条都在真实路径上有触发点（flags／gallery／notebook_3d／
#      nohu_explore／player_behavior），⛔ 无空挂条目。
#   ② 成就屏改「只列已解锁」——宪法 C3 零分母：⛔ 不摆未解锁位、⛔ 不给 x/N、
#      ⛔ 不写「还剩」。玩家看到的就是自己留下的痕迹。
#   ③ 并入推理成就（systems/hypothesis_system.rpy 的 _ACHIEVEMENT_DEFS，本周目足迹），
#      与主成就（跨周目累计）分栏；⛔ 不复制其数据表，避免两处漂移。
# ============================================================================
init offset = -3

# 成就列表（顺序＝成就屏上屏顺序）
define ACHIEVEMENTS = [
    {"id": "first_clue", "name": "初来乍到", "desc": "收集第一条线索"},
    {"id": "first_speech", "name": "摆上桌", "desc": "第一次把自己的推理摆到台面上"},
    {"id": "five_rkeys", "name": "小有斩获", "desc": "收集5条推理钥匙"},
    {"id": "ten_rkeys", "name": "推理专家", "desc": "收集10条推理钥匙"},
    {"id": "first_week2", "name": "二周目玩家", "desc": "解锁二周目"},
    {"id": "first_week3", "name": "三周目玩家", "desc": "解锁三周目"},
    {"id": "finish_l1", "name": "推开门", "desc": "把这一路的疑问逐一理清"},
    {"id": "finish_l3", "name": "再往深处", "desc": "把更深处留下的疑问也理清"},
    {"id": "triple_verify", "name": "三人成组", "desc": "完成第一次三人成组验证"},
    {"id": "bookmark_added", "name": "标记狂人", "desc": "添加第一个书签"},
    {"id": "graduated", "name": "毕业啦", "desc": "通过毕业考试"},
    {"id": "first_ending", "name": "落幕", "desc": "第一次迎来一个结局"},
    {"id": "first_bad_end", "name": "走不回来的路", "desc": "第一次走进走不回来的那一条"},
    {"id": "first_cg", "name": "第一眼", "desc": "第一次在档案里留下一幅画"},
    {"id": "journal_open", "name": "翻开的手", "desc": "第一次翻开手账"},
    {"id": "nohu_first", "name": "另一座村庄", "desc": "第一次在野户村走到一段路的尽头"},
    {"id": "self_overturn", "name": "自己拆自己", "desc": "第一次推翻自己先前的结论"},
]

# ⛔ 宪法 C1 不剧透：这三条推理成就的 desc 直指核心反转，
#   成就屏只显示名字、不显示描述（解锁 toast 仍走 hypothesis_system 原文）。
define HS_ACHV_DESC_MASK = ("awakened_reader", "sacrificer", "complicit_reader")

default persistent.unlocked_achievements = []

init python:
    def unlock_achievement(achievement_id):
        """解锁成就（幂等；persistent 跨周目/重开保留）。"""
        # 找到对应成就
        for ach in ACHIEVEMENTS:
            if ach["id"] == achievement_id:
                if achievement_id not in persistent.unlocked_achievements:
                    persistent.unlocked_achievements.append(achievement_id)
                    renpy.notify("🏆 记下了一笔：" + ach["name"])
                return

    def achievement_view_main():
        """已解锁的主成就（⛔ 未解锁不入列——零分母 C3）。"""
        _un = getattr(persistent, "unlocked_achievements", None) or []
        return [a for a in ACHIEVEMENTS if a["id"] in _un]

    def achievement_view_hypothesis():
        """已解锁的推理成就 [(name, desc)]；数据表在 hypothesis_system，⛔ 不在此复制。"""
        _defs = getattr(store, "_ACHIEVEMENT_DEFS", None) or {}
        _un = getattr(store, "hs_achievements", None) or {}
        _out = []
        for _k in _defs:
            if _k in _un:
                _desc = "" if _k in HS_ACHV_DESC_MASK else _defs[_k].get("desc", "")
                _out.append((hs_player_title(_defs[_k].get("name") or "一项成就"), _desc))
        return _out


screen achievement_system_screen():

    modal True
    zorder 100

    key "K_ESCAPE" action Hide("achievement_system_screen")

    # QA168：字号、框宽高、卡片与间距随系统字号档缩放；≤1.0 档保留原字号，
    #        并将标题/副题/成就框重新排布，修掉生产 1.0 档标题被成就框遮住的既有重叠。
    $ _ach_sc = pref_ui_scale()
    $ _ach_t = min(1.0, max(0.0, (_ach_sc - 1.0) / 0.75))
    $ _ach_fs_title = pref_fs(26, 20, 46)
    $ _ach_fs_sub = pref_fs(14, 11, 25)
    $ _ach_fs_group = pref_fs(15, 12, 26)
    $ _ach_fs_name = pref_fs(16, 13, 28)
    $ _ach_fs_desc = pref_fs(13, 11, 23)
    $ _ach_fs_icon = pref_fs(16, 13, 28)
    $ _ach_fs_empty = pref_fs(16, 13, 28)
    $ _ach_fs_close = pref_fs(14, 11, 25)
    $ _ach_fw = 940 if _ach_sc <= 1.0 else int(round(940 + 420 * _ach_t))
    $ _ach_fh = 660 if _ach_sc <= 1.0 else int(round(660 + 100 * _ach_t))
    $ _ach_y_title = 0.035 if _ach_sc <= 1.0 else 0.028
    $ _ach_y_line = 0.085 if _ach_sc <= 1.0 else 0.088
    $ _ach_y_sub = 0.115 if _ach_sc <= 1.0 else 0.121
    $ _ach_y_frame = 0.36 if _ach_sc <= 1.0 else 0.53
    $ _ach_pad_h = 24 if _ach_sc <= 1.0 else int(round(24 + 16 * _ach_t))
    $ _ach_pad_v = 20 if _ach_sc <= 1.0 else int(round(20 + 16 * _ach_t))
    $ _ach_padding = (_ach_pad_h, _ach_pad_v, _ach_pad_h, _ach_pad_v)
    $ _ach_vsp = 12 if _ach_sc <= 1.0 else int(round(12 + 8 * _ach_t))
    $ _ach_hsp = 12 if _ach_sc <= 1.0 else int(round(12 + 8 * _ach_t))
    $ _ach_card_vsp = 2 if _ach_sc <= 1.0 else int(round(2 + 2 * _ach_t))
    $ _ach_card_h = 12 if _ach_sc <= 1.0 else int(round(12 + 8 * _ach_t))
    $ _ach_card_v = 10 if _ach_sc <= 1.0 else int(round(10 + 8 * _ach_t))
    $ _ach_card_pad = (_ach_card_h, _ach_card_v, _ach_card_h, _ach_card_v)
    $ _ach_line_w = 200 if _ach_sc <= 1.0 else int(round(200 + 100 * _ach_t))
    $ _ach_group_off = 0 if _ach_sc <= 1.0 else int(round(8 * _ach_t))

    add Solid("#1a1a1a")

    text "🏆 成就":
        xalign 0.5
        yalign _ach_y_title
        size _ach_fs_title
        color "#cdbfa0"
        bold True

    add "#b8924a" xalign 0.5 yalign _ach_y_line xsize _ach_line_w ysize 1

    # 🔴 宪法 C3 零分母：⛔ 不显示已解锁数 / 总数 / 缺口。
    text "🏆 成就——你在这座宅子里留下的痕迹":
        xalign 0.5
        yalign _ach_y_sub
        size _ach_fs_sub
        color "#888"

    frame:
        xalign 0.5
        yalign _ach_y_frame
        xsize _ach_fw
        ysize _ach_fh
        background "#2a2520"
        padding _ach_padding

        viewport:
            mousewheel True
            draggable True
            scrollbars "vertical"

            vbox:
                spacing _ach_vsp
                xfill True

                $ _ach_main = achievement_view_main()
                $ _ach_hs = achievement_view_hypothesis()

                if not _ach_main and not _ach_hs:
                    text "还没有留下痕迹。":
                        size _ach_fs_empty
                        color "#8a8071"
                        xalign 0.5

                if _ach_main:
                    text "宅邸 · 跨周目":
                        size _ach_fs_group
                        color "#b8924a"
                        bold True

                    for _a in _ach_main:
                        frame:
                            xfill True
                            background "#3a3530"
                            padding _ach_card_pad
                            hbox:
                                spacing _ach_hsp
                                text "◆" size _ach_fs_icon color "#b8924a"
                                vbox:
                                    spacing _ach_card_vsp
                                    text _(_a["name"]):
                                        size _ach_fs_name
                                        color "#f3e2bc"
                                        bold True
                                    text _(_a["desc"]):
                                        size _ach_fs_desc
                                        color "#9a9284"

                if _ach_hs:
                    text "推理 · 本周目":
                        size _ach_fs_group
                        color "#b8924a"
                        bold True
                        yoffset _ach_group_off

                    for _hn, _hd in _ach_hs:
                        frame:
                            xfill True
                            background "#3a3530"
                            padding _ach_card_pad
                            hbox:
                                spacing _ach_hsp
                                text "◇" size _ach_fs_icon color "#8b7355"
                                vbox:
                                    spacing _ach_card_vsp
                                    text _(_hn):
                                        size _ach_fs_name
                                        color "#f3e2bc"
                                        bold True
                                    text _(_hd):
                                        size _ach_fs_desc
                                        color "#9a9284"

    textbutton "关闭":
        action Hide("achievement_system_screen")
        xalign 0.5
        yalign 0.95
        text_color "#888"
        text_size _ach_fs_close
