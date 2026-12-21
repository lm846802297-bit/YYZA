# ============================================================================
# systems/sci_occult_dual.rpy —— 科学/灵异双路线互补
# ----------------------------------------------------------------------------
# 灵感：流行之神
# 同一个怪现象，用科学解释说得通，用灵异解释也说得通
# 一周目香月=科学视角，二周目麦卡托=灵异视角，三周目=完整真相
# ============================================================================
init offset = -3


# ============================================================================
# 数据：H现象的双路线文案
# ============================================================================
# 2026-10-02 玩家化：同一现场三种看法，口语，不用"层/比拟"等黑话
define DUAL_H_DESCRIPTIONS = {
    "H01": {
        "scientific": "现场给人反锁的印象。不过，单凭门关着，还不能判断它是怎么关上的。",
        "occult": "这反锁的门，倒像是故意做给人看的。整起命案不像偷偷摸摸干的，倒像一场演给你看的戏。",
        "complete": "再想想保险柜：那层灰覆得太匀了。它未必能证明备用钥匙一直没人碰过。",
    },
    "H02": {
        "scientific": "伊都的头颅被发现时，不在自己的尸身旁。",
        "occult": "可头偏偏被摆在最显眼的地方。这不是藏尸——是故意让人看见，像在摆一出戏的场面。",
        "complete": "发现头颅的位置，不一定是遇害的位置。先把这两处各自记清。",
    },
    "H12": {
        "scientific": "矮桌上摆着一张唱片。头颅就在唱片上。",
        "occult": "可这姿势摆得太巧了——不像是随手丢的，倒像是照着哪本侦探小说里的场面摆出来的。",
        "complete": "额发之后的那张脸，可以和肖像画再对照一次。",
    },
}


# 现场 → 该现场可「换个眼光」看的那条 H 现象（2026-10-30 接入用）
#   ⛔ 只挂有双路线文案的三个现场；其余现场无此按钮（不显示空按钮）
define DUAL_SCENE_TO_H = {
    "moon_room":  "H01",
    "hisae_room": "H12",
}


# ============================================================================
# 状态：当前视角
# ============================================================================
default current_view_mode = "scientific"  # scientific / occult / complete


# ============================================================================
# 函数：获取H现象的描述
# ============================================================================
init python:
    def _dual_active_week():
        return getattr(store, "week_count", 1) or 1

    def dual_complete_available(flag_id=None):
        if _dual_active_week() < 3:
            return False
        # 看穿档只在当前存档已取得该现场的对应证据时开放。
        available = {
            "H01": ("H21", "R09"),
            "H12": ("H12", "R10"),
        }
        if flag_id is None:
            return any(all(has(key) for key in needs) for needs in available.values())
        needed = available.get(flag_id, ())
        return bool(needed) and all(has(key) for key in needed)

    def _effective_view_mode(mode, flag_id=None):
        if mode == "complete" and dual_complete_available(flag_id):
            return "complete"
        if mode in ("occult", "complete") and _dual_active_week() >= 2:
            return "occult"
        return "scientific"

    def set_view_mode(mode):
        global current_view_mode
        current_view_mode = _effective_view_mode(mode)

    def get_view_mode(flag_id=None):
        # 加载旧存档后也在读取端校正：不依赖用户再点一次切换。
        return _effective_view_mode(current_view_mode, flag_id)

    def get_h_description(flag_id):
        descs = DUAL_H_DESCRIPTIONS.get(flag_id)
        return descs[get_view_mode(flag_id)] if descs else ""

    def _dual_h_view_name(flag_id=None):
        return {"scientific": "表面", "occult": "另一种解释",
                "complete": "看穿"}[get_view_mode(flag_id)]

    def auto_set_view_by_week():
        set_view_mode("occult" if _dual_active_week() >= 2 else "scientific")


# ============================================================================
# Screen：视角切换面板
# ============================================================================
screen view_mode_switcher():
    # QA98：点击选项后同时应用并关闭面板；旧版只有 Function 且无选中态，
    # 玩家点完面板毫无变化、不知是否生效。关闭后回到手帐/现场即可看到变化。
    modal True
    zorder 100
    key "K_ESCAPE" action Hide("view_mode_switcher")

    add Solid("#000000cc")

    $ _vm_sc = pref_ui_scale()
    $ _vm_t = max(0.0, min((_vm_sc - 1.0) / 0.75, 1.0))
    $ _vm_fs_title = pref_fs(26, 20, 44)
    $ _vm_fs_sub = pref_fs(16, 12, 28)
    $ _vm_fs_btn = pref_fs(18, 14, 30)
    $ _vm_fs_close = pref_fs(14, 11, 26)
    $ _vm_fw = 600 if _vm_sc <= 1.0 else int(round(600 + 300 * _vm_t))
    $ _vm_fh = 400 if _vm_sc <= 1.0 else int(round(400 + 280 * _vm_t))
    $ _vm_pad = 30 if _vm_sc <= 1.0 else int(round(30 + 16 * _vm_t))
    $ _vm_rule = 250 if _vm_sc <= 1.0 else int(round(250 + 110 * _vm_t))
    $ _vm_n1 = 20 if _vm_sc <= 1.0 else int(round(20 + 12 * _vm_t))
    $ _vm_n2 = 30 if _vm_sc <= 1.0 else int(round(30 + 16 * _vm_t))
    $ _vm_bw = 400 if _vm_sc <= 1.0 else int(round(400 + 160 * _vm_t))
    $ _vm_bh = 60 if _vm_sc <= 1.0 else int(round(60 + 30 * _vm_t))
    $ _vm_sp = 15 if _vm_sc <= 1.0 else int(round(15 + 9 * _vm_t))

    frame:
        xalign 0.5
        yalign 0.5
        xsize _vm_fw
        ysize _vm_fh
        background "#1a1a1a"
        padding (_vm_pad, _vm_pad, _vm_pad, _vm_pad)

        has vbox
        text "—— 同一个现场，换个眼光再看 ——":
            xalign 0.5
            size _vm_fs_title
            color "#cdbfa0"
            bold True

        add "#b8924a" xalign 0.5 yalign 0.15 xsize _vm_rule ysize 1

        null height _vm_n1

        text "同一件事，你可以只看表面，也可以往深里再想一层。":
            xalign 0.5
            size _vm_fs_sub
            color "#888"

        null height _vm_n2

        vbox:
            spacing _vm_sp
            xalign 0.5

            button:
                action [Function(set_view_mode, "scientific"), Hide("view_mode_switcher")]
                xsize _vm_bw
                ysize _vm_bh
                background "#2a2520"
                hover_background "#3a3530"

                text "只看表面":
                    size _vm_fs_btn color "#cdbfa0" xalign 0.5

            if _dual_active_week() >= 2:
                button:
                    action [Function(set_view_mode, "occult"), Hide("view_mode_switcher")]
                    xsize _vm_bw
                    ysize _vm_bh
                    background "#2a2520"
                    hover_background "#3a3530"

                    text "换个眼光":
                        size _vm_fs_btn color "#cdbfa0" xalign 0.5

            if dual_complete_available():
                button:
                    action [Function(set_view_mode, "complete"), Hide("view_mode_switcher")]
                    xsize _vm_bw
                    ysize _vm_bh
                    background "#2a2520"
                    hover_background "#3a3530"

                    text "再想深一层":
                        size _vm_fs_btn color "#cdbfa0" xalign 0.5

        textbutton "关闭":
            action Hide("view_mode_switcher")
            xalign 0.5
            text_color "#888"
            text_size _vm_fs_close
